"""The shell connection through the real CLI, zsh and mounted launcher TUI, and the PowerShell profiles through their seams."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import pty
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from instructions_install import InstructionsInstaller
from instructions_transaction import operation_scope, pending_status

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / "launch"))
import host_platform
import shell_integration
from shell_integration import END, OFF, ShellIntegration, ShellIntegrationError, START


class ShellFixture:
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="agent-bios-shell-test-")
        self.root = Path(self.temp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.state = self.root / "state"
        self.user = self.root / "instructions"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENT_BIOS_", "AGENT_LAUNCH_", "GIT_"))}
        self.env.update(HOME=str(self.home), ZDOTDIR=str(self.home),
                        CLAUDE_CONFIG_DIR=str(self.home / ".claude"), CODEX_HOME=str(self.home / ".codex"),
                        AGENT_BIOS_STATE_DIR=str(self.state), AGENT_BIOS_INSTRUCTIONS_DIR=str(self.user),
                        AGENT_BIOS_PRIVATE_INSTRUCTIONS="1", AGENT_BIOS_UPDATE_CHECK="0",
                        AGENT_LAUNCH_LANG="en", PYTHONDONTWRITEBYTECODE="1", TERM="xterm-256color",
                        # A shell that has no connection: the fixture's install writes nothing for one,
                        # and each test makes the connection it is about.
                        SHELL="/bin/sh")
        self.zsh = {**self.env, "SHELL": "/bin/zsh"}
        for relative in (".claude/CLAUDE.md", ".codex/AGENTS.md"):
            target = self.home / relative
            target.parent.mkdir()
            target.write_bytes(b"user-owned instructions; never replace\n")
        self.original = b"# user's shell settings, without a final newline"
        (self.home / ".zshrc").write_bytes(self.original)
        self.installer = InstructionsInstaller(SOURCE, self.env)
        self.installer.install("none")
        self.manager = ShellIntegration(self.env, SOURCE)

    def tearDown(self):
        self.temp.cleanup()

    def assert_globals(self):
        for relative in (".claude/CLAUDE.md", ".codex/AGENTS.md"):
            self.assertEqual(b"user-owned instructions; never replace\n", (self.home / relative).read_bytes())

    def cli(self, *args, check=True):
        return subprocess.run(["/bin/bash", str(SOURCE / "install.sh"), *args],
                              env=self.env, text=True, capture_output=True, check=check)


class ShellTests(ShellFixture, unittest.TestCase):
    def test_a_shell_without_a_connection_gets_none_and_help_names_real_entrypoints(self):
        self.assertEqual("none", self.installer.install()["shell_connection"]["state"])
        self.assertFalse(self.manager.status()["enabled"])
        self.assertFalse(self.manager.script.exists())
        self.assertFalse(self.manager.receipt.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        help_text = self.cli("help").stdout
        for command in ("agent-launch claude", "agent-launch codex", "agent-launch --instructions",
                        "agent-bios shell restore", "agent-bios shell remove"):
            self.assertIn(command, help_text)
        self.assert_globals()

    def test_the_connection_names_the_packages_lister(self):
        # The wrapper runs the subcommand lister from the package the connection was made from.
        header = self.manager._script_body().split(b"\n")[:3]
        self.assertIn(("typeset -g _agent_launch_claude_lister="
                       + shlex.quote(str(SOURCE / "launch" / "claude_subcommands.py"))).encode(), header)
        self.assertTrue((SOURCE / "launch" / "claude_subcommands.py").is_file())

    def test_cli_restore_idempotent_remove_preserves_user_bytes(self):
        restored = json.loads(self.cli("shell", "restore").stdout)
        self.assertTrue(restored["enabled"])
        backup = Path(restored["backup_root"])
        self.assertTrue((backup / "paths.json").is_file())
        self.assertEqual([], json.loads(self.cli("shell", "restore").stdout)["changed_paths"])
        self.assertEqual(1, self.manager.startup.read_bytes().count(START))
        self.assertTrue(json.loads(self.cli("shell").stdout)["enabled"])
        removed = json.loads(self.cli("shell", "remove").stdout)
        self.assertFalse(removed["enabled"])
        self.assertFalse(self.manager.script.exists())
        self.assertEqual(OFF, json.loads(self.manager.receipt.read_bytes()))
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assertEqual([], json.loads(self.cli("shell", "remove").stdout)["changed_paths"])
        self.assert_globals()

    def test_missing_and_empty_startup_have_distinct_roundtrips(self):
        for existed in (False, True):
            with self.subTest(existed=existed):
                self.manager.startup.unlink(missing_ok=True)
                if existed:
                    self.manager.startup.touch()
                self.manager.apply("restore")
                self.manager.apply("remove")
                self.assertEqual(existed, self.manager.startup.exists())
                if existed:
                    self.assertEqual(b"", self.manager.startup.read_bytes())

    def test_dry_run_does_not_create_or_modify_shell_state(self):
        preview = json.loads(self.cli("shell", "restore", "--dry-run").stdout)
        self.assertTrue(preview["preview"])
        self.assertFalse(self.manager.script.exists())
        self.assertFalse(self.manager.receipt.exists())
        self.assertFalse((self.state / "runtime/shell-backups").exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())

    def test_incomplete_connection_is_disclosed_and_can_be_restored(self):
        self.manager.apply("restore")
        self.manager.receipt.unlink()
        incomplete = self.manager.status()
        self.assertFalse(incomplete["enabled"])
        self.assertTrue(incomplete["needs_action"])
        self.manager.apply("restore")
        self.assertTrue(self.manager.status()["enabled"])
        self.assertEqual([], self.manager.status()["needs_action"])
        self.manager.apply("remove")
        self.assertEqual(self.original, self.manager.startup.read_bytes())

    def crash_restore_after(self, target):
        code = '''
import os, signal, sys
sys.path.insert(0, sys.argv[1])
from shell_integration import ShellIntegration
manager = ShellIntegration()
original = manager._write
def crash(path, body, mode):
    original(path, body, mode)
    if str(path) == sys.argv[2]:
        os.kill(os.getpid(), signal.SIGKILL)
manager._write = crash
manager.apply("restore")
'''
        result = subprocess.run([sys.executable, "-c", code, str(SOURCE / "launch"), str(target)],
                                env=self.env, capture_output=True, timeout=20)
        self.assertEqual(-signal.SIGKILL, result.returncode, result.stderr.decode())

    def test_first_restore_persists_intent_before_publishing_script(self):
        for target in (self.manager.receipt, self.manager.script, self.manager.startup):
            with self.subTest(kill_after=target):
                self.crash_restore_after(target)
                self.assertTrue(self.manager.receipt.is_file())
                self.manager.apply("remove")
                self.assertFalse(self.manager.script.exists())
                self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assert_globals()

    def test_uninstall_cleans_orphan_script_without_receipt(self):
        self.manager.apply("restore")
        self.manager.receipt.unlink()  # old script-first restore crash state
        self.cli("uninstall")
        self.assertFalse(self.manager.script.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assert_globals()

    def test_reset_cleans_orphan_script_without_receipt(self):
        self.manager.apply("restore")
        self.manager.receipt.unlink()
        preview = self.installer.reset()
        self.assertIn(str(self.manager.script), preview["restore_defaults"])
        self.installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
        self.assertFalse(self.manager.script.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assert_globals()

    def test_install_recovers_orphan_script_without_receipt(self):
        self.manager.apply("restore")
        self.manager.receipt.unlink()
        self.installer.install()
        self.assertTrue(self.manager.status()["enabled"])

    def test_install_repairs_missing_and_nonexecutable_launcher_of_a_connection(self):
        self.manager.apply("restore")
        launcher = self.home / ".local/bin/agent-launch"
        for fault in ("missing", "nonexecutable"):
            with self.subTest(fault=fault):
                if fault == "missing":
                    launcher.unlink()
                else:
                    launcher.chmod(0o644)
                self.assertFalse(self.manager.status()["enabled"])
                self.installer.install()
                self.assertTrue(os.access(launcher, os.X_OK))
                self.assertTrue(self.manager.status()["enabled"])

    def test_a_foreign_shell_symlink_is_not_claimed(self):
        foreign = self.root / "foreign-shell.zsh"
        foreign.write_bytes(b"# user's own shell adapter\n")
        self.manager.script.symlink_to(foreign)
        self.installer.install()
        refused = InstructionsInstaller(SOURCE, self.zsh).install()["shell_connection"]
        self.assertEqual("not_connected", refused["state"])
        self.assertIn("symlink", refused["unconnected"][0]["detail"])
        self.assertFalse(self.manager.receipt.exists())
        preview = self.installer.reset()
        self.installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
        self.installer.uninstall()
        self.assertTrue(self.manager.script.is_symlink())
        self.assertEqual(b"# user's own shell adapter\n", foreign.read_bytes())
        self.assertEqual(self.original, self.manager.startup.read_bytes())

    def test_nonexecutable_launcher_is_not_reported_as_enabled(self):
        self.manager.apply("restore")
        (self.home / ".local/bin/agent-launch").chmod(0o644)
        result = self.cli("shell", "status", check=False)
        self.assertEqual(1, result.returncode)
        status = json.loads(result.stdout)
        self.assertFalse(status["enabled"])
        self.assertTrue(status["needs_action"])

    def test_shell_remove_does_not_require_ownership_of_launcher(self):
        self.manager.apply("restore")
        launcher = self.home / ".local/bin/agent-launch"
        launcher.unlink()
        foreign = self.root / "foreign-launcher"
        foreign.write_bytes(b"#!/bin/sh\nexit 0\n")
        foreign.chmod(0o755)
        launcher.symlink_to(foreign)
        self.assertFalse(self.manager.status()["enabled"])
        self.cli("shell", "remove")
        self.assertFalse(self.manager.script.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assertTrue(launcher.is_symlink())
        self.assertEqual(b"#!/bin/sh\nexit 0\n", foreign.read_bytes())

    def test_invalid_install_record_prevents_any_uninstall_mutation(self):
        self.manager.apply("restore")
        paths = (self.manager.startup, self.manager.script, self.manager.receipt,
                 self.home / ".local/bin/agent-launch")
        before = {path: path.read_bytes() for path in paths}
        original = self.installer.record_path.read_bytes()
        for fault in ("invalid-json", "unsafe-release", "invalid-ownership"):
            with self.subTest(fault=fault):
                record = json.loads(original)
                if fault == "unsafe-release":
                    record["package_root"] = str(self.root / "foreign-release")
                elif fault == "invalid-ownership":
                    record["launcher"]["path"] = str(self.root / "foreign-launcher")
                self.installer.record_path.write_bytes(
                    b"not-json" if fault == "invalid-json" else json.dumps(record).encode())
                result = self.cli("uninstall", check=False)
                self.assertNotEqual(0, result.returncode)
                self.assertEqual(before, {path: path.read_bytes() if path.exists() else None for path in paths})
        self.assert_globals()

    def test_install_replay_refuses_changed_parent_before_any_projection(self):
        custom = self.home / "zsh-config"
        custom.mkdir()
        env = {**self.env, "ZDOTDIR": str(custom)}
        manager = ShellIntegration(env, SOURCE)
        manager.startup.write_bytes(self.original)
        manager.apply("restore")
        manager.startup.write_bytes(self.original)
        installer = InstructionsInstaller(SOURCE, env)
        original_write = installer._write_planned

        def interrupted(path, version, mode):
            if path == manager.startup:
                raise OSError("fixture pre-shell crash")
            original_write(path, version, mode)

        with patch.object(installer, "_write_planned", interrupted):
            with self.assertRaisesRegex(OSError, "pre-shell crash"):
                installer.install()
        custom.rename(self.root / "original-zsh-config")
        foreign = self.root / "foreign-zsh-config"
        foreign.mkdir()
        (foreign / ".zshrc").write_bytes(self.original)
        custom.symlink_to(foreign, target_is_directory=True)
        with self.assertRaises(RuntimeError) as failure:
            InstructionsInstaller(SOURCE, env).install()
        self.assertEqual(self.original, (foreign / ".zshrc").read_bytes())
        self.assertIn("symlink", f"{failure.exception} {failure.exception.__cause__}")
        self.assertTrue(pending_status(self.state)["pending"])

    def test_planned_write_and_delete_recheck_parent_symlinks(self):
        parent = self.root / "projection"
        parent.mkdir()
        target = parent / "file"
        target.write_bytes(b"before")
        before = self.installer._file_version(target)
        parent.rename(self.root / "original-projection")
        foreign = self.root / "foreign-projection"
        foreign.mkdir()
        (foreign / "file").write_bytes(b"before")
        parent.symlink_to(foreign, target_is_directory=True)
        self.assertFalse(self.installer._matches_version(target, before))
        for after in (self.installer._planned_version(b"after"), {"exists": False}):
            with self.subTest(after=after):
                with self.assertRaisesRegex(RuntimeError, "symlink"):
                    self.installer._write_planned(target, after, 0o600)
                self.assertEqual(b"before", (foreign / "file").read_bytes())

    @unittest.skipUnless(sys.platform == "darwin", "macOS system path aliases")
    def test_system_temp_alias_is_not_a_user_symlink_redirect(self):
        try:
            relative = self.root.relative_to("/private/var")
        except ValueError:
            self.skipTest("temporary root does not use the macOS /var alias")
        root = Path("/var") / relative / "system-alias-case"
        home, state, user = root / "home", root / "state", root / "user"
        home.mkdir(parents=True)
        env = {**self.env, "HOME": str(home), "ZDOTDIR": str(home),
               "CODEX_HOME": str(home / ".codex"), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
               "AGENT_BIOS_STATE_DIR": str(state), "AGENT_BIOS_INSTRUCTIONS_DIR": str(user)}
        installer = InstructionsInstaller(SOURCE, env)
        installer.install("none")
        manager = ShellIntegration(env, SOURCE)
        self.assertTrue(manager.apply("restore")["enabled"])
        installer.install()
        preview = installer.reset()
        installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
        self.assertFalse(manager.script.exists())
        installer.uninstall()

    def test_restore_requires_a_real_private_installation(self):
        (self.state / "runtime/private-install.json").write_text("{}")
        with self.assertRaisesRegex(ShellIntegrationError, "private installation"):
            self.manager.apply("restore")
        self.assertFalse(self.manager.script.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())

    def test_record_is_read_once_per_plan(self):
        self.manager.apply("restore")
        original = self.manager._read
        reads = 0

        def count(path):
            nonlocal reads
            if path == self.manager.receipt:
                reads += 1
            return original(path)

        self.manager._read = count
        self.manager.plan("remove")
        self.assertEqual(1, reads)

    def test_custom_zdotdir_is_respected(self):
        custom = self.home / "shell settings"
        custom.mkdir()
        other = ShellIntegration({**self.env, "ZDOTDIR": str(custom)}, SOURCE)
        other.apply("restore")
        self.assertIn(START, (custom / ".zshrc").read_bytes())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        with self.assertRaisesRegex(ShellIntegrationError, "HOME/ZDOTDIR"):
            self.manager.apply("remove")
        other.apply("remove")
        self.assertFalse((custom / ".zshrc").exists())

    def test_unknown_or_edited_script_is_preserved(self):
        self.manager.script.parent.mkdir(parents=True, exist_ok=True)
        self.manager.script.write_bytes(b"user script\n")
        for action in ("restore", "remove"):
            with self.assertRaisesRegex(ShellIntegrationError, "unowned or edited"):
                self.manager.apply(action)
        self.assertEqual(b"user script\n", self.manager.script.read_bytes())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.manager.script.unlink()
        self.manager.apply("restore")
        self.manager.script.write_bytes(b"my edited script\n")
        with self.assertRaisesRegex(ShellIntegrationError, "unowned or edited"):
            self.manager.apply("remove")
        self.assertIn(START, self.manager.startup.read_bytes())

    def test_edited_block_and_symlink_are_refused(self):
        self.manager.apply("restore")
        edited = self.manager.startup.read_bytes().replace(b"&& source", b"&& .")
        self.manager.startup.write_bytes(edited)
        with self.assertRaisesRegex(ShellIntegrationError, "block was edited"):
            self.manager.apply("remove")
        self.assertEqual(edited, self.manager.startup.read_bytes())
        self.manager.startup.unlink()
        target = self.root / "foreign"
        target.write_bytes(b"foreign data")
        self.manager.startup.symlink_to(target)
        with self.assertRaisesRegex(ShellIntegrationError, "symlink"):
            self.manager.apply("restore")
        self.assertEqual(b"foreign data", target.read_bytes())

    def test_mid_write_failure_rolls_back_and_keeps_verified_backup(self):
        real_write = self.manager._write
        failed = False

        def interrupted(path, body, mode):
            nonlocal failed
            real_write(path, body, mode)
            if path == self.manager.startup and not failed:
                failed = True
                raise OSError("fixture write interruption")

        self.manager._write = interrupted
        with self.assertRaisesRegex(ShellIntegrationError, "originals saved"):
            self.manager.apply("restore")
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assertFalse(self.manager.script.exists())
        backups = list((self.state / "runtime/shell-backups").glob("*/paths.json"))
        self.assertEqual(1, len(backups))
        rows = json.loads(backups[0].read_text())
        startup = next(row for row in rows if row["path"] == str(self.manager.startup))
        self.assertEqual(self.original, (backups[0].parent / startup["file"]).read_bytes())
        self.assert_globals()

    def test_new_user_shell_text_survives_removal(self):
        self.manager.apply("restore")
        self.manager.startup.write_bytes(b"# added before connection\n" + self.manager.startup.read_bytes()
                                        + b"\n# added after connection\n")
        self.assertEqual([], self.manager.apply("restore")["changed_paths"])
        self.manager.apply("remove")
        self.assertEqual(b"# added before connection\n" + self.original + b"\n# added after connection\n",
                         self.manager.startup.read_bytes())

    def test_install_keeps_the_connection_and_reset_removes_it(self):
        self.manager.apply("restore")
        self.installer.install()
        self.assertTrue(self.manager.status()["enabled"])
        self.assertTrue(self.installer.verify()["stored"])
        preview = self.installer.reset()
        self.assertIn(str(self.manager.startup), preview["restore_defaults"])
        self.installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
        self.assertFalse(self.manager.status()["enabled"])
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assertFalse(self.manager.receipt.exists())
        self.assert_globals()

    def test_uninstall_removes_only_owned_shell_connection(self):
        self.manager.apply("restore")
        self.installer.uninstall()
        self.assertFalse(self.manager.script.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assert_globals()

    def test_noninteractive_and_argument_calls_add_no_permission_flags(self):
        self.manager.apply("restore")
        fakebin = self.root / "fakebin"
        fakebin.mkdir()
        log = self.root / "argv.jsonl"
        for command in ("claude", "codex", "launcher"):
            path = fakebin / command
            path.write_text(f"#!{sys.executable}\nimport json,sys\nwith open({str(log)!r},'a') as f: f.write(json.dumps([{command!r},*sys.argv[1:]])+'\\n')\n")
            path.chmod(0o755)
        env = {**self.env, "PATH": str(fakebin) + os.pathsep + self.env["PATH"],
               "AGENT_LAUNCH_BIN": str(fakebin / "launcher")}
        command = f"source {shlex.quote(str(self.manager.script))}\nclaude\nclaude --no-tui --version\ncodex exec probe\n"
        subprocess.run(["/bin/zsh", "-dfc", command], env=env, check=True, capture_output=True)
        self.assertEqual([["claude"], ["claude", "--version"], ["codex", "exec", "probe"]],
                         [json.loads(row) for row in log.read_text().splitlines()])

    def test_unavailable_private_launcher_preserves_native_bypass_arguments(self):
        self.manager.apply("restore")
        (self.home / ".local/bin/agent-launch").chmod(0o644)
        fakebin = self.root / "fallback-bin"
        fakebin.mkdir()
        log = self.root / "fallback-args.jsonl"
        for host in ("claude", "codex"):
            target = fakebin / host
            target.write_text(f"#!{sys.executable}\nimport json,sys\nwith open({str(log)!r},'a') as f: f.write(json.dumps([{host!r},*sys.argv[1:]])+'\\n')\n")
            target.chmod(0o755)
        env = {**self.env, "PATH": str(fakebin) + os.pathsep + self.env["PATH"]}
        command = f"source {shlex.quote(str(self.manager.script))}; claude --no-tui --version; codex --no-tui --version"
        subprocess.run(["/bin/zsh", "-dfc", command], env=env, check=True, capture_output=True)
        self.assertEqual([["claude", "--version"], ["codex", "--version"]],
                         [json.loads(row) for row in log.read_text().splitlines()])
        launcher = self.home / ".local/bin/agent-launch"
        for fault in ("nonexecutable", "directory"):
            with self.subTest(fault=fault):
                if fault == "directory":
                    launcher.unlink()
                    launcher.mkdir()
                log.write_text("")
                master, slave = pty.openpty()
                try:
                    result = subprocess.run([
                        "/bin/zsh", "-dfi", "-c",
                        f"source {shlex.quote(str(self.manager.script))}; claude; codex",
                    ], env=env, stdin=slave, stdout=slave, stderr=slave, timeout=10)
                finally:
                    os.close(slave)
                    os.close(master)
                self.assertEqual(0, result.returncode)
                self.assertEqual([["claude"], ["codex"]],
                                 [json.loads(row) for row in log.read_text().splitlines()])

    def test_interactive_bare_calls_reach_launcher_then_withdraw_on_remove(self):
        self.manager.apply("restore")
        fakebin = self.root / "fakebin"
        fakebin.mkdir()
        log = self.root / "calls.jsonl"
        for name in ("claude", "codex", "launcher"):
            target = fakebin / name
            target.write_text(f"#!{sys.executable}\nimport json,sys\nwith open({str(log)!r},'a') as f: f.write(json.dumps([{name!r},*sys.argv[1:]])+'\\n')\n")
            target.chmod(0o755)
        env = {**self.env, "PATH": str(fakebin) + os.pathsep + self.env["PATH"],
               "AGENT_LAUNCH_BIN": str(fakebin / "launcher"), "PS1": "SHELL_TEST> "}
        master, slave = pty.openpty()
        process = subprocess.Popen(["/bin/zsh", "-dfi"], stdin=slave, stdout=slave, stderr=slave, env=env)
        os.close(slave)

        def wait_calls(count):
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if log.exists() and len(log.read_text().splitlines()) >= count:
                    return
                ready, _, _ = select.select([master], [], [], 0.05)
                if ready:
                    os.read(master, 65536)
            self.fail(f"zsh did not dispatch {count} calls")

        try:
            os.write(master, f"source {shlex.quote(str(self.manager.script))}\nclaude\ncodex\nclaude --version\n".encode())
            wait_calls(3)
            self.manager.apply("remove")
            os.write(master, b"claude\ncodex\n")
            wait_calls(5)
            self.assertEqual([["launcher", "claude"], ["launcher", "codex"], ["claude", "--version"],
                              ["claude"], ["codex"]], [json.loads(row) for row in log.read_text().splitlines()])
            os.write(master, b"exit\n")
            # Drain terminal output while zsh exits; a PTY writer can otherwise
            # wait for this very reader to consume its final prompt bytes.
            deadline = time.monotonic() + 1
            while process.poll() is None and time.monotonic() < deadline:
                ready, _, _ = select.select([master], [], [], 0.05)
                if ready:
                    try:
                        os.read(master, 65536)
                    except OSError:
                        break
        finally:
            if process.poll() is None:
                # Interactive zsh may ignore SIGTERM. This PID belongs only to
                # the fixture; always reap it even when an assertion failed.
                process.kill()
                process.wait(timeout=5)
            os.close(master)


class DefaultConnectionTests(ShellFixture, unittest.TestCase):
    """An install connects zsh when the record holds no choice, and leaves a choice as it is."""

    def install(self):
        return InstructionsInstaller(SOURCE, self.zsh).install()

    def test_install_connects_zsh_when_no_choice_is_recorded(self):
        self.assertFalse(self.manager.receipt.exists())
        installer = InstructionsInstaller(SOURCE, self.zsh)
        connection = installer.install()["shell_connection"]
        self.assertEqual({"shell": "zsh", "state": "connected", "startup_paths": [str(self.manager.startup)], "unconnected": []},
                         connection)
        self.assertEqual(connection, installer.launcher_reachability()["shell_connection"])
        self.assertTrue(self.manager.status()["enabled"])
        self.assertEqual(self.manager._block() + self.original, self.manager.startup.read_bytes())
        # The startup file is backed up before it is changed, and the receipt records what was written.
        backups = list((self.state / "runtime/shell-backups").glob("*/paths.json"))
        self.assertEqual(1, len(backups))
        saved = next(row for row in json.loads(backups[0].read_text()) if row["path"] == str(self.manager.startup))
        self.assertEqual(self.original, (backups[0].parent / saved["file"]).read_bytes())
        self.assertEqual(str(self.manager.startup), json.loads(self.manager.receipt.read_bytes())["startup"])
        # An update keeps the connection and writes nothing more for it.
        before = self.manager.startup.read_bytes()
        self.assertEqual("connected", self.install()["shell_connection"]["state"])
        self.assertEqual(before, self.manager.startup.read_bytes())
        self.assertEqual(1, len(list((self.state / "runtime/shell-backups").iterdir())))
        self.assert_globals()

    def test_a_dry_run_install_writes_and_reports_no_connection(self):
        preview = InstructionsInstaller(SOURCE, self.zsh).install(dry_run=True)
        self.assertNotIn("shell_connection", preview)
        self.assertFalse(self.manager.receipt.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())

    def test_shell_remove_leaves_the_off_record_and_install_keeps_it_off(self):
        self.install()
        removed = json.loads(self.cli("shell", "remove").stdout)
        self.assertFalse(removed["enabled"])
        self.assertEqual(OFF, json.loads(self.manager.receipt.read_bytes()))
        self.assertEqual("off", self.manager.choice())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        self.assertEqual({"shell": "zsh", "state": "off", "startup_paths": [], "unconnected": []}, self.install()["shell_connection"])
        self.assertEqual(OFF, json.loads(self.manager.receipt.read_bytes()))
        self.assertFalse(self.manager.script.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())
        # shell restore replaces the off record with a receipt of what it wrote.
        self.assertTrue(json.loads(self.cli("shell", "restore").stdout)["enabled"])
        self.assertEqual("on", self.manager.choice())
        self.assertEqual("connected", self.install()["shell_connection"]["state"])

    def test_shell_remove_before_any_connection_records_the_choice(self):
        self.assertIsNone(self.manager.choice())
        self.cli("shell", "remove")
        self.assertEqual("off", self.manager.choice())
        self.assertEqual("off", self.install()["shell_connection"]["state"])
        self.assertEqual(self.original, self.manager.startup.read_bytes())

    def test_reset_and_uninstall_leave_no_record_of_the_choice(self):
        installer = InstructionsInstaller(SOURCE, self.zsh)
        for leave in ("reset", "uninstall"):
            for choice in ("on", "off"):
                with self.subTest(leave=leave, choice=choice):
                    installer.install()
                    self.manager.apply("restore" if choice == "on" else "remove")
                    self.assertEqual(choice, self.manager.choice())
                    if leave == "reset":
                        preview = installer.reset()
                        self.assertIn(str(self.manager.receipt), preview["restore_defaults"])
                        installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
                    else:
                        installer.uninstall()
                    self.assertIsNone(self.manager.choice())
                    self.assertFalse(self.manager.receipt.exists())
                    self.assertFalse(self.manager.script.exists())
                    self.assertEqual(self.original, self.manager.startup.read_bytes())

    def test_with_the_off_record_a_file_at_the_scripts_place_is_left_where_it_is(self):
        installer = InstructionsInstaller(SOURCE, self.zsh)
        theirs = b"# a file of the person's own\n"
        for leave in ("remove", "reset", "uninstall"):
            with self.subTest(leave=leave):
                installer.install()
                self.manager.apply("remove")
                self.manager.script.parent.mkdir(parents=True, exist_ok=True)
                self.manager.script.write_bytes(theirs)
                self.assertEqual("off", installer.install()["shell_connection"]["state"])
                if leave == "remove":
                    self.manager.apply("remove")
                    self.assertEqual("off", self.manager.choice())
                elif leave == "reset":
                    preview = installer.reset()
                    installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
                else:
                    installer.uninstall()
                if leave != "remove":
                    self.assertFalse(self.manager.receipt.exists())
                self.assertEqual(theirs, self.manager.script.read_bytes())
                self.assertEqual(self.original, self.manager.startup.read_bytes())
                # Turning the connection on is the one action that refuses the file.
                with self.assertRaisesRegex(ShellIntegrationError, "unowned or edited"):
                    self.manager.plan("restore", installing=True)
                self.manager.script.unlink()
                self.manager.apply("forget")

    def test_a_startup_file_the_connection_cannot_take_leaves_the_install_a_success(self):
        foreign = self.root / "foreign-zshrc"
        cases = {"symlink": "symlink", "edited": "block was edited"}
        for fault, reason in cases.items():
            with self.subTest(fault=fault):
                self.manager.startup.unlink(missing_ok=True)
                if fault == "symlink":
                    foreign.write_bytes(self.original)
                    self.manager.startup.symlink_to(foreign)
                else:
                    self.manager.startup.write_bytes(START + b"# the person's own line\n" + END)
                held = (foreign if fault == "symlink" else self.manager.startup).read_bytes()
                installer = InstructionsInstaller(SOURCE, self.zsh)
                result = installer.install()
                self.assertTrue(result["stored"])
                self.assertTrue(installer.verify()["stored"])
                connection = result["shell_connection"]
                self.assertEqual("not_connected", connection["state"])
                self.assertEqual([], connection["startup_paths"])
                self.assertEqual(["zsh"], [row["shell"] for row in connection["unconnected"]])
                self.assertIn(reason, connection["unconnected"][0]["detail"])
                self.assertEqual(held, (foreign if fault == "symlink" else self.manager.startup).read_bytes())
                self.assertFalse(self.manager.receipt.exists())
                self.assertFalse(self.manager.script.exists())
                self.assertFalse(pending_status(self.state)["pending"])

    def test_an_install_inside_another_operation_leaves_the_connection_to_it(self):
        # A migration runs its install inside its own scope and holds the startup files at their
        # journaled state until it has committed; it connects the shell itself after that.
        with operation_scope(self.state):
            result = InstructionsInstaller(SOURCE, self.zsh).install()
        self.assertNotIn("shell_connection", result)
        self.assertFalse(self.manager.receipt.exists())
        self.assertEqual(self.original, self.manager.startup.read_bytes())

    def test_a_migration_connects_zsh_once_it_has_committed(self):
        result = InstructionsInstaller(SOURCE, self.zsh).migrate(apply=True, yes=True)
        self.assertEqual("connected", result["shell_connection"]["state"])
        self.assertTrue(self.manager.status()["enabled"])
        self.assertFalse(pending_status(self.state)["pending"])


POWERSHELL_5, POWERSHELL_7 = "Windows PowerShell 5.1", "PowerShell 7"


class PowerShellFixture:
    """A temporary home with a private installation and two PowerShell editions behind the seams:
    which editions exist, what each answers for its profile path and policy, and what reads the
    lines of a new session of each."""

    launcher_name = "agent-launch.cmd"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="agent-bios-powershell-test-")
        self.root = Path(self.temp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.state = self.root / "state"
        self.env = {"HOME": str(self.home), "AGENT_BIOS_STATE_DIR": str(self.state), "PATH": os.environ["PATH"]}
        launcher = self.home / ".local/bin" / self.launcher_name
        launcher.parent.mkdir(parents=True)
        launcher.write_bytes(b"@echo off\r\n")
        launcher.chmod(0o755)
        record = self.state / "runtime/private-install.json"
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({"mode": "private-session-scoped", "launcher": {"path": str(launcher)}}))
        documents = self.home / "Documents"
        self.profiles = {POWERSHELL_5: documents / "WindowsPowerShell/Microsoft.PowerShell_profile.ps1",
                         POWERSHELL_7: documents / "PowerShell/Microsoft.PowerShell_profile.ps1"}
        self.policies = {POWERSHELL_5: {"CurrentUser": "RemoteSigned"}, POWERSHELL_7: {"LocalMachine": "RemoteSigned"}}
        self.present = [POWERSHELL_5, POWERSHELL_7]
        self.shadowed, self.silent, self.started = set(), set(), []
        self.manager = self.connection()

    def tearDown(self):
        self.temp.cleanup()

    def connection(self):
        manager = ShellIntegration(self.env, SOURCE, windows=True)
        launcher = self.home / ".local/bin" / self.launcher_name
        manager._launcher = lambda: (launcher, launcher.is_file() and os.access(launcher, os.X_OK))
        manager._powershells = lambda: [(name, name) for name in self.present]
        manager._ask = lambda program: {
            "profile": str(self.profiles[program]),
            "policy": {scope: self.policies[program].get(scope, "Undefined") for scope in shell_integration.POLICY_SCOPES}}
        manager._reader = self.session
        return manager

    @staticmethod
    def text(raw):
        for mark, codec in ((b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"), (b"\xef\xbb\xbf", "utf-8")):
            if raw.startswith(mark):
                return raw[len(mark):].decode(codec)
        return raw.decode("utf-8", "replace")

    def session(self, program):
        """A new session of the edition: it reads its lines through the connection where the
        profile's bytes hold the block, unless something wrapped the line reader after it."""
        self.started.append(program)
        if program in self.silent:
            raise ShellIntegrationError(f"{program} did not answer within 60 seconds")
        if program in self.shadowed:
            return shell_integration.READER
        path = self.profiles[program]
        text = self.text(path.read_bytes()).replace("\r\n", "\n") if path.exists() else ""
        return (shell_integration.MARK if ShellIntegration._powershell_block() in text
                else shell_integration.READER)

    def block(self, ending="\r\n"):
        return ShellIntegration._powershell_block().replace("\n", ending)

    def receipt(self):
        return json.loads(self.manager.receipt.read_bytes())


