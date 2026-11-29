"""The POSIX interpreter binding the standalone install command relies on.

A command that exports AGENT_BIOS_PYTHON holds every Python step to that interpreter:
install.sh, the agent-launch launcher it deploys, the launcher's shell adapters and the
managed-environment provisioner. Unset, each keeps resolving python3 on PATH.
"""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from instructions_install import InstructionsInstaller, InstallError
from instructions_setup import dependency_inventory

ROOT = Path(__file__).resolve().parents[1]
POSIX_ONLY = unittest.skipIf(os.name == "nt", "POSIX command binding")
# A command-position python3: at a line start, after `exec`, a pipe, `$(`, `!` or an
# assignment prefix -- not inside a word, a path or a quoted message.
BARE = re.compile(r'(?:^|[\s|(!;&])python3(?=\s+["\'$-])')


def recording_interpreter(directory: Path, name: str, log: Path) -> Path:
    path = directory / name
    path.write_text('#!/bin/sh\nprintf "%s\\n" "$0" "$@" > ' + "'" + str(log) + "'\n"
                    'printf "AGENT_BIOS_PYTHON=%s\\n" "${AGENT_BIOS_PYTHON:-}" >> ' + "'" + str(log) + "'\n")
    path.chmod(0o755)
    return path


def decoy_path(directory: Path) -> str:
    decoy = directory / "decoy"
    decoy.mkdir()
    (decoy / "python3").write_text("#!/bin/sh\necho PATH-PYTHON-DECOY >&2\nexit 97\n")
    (decoy / "python3").chmod(0o755)
    return str(decoy) + os.pathsep + "/usr/bin:/bin"


