#!/usr/bin/env python3
"""`agent-bios update --check` records the answer of the registry, or of the installation page where npm
is missing and on Windows, or that there was none; and the launcher of a private installation shows its
version, asks once a day and announces a newer one.

The registry is a fake `npm` on PATH and the page a stand-in, so nothing here reaches a network. The failing lookup is the
half that matters: an offline machine must record its attempt, or it retries on every launch.
"""
import contextlib
import http.client
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "compose"))
import host_platform
import install_page
import native_cli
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
                   AGENT_BIOS_PYTHON=sys.executable)
        env.update(extra)
        script = f'{before}\nexec bash "$1" update --check'
        return subprocess.run([shutil.which("bash"), "-c", script, "check", str(ROOT / "install.sh")], env=env,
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

    def test_a_file_in_the_working_directory_is_not_run(self):
        # The launcher starts the lookup in the home folder, where a json.py can be anything.
        self.registry("9.9.9")
        (self.home / "json.py").write_text("open('ran', 'w')\nraise SystemExit(1)\n", encoding="utf-8")
        result = self.check(cwd=self.home)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertFalse((self.home / "ran").exists())
        self.assertEqual("9.9.9", json.loads(self.cache.read_text(encoding="utf-8"))["latest"])

    def test_the_record_goes_where_the_launcher_is_told_to_read_it(self):
        self.registry("9.9.9")
        record = self.root / "elsewhere/record.json"
        result = self.check(AGENT_BIOS_UPDATE_CHECK_STATE=str(record))
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("9.9.9", json.loads(record.read_text(encoding="utf-8"))["latest"])
        self.assertFalse(self.cache.exists())

    def without_npm(self, answer):
        """A PATH that holds the tools the command uses and no npm, and a Python whose page module answers."""
        tools = self.root / "tools"
        tools.mkdir()
        for name in ("bash", "sh", "date", "tr", "dirname", "readlink", "mkdir"):
            (tools / name).symlink_to(shutil.which(name))
        python = self.stub / "python"
        python.write_text(f'#!/bin/sh\ncase "$1" in */install_page.py) {answer};; esac\n'
                          f'exec "{sys.executable}" "$@"\n', encoding="utf-8")
        python.chmod(0o755)
        return {"PATH": str(tools), "AGENT_BIOS_PYTHON": str(python)}

    def test_without_npm_the_installation_page_is_asked(self):
        result = self.check(**self.without_npm("echo 9.9.9; exit 0"))
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("9.9.9", json.loads(self.cache.read_text(encoding="utf-8"))["latest"])

    def test_a_page_that_does_not_answer_records_the_attempt_and_no_version(self):
        result = self.check(**self.without_npm("exit 1"))
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("could not reach the installation page", result.stdout)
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


class InstallationPageTest(unittest.TestCase):
    """The page's answer, and `agent-bios update` of the entry Windows runs."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="agent-bios-page-")).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.cache = self.home / ".local/share/agent-bios/update-check.json"
        environment = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        environment.start()
        self.addCleanup(environment.stop)
        for name in ("AGENT_BIOS_UPDATE_CHECK", "AGENT_BIOS_UPDATE_CHECK_STATE", "AGENT_BIOS_WINDOWS_BINDING"):
            os.environ.pop(name, None)
        self.asked = []

    def page(self, body):
        def answer(request, timeout, context):
            self.asked.append(request.full_url)
            if isinstance(body, Exception):
                raise body
            return io.BytesIO(body)
        return patch.object(install_page.urllib.request, "urlopen", answer)

    def update(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = native_cli.main(["update", *args])
        return code, out.getvalue()

    def test_the_version_the_page_serves_is_read_from_its_tag(self):
        for body, version in ((b'{"tag": "windows-script-v9.9.9-preview.2"}', "9.9.9"),
                              (b'{"tag": "windows-script-v9.9.9"}', "9.9.9"),
                              (b'{"tag": "windows-script-v9.9.9-preview.2 and more"}', None),
                              (b'{"tag": null}', None), (b'[]', None), (b'<html>', None), (b'\xff', None),
                              (b'{"tag": "windows-script-v9.9.9"}' + b" " * install_page.ANSWER_LIMIT, None),
                              (OSError("no network"), None), (http.client.BadStatusLine("?"), None)):
            with self.subTest(body=body if isinstance(body, Exception) else body[:50]), self.page(body):
                self.assertEqual(version, install_page.served_version())
        # The address is the repository's page, which the README's commands name too.
        page = self.asked[0].removesuffix("/bootstrap.json")
        self.assertIn(install_page.windows_command(), (ROOT / "README.md").read_text(encoding="utf-8").splitlines())
        self.assertIn(page + "/install.ps1", install_page.windows_command())

    def test_a_repository_elsewhere_has_no_page_of_ours(self):
        # <owner>.github.io of another host's owner belongs to whoever has that name on GitHub.
        package = self.home / "package.json"
        package.write_text('{"repository": {"url": "git+https://gitlab.test/acme/agent-bios.git"}}', encoding="utf-8")
        with patch.object(install_page, "PACKAGE", package), self.page(b'{"tag": "windows-script-v9.9.9"}'):
            self.assertIsNone(install_page.served_version())
            with patch.dict(os.environ, AGENT_BIOS_WINDOWS_BINDING="deployment.json"):
                code, out = self.update()
        self.assertEqual([], self.asked)
        self.assertEqual(0, code)
        self.assertNotIn("irm", out)

    def test_a_python_without_certificates_uses_the_systems(self):
        bundle, later = self.home / "system.pem", self.home / "later.pem"
        for path in (bundle, later):
            path.write_text("", encoding="utf-8")
        places = (self.home / "absent.pem", bundle, later)
        for held, loaded in ((0, [str(bundle)]), (1, [])):
            context = Mock(cert_store_stats=Mock(return_value={"x509_ca": held}))
            with self.subTest(held=held), patch.object(install_page, "SYSTEM_BUNDLES", places), \
                    patch.object(install_page.ssl, "create_default_context", return_value=context):
                self.assertIs(context, install_page.trust())
                self.assertEqual(loaded, [call.args[0] for call in context.load_verify_locations.call_args_list])

    def test_a_check_is_recorded_where_the_launcher_reads_it(self):
        with self.page(b'{"tag": "windows-script-v9.9.9-preview.2"}'):
            code, out = self.update("--check")
        self.assertEqual(0, code)
        self.assertIn("latest 9.9.9", out)
        record = json.loads(self.cache.read_text(encoding="utf-8"))
        self.assertEqual(("9.9.9", PACKAGE["version"]), (record["latest"], record["current"]))
        self.assertLess(abs(time.time() - record["checked_at"]), 60)

    def test_the_record_goes_where_the_launcher_is_told_to_read_it(self):
        record = self.home / "elsewhere/record.json"
        with patch.dict(os.environ, AGENT_BIOS_UPDATE_CHECK_STATE=str(record)), \
                self.page(b'{"tag": "windows-script-v9.9.9"}'):
            self.assertEqual(0, self.update("--check")[0])
        self.assertEqual("9.9.9", json.loads(record.read_text(encoding="utf-8"))["latest"])
        self.assertFalse(self.cache.exists())

    def test_a_check_without_an_answer_records_the_attempt(self):
        with self.page(OSError("no network")):
            code, out = self.update("--check")
        self.assertEqual(0, code)
        self.assertIn("could not reach the installation page", out)
        self.assertNotIn("latest", json.loads(self.cache.read_text(encoding="utf-8")))

    def test_the_opt_out_asks_and_records_nothing(self):
        with patch.dict(os.environ, AGENT_BIOS_UPDATE_CHECK="0"), self.page(b"{}"):
            code, out = self.update("--check")
        self.assertEqual((0, [], False), (code, self.asked, self.cache.exists()))
        self.assertIn("update check disabled", out)

    def test_update_prints_the_install_command_and_asks_nothing(self):
        for binding, named in (({"AGENT_BIOS_WINDOWS_BINDING": "deployment.json"}, True), ({}, False)):
            # The EXE installer's copy and a checkout run this entry too; the command would add a second copy.
            with self.subTest(binding=binding), patch.dict(os.environ, binding), self.page(b"{}"):
                code, out = self.update()
                self.assertEqual((0, []), (code, self.asked))
                self.assertEqual(named, install_page.windows_command() in out, out)
        self.assertEqual(2, self.update("--bogus")[0])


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
        self.assertEqual(f"{self.home} view {PACKAGE['name']} version\n", self.asked.read_text(encoding="utf-8"))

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

    def test_an_older_answer_is_asked_for_again(self):
        self.record(PACKAGE["version"], age=25 * 3600)
        with patch.object(self.launcher.subprocess, "Popen") as started:
            self.assertEqual(self.here, self.launcher.version_label())
            started.assert_called_once()

    def test_windows_asks_through_its_own_entry(self):
        with patch.object(host_platform, "WINDOWS", True), \
                patch.object(self.launcher.subprocess, "Popen") as started:
            self.assertEqual(self.here, self.launcher.version_label())
        self.assertEqual([sys.executable, str(ROOT / "compose/native_cli.py"), "update", "--check"],
                         started.call_args.args[0])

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