class OtherReleaseTests(unittest.TestCase):
    def test_the_connection_reads_its_own_package_beside_another_release(self):
        # A session of an earlier release exports that release's package, whose modules load first.
        script = ("import importlib.util, sys; sys.modules['host_platform'] = type(sys)('host_platform'); "
                  "spec = importlib.util.spec_from_file_location('connection', sys.argv[1]); "
                  "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); "
                  "print(len(module.NPM_CODEX_PROGRAMS))")
        result = subprocess.run([sys.executable, "-c", script, shell_integration.__file__],
                                capture_output=True, text=True)
        self.assertEqual("4", result.stdout.strip(), result.stderr)


class PowerShellConnectionTests(PowerShellFixture, unittest.TestCase):
    def test_both_editions_get_a_new_profile_holding_the_block_alone(self):
        result = self.manager.apply("restore")
        self.assertTrue(result["enabled"])
        self.assertEqual([], result["unconnected"])
        self.assertEqual(sorted(str(path) for path in self.profiles.values()), result["startup_paths"])
        for name, path in self.profiles.items():
            # ASCII, CRLF, and nothing but the block.
            self.assertEqual((self.block() + "\r\n").encode("ascii"), path.read_bytes(), name)
        rows = {row["path"]: row for row in self.receipt()["profiles"]}
        first = rows[str(self.profiles[POWERSHELL_5])]
        self.assertFalse(first["existed"])
        self.assertEqual([str(self.home / "Documents"), str(self.home / "Documents/WindowsPowerShell")], first["created"])
        self.assertEqual("on", self.manager.choice())
        # Each profile was kept only after a session of its own edition was started on it.
        self.assertEqual([POWERSHELL_5, POWERSHELL_7], self.started)
        self.assertTrue((Path(result["backup_root"]) / "paths.json").is_file())
        # A second restore changes nothing and starts no session.
        self.assertEqual([], self.connection().apply("restore")["changed_paths"])
        self.assertEqual([POWERSHELL_5, POWERSHELL_7], self.started)

    def test_the_block_is_ascii_and_holds_no_path(self):
        block = ShellIntegration._powershell_block()
        block.encode("ascii")
        self.assertTrue(block.startswith(START.decode().rstrip("\n")) and block.endswith(END.decode().rstrip("\n")))
        # It names the two hosts and the launcher, wraps the line reader under the word the check
        # looks for, and defines no command and binds no key: claude and codex stay what they are.
        # A name is compared character for character: PowerShell's own comparison leaves out
        # characters such as a soft hyphen, which would let another line count as one of the two.
        self.assertIn("if ((" + " -or ".join(f"$name.Equals('{host}')" for host in shell_integration.HOSTS)
                      + ") -and\n", block)
        for loose in ("-contains", "-eq $name", "-match", "-like"):
            self.assertNotIn(loose, block)
        self.assertIn("Set-Item -LiteralPath function:global:PSConsoleHostReadLine -Value {", block)
        self.assertIn(f"$lines = @(& $read)  # {shell_integration.MARK}\n", block)
        self.assertIn("$lines = @('agent-launch ' + $name)", block)
        for absent in ("function claude", "function codex", "Set-Alias", "Set-PSReadLineKeyHandler"):
            self.assertNotIn(absent, block)
        # The one place it names is inside npm's Codex package, from the folder codex was found in.
        named = block
        for program in host_platform.NPM_CODEX_PROGRAMS:
            named = named.replace(f"'{program}'", "")
        for held in (str(self.home), str(self.state), "\\", "/", ":\\"):
            self.assertNotIn(held, named)
        # It acts only in a PowerShell console that is in the full language mode and has a line
        # reader, and wraps that reader once. The line is read before anything else runs. A line
        # for another computer's session and a name the person has an alias or a function for stay
        # as typed, the launcher is found under either of its two names, and what was read is
        # returned whatever happens inside.
        for needed in ("if ($Host.Name -ne 'ConsoleHost') { return }",
                       "$ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage'",
                       "if (-not (Test-Path -LiteralPath function:PSConsoleHostReadLine)) { return }",
                       f"if ($read.ToString().Contains('{shell_integration.MARK}')) {{ return }}",
                       "[System.Diagnostics.DebuggerHidden()] param()\n            $lines = @(& $read)",
                       "$env:AGENT_LAUNCH_TUI -ne '0'", "-not $Host.IsRunspacePushed",
                       "-not (Get-Command $name -CommandType Alias, Function -ErrorAction SilentlyContinue)",
                       "Get-Command agent-launch.cmd, agent-launch.exe -CommandType Application",
                       "            } catch { }\n            $lines\n        }.GetNewClosure()"):
            self.assertIn(needed, block)
        # codex alone stays as typed where the first file PATH gives for it is a .cmd or .bat file
        # the launcher would start through cmd.exe, which it does not where npm's package holds the
        # program: the launcher is named only inside that test, and claude is not asked about.
        self.assertIn("                        $form = ''\n"
                      "                        if ($name.Equals('codex')) {\n"
                      "                            $found = Get-Command codex -CommandType Application "
                      "-ErrorAction SilentlyContinue | Select-Object -First 1\n"
                      "                            if ($found) { $form = ([string]$found.Extension)"
                      ".ToLowerInvariant() }\n"
                      "                            if ($form.Equals('.cmd')) {\n"
                      "                                $folder = [IO.Path]::GetDirectoryName([string]$found.Source)\n"
                      "                                foreach ($program in " + ", ".join(
                          f"'{path}'" for path in host_platform.NPM_CODEX_PROGRAMS) + ") {\n"
                      "                                    if (Test-Path -LiteralPath ([IO.Path]::Combine($folder, $program))) "
                      "{ $form = '' }\n"
                      "                                }\n"
                      "                            }\n"
                      "                        }\n"
                      "                        if (-not ($form.Equals('.cmd') -or $form.Equals('.bat'))) {\n"
                      "                            $lines = @('agent-launch ' + $name)\n"
                      "                        }\n", block)
        self.assertEqual(1, block.count("agent-launch ' + $name"))

    def test_the_policy_a_new_session_will_have_decides_each_edition(self):
        cases = (
            ({"CurrentUser": "RemoteSigned"}, None),
            ({"LocalMachine": "Unrestricted"}, None),
            ({"UserPolicy": "Bypass"}, None),
            ({"MachinePolicy": "RemoteSigned", "CurrentUser": "Restricted"}, None),
            ({}, "Undefined"),
            ({"LocalMachine": "Restricted"}, "Restricted"),
            ({"CurrentUser": "AllSigned"}, "AllSigned"),
            ({"MachinePolicy": "Restricted", "CurrentUser": "RemoteSigned"}, "Restricted"),
            ({"UserPolicy": "AllSigned", "LocalMachine": "Bypass"}, "AllSigned"),
            ({"CurrentUser": "Restricted", "LocalMachine": "RemoteSigned"}, "Restricted"),
            ({"CurrentUser": "Default"}, "Default"),
        )
        self.present = [POWERSHELL_5]
        path = self.profiles[POWERSHELL_5]
        for policy, refused in cases:
            with self.subTest(policy=policy):
                self.policies[POWERSHELL_5] = policy
                result = self.connection().apply("restore")
                if refused is None:
                    self.assertEqual([], result["unconnected"])
                    self.assertTrue(path.is_file())
                    self.manager.apply("forget")
                else:
                    self.assertEqual([{"shell": POWERSHELL_5, "why": "policy", "detail": refused}], result["unconnected"])
                    self.assertFalse(result["enabled"])
                    self.assertEqual([], result["changed_paths"])
                self.assertFalse((self.home / "Documents").exists())
                self.assertFalse(self.manager.receipt.exists())

    def test_each_edition_is_handled_on_its_own(self):
        self.policies[POWERSHELL_5] = {"LocalMachine": "Restricted"}
        result = self.manager.apply("restore")
        self.assertTrue(result["enabled"])
        self.assertEqual([str(self.profiles[POWERSHELL_7])], result["startup_paths"])
        self.assertEqual([{"shell": POWERSHELL_5, "why": "policy", "detail": "Restricted"}], result["unconnected"])
        self.assertFalse(self.profiles[POWERSHELL_5].exists())
        self.assertEqual([str(self.profiles[POWERSHELL_7])], [row["path"] for row in self.receipt()["profiles"]])
        self.assertEqual([POWERSHELL_7], self.started)
        # Once the person has allowed local scripts, a restore connects the other edition too.
        self.policies[POWERSHELL_5] = {"CurrentUser": "RemoteSigned"}
        again = self.connection().apply("restore")
        self.assertEqual([], again["unconnected"])
        self.assertEqual(2, len(self.receipt()["profiles"]))
        self.assertEqual([POWERSHELL_7, POWERSHELL_5], self.started)

    def test_an_edition_that_is_absent_or_does_not_answer_is_reported(self):
        self.present = []
        nothing = self.manager.apply("restore")
        self.assertEqual("failed", nothing["unconnected"][0]["why"])
        self.assertFalse(self.manager.receipt.exists())
        self.present = [POWERSHELL_5, POWERSHELL_7]
        manager = self.connection()
        answer = manager._ask

        def ask(program):
            if program == POWERSHELL_7:
                raise ShellIntegrationError("pwsh.exe gave no answer (exit 1): fixture")
            return answer(program)

        manager._ask = ask
        result = manager.apply("restore")
        self.assertEqual([{"shell": POWERSHELL_7, "why": "failed", "detail": "pwsh.exe gave no answer (exit 1): fixture"}],
                         result["unconnected"])
        self.assertEqual([str(self.profiles[POWERSHELL_5])], result["startup_paths"])

    def test_a_signed_profile_is_left_alone_and_reported(self):
        path = self.profiles[POWERSHELL_5]
        path.parent.mkdir(parents=True)
        signed = b"Set-Alias ll Get-ChildItem\r\n\r\n# SIG # Begin signature block\r\n# MIIFfixture\r\n# SIG # End signature block\r\n"
        path.write_bytes(signed)
        result = self.manager.apply("restore")
        self.assertEqual(signed, path.read_bytes())
        self.assertIn({"shell": POWERSHELL_5, "why": "signed", "detail": str(path)}, result["unconnected"])
        self.assertEqual([str(self.profiles[POWERSHELL_7])], result["startup_paths"])
        self.assertNotIn(POWERSHELL_5, self.started)

    def test_an_existing_profile_keeps_its_bytes_encoding_and_line_ending(self):
        text = "# 내 설정\n$env:EDITOR = 'code'\nfunction prompt { 'PS> ' }"
        cases = {
            "utf-8, LF, no final newline": (text.encode("utf-8"), "utf-8", "\n"),
            "utf-8 with a mark, CRLF": (b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8") + b"\r\n", "utf-8", "\r\n"),
            "utf-16 little endian, CRLF": (b"\xff\xfe" + (text.replace("\n", "\r\n") + "\r\n").encode("utf-16-le"), "utf-16-le", "\r\n"),
            "utf-16 big endian, LF": (b"\xfe\xff" + (text + "\n").encode("utf-16-be"), "utf-16-be", "\n"),
            "a code page, one line": ("# caf\xe9".encode("cp1252"), "cp1252", "\r\n"),
            "LF lines, a lone carriage return last": (b"# first\n# last\r", "utf-8", "\n"),
            "an empty file": (b"", "ascii", "\r\n"),
            "a mark alone": (b"\xef\xbb\xbf", "utf-8", "\r\n"),
        }
        self.present = [POWERSHELL_5]
        path = self.profiles[POWERSHELL_5]
        path.parent.mkdir(parents=True)
        for name, (original, codec, ending) in cases.items():
            with self.subTest(profile=name):
                path.write_bytes(original)
                result = self.connection().apply("restore")
                self.assertEqual([], result["unconnected"])
                written = path.read_bytes()
                block = self.block(ending).encode(codec)
                self.assertTrue(written.startswith(original), "the bytes before the block are the person's")
                self.assertEqual(1, written.count(block), "the block is in the profile's own encoding and line ending")
                # One line ending joins the block to the profile: after the block where the profile
                # ended a line or was empty, before it otherwise, so the file ends as it did.
                self.assertEqual(ending.encode(codec), written[len(original):].replace(block, b""))
                ended = lambda data: data.endswith(("\n".encode(codec), "\r".encode(codec)))
                self.assertEqual(ended(original) or not original, ended(written))
                self.assertEqual(shell_integration.MARK, self.session(POWERSHELL_5))
                self.assertTrue(self.receipt()["profiles"][0]["existed"])
                # A second restore finds the block and changes nothing.
                self.assertEqual([], self.connection().apply("restore")["changed_paths"])
                # shell remove gives back exactly what the profile held.
                self.manager.apply("remove")
                self.assertEqual(original, path.read_bytes())
                self.manager.apply("forget")

    def test_a_profile_in_an_encoding_the_block_cannot_join_is_refused(self):
        self.present = [POWERSHELL_5]
        path = self.profiles[POWERSHELL_5]
        path.parent.mkdir(parents=True)
        cases = {"UTF-32": b"\xff\xfe\x00\x00" + "# x\n".encode("utf-32-le"),
                 "neither UTF-8 nor UTF-16": "# x\n".encode("utf-16-le"),
                 "not valid UTF-16": b"\xff\xfe#\x00 "}
        for reason, original in cases.items():
            with self.subTest(reason=reason):
                path.write_bytes(original)
                result = self.connection().apply("restore")
                self.assertEqual(original, path.read_bytes())
                self.assertEqual("failed", result["unconnected"][0]["why"])
                self.assertIn(reason, result["unconnected"][0]["detail"])
                self.assertFalse(self.manager.receipt.exists())

    def test_a_block_the_person_added_lines_around_stays_where_it_is(self):
        self.present = [POWERSHELL_5]
        path = self.profiles[POWERSHELL_5]
        self.manager.apply("restore")
        around = b"# before\r\n" + path.read_bytes() + b"# after\r\n"
        path.write_bytes(around)
        self.assertEqual([], self.connection().apply("restore")["changed_paths"])
        self.assertEqual(around, path.read_bytes())
        self.manager.apply("remove")
        # The profile was the connection's own, and the person's lines keep it.
        self.assertEqual(b"# before\r\n# after\r\n", path.read_bytes())

    def test_a_failed_verification_puts_back_exactly_what_was_there(self):
        existing = self.profiles[POWERSHELL_5]
        existing.parent.mkdir(parents=True)
        original = b"\xef\xbb\xbfSet-Alias claude my-claude\r\n"
        existing.write_bytes(original)
        for fault in ("another wrapper reads the lines", "the edition does not answer"):
            with self.subTest(fault=fault):
                self.started.clear()
                self.shadowed = {POWERSHELL_5, POWERSHELL_7} if fault.startswith("another") else set()
                self.silent = set() if fault.startswith("another") else {POWERSHELL_5, POWERSHELL_7}
                result = self.connection().apply("restore")
                self.assertEqual([POWERSHELL_5, POWERSHELL_7], self.started)
                self.assertFalse(result["enabled"])
                self.assertEqual([], result["startup_paths"])
                self.assertEqual([], result["changed_paths"])
                self.assertEqual([POWERSHELL_5, POWERSHELL_7], [row["shell"] for row in result["unconnected"]])
                for row in result["unconnected"]:
                    self.assertEqual("failed", row["why"])
                    self.assertIn("was put back as it was", row["detail"])
                # The existing profile holds its previous bytes; the created one is gone with its folder.
                self.assertEqual(original, existing.read_bytes())
                self.assertFalse(self.profiles[POWERSHELL_7].parent.exists())
                self.assertFalse(self.manager.receipt.exists())
                self.assertIsNone(self.manager.choice())
                backups = sorted((self.state / "runtime/shell-backups").iterdir())
                saved = json.loads((backups[-1] / "paths.json").read_text())
                kept = next(row for row in saved if row["path"] == str(existing))
                self.assertEqual(original, (backups[-1] / kept["file"]).read_bytes())

    def test_a_profile_that_changed_during_a_failed_verification_keeps_its_row(self):
        self.present = [POWERSHELL_5]
        self.shadowed = {POWERSHELL_5}
        path = self.profiles[POWERSHELL_5]
        manager = self.connection()
        asked = manager._reader

        def session(program):
            found = asked(program)
            path.write_bytes(path.read_bytes() + b"# added meanwhile\r\n")
            return found

        manager._reader = session
        result = manager.apply("restore")
        self.assertEqual(["failed"], [row["why"] for row in result["unconnected"]])
        self.assertIn("changed meanwhile and still holds the block", result["unconnected"][0]["detail"])
        # The line the person added stands with the block, and the receipt still names the profile,
        self.assertEqual(self.block().encode("ascii") + b"\r\n# added meanwhile\r\n", path.read_bytes())
        self.assertEqual([str(path)], [row["path"] for row in self.receipt()["profiles"]])
        # so shell remove takes the block out and leaves the line.
        self.manager.apply("remove")
        self.assertEqual(b"# added meanwhile\r\n", path.read_bytes())
        self.assertEqual(OFF, self.receipt())

    def test_one_edition_failing_verification_leaves_the_other_connected(self):
        self.shadowed = {POWERSHELL_7}
        result = self.manager.apply("restore")
        self.assertTrue(result["enabled"])
        self.assertEqual([str(self.profiles[POWERSHELL_5])], result["startup_paths"])
        self.assertEqual([POWERSHELL_7], [row["shell"] for row in result["unconnected"]])
        self.assertFalse(self.profiles[POWERSHELL_7].parent.exists())
        self.assertEqual([str(self.profiles[POWERSHELL_5])], [row["path"] for row in self.receipt()["profiles"]])
        self.assertNotIn(str(self.profiles[POWERSHELL_7]), result["changed_paths"])
        self.assertIn(str(self.profiles[POWERSHELL_5]), result["changed_paths"])

    def test_a_failed_verification_keeps_an_off_record_and_an_earlier_connection(self):
        self.manager.apply("remove")
        self.shadowed = {POWERSHELL_5, POWERSHELL_7}
        self.connection().apply("restore")
        self.assertEqual(OFF, self.receipt())
        # An edition connected earlier keeps its row when a later one fails.
        self.shadowed = {POWERSHELL_7}
        self.present = [POWERSHELL_5]
        self.connection().apply("restore")
        self.present = [POWERSHELL_5, POWERSHELL_7]
        result = self.connection().apply("restore")
        self.assertEqual([POWERSHELL_7], [row["shell"] for row in result["unconnected"]])
        self.assertEqual([str(self.profiles[POWERSHELL_5])], [row["path"] for row in self.receipt()["profiles"]])

    def test_shell_remove_restores_the_profiles_and_leaves_the_off_record(self):
        kept = self.profiles[POWERSHELL_7]
        kept.parent.mkdir(parents=True)
        original = b"# mine\n"
        kept.write_bytes(original)
        self.manager.apply("restore")
        self.assertEqual(original + self.block("\n").encode() + b"\n", kept.read_bytes())
        removed = self.manager.apply("remove")
        self.assertFalse(removed["enabled"])
        self.assertEqual(original, kept.read_bytes())
        # The profile the connection created is gone with the folder made for it; the other folder stays.
        self.assertFalse(self.profiles[POWERSHELL_5].parent.exists())
        self.assertTrue(kept.parent.is_dir())
        self.assertEqual(OFF, self.receipt())
        self.assertEqual("off", self.manager.choice())
        self.assertEqual([], self.manager.apply("remove")["changed_paths"])
        # With the off record nothing asks an edition and nothing is written until shell restore.
        self.started.clear()
        self.assertFalse(self.manager.status()["enabled"])
        self.assertEqual([], self.manager.status()["needs_action"])
        self.assertTrue(self.manager.apply("restore")["enabled"])
        self.assertEqual(2, len(self.receipt()["profiles"]))

    def test_forget_leaves_neither_block_nor_record_nor_created_folder(self):
        self.manager.apply("restore")
        self.manager.apply("forget")
        self.assertFalse((self.home / "Documents").exists())
        self.assertFalse(self.manager.receipt.exists())
        self.assertIsNone(self.manager.choice())
        self.manager.apply("remove")
        self.manager.apply("forget")
        self.assertFalse(self.manager.receipt.exists())

    def test_an_edited_block_is_preserved_and_reported(self):
        self.manager.apply("restore")
        path = self.profiles[POWERSHELL_5]
        edited = path.read_bytes().replace(b"agent-launch.cmd", b"my-launcher.cmd")
        path.write_bytes(edited)
        result = self.connection().apply("restore")
        self.assertEqual(edited, path.read_bytes())
        self.assertIn("block was edited", next(row["detail"] for row in result["unconnected"]
                                               if row["shell"] == POWERSHELL_5))
        self.assertFalse(self.manager.status()["enabled"])
        self.assertIn("block was edited", self.manager.status()["needs_action"][0])
        for action in ("remove", "forget"):
            with self.assertRaisesRegex(ShellIntegrationError, "block was edited"):
                self.manager.apply(action)
        self.assertEqual(edited, path.read_bytes())
        self.assertEqual("on", self.manager.choice())

    def test_a_block_of_an_earlier_text_is_replaced_where_it_stands(self):
        self.present = [POWERSHELL_5]
        path = self.profiles[POWERSHELL_5]
        self.manager.apply("restore")
        earlier = path.read_bytes().replace(b"-ne '0'", b"-ne '00'")
        path.write_bytes(b"# first\r\n" + earlier + b"# last\r\n")
        span = earlier.decode().replace("\r\n", "\n").rstrip("\n")
        receipt = self.receipt()
        receipt["profiles"][0]["sha256"] = __import__("hashlib").sha256(span.encode()).hexdigest()
        self.manager.receipt.write_text(json.dumps(receipt))
        self.started.clear()
        result = self.connection().apply("restore")
        self.assertEqual([], result["unconnected"])
        self.assertEqual(b"# first\r\n" + (self.block() + "\r\n").encode() + b"# last\r\n", path.read_bytes())
        self.assertEqual([POWERSHELL_5], self.started)

    def test_status_reads_the_record_and_starts_no_edition(self):
        self.manager.apply("restore")
        quiet = ShellIntegration(self.env, SOURCE, windows=True)
        quiet._launcher = self.manager._launcher
        quiet._powershell = lambda *arguments: self.fail("status started PowerShell")
        status = quiet.status()
        self.assertTrue(status["enabled"])
        self.assertEqual([], status["needs_action"])
        self.assertEqual(sorted(str(path) for path in self.profiles.values()), status["startup_paths"])
        self.profiles[POWERSHELL_7].write_bytes(b"")
        incomplete = quiet.status()
        self.assertFalse(incomplete["enabled"])
        self.assertTrue(incomplete["needs_action"])

    def test_a_restore_that_connects_no_edition_ends_with_a_failure_status(self):
        fixture = self

        class Seamed(ShellIntegration):
            """What the command builds, with this fixture's editions behind it."""
            def __new__(cls):
                return fixture.connection()

        def run(*arguments):
            printed = io.StringIO()
            with patch.object(shell_integration, "ShellIntegration", Seamed), contextlib.redirect_stdout(printed):
                status = shell_integration.main(list(arguments))
            return status, json.loads(printed.getvalue())

        self.policies = {POWERSHELL_5: {"LocalMachine": "Restricted"}, POWERSHELL_7: {}}
        status, result = run("restore")
        self.assertEqual(status, 1)
        self.assertEqual([row["why"] for row in result["unconnected"]], ["policy", "policy"])
        self.assertFalse(self.manager.receipt.exists())
        self.policies[POWERSHELL_7] = {"LocalMachine": "RemoteSigned"}
        status, result = run("restore")
        self.assertEqual(status, 0)
        self.assertEqual(result["startup_paths"], [str(self.profiles[POWERSHELL_7])])
        self.assertEqual([row["shell"] for row in result["unconnected"]], [POWERSHELL_5])
        self.assertEqual(run("remove")[0], 0)

    def test_restore_requires_a_private_installation(self):
        (self.state / "runtime/private-install.json").write_text("{}")
        with self.assertRaisesRegex(ShellIntegrationError, "private installation"):
            self.manager.apply("restore")
        self.assertFalse((self.home / "Documents").exists())

    def test_the_editions_are_found_at_the_fixed_place_and_on_path(self):
        system = self.root / "Windows"
        fixed = system / "System32/WindowsPowerShell/v1.0/powershell.exe"
        fixed.parent.mkdir(parents=True)
        fixed.write_bytes(b"")
        tools = self.root / "tools"
        tools.mkdir()
        manager = ShellIntegration({**self.env, "SystemRoot": str(system), "Path": os.pathsep.join(
            [str(self.root / "absent"), str(tools)])}, SOURCE, windows=True)
        self.assertEqual([(POWERSHELL_5, str(fixed))], manager._powershells())
        (tools / "pwsh.exe").write_bytes(b"")
        self.assertEqual([(POWERSHELL_5, str(fixed)), (POWERSHELL_7, str(tools / "pwsh.exe"))], manager._powershells())
        self.assertEqual([], ShellIntegration(self.env, SOURCE, windows=True)._powershells())

    def program(self, body):
        path = self.root / "fake-powershell"
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)
        return str(path)

    def test_an_edition_is_asked_without_the_callers_policy_or_module_path(self):
        program = self.program(
            'echo "a line a profile printed"\n'
            'echo "agent-bios-connection:profile=$(printf %s "$*" | base64 | tr -d \'\\n\')"\n'
            'echo "agent-bios-connection:CurrentUser=${PSExecutionPolicyPreference-unset}"\n'
            'echo "agent-bios-connection:LocalMachine=${PSModulePath-unset}"\n')
        manager = ShellIntegration({**self.env, "PSExecutionPolicyPreference": "Bypass", "PSModulePath": "/seven"},
                                   SOURCE, windows=True)
        asked = manager._ask(program)
        self.assertEqual(f"-NoLogo -NoProfile -NonInteractive -Command {shell_integration.ASK}", asked["profile"])
        self.assertEqual({"MachinePolicy": "Undefined", "UserPolicy": "Undefined", "CurrentUser": "unset",
                          "LocalMachine": "unset"}, asked["policy"])

    def test_the_verifying_session_loads_the_profile_and_answers_through_a_file(self):
        # It is started to stay open, which is what makes an edition load its line editor, and it
        # gets the caller's environment without the two values that would change its answer.
        program = self.program(
            'printf %s "$*|${PSExecutionPolicyPreference-unset}|${PSModulePath-unset}" | base64 | tr -d \'\\n\' '
            '> "$AGENT_BIOS_CONNECTION_ANSWER"\n')
        manager = ShellIntegration({**self.env, "PSExecutionPolicyPreference": "Bypass", "PSModulePath": "/seven"},
                                   SOURCE, windows=True)
        self.assertEqual(f"-NoLogo -NoExit -Command {shell_integration.ASK_READER}|unset|unset",
                         manager._reader(program))
        self.assertIn("exit", shell_integration.ASK_READER.rsplit(";", 1)[-1])
        with self.assertRaisesRegex(ShellIntegrationError, "gave no answer"):
            manager._reader(self.program("exit 0\n"))
        with self.assertRaisesRegex(ShellIntegrationError, "did not start"):
            manager._reader(str(self.root / "absent.exe"))
        # An answer that was written and cannot be read, as where another program holds the file,
        # is no answer.
        answering = self.program('printf %s x | base64 | tr -d \'\\n\' > "$AGENT_BIOS_CONNECTION_ANSWER"\n')
        self.assertEqual("x", manager._reader(answering))
        with patch.object(Path, "read_text", side_effect=PermissionError("held by another program")):
            with self.assertRaisesRegex(ShellIntegrationError, "gave no answer"):
                manager._reader(answering)
        with patch.object(shell_integration, "TIME_LIMIT", 1):
            with self.assertRaisesRegex(ShellIntegrationError, "did not answer within 1 seconds"):
                manager._reader(self.program("exec sleep 20\n"))

    def test_an_edition_that_gives_no_answer_or_takes_too_long_is_an_error(self):
        with self.assertRaisesRegex(ShellIntegrationError, r"gave no answer \(exit 3\): scripts are disabled"):
            self.manager._powershell(self.program("echo scripts are disabled >&2\nexit 3\n"), [], "x")
        with self.assertRaisesRegex(ShellIntegrationError, "did not start"):
            self.manager._powershell(str(self.root / "absent.exe"), [], "x")
        with patch.object(shell_integration, "TIME_LIMIT", 1):
            with self.assertRaisesRegex(ShellIntegrationError, "did not answer within 1 seconds"):
                self.manager._powershell(self.program("exec sleep 20\n"), [], "x")

    def test_only_a_session_that_reads_its_lines_through_the_connection_counts(self):
        for found, said in ((shell_integration.READER, "does not read its lines through the connection"),
                            ("", "reads its lines without PSReadLine, which the connection needs"),
                            (shell_integration.MARK.lower(), "does not read its lines through the connection")):
            with self.subTest(found=found):
                manager = self.connection()
                manager._reader = lambda program, found=found: found
                result = manager.apply("restore")
                self.assertFalse(result["enabled"])
                self.assertEqual(["failed", "failed"], [row["why"] for row in result["unconnected"]])
                self.assertIn(said, result["unconnected"][0]["detail"])
                self.assertFalse(any(path.exists() for path in self.profiles.values()))


