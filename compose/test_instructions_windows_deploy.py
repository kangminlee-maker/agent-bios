"""Ownership, state-preservation and binding tests without mutating host PATH."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import windows_deploy as deploy

# What the bootstrap passes with --python-approval: the release's runtime policy and series.
APPROVAL = {"series": "3.14", "publisher_thumbprints": ["2650247A" + "0" * 32],
            "publisher_identities": [{"publisher": "Python Software Foundation",
                                      "root": "F40042E2E5F7E8EF8189FED15519AECE42C3BFA2",
                                      "eku": "1.3.6.1.4.1.311.97.608394634.79987812.305991749.578777327"}]}
CPYTHON_3_14_11 = {"version": [3, 14, 11], "bits": 64, "machine": "AMD64", "implementation": "cpython"}


class Integration:
    def __init__(self):
        self.applied = []
        self.removed = []
        self.fail = False

    def apply(self, root, prior):
        if self.fail:
            raise OSError("simulated platform failure")
        self.applied.append(root)
        return {"owner": deploy.OWNER, "schema_version": 1, "root": str(root), "path_entry": str(root / "bin"), "shortcuts": {}}

    def remove(self, root, receipt):
        self.removed.append(root)
        return []


class Installer:
    def __init__(self, root):
        self.record_path = root / "runtime/private-install.json"
        self.installs, self.verifies, self.uninstalls = 0, 0, 0
        self.fail = False
        self.active = False
        self.env = None
        self.report = None

    def install(self):
        self.installs += 1
        if self.fail:
            raise RuntimeError("native update failure")

    def verify(self):
        self.verifies += 1

    def uninstall(self):
        self.uninstalls += 1
        self.record_path.unlink(missing_ok=True)
        return self.report

    def _active_intents(self):
        return ["active"] if self.active else []


class MemoryWindowsIntegration(deploy.WindowsIntegration):
    """Use production PATH/shortcut ownership logic with isolated OS adapters."""
    def __init__(self, value="other;entry"):
        self.value = value
        self.kind = 2
        self.writes = []
        self.revision = 0

    def _path(self):
        return self.value, self.kind

    def _set_path(self, value, kind):
        self.value, self.kind = value, kind
        self.writes.append(value)

    def _shortcut(self, target, destination, command):
        self.revision += 1
        destination.write_text(str(target) + " " + command + " " + str(self.revision), encoding="utf-8")


class WindowsDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()
        self.source = self.base / "approved 한글 bundle"
        self.root = self.base / "Programs/app with spaces"
        self.state = self.base / "private state"
        self.python = self.base / "external python/python.exe"
        self.python.parent.mkdir()
        self.python.write_bytes(b"approved Python fixture")
        self.env = {"HOME": str(self.base / "home"), "AGENT_BIOS_STATE_DIR": str(self.state)}
        self.integration = Integration()
        self.installer = Installer(self.state)
        self.probes = []
        self.bundle()
        self.subject = self.deployment()

    def tearDown(self):
        self.temp.cleanup()

    def bundle(self, version="0.19.3"):
        for relative in ("package/compose", "dependencies"):
            (self.source / relative).mkdir(parents=True, exist_ok=True)
        (self.source / "package/package.json").write_text(json.dumps({"name": "agent-bios", "version": version}), encoding="utf-8")
        (self.source / "package/compose/runtime_entry.py").write_text("# entry fixture\n", encoding="utf-8")
        (self.source / "package/compose/native_cli.py").write_text("# native fixture\n", encoding="utf-8")
        (self.source / "dependencies/package.py").write_text("# dependencies fixture\n", encoding="utf-8")
        (self.source / "package/compose/windows_command.py").write_text("# command fixture\n", encoding="utf-8")

    def factory(self, package, env):
        self.installer.env = env
        return self.installer

    def probe(self, binding):
        self.probes.append(binding)
        self.assertTrue(Path(binding["python"]["path"]).is_file())
        self.assertEqual(deploy._hash(Path(binding["python"]["path"])), binding["python"]["sha256"])

    def deployment(self, **kwargs):
        return deploy.Deployment(self.root, environ=self.env, integration=self.integration,
                                 installer_factory=self.factory, probe=kwargs.pop("probe", self.probe), **kwargs)

    def install(self, managed=None, approval=APPROVAL):
        return self.subject.install(self.source, self.python, managed, approval)

    def configured(self):
        self.installer.record_path.parent.mkdir(parents=True, exist_ok=True)
        self.installer.record_path.write_text('{"selection":["@local/personal"]}', encoding="utf-8")

    def binding(self):
        return deploy._json(self.root / "deployment.json")

    def test_first_install_is_software_only_and_writes_the_commands(self):
        result = self.install()
        self.assertTrue(result["configuration_pending"])
        self.assertFalse(result["private_environment_updated"])
        self.assertEqual(self.installer.installs, 0)
        self.assertEqual(self.binding()["python"]["managed_root"], None)
        self.assertEqual({entry.name for entry in (self.root / "bin").iterdir()}, set(deploy.COMMANDS))
        self.assertEqual(self.subject.verify()["version"], "0.19.3")

    def test_each_command_is_one_cmd_line_running_the_bound_python_without_powershell(self):
        # PATH names bin/. PowerShell picks a .ps1 over a .cmd and a new window's default
        # Restricted policy refuses it, and a per-run policy bypass is what security products
        # flag (2026-12-01), so a command runs the bound Python itself and no script file.
        result = self.install()
        binding = self.binding()
        self.assertEqual(result["path_root"], str(self.root / "bin"))
        self.assertEqual(result["commands_root"], str(self.root / "bin"))
        release = str(Path(binding["release_root"]).relative_to(self.root)).replace("/", "\\")
        for name, command in deploy.COMMANDS.items():
            path = self.root / "bin" / name
            body = path.read_bytes().decode("ascii")
            lines = body.split("\r\n")
            self.assertEqual(lines[0], "@echo off")
            self.assertEqual(lines[2:], [""])
            # Uninstall deletes this file and bin/ while Python runs, so the batch has ended
            # before Python starts and nothing after it reads the file (CI, 2026-12-01).
            self.assertTrue(lines[1].startswith(f'(goto) 2>nul & "{self.python}" -I -X utf8 '), lines[1])
            self.assertTrue(lines[1].endswith(
                f'"%~dp0..\\{release}\\package\\compose\\windows_command.py" --root "%~dp0.." {command} %*'), lines[1])
            self.assertNotIn("exit /b", body)
            self.assertIn(f'--dependencies "%~dp0..\\{release}\\dependencies"', lines[1])
            self.assertNotIn("powershell", body.lower())
            self.assertNotIn("ExecutionPolicy", body)
            self.assertEqual(binding["command_inventory"]["bin/" + name], deploy._hash(path))

    def test_a_python_is_named_only_by_what_a_cmd_line_reads_alike_everywhere(self):
        profile = self.base / "Users/홍길동"
        env = {"USERPROFILE": str(profile), "LOCALAPPDATA": str(profile / "AppData/Local"),
               "ProgramFiles": str(self.base / "PF")}
        root = profile / "AppData/Local/Programs/agent-bios-script"
        cases = [
            # The deployment's own runtime, from the command file's folder, before any variable.
            (root / "runtimes/abc/python.exe", "%~dp0..\\runtimes\\abc\\python.exe"),
            # The deepest per-user folder that leaves plain ASCII.
            (profile / "AppData/Local/Programs/Python/Python314/python.exe",
             "%LOCALAPPDATA%\\Programs\\Python\\Python314\\python.exe"),
            (profile / "scoop/python.exe", "%USERPROFILE%\\scoop\\python.exe"),
            (profile / "AppData/Local/Py 100%/python.exe", "%LOCALAPPDATA%\\Py 100%%\\python.exe"),
            # A plain path is written as it is, even under a folder with a variable: a 32-bit
            # cmd.exe expands %ProgramFiles% to Program Files (x86). A literal % is doubled.
            (self.base / "PF/Python 100% ok/python.exe", str(self.base / "PF/Python 100%% ok/python.exe")),
            (self.base / "plain/python.exe", str(self.base / "plain/python.exe")),
        ]
        for path, expected in cases:
            with self.subTest(path=str(path)):
                self.assertEqual(deploy._cmd_path(path, root, env, short_path=lambda _: None), expected)
        # Never by %ProgramFiles%, even where only that would leave plain ASCII.
        system = {**env, "ProgramFiles": str(self.base / "프로그램")}
        with self.assertRaisesRegex(deploy.DeploymentError, "-PrivateRuntime"):
            deploy._cmd_path(self.base / "프로그램/Python314/python.exe", root, system, short_path=lambda _: None)
        foreign = self.base / "업무 도구/python.exe"
        self.assertEqual(deploy._cmd_path(foreign, root, env, short_path=lambda _: "C:\\UPMU~1\\python.exe"),
                         "C:\\UPMU~1\\python.exe")
        for short in (None, "C:\\업무~1\\python.exe"):
            with self.subTest(short=short), self.assertRaisesRegex(deploy.DeploymentError, "-PrivateRuntime"):
                deploy._cmd_path(foreign, root, env, short_path=lambda _: short)

    def test_an_unnameable_python_is_refused_before_anything_is_written(self):
        python = self.base / "업무 도구/python.exe"
        python.parent.mkdir()
        python.write_bytes(b"approved Python fixture")
        with patch.object(deploy, "_short_path", return_value=None), \
             self.assertRaisesRegex(deploy.DeploymentError, "cannot be written into a cmd file"):
            self.subject.install(self.source, python)
        self.assertFalse((self.root / "bin").exists())
        self.assertFalse((self.root / "deployment.json").exists())

    def legacy_layout(self):
        """Turn the installed deployment into the shape 0.21.0 wrote: a signed PowerShell
        wrapper beside a policy-bypassing cmd shim in bin/, files keyed by name."""
        binding = self.binding()
        inventory = {}
        for name, wrapper in deploy.LEGACY_WRAPPERS.items():
            (self.root / "bin" / wrapper).write_bytes(b"# signed static wrapper fixture\r\n")
            (self.root / "bin" / name).write_bytes(deploy._legacy_shim(wrapper))
            inventory[wrapper] = deploy._hash(self.root / "bin" / wrapper)
            inventory[name] = deploy._hash(self.root / "bin" / name)
        binding.update(commands_root=str(self.root / "bin"), command_inventory=inventory)
        (self.root / "deployment.json").write_bytes(deploy._canonical(binding))

    def test_an_update_from_the_0_21_0_layout_removes_its_powershell_wrappers(self):
        self.install()
        self.legacy_layout()
        self.assertEqual(self.subject.verify()["version"], "0.19.3")  # the old shape still reads
        self.bundle("0.19.4")
        self.install()
        self.assertEqual({entry.name for entry in (self.root / "bin").iterdir()}, set(deploy.COMMANDS))
        self.assertEqual(set(self.binding()["command_inventory"]), {"bin/" + name for name in deploy.COMMANDS})
        self.assertEqual(self.subject.verify()["version"], "0.19.4")

    def test_a_changed_0_21_0_wrapper_in_bin_is_refused_not_removed(self):
        self.install()
        self.legacy_layout()
        script = self.root / "bin/agent-bios.ps1"
        script.write_text("user's script")
        self.bundle("0.19.4")
        with self.assertRaisesRegex(deploy.DeploymentError, "modified or unowned command"):
            self.install()
        self.assertEqual(script.read_text(), "user's script")

    def test_a_binding_claiming_the_old_layout_with_other_shims_is_refused(self):
        self.install()
        self.legacy_layout()
        binding = self.binding()
        binding["command_inventory"]["agent-bios.cmd"] = "0" * 64
        (self.root / "deployment.json").write_bytes(deploy._canonical(binding))
        with self.assertRaisesRegex(deploy.DeploymentError, "invalid command ownership inventory"):
            self.subject.verify()

    def test_verify_names_a_script_that_would_shadow_a_command(self):
        self.install()
        (self.root / "bin/agent-launch.ps1").write_text("# anything\r\n")
        with self.assertRaisesRegex(deploy.DeploymentError, "shadow the installed commands.*agent-launch.ps1"):
            self.subject.verify()

    def test_modified_command_is_refused_before_private_update(self):
        self.install()
        self.configured()
        command = self.root / "bin/agent-bios.cmd"
        command.write_bytes(b"@echo off\r\nstart other.exe\r\n")
        self.bundle("0.19.4")
        with self.assertRaisesRegex(deploy.DeploymentError, "modified or unowned command"):
            self.install()
        self.assertEqual(command.read_bytes(), b"@echo off\r\nstart other.exe\r\n")
        self.assertEqual(self.installer.installs, 0)

    def test_verify_rejects_a_replaced_command(self):
        self.install()
        (self.root / "bin/agent-launch.cmd").write_text("@echo off\r\n")
        with self.assertRaises(deploy.DeploymentError):
            self.subject.verify()

    def command_environment(self, **overrides):
        import windows_command
        binding = self.binding()
        arguments = {"environ": dict(self.env), "executable": str(self.python),
                     "here": Path(binding["application_root"]) / "compose/windows_command.py"}
        arguments.update(overrides)
        return windows_command.prepare(self.root, **arguments)

    def test_the_command_selects_the_saved_private_roots_for_its_own_process(self):
        self.install()
        binding = self.binding()
        environ = self.command_environment()
        for name, value in binding["private_environment"].items():
            self.assertEqual(environ[name], value)
        self.assertEqual(environ["AGENT_BIOS_WINDOWS_BINDING"], str(self.root / "deployment.json"))

    def test_the_command_refuses_what_the_powershell_wrappers_refused(self):
        self.install()
        binding = self.binding()
        cases = {
            "no longer binds": dict(here=self.base / "elsewhere/compose/windows_command.py"),
            "bound Python is missing or changed": dict(executable=str(self.base / "other/python.exe")),
            "differs from the saved deployment root": dict(environ={**self.env, "CODEX_HOME": str(self.base / "x")}),
        }
        for message, overrides in cases.items():
            with self.subTest(message=message), self.assertRaisesRegex(deploy.DeploymentError, message):
                self.command_environment(**overrides)
        binding["private_environment"].pop("CODEX_HOME")
        (self.root / "deployment.json").write_bytes(deploy._canonical(binding))
        with self.assertRaisesRegex(deploy.DeploymentError, "private environment binding is incomplete"):
            self.command_environment()

    def test_installation_records_the_approval_the_bootstrap_applied(self):
        self.install()
        self.assertEqual(self.binding()["python"]["approval"], APPROVAL)
        broken = {
            "a missing field": {k: v for k, v in APPROVAL.items() if k != "series"},
            "a minor-only series": {**APPROVAL, "series": "14"},
            "a short thumbprint": {**APPROVAL, "publisher_thumbprints": ["ABC"]},
            "the shared 1.0 usage": {**APPROVAL, "publisher_identities": [{**APPROVAL["publisher_identities"][0],
                                                                          "eku": "1.3.6.1.4.1.311.97.1.0"}]},
            "nothing approved": {**APPROVAL, "publisher_thumbprints": [], "publisher_identities": []},
        }
        for name, approval in broken.items():
            with self.subTest(name), self.assertRaisesRegex(deploy.DeploymentError, "invalid Python approval policy"):
                self.deployment().install(self.source, self.python, None, approval)
        with self.assertRaises(SystemExit):
            deploy.main(["install", "--source", str(self.source), "--python", str(self.python), "--root", str(self.root)])

    def updated_in_place(self):
        """IT replaces the Python it deployed with the next patch release at the same path."""
        self.python.write_bytes(b"approved Python fixture, the next patch release")
        return deploy._hash(self.python)

    def test_an_external_python_updated_in_place_is_relinked_when_it_still_passes(self):
        import contextlib
        import io
        self.install()
        before = self.binding()
        current = self.updated_in_place()
        checks = []
        notice = io.StringIO()
        with contextlib.redirect_stderr(notice):
            self.command_environment(running=CPYTHON_3_14_11,
                                     check_publisher=lambda *args: checks.append(args), probe=self.probe)
        self.assertEqual(checks, [(self.python, APPROVAL)])
        self.assertEqual(self.probes[-1]["python"]["sha256"], current, "the probe runs the changed file")
        after = self.binding()
        self.assertEqual(after["python"]["sha256"], current)
        self.assertEqual({**after, "python": None}, {**before, "python": None}, "only the Python's digest moves")
        self.assertIn("changed since installation", notice.getvalue())
        self.assertIn("3.14.11", notice.getvalue())
        self.command_environment(check_publisher=lambda *args: checks.append(args))
        self.assertEqual(len(checks), 1, "a re-linked Python is not checked again")
        self.assertEqual(self.subject.verify()["version"], "0.19.3")

    def test_a_changed_python_failing_any_installation_rule_is_refused_and_not_relinked(self):
        self.install()
        recorded = self.binding()["python"]["sha256"]
        self.updated_in_place()

        def refuse(*_args):
            raise deploy.DeploymentError("Signature approval failed for the file (NotSigned; no signature of its own).")

        def failing_probe(_binding):
            raise deploy.DeploymentError("staged application probe failed: no module")

        cases = {
            "another series": (dict(running={**CPYTHON_3_14_11, "version": [3, 15, 0]}), "no longer CPython 3.14 x64"),
            "32-bit": (dict(running={**CPYTHON_3_14_11, "bits": 32}), "no longer CPython 3.14 x64"),
            "ARM64": (dict(running={**CPYTHON_3_14_11, "machine": "ARM64"}), "no longer CPython 3.14 x64"),
            "another implementation": (dict(running={**CPYTHON_3_14_11, "implementation": "pypy"}),
                                       "no longer CPython 3.14 x64"),
            "its signature": (dict(running=CPYTHON_3_14_11, check_publisher=refuse), "Signature approval failed"),
            "the application probe": (dict(running=CPYTHON_3_14_11, check_publisher=lambda *a: None,
                                           probe=failing_probe), "probe failed"),
        }
        for name, (overrides, message) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(deploy.DeploymentError, message):
                self.command_environment(**overrides)
            self.assertEqual(self.binding()["python"]["sha256"], recorded, name)

    def test_a_changed_private_runtime_or_an_unrecorded_approval_is_refused(self):
        self.install(self.python.parent)
        bound = Path(self.binding()["python"]["path"])
        bound.write_bytes(b"damaged private runtime")
        with self.assertRaisesRegex(deploy.DeploymentError, "private Python runtime .* changed"):
            self.command_environment(executable=str(bound), running=CPYTHON_3_14_11,
                                     check_publisher=lambda *a: self.fail("a private runtime is not re-approved"))
        # A binding written before 0.21.1 has no approval to check a changed file against.
        root = self.root
        self.root = self.base / "older installation"
        self.subject = self.deployment()
        self.install(approval=None)
        self.updated_in_place()
        with self.assertRaisesRegex(deploy.DeploymentError, "recorded no approval"):
            self.command_environment(running=CPYTHON_3_14_11,
                                     check_publisher=lambda *a: self.fail("nothing to check against"))
        self.root = root

    def test_the_publisher_check_reads_the_file_in_this_process(self):
        # No PowerShell after installation: a security product may flag Python starting it
        # with code passed as text, and a restricted PowerShell cannot run the check at all.
        import windows_signer
        with patch.object(deploy.subprocess, "run", side_effect=AssertionError("no child process")), \
             patch.object(windows_signer, "file_signer", return_value=windows_signer.Signer("HashMismatch")):
            with self.assertRaisesRegex(deploy.DeploymentError,
                                        "not approved: Signature approval failed .*HashMismatch; no signature of its own"):
                deploy._check_publisher(self.python, APPROVAL)
        signer = windows_signer.Signer("Valid", "AB" * 20, "Python Software Foundation",
                                       APPROVAL["publisher_identities"][0]["root"], (APPROVAL["publisher_identities"][0]["eku"],))
        with patch.object(windows_signer, "file_signer", return_value=signer):
            deploy._check_publisher(self.python, APPROVAL)
        with patch.object(windows_signer, "file_signer", side_effect=OSError("cannot read a certificate thumbprint")), \
             self.assertRaisesRegex(deploy.DeploymentError, "not approved: cannot read"):
            deploy._check_publisher(self.python, APPROVAL)


    def test_a_command_line_the_installer_did_not_write_is_refused(self):
        import windows_command
        for argv in ([], ["--root", str(self.root)], ["--root", str(self.root), "python"], ["agent-bios"]):
            with self.subTest(argv=argv):
                self.assertEqual(windows_command.main(argv), 2)

    def test_configured_update_calls_native_preserving_selection_and_runtime_identity(self):
        self.install()
        self.configured()
        before = self.installer.record_path.read_bytes()
        self.bundle("0.19.4")
        previous = dict(os.environ)
        result = self.install()
        self.assertTrue(result["private_environment_updated"])
        self.assertFalse(result["configuration_pending"])
        self.assertEqual(self.installer.installs, 1)
        self.assertEqual(self.installer.record_path.read_bytes(), before)
        self.assertEqual(self.installer.env["AGENT_BIOS_PYTHON_EXECUTABLE"], str(self.python))
        self.assertEqual(self.installer.env["AGENT_BIOS_PYTHON_DEPS"], self.binding()["dependencies_root"])
        for name in ("AGENT_BIOS_PYTHON_EXECUTABLE", "AGENT_BIOS_PYTHON_DEPS", "AGENT_BIOS_PYTHON_ENTRY"):
            self.assertEqual(os.environ.get(name), previous.get(name))

    def test_downgrade_refused_before_native_update_or_binding_switch(self):
        self.install()
        self.configured()
        before = (self.root / "deployment.json").read_bytes()
        self.bundle("0.19.2")
        with self.assertRaisesRegex(deploy.DeploymentError, "downgrade refused"):
            self.install()
        self.assertEqual((self.root / "deployment.json").read_bytes(), before)
        self.assertEqual(self.installer.installs, 0)

    def test_prerelease_ordering_does_not_use_lexical_numeric_identifiers(self):
        self.assertLess(deploy._version("1.2.3-rc.2"), deploy._version("1.2.3-rc.10"))
        self.assertLess(deploy._version("1.2.3-rc.10"), deploy._version("1.2.3"))

    def test_unowned_nonempty_root_is_unchanged(self):
        self.root.mkdir(parents=True)
        foreign = self.root / "unrelated.txt"
        foreign.write_text("mine")
        with self.assertRaisesRegex(deploy.DeploymentError, "unowned nonempty"):
            self.install()
        self.assertEqual(list(self.root.iterdir()), [foreign])

    def test_inno_root_is_named_refusal(self):
        self.root.mkdir(parents=True)
        (self.root / "unins000.exe").write_bytes(b"inno")
        with self.assertRaisesRegex(deploy.DeploymentError, "Inno-managed"):
            self.install()
        self.assertFalse((self.root / "owner.json").exists())

    def test_redirected_destination_is_rejected(self):
        target = self.base / "foreign"
        target.mkdir()
        self.root.parent.mkdir()
        try:
            self.root.symlink_to(target, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"symlink privilege unavailable: {exc}")
        with self.assertRaisesRegex(RuntimeError, "symlink"):
            self.install()
        self.assertEqual(list(target.iterdir()), [])

    def test_redirected_bundle_entry_is_rejected_before_claiming_root(self):
        try:
            (self.source / "package/foreign").symlink_to(self.python)
        except OSError as exc:
            self.skipTest(f"symlink privilege unavailable: {exc}")
        with self.assertRaisesRegex(deploy.DeploymentError, "redirected bundle"):
            self.install()
        self.assertFalse(self.root.exists())

    def test_missing_command_entry_does_not_create_installation(self):
        (self.source / "package/compose/windows_command.py").unlink()
        with self.assertRaisesRegex(deploy.DeploymentError, "incomplete application bundle"):
            self.install()
        self.assertFalse(self.root.exists())

    def test_same_version_repairs_missing_owned_release_file(self):
        self.install()
        binding = self.binding()
        missing = Path(binding["application_root"]) / "compose/native_cli.py"
        missing.unlink()
        self.install()
        self.assertTrue(missing.is_file())
        self.assertEqual(self.binding()["release_root"], binding["release_root"])

    def test_same_version_does_not_delete_unknown_release_file(self):
        self.install()
        unknown = Path(self.binding()["release_root"]) / "user-file.txt"
        unknown.write_text("keep")
        with self.assertRaisesRegex(deploy.DeploymentError, "unexpected files"):
            self.install()
        self.assertEqual(unknown.read_text(), "keep")

    def test_bad_probe_does_not_publish_binding_or_update_private_state(self):
        self.install()
        self.configured()
        before = (self.root / "deployment.json").read_bytes()
        def fail(binding):
            raise deploy.DeploymentError("probe failed")
        self.subject = self.deployment(probe=fail)
        with self.assertRaisesRegex(deploy.DeploymentError, "probe failed"):
            self.install()
        self.assertEqual((self.root / "deployment.json").read_bytes(), before)
        self.assertEqual(self.installer.installs, 0)

    def test_fresh_script_root_cannot_adopt_preexisting_private_installation(self):
        self.configured()
        before = self.installer.record_path.read_bytes()
        with self.assertRaisesRegex(deploy.DeploymentError, "explicit deployment handoff"):
            self.install()
        self.assertFalse(self.root.exists())
        self.assertFalse((self.state / ".corpus-store.lock").exists())
        self.assertEqual(self.installer.record_path.read_bytes(), before)
        self.assertEqual(self.installer.installs, 0)
        self.assertEqual(self.integration.applied, [])

    def test_personal_source_only_state_does_not_block_new_script_installation(self):
        self.state.mkdir()
        personal = self.state / "personal.md"
        personal.write_text("personal source without installed runtime")
        self.assertTrue(self.install()["configuration_pending"])
        self.assertEqual(personal.read_text(), "personal source without installed runtime")

    def test_detached_root_reinstall_retains_custom_private_roots_without_reactivating_instructions(self):
        custom = self.base / "custom private authoring"
        self.env["AGENT_BIOS_INSTRUCTIONS_DIR"] = str(custom)
        self.subject = self.deployment()
        self.install()
        expected = self.binding()["private_environment"]
        self.configured()
        self.subject.uninstall()
        self.assertFalse(self.installer.record_path.exists())
        self.env.pop("AGENT_BIOS_INSTRUCTIONS_DIR")
        self.subject = self.deployment()
        result = self.install()
        self.assertTrue(result["configuration_pending"])
        self.assertEqual(self.binding()["private_environment"], expected)
        self.assertEqual(self.installer.installs, 0)

    def test_detached_root_cannot_adopt_private_state_installed_elsewhere(self):
        self.install()
        self.subject.uninstall()
        self.configured()  # Another deployment has since installed this shared state.
        before = (self.root / "owner.json").read_bytes()
        self.subject = self.deployment()
        with self.assertRaisesRegex(deploy.DeploymentError, "explicit deployment handoff"):
            self.install()
        self.assertEqual((self.root / "owner.json").read_bytes(), before)
        self.assertFalse((self.root / "deployment.json").exists())
        self.assertFalse((self.root / "bin/agent-bios.cmd").exists())
        self.assertEqual(self.installer.installs, 0)

    def test_detached_root_keeps_version_floor(self):
        self.install()
        self.subject.uninstall()
        self.bundle("0.19.2")
        self.subject = self.deployment()
        with self.assertRaisesRegex(deploy.DeploymentError, "downgrade refused"):
            self.install()
        self.assertFalse((self.root / "deployment.json").exists())

    def test_detached_root_rejects_explicit_authoring_relocation(self):
        self.install()
        self.subject.uninstall()
        self.env["AGENT_BIOS_INSTRUCTIONS_DIR"] = str(self.base / "different authoring root")
        with self.assertRaisesRegex(deploy.DeploymentError, "AGENT_BIOS_INSTRUCTIONS_DIR differs"):
            self.deployment()

    def test_private_update_failure_keeps_old_binding_and_pending_receipt(self):
        self.install()
        self.configured()
        before = (self.root / "deployment.json").read_bytes()
        self.bundle("0.19.4")
        self.installer.fail = True
        with self.assertRaisesRegex(deploy.DeploymentError, "native recovery is required"):
            self.install()
        self.assertEqual((self.root / "deployment.json").read_bytes(), before)
        self.assertEqual(deploy._json(self.root / "operation.json")["phase"], "private_update_needs_recovery")
        with self.assertRaisesRegex(deploy.DeploymentError, "operation is incomplete"):
            self.subject.verify()

    def test_platform_failure_keeps_native_updates_and_reports_pending_then_retry_recovers(self):
        self.install()
        self.configured()
        before = self.binding()
        self.bundle("0.19.4")
        self.integration.fail = True
        with self.assertRaisesRegex(OSError, "platform failure"):
            self.install()
        self.assertEqual(self.installer.installs, 1)
        self.assertEqual(self.binding(), before)
        self.assertEqual(deploy._json(self.root / "operation.json")["phase"], "private_environment_updated")
        self.integration.fail = False
        self.assertEqual(self.install()["version"], "0.19.4")

    def test_managed_runtime_is_copied_and_staging_may_be_removed(self):
        managed = self.python.parent
        result = self.install(managed)
        bound = Path(self.binding()["python"]["path"])
        self.assertNotEqual(bound, self.python)
        self.assertTrue(str(bound).startswith(str(self.root / "runtimes")))
        self.python.unlink()
        self.assertTrue(bound.is_file())
        self.assertTrue(self.subject.verify()["application_deployed"])

    def test_uninstall_detaches_owned_commands_but_preserves_personal_data_and_historical_code(self):
        self.install(self.python.parent)
        self.configured()
        personal = self.state / "personal.md"
        personal.write_text("personal instructions")
        command = self.root / "bin/agent-launch.cmd"
        command.write_text("user customized")
        binding = self.binding()
        edited = str(self.root / "app-default-the-person-edited.md")
        self.installer.report = {"app_defaults": {"hosts": {"claude": {"state": "off", "kept": [edited]}}}}
        result = self.subject.uninstall()
        self.assertIn(edited, result["retained_paths"])
        self.assertEqual(self.installer.uninstalls, 1)
        self.assertEqual(personal.read_text(), "personal instructions")
        self.assertEqual(command.read_text(), "user customized")
        self.assertEqual(result["retained_release_paths"], [binding["release_root"]])
        self.assertEqual(result["retained_runtime_paths"], [binding["python"]["managed_root"]])
        self.assertFalse((self.root / "deployment.json").exists())
        # An owned command leaves; a customized one is retained like any edit.
        self.assertFalse((self.root / "bin/agent-bios.cmd").exists())
        self.assertIn(str(command), result["retained_paths"])
        self.assertTrue(Path(binding["python"]["path"]).exists())

    def test_external_python_survives_uninstall(self):
        self.install()
        result = self.subject.uninstall()
        self.assertTrue(result["external_python_preserved"])
        self.assertTrue(self.python.exists())
        self.assertEqual(result["retained_runtime_paths"], [])

    def test_active_activation_refuses_removal_before_any_detach(self):
        self.install()
        self.installer.active = True
        with self.assertRaisesRegex(deploy.DeploymentError, "active instructions activation"):
            self.subject.uninstall()
        self.assertEqual(self.installer.uninstalls, 0)
        self.assertEqual(self.integration.removed, [])
        self.assertTrue((self.root / "bin/agent-bios.cmd").exists())

    def test_forged_tree_ownership_is_rejected_before_private_removal(self):
        self.install()
        owner = deploy._json(self.root / "owner.json")
        owner["trees"]["../../external python"] = {"python.exe": deploy._hash(self.python)}
        (self.root / "owner.json").write_bytes(deploy._canonical(owner))
        with self.assertRaisesRegex(deploy.DeploymentError, "invalid owned tree claim"):
            self.subject.uninstall()
        self.assertEqual(self.installer.uninstalls, 0)
        self.assertTrue(self.python.exists())

    def test_changed_private_state_root_is_refused(self):
        self.install()
        self.env["AGENT_BIOS_STATE_DIR"] = str(self.base / "different state")
        with self.assertRaisesRegex(deploy.DeploymentError, "differs from the saved"):
            self.deployment()

    def test_saved_custom_authoring_root_survives_absent_later_environment(self):
        custom = self.base / "custom personal instructions"
        self.env["AGENT_BIOS_INSTRUCTIONS_DIR"] = str(custom)
        self.subject = self.deployment()
        self.install()
        self.configured()
        self.env.pop("AGENT_BIOS_INSTRUCTIONS_DIR")
        self.subject = self.deployment()
        self.bundle("0.19.4")
        self.install()
        self.assertEqual(self.installer.env["AGENT_BIOS_INSTRUCTIONS_DIR"], str(custom))
        self.assertEqual(self.binding()["private_environment"]["AGENT_BIOS_INSTRUCTIONS_DIR"], str(custom))

    def test_explicit_authoring_root_relocation_is_rejected(self):
        self.install()
        self.env["AGENT_BIOS_INSTRUCTIONS_DIR"] = str(self.base / "new personal root")
        with self.assertRaisesRegex(deploy.DeploymentError, "AGENT_BIOS_INSTRUCTIONS_DIR differs"):
            self.deployment()

    def test_legacy_authoring_alias_is_saved_as_canonical_environment(self):
        self.env["AGENT_BIOS_CORPUS_DIR"] = str(self.base / "legacy root")
        self.subject = self.deployment()
        self.install()
        self.assertEqual(self.binding()["private_environment"]["AGENT_BIOS_INSTRUCTIONS_DIR"], str(self.base / "legacy root"))
        self.assertNotIn("AGENT_BIOS_CORPUS_DIR", self.binding()["private_environment"])

    def test_overlapping_source_and_deployment_root_is_rejected(self):
        self.root = self.source / "nested install"
        self.subject = self.deployment()
        with self.assertRaisesRegex(deploy.DeploymentError, "source bundle and deployment root must be separate"):
            self.install()
        self.assertFalse(self.root.exists())

    def test_overlapping_private_state_and_program_root_is_refused(self):
        self.env["AGENT_BIOS_STATE_DIR"] = str(self.root / "personal")
        with self.assertRaisesRegex(deploy.DeploymentError, "must be separate"):
            self.deployment()

    def test_persistent_path_preserves_preexisting_entry_and_registry_type(self):
        self.root.mkdir(parents=True)
        self.integration = MemoryWindowsIntegration("first;" + str(self.root / "bin") + ";last")
        self.integration.kind = 1
        with patch.dict(os.environ, {"APPDATA": str(self.base / "roaming")}):
            receipt = self.integration.apply(self.root, {})
            self.assertIsNone(receipt["path_entry"])
            original = self.integration.value
            self.integration.remove(self.root, receipt)
        self.assertEqual(self.integration.value, original)
        self.assertEqual(self.integration.kind, 1)

    def test_persistent_path_add_and_remove_preserve_empty_and_unrelated_entries(self):
        self.root.mkdir(parents=True)
        self.integration = MemoryWindowsIntegration("first;;last;")
        with patch.dict(os.environ, {"APPDATA": str(self.base / "roaming")}):
            receipt = self.integration.apply(self.root, {})
            self.assertEqual(self.integration.value, "first;;last;" + str(self.root / "bin"))
            self.integration.value += ";later"
            self.integration.remove(self.root, receipt)
        self.assertEqual(self.integration.value, "first;;last;later")

    def test_preexisting_foreign_start_menu_group_fails_before_path_mutation(self):
        self.root.mkdir(parents=True)
        self.integration = MemoryWindowsIntegration()
        with patch.dict(os.environ, {"APPDATA": str(self.base / "roaming")}):
            group = self.integration._group(self.root)
            group.mkdir(parents=True)
            (group / "foreign.txt").write_text("foreign")
            with self.assertRaisesRegex(deploy.DeploymentError, "unowned Start menu"):
                self.integration.apply(self.root, {})
        self.assertEqual(self.integration.writes, [])

    def test_start_menu_shortcuts_open_the_installed_command(self):
        # A shortcut runs exactly what a typed `agent-bios` runs, so no PowerShell script and
        # no execution policy stands between it and the application.
        self.root.mkdir(parents=True)
        integration = MemoryWindowsIntegration()
        targets = []
        integration._shortcut = lambda target, destination, command: (
            targets.append(target), destination.write_text(command, encoding="utf-8"))
        with patch.dict(os.environ, {"APPDATA": str(self.base / "roaming")}):
            integration.apply(self.root, {})
        self.assertEqual(targets, [self.root / "bin/agent-bios.cmd"] * 2)
        calls = []
        with patch.dict(os.environ, {"SystemRoot": str(self.base / "Windows")}), \
             patch.object(deploy.subprocess, "run",
                          side_effect=lambda argv, **kw: calls.append((argv, kw)) or
                          type("Done", (), {"returncode": 0, "stdout": "", "stderr": ""})()):
            deploy.WindowsIntegration._shortcut(integration, self.root / "bin/agent-bios.cmd",
                                                self.base / "x.lnk", "install")
        script = calls[0][0][-1]
        self.assertNotIn("ExecutionPolicy", script)
        self.assertIn("$env:AGENT_BIOS_SHORTCUT_TARGET, $env:AGENT_BIOS_SHORTCUT_COMMAND", script)
        self.assertEqual(calls[0][1]["env"]["AGENT_BIOS_SHORTCUT_TARGET"], str(self.root / "bin/agent-bios.cmd"))
        self.assertEqual(calls[0][1]["env"]["AGENT_BIOS_SHORTCUT_COMMAND"], "install")

    def test_modified_start_menu_shortcut_is_preserved(self):
        self.root.mkdir(parents=True)
        self.integration = MemoryWindowsIntegration()
        with patch.dict(os.environ, {"APPDATA": str(self.base / "roaming")}):
            receipt = self.integration.apply(self.root, {})
            shortcut = self.integration._group(self.root) / "agent-bios.lnk"
            shortcut.write_text("user changed target")
            retained = self.integration.remove(self.root, receipt)
        self.assertEqual(retained, [str(shortcut)])
        self.assertEqual(shortcut.read_text(), "user changed target")

    def test_start_menu_replace_failure_is_recoverable_from_pending_ownership(self):
        self.root.mkdir(parents=True)
        self.integration = MemoryWindowsIntegration()
        with patch.dict(os.environ, {"APPDATA": str(self.base / "roaming")}):
            prior = self.integration.apply(self.root, {})
            real_replace = os.replace
            def fail_link(source, destination):
                if str(destination).endswith("agent-bios.lnk"):
                    raise OSError("interrupted shortcut publication")
                return real_replace(source, destination)
            with patch.object(deploy.os, "replace", side_effect=fail_link):
                with self.assertRaisesRegex(OSError, "interrupted shortcut"):
                    self.integration.apply(self.root, prior)
            pending = deploy._json(self.root / "platform.json")
            self.assertTrue(pending["pending_shortcuts"])
            complete = self.integration.apply(self.root, pending)
        self.assertEqual(complete["pending_shortcuts"], {})
        self.assertEqual(len(complete["shortcuts"]), 2)

    def test_invalid_shortcut_receipt_cannot_remove_outside_owned_group(self):
        self.root.mkdir(parents=True)
        self.integration = MemoryWindowsIntegration()
        with patch.dict(os.environ, {"APPDATA": str(self.base / "roaming")}):
            receipt = self.integration.apply(self.root, {})
            original_path = self.integration.value
            receipt["shortcuts"][str(self.python)] = deploy._hash(self.python)
            with self.assertRaisesRegex(deploy.DeploymentError, "invalid Start menu ownership"):
                self.integration.remove(self.root, receipt)
        self.assertEqual(self.integration.value, original_path)
        self.assertTrue(self.python.is_file())


class WindowsSignerRuleTests(unittest.TestCase):
    """windows_signer.approves is the second reader of Assert-Publisher's rule; the Windows
    smoke holds both readers to one verdict on real files, this holds the rule's cases."""

    def test_the_rule_matches_assert_publisher_case_for_case(self):
        import windows_signer
        identity = APPROVAL["publisher_identities"][0]
        pinned = APPROVAL["publisher_thumbprints"][0]
        Signer = windows_signer.Signer
        cases = {
            "a pinned certificate, any case": (Signer("Valid", pinned.lower()), True),
            "the identity, root in any case": (Signer("Valid", "C" * 40, "PSF", identity["root"].lower(),
                                                      ("1.3.6.1.5.5.7.3.3", identity["eku"])), True),
            "the identity's usage in another case is another usage": (
                Signer("Valid", "C" * 40, "PSF", identity["root"], (identity["eku"].upper() + "X",)), False),
            "the shared usage only": (Signer("Valid", "C" * 40, "PSF", identity["root"], ("1.3.6.1.4.1.311.97.1.0",)), False),
            "the usage under another root": (Signer("Valid", "C" * 40, "PSF", "D" * 40, (identity["eku"],)), False),
            "the usage with no root reached": (Signer("Valid", "C" * 40, "PSF", None, (identity["eku"],)), False),
            "a pinned certificate whose signature fails": (Signer("HashMismatch", pinned), False),
            "no signature of its own": (Signer("NotSigned"), False),
            "nothing read": (None, False),
        }
        for name, (signer, expected) in cases.items():
            with self.subTest(name):
                self.assertIs(windows_signer.approves(signer, APPROVAL), expected)

    def test_a_refusal_names_the_status_and_the_signer_as_the_bootstrap_does(self):
        import windows_signer
        signed = windows_signer.Signer("Valid", "C" * 40, "Someone Else")
        with self.assertRaisesRegex(ValueError, r"Signature approval failed for 'x' \(Valid; signed by Someone Else, C{40}\)\. "
                                                r"Use the approved distribution"):
            windows_signer.assert_publisher(Path("x"), APPROVAL, read=lambda path: signed)
        with self.assertRaisesRegex(ValueError, r"\(NotSigned; no signature of its own\)"):
            windows_signer.assert_publisher(Path("x"), APPROVAL, read=lambda path: windows_signer.Signer("NotSigned"))


if __name__ == "__main__":
    unittest.main()