@POSIX_ONLY
class InstallShBindingTests(unittest.TestCase):
    def run_cli(self, env, *args):
        return subprocess.run(["/bin/bash", str(ROOT / "install.sh"), *args], env=env,
                              capture_output=True, text=True, timeout=30)

    def test_bound_interpreter_runs_the_command_instead_of_path_python3(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "argv"
            bound = recording_interpreter(root, "bound-python", log)
            env = {"HOME": str(root), "PATH": decoy_path(root), "AGENT_BIOS_PYTHON": str(bound)}
            result = self.run_cli(env, "instructions", "show", "한글 & value")
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertNotIn("PATH-PYTHON-DECOY", result.stderr)
            self.assertEqual([str(bound), str(ROOT / "compose/instructions.py"), "--repo", str(ROOT),
                              "show", "한글 & value", f"AGENT_BIOS_PYTHON={bound}"],
                             log.read_text(encoding="utf-8").splitlines())

    def test_a_relative_or_missing_binding_stops_before_any_python_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for value, words in (("bin/python3", "must be an absolute path"),
                                 (str(root / "gone/python3"), "missing or not executable"),
                                 (str(root), "missing or not executable")):
                result = self.run_cli({"HOME": str(root), "PATH": decoy_path(root) if not (root / "decoy").exists()
                                       else str(root / "decoy") + os.pathsep + "/usr/bin:/bin",
                                       "AGENT_BIOS_PYTHON": value}, "instructions", "show")
                self.assertEqual(2, result.returncode, value)
                self.assertIn(words, result.stderr, value)
                self.assertNotIn("PATH-PYTHON-DECOY", result.stderr, value)

    def test_unbound_install_sh_still_resolves_python3_on_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self.run_cli({"HOME": str(root), "PATH": decoy_path(root)}, "instructions", "show")
            self.assertEqual(97, result.returncode)
            self.assertIn("PATH-PYTHON-DECOY", result.stderr)

    def test_no_shipped_shell_step_runs_a_bare_python3(self):
        # The binding is only as good as its coverage: one bare python3 left in a command
        # position runs whatever PATH finds on a machine that has no usable one.
        allowed = {"install.sh": {'  PY=python3'},
                   "wrappers/claude-run.sh": {'helper_python="${AGENT_BIOS_PYTHON:-python3}"'},
                   "wrappers/codex-run.sh": {'helper_python="${AGENT_BIOS_PYTHON:-python3}"'},
                   "launch/provision-venv.sh": {'PYTHON="${AGENT_LAUNCH_PYTHON:-${AGENT_BIOS_PYTHON:-python3}}"'}}
        for relative, exempt in allowed.items():
            text = (ROOT / relative).read_text(encoding="utf-8")
            found = [line for line in text.splitlines()
                     if not line.lstrip().startswith("#") and BARE.search(line) and line not in exempt]
            self.assertEqual([], found, relative)
            for line in exempt:
                self.assertIn(line, text.splitlines(), relative)
        self.assertTrue(BARE.search('  exec python3 "$x"') and BARE.search('t="$(python3 -c 1)"'))


@POSIX_ONLY
class LauncherBindingTests(unittest.TestCase):
    def installer(self, home, **extra):
        with patch("instructions_install.WINDOWS", False):
            return InstructionsInstaller(ROOT, {"HOME": str(home), **extra})

    def test_unbound_launcher_keeps_the_released_bytes(self):
        with tempfile.TemporaryDirectory() as tmp, patch("instructions_install.WINDOWS", False):
            installer = self.installer(tmp)
            self.assertIsNone(installer._current_launcher_runtime())
            body = installer._launcher_body(ROOT).decode()
            self.assertTrue(body.endswith('exec python3 "$AGENT_BIOS_PACKAGE_ROOT/launch/agent-launch.py" "$@"\n'))
            self.assertEqual(body, installer._launcher_body(ROOT, launcher_runtime=None, current=False).decode())
            self.assertNotIn("AGENT_BIOS_PYTHON", body)

    def test_bound_launcher_exports_and_runs_its_recorded_interpreter(self):
        with tempfile.TemporaryDirectory() as tmp, patch("instructions_install.WINDOWS", False):
            root = Path(tmp)
            log = root / "argv"
            bound = recording_interpreter(root, "bound python's", log)
            installer = self.installer(root, AGENT_BIOS_PYTHON=str(bound))
            spec = installer._current_launcher_runtime()
            self.assertEqual({"schema_version": 1, "python": str(bound), "environment": {}}, spec)
            body = installer._launcher_body(ROOT)
            self.assertEqual(body, installer._launcher_body(ROOT, launcher_runtime=spec, current=False))
            launcher = root / "agent-launch"
            launcher.write_bytes(body)
            launcher.chmod(0o755)
            result = subprocess.run([str(launcher), "--help", "한글 & value"], capture_output=True, text=True,
                                    env={"HOME": str(root), "PATH": decoy_path(root)}, timeout=30)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([str(bound), str(ROOT / "launch/agent-launch.py"), "--help", "한글 & value",
                              f"AGENT_BIOS_PYTHON={bound}"], log.read_text(encoding="utf-8").splitlines())

    def test_recorded_binding_validates_after_the_interpreter_changes_and_refuses_tampering(self):
        with tempfile.TemporaryDirectory() as tmp, patch("instructions_install.WINDOWS", False):
            home = Path(tmp)
            spec = {"schema_version": 1, "python": "/opt/old/bin/python3", "environment": {}}
            recorded = self.installer(home, AGENT_BIOS_PYTHON="/opt/old/bin/python3")
            body = recorded._launcher_body(ROOT)
            launcher = recorded.bin_root / "agent-launch"
            record = {"launcher": {"path": str(launcher), "sha256": hashlib.sha256(body).hexdigest()},
                      "launcher_runtime": spec, "config_files": []}
            moved = self.installer(home, AGENT_BIOS_PYTHON="/opt/new/bin/python3")
            moved._validate_owned_record(record, ROOT)
            self.assertNotEqual(body, moved._launcher_body(ROOT))
            unbound = self.installer(home)
            unbound._validate_owned_record(record, ROOT)
            for broken in ({**spec, "python": "relative/python3"}, {**spec, "environment": {"X": "/y"}},
                           {**spec, "python": "/opt/bad\n/python3"}):
                with self.assertRaises(InstallError):
                    unbound._launcher_body(ROOT, launcher_runtime=broken, current=False)
            record["launcher"]["sha256"] = "0" * 64
            with self.assertRaisesRegex(InstallError, "launcher ownership"):
                unbound._validate_owned_record(record, ROOT)

    def test_a_relative_binding_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp, patch("instructions_install.WINDOWS", False):
            with self.assertRaisesRegex(InstallError, "absolute"):
                self.installer(tmp, AGENT_BIOS_PYTHON="python3")._current_launcher_runtime()


@POSIX_ONLY
class ChildInterpreterTests(unittest.TestCase):
    def test_adapters_run_their_helpers_under_the_bound_interpreter(self):
        # Each adapter's helper calls go through one variable whose default is the only
        # python3 left, so binding it moves every call (checked statically above too).
        for relative in ("wrappers/claude-run.sh", "wrappers/codex-run.sh"):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn('helper_python="${AGENT_BIOS_PYTHON:-python3}"', text)
            self.assertGreater(text.count('"$helper_python"'), 3, relative)

    def test_provisioner_creates_the_managed_environment_with_the_bound_interpreter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "argv"
            bound = recording_interpreter(root, "bound-python", log)
            env = {"HOME": str(root), "PATH": decoy_path(root), "AGENT_BIOS_PYTHON": str(bound),
                   "AGENT_LAUNCH_VENV": str(root / "venv")}
            subprocess.run(["/bin/bash", str(ROOT / "launch/provision-venv.sh"), "--learning-only"],
                           env=env, capture_output=True, text=True, timeout=30)
            self.assertTrue(log.is_file(), "the bound interpreter was never asked")
            self.assertEqual(str(bound), log.read_text(encoding="utf-8").splitlines()[0])
            env["AGENT_LAUNCH_PYTHON"] = str(recording_interpreter(root, "chosen-python", log))
            subprocess.run(["/bin/bash", str(ROOT / "launch/provision-venv.sh"), "--learning-only"],
                           env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(env["AGENT_LAUNCH_PYTHON"], log.read_text(encoding="utf-8").splitlines()[0])

    def test_dependency_chooser_reports_the_bound_interpreter_not_path_python3(self):
        seen = []

        def runner(argv, **_kwargs):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, stdout="3.13.18\n", stderr="")

        def which(name, path=None):
            return "/usr/bin/" + name

        rows = dependency_inventory(ROOT, {"HOME": "/nonexistent-home", "PATH": "/usr/bin",
                                           "AGENT_BIOS_PYTHON": "/opt/bound/bin/python3"},
                                    runner=runner, which=which, system="Linux")
        row = next(row for row in rows if row["id"] == "python3")
        self.assertEqual("/opt/bound/bin/python3", row["path"])
        venv = next(row for row in rows if row["id"] == "python-venv")
        self.assertEqual("/opt/bound/bin/python3", venv["path"])
        rows = dependency_inventory(ROOT, {"HOME": "/nonexistent-home", "PATH": "/usr/bin"},
                                    runner=runner, which=which, system="Linux")
        self.assertEqual("/usr/bin/python3", next(row for row in rows if row["id"] == "python3")["path"])


if __name__ == "__main__":
    unittest.main()