class PowerShellInstallTests(PowerShellFixture, unittest.TestCase):
    """The installer on a windows-mode connection: default connect, the off record, reset and uninstall."""

    launcher_name = "agent-launch"

    def setUp(self):
        super().setUp()
        (self.state / "runtime/private-install.json").unlink()
        self.env.update(CLAUDE_CONFIG_DIR=str(self.home / ".claude"), CODEX_HOME=str(self.home / ".codex"),
                        AGENT_BIOS_INSTRUCTIONS_DIR=str(self.root / "instructions"), PYTHONDONTWRITEBYTECODE="1")
        (self.home / ".local/bin" / self.launcher_name).unlink()
        self.installer = InstructionsInstaller(SOURCE, self.env)
        self.installer._shell_manager = self.connection

    def test_install_connects_each_edition_and_reports_the_one_it_could_not(self):
        self.policies[POWERSHELL_5] = {}
        connection = self.installer.install("none")["shell_connection"]
        self.assertEqual({"shell": "PowerShell", "state": "connected", "startup_paths": [str(self.profiles[POWERSHELL_7])],
                          "unconnected": [{"shell": POWERSHELL_5, "why": "policy", "detail": "Undefined"}]}, connection)
        self.assertEqual(connection, self.installer.launcher_reachability()["shell_connection"])
        self.assertFalse(self.profiles[POWERSHELL_5].exists())
        # An update asks again, so an edition the person has since allowed is connected.
        self.policies[POWERSHELL_5] = {"CurrentUser": "RemoteSigned"}
        again = self.installer.install()["shell_connection"]
        self.assertEqual([], again["unconnected"])
        self.assertEqual(2, len(again["startup_paths"]))
        self.assertFalse(pending_status(self.state)["pending"])

    def test_install_where_no_edition_runs_scripts_writes_nothing_and_still_succeeds(self):
        self.policies = {POWERSHELL_5: {}, POWERSHELL_7: {"LocalMachine": "AllSigned"}}
        result = self.installer.install("none")
        self.assertTrue(result["stored"])
        self.assertEqual("not_connected", result["shell_connection"]["state"])
        self.assertEqual(["policy", "policy"], [row["why"] for row in result["shell_connection"]["unconnected"]])
        self.assertFalse((self.home / "Documents").exists())
        self.assertFalse(self.manager.receipt.exists())
        self.assertEqual([], self.started)

    def test_install_leaves_an_off_record_and_the_profiles_alone(self):
        self.installer.install("none")
        self.manager.apply("remove")
        self.started.clear()
        asked = []
        self.installer._shell_manager = lambda: self._counting(asked)
        self.assertEqual({"shell": "PowerShell", "state": "off", "startup_paths": [], "unconnected": []},
                         self.installer.install()["shell_connection"])
        self.assertEqual([], asked)
        self.assertEqual([], self.started)
        self.assertEqual(OFF, self.receipt())
        self.assertFalse((self.home / "Documents").exists())

    def _counting(self, asked):
        manager = self.connection()
        answer = manager._ask
        manager._ask = lambda program: (asked.append(program), answer(program))[1]
        return manager

    def test_uninstall_removes_the_blocks_through_the_receipt(self):
        kept = self.profiles[POWERSHELL_5]
        kept.parent.mkdir(parents=True)
        kept.write_bytes(b"# mine\r\n")
        self.installer.install("none")
        self.assertIn(START.rstrip(b"\n"), kept.read_bytes())
        self.installer._shell_manager = lambda: self._counting(self.started)
        self.started.clear()
        removed = self.installer.uninstall()["removed"]
        self.assertIn(str(kept), removed)
        self.assertEqual(b"# mine\r\n", kept.read_bytes())
        self.assertFalse(self.profiles[POWERSHELL_7].parent.exists())
        self.assertFalse(self.manager.receipt.exists())
        # Removal works from the receipt: no edition is asked or started.
        self.assertEqual([], self.started)

    def test_uninstall_removes_an_off_record(self):
        self.installer.install("none")
        self.manager.apply("remove")
        self.installer.uninstall()
        self.assertFalse(self.manager.receipt.exists())

    def test_reset_removes_the_blocks_the_record_and_the_folders_made_for_them(self):
        self.installer.install("none")
        preview = self.installer.reset()
        for path in self.profiles.values():
            self.assertIn(str(path), preview["restore_defaults"])
        self.installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
        self.assertFalse((self.home / "Documents").exists())
        self.assertFalse(self.manager.receipt.exists())
        self.assertFalse(pending_status(self.state)["pending"])


