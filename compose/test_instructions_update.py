#!/usr/bin/env python3
"""`agent-bios update --check` records what the registry answered, or that it did not answer, and the
launcher of a private installation shows its version, asks once a day and announces a newer one.

The registry is a fake `npm` on PATH, so nothing here reaches a network. The failing lookup is the
half that matters: an offline machine must record its attempt, or it retries on every launch.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))


@unittest.skipIf(os.name == "nt", "install.sh is the POSIX front end")
class UpdateCheckTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="agent-bios-update-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.home, self.stub = self.root / "home", self.root / "stub"
        self.home.mkdir()
        self.stub.mkdir()
        self.cache = self.home / ".local/share/agent-bios/update-check.json"

    def registry(self, version):
        """A registry that answers `version`, or with None one that cannot be reached."""
        # Like node, the stub cannot run in a working directory that no longer exists.
        answer = "exit 1" if version is None else (
            f'pwd -P >/dev/null 2>&1 || exit 1\n[ "$1" = view ] && echo "{version}"\nexit 0')
        npm = self.stub / "npm"
        npm.write_text(f"#!/bin/sh\n{answer}\n", encoding="utf-8")
        npm.chmod(0o755)

    def check(self, *, cwd=None, before="", **extra):
        env = {key: value for key, value in os.environ.items() if not key.startswith("AGENT_BIOS_")}
        env.update(HOME=str(self.home), PATH=f"{self.stub}{os.pathsep}{env.get('PATH', '')}",
                   AGENT_BIOS_PYTHON=sys.executable, **extra)
        script = f'{before}\nexec bash "$1" update --check'
        return subprocess.run(["bash", "-c", script, "check", str(ROOT / "install.sh")], env=env,
                              cwd=cwd or self.root, capture_output=True, text=True, timeout=60)

    def test_an_answer_is_recorded_beside_the_installed_version(self):
        self.registry("9.9.9")
        result = self.check()
        self.assertEqual(0, result.returncode, result.stderr)
        record = json.loads(self.cache.read_text(encoding="utf-8"))
        installed = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(("9.9.9", installed), (record["latest"], record["current"]))

    def test_a_deleted_working_directory_still_reaches_the_registry(self):
        self.registry("9.9.9")
        gone = self.root / "gone"
        gone.mkdir()
        result = self.check(cwd=gone, before='rmdir "$PWD"')
        self.assertFalse(gone.exists())
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("9.9.9", json.loads(self.cache.read_text(encoding="utf-8"))["latest"])

    def test_an_unreachable_registry_records_the_attempt_and_no_version(self):
        self.registry(None)
        result = self.check()
        self.assertEqual(0, result.returncode, result.stderr)
        record = json.loads(self.cache.read_text(encoding="utf-8"))
        self.assertIn("checked_at", record)
        self.assertNotIn("latest", record)

    def test_the_opt_out_writes_nothing_and_says_why(self):
        self.registry("9.9.9")
        result = self.check(AGENT_BIOS_UPDATE_CHECK="0")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertFalse(self.cache.exists())
        self.assertIn("update check disabled", result.stdout)

    def test_the_retired_global_installer_is_refused_rather_than_replaced(self):
        for command in ("install", "onboard", "update", "verify", "status", "uninstall"):
            with self.subTest(command=command):
                result = subprocess.run(
                    ["bash", str(ROOT / "install.sh"), command],
                    env={**os.environ, "HOME": str(self.home), "AGENT_BIOS_LEGACY_INSTALL": "1"},
                    cwd=self.root, capture_output=True, text=True, timeout=60)
                self.assertEqual(2, result.returncode)
                self.assertIn("agent-bios migrate", result.stdout)
        self.assertEqual([], list(self.home.iterdir()))


class LauncherVersionTest(unittest.TestCase):
    """The launcher's version line, with the real `update --check` of the package behind it."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="agent-bios-version-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.home, self.state, self.stub, self.project = [
            self.root / name for name in ("home", "state", "stub", "project")]
        for path in (self.home, self.state, self.stub, self.project):
            path.mkdir()
        self.cache, self.asked = self.home / ".local/share/agent-bios/update-check.json", self.root / "asked"
        npm = self.stub / "npm"
        npm.write_text(f'#!/bin/sh\necho "$(pwd -P) $*" >> "{self.asked}"\necho 99.0.0\n', encoding="utf-8")
        npm.chmod(0o755)
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("AGENT_BIOS_", "AGENT_LAUNCH_"))}
        env.update(HOME=str(self.home), AGENT_BIOS_STATE_DIR=str(self.state),
                   AGENT_BIOS_PRIVATE_INSTRUCTIONS="1", AGENT_BIOS_PACKAGE_ROOT=str(ROOT),
                   AGENT_LAUNCH_LANG="en", PATH=f"{self.stub}{os.pathsep}/usr/bin{os.pathsep}/bin",
                   AGENT_BIOS_PYTHON=sys.executable)
        environment = patch.dict(os.environ, env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.project)
        spec = importlib.util.spec_from_file_location("version_test_launcher", ROOT / "launch/agent-launch.py")
        self.launcher = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.launcher
        spec.loader.exec_module(self.launcher)
        self.launcher.load_catalogs(ROOT / "launch/agent-launch.toml")
        self.here = f"agent-bios v{PACKAGE['version']} · {PACKAGE['releaseDate']}"

    def record(self, latest, age=0):
        self.cache.parent.mkdir(parents=True)
        self.cache.write_text(json.dumps({"checked_at": int(time.time()) - age, "latest": latest}), encoding="utf-8")

    def answered(self):
        deadline = time.monotonic() + 30
        while not self.cache.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(self.cache.exists(), "the lookup recorded nothing")

    @unittest.skipIf(os.name == "nt", "the lookup is install.sh's")
    def test_a_private_installation_asks_once_and_then_announces(self):
        for _ in range(3):  # one launch draws several screens
            self.assertEqual(self.here, self.launcher.version_label())
        self.answered()
        self.assertEqual(f"{self.here} · v99.0.0 available", self.launcher.version_label())
        # Not from the user's project, whose .npmrc npm would read.
        self.assertEqual(f"{ROOT} view {PACKAGE['name']} version\n", self.asked.read_text(encoding="utf-8"))

    def test_the_notice_names_the_update_command_where_there_is_one(self):
        self.record("99.0.0")
        for found, notice in ((None, "v99.0.0 available"),
                              ("/bin/agent-bios", "v99.0.0 available: agent-bios update")):
            with self.subTest(found=found), patch.object(self.launcher.shutil, "which", return_value=found):
                self.assertEqual(f"{self.here} · {notice}", self.launcher.version_label())

    def test_an_answer_of_the_last_day_is_not_asked_for_again(self):
        self.record(PACKAGE["version"], age=23 * 3600)
        with patch.object(self.launcher.subprocess, "Popen") as started:
            self.assertEqual(self.here, self.launcher.version_label())
            started.assert_not_called()

    @unittest.skipIf(os.name == "nt", "the lookup is install.sh's")
    def test_an_older_answer_is_asked_for_again(self):
        self.record(PACKAGE["version"], age=25 * 3600)
        with patch.object(self.launcher.subprocess, "Popen") as started:
            self.assertEqual(self.here, self.launcher.version_label())
            started.assert_called_once()

    def test_the_opt_out_shows_the_version_and_asks_nothing(self):
        with patch.dict(os.environ, AGENT_BIOS_UPDATE_CHECK="0"), \
                patch.object(self.launcher.subprocess, "Popen") as started:
            self.assertEqual(self.here, self.launcher.version_label())
            started.assert_not_called()

    def test_a_launcher_outside_a_private_installation_shows_and_asks_nothing(self):
        with patch.dict(os.environ, AGENT_BIOS_PRIVATE_INSTRUCTIONS="0"), \
                patch.object(self.launcher.subprocess, "Popen") as started:
            self.assertIsNone(self.launcher.version_label())
            started.assert_not_called()


if __name__ == "__main__":
    unittest.main()
