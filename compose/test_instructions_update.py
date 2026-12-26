#!/usr/bin/env python3
"""`agent-bios update --check` records what the registry answered, or that it did not answer.

The registry is a fake `npm` on PATH, so nothing here reaches a network. The failing lookup is the
half that matters: an offline machine must record its attempt, or it retries on every launch.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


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


if __name__ == "__main__":
    unittest.main()