class ShellTUITests(ShellFixture, unittest.IsolatedAsyncioTestCase):
    async def test_real_mode_menu_restores_and_removes_connection(self):
        await self.drive_menu(False)

    async def test_dry_run_menu_does_not_restore(self):
        await self.drive_menu(True)

    async def drive_menu(self, preview):
        from textual.widgets import OptionList
        spec = importlib.util.spec_from_file_location("shell_test_launcher", SOURCE / "launch/agent-launch.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        with patch.dict(os.environ, self.env, clear=True):
            spec.loader.exec_module(module)
            config_path = self.home / ".config/agent-launch/profiles.toml"
            module.load_catalogs(config_path)
            config = module.load_config(config_path)
            app = module._build_app_class()(config, "claude", None, False, config_path, preview)
            async with app.run_test(size=(120, 42)) as pilot:
                async def choose_value(value):
                    for _ in range(150):
                        options = getattr(app.screen, "_options", [])
                        found = [i for i, option in enumerate(options) if option.value == value]
                        if found:
                            screen = app.screen
                            # A pushed Screen exposes _options before on_mount
                            # installs its default highlight. Wait for that real
                            # UI lifecycle before simulating the user's choice.
                            await pilot.pause()
                            if app.screen is not screen or not screen.is_mounted:
                                continue
                            choices = screen.query_one(OptionList)
                            choices.focus()
                            await pilot.pause()
                            choices.highlighted = found[0]
                            await pilot.press("enter")
                            await pilot.pause()
                            return
                        await asyncio.sleep(0.02)
                    self.fail(f"real launcher screen did not expose {value}")

                await choose_value(module.SHELL_CONNECTION_OPTION)
                await choose_value("restore")
                await choose_value("apply")
                await choose_value("back")
                self.assertEqual(not preview, self.manager.status()["enabled"])
                if not preview:
                    await choose_value("remove")
                    await choose_value("apply")
                    await choose_value("back")
                    self.assertFalse(self.manager.status()["enabled"])
                await choose_value("back")
                await pilot.press("q")
                await pilot.pause()
            self.assertEqual(self.original, self.manager.startup.read_bytes())
            self.assert_globals()


if __name__ == "__main__":
    unittest.main()
