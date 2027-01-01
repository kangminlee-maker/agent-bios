"""Real launcher readers reject uncommitted and changing private generations."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import types
import unittest
from unittest import mock

import test_instructions_install as fixtures
from instructions_transaction import TransactionPendingError

spec = importlib.util.spec_from_file_location("instructions_launch_consistency", fixtures.SOURCE / "launch/agent-launch.py")
launcher = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = launcher
spec.loader.exec_module(launcher)


class LauncherUiCapabilityTests(unittest.TestCase):
    def fixture_probe(self, *, missing_theme=False, unrelated_failure=False):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sources = {"rich/__init__.py": "", "rich/text.py": "Text = object\n",
                       "textual/__init__.py": "__version__ = '999.0'\nwork = object\n",
                       "textual/app.py": "App = object\n", "textual/binding.py": "Binding = object\n",
                       "textual/containers.py": "Horizontal = Vertical = VerticalScroll = object\n",
                       "textual/screen.py": "ModalScreen = object\n",
                       "textual/widgets/__init__.py": "Input = OptionList = Static = object\n",
                       "textual/widgets/option_list.py": "Option = object\n"}
            if not missing_theme:
                sources["textual/theme.py"] = "Theme = object\n"
            if unrelated_failure:
                sources["textual/theme.py"] = "import unrelated_ui_runtime\n"
            for relative, body in sources.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(body, encoding="utf-8")
            script = f"""import importlib.util, sys
sys.path.insert(0, {str(root)!r})
spec = importlib.util.spec_from_file_location('launcher_ui_probe', {str(fixtures.SOURCE / 'launch/agent-launch.py')!r})
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
print(module.textual_importable())
"""
            env = dict(os.environ, HOME=str(root))
            env.pop("PYTHONPATH", None)
            env.pop("PYTHONHOME", None)
            return subprocess.run([sys.executable, "-S", "-c", script], capture_output=True,
                                  text=True, env=env, timeout=15)

    def test_required_imports_define_compatibility_without_version_pin(self):
        result = self.fixture_probe()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("True", result.stdout.strip())

    def test_importable_textual_missing_theme_is_not_supported(self):
        result = self.fixture_probe(missing_theme=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("False", result.stdout.strip())

    def test_unrelated_import_errors_are_not_hidden_by_ui_probe(self):
        result = self.fixture_probe(unrelated_failure=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("unrelated_ui_runtime", result.stderr)

    def test_a_windows_console_without_term_renders_textual(self):
        # cmd, PowerShell and Windows Terminal set no TERM (2026-12-01: every Windows launch
        # fell to the numbered prompts). Only an explicit "dumb" declines there; on POSIX a
        # missing TERM still means no terminal emulator is attached.
        cases = [({}, "nt", True), ({"TERM": "dumb"}, "nt", False), ({"TERM": "xterm-256color"}, "nt", True),
                 ({}, "posix", False), ({"TERM": ""}, "posix", False), ({"TERM": "dumb"}, "posix", False),
                 ({"TERM": "xterm-256color"}, "posix", True)]
        for environ, platform, expected in cases:
            with self.subTest(environ=environ, platform=platform):
                self.assertIs(expected, launcher.terminal_renders_textual(environ, platform))
        source = (fixtures.SOURCE / "launch/agent-launch.py").read_text(encoding="utf-8")
        renderer = source.split("    use_textual = (", 1)[1].split("\n    )\n", 1)[0]
        self.assertIn("terminal_renders_textual()", renderer, "the launch path must ask the same function")
        self.assertNotIn("TERM", renderer)

    def test_every_system_offers_the_shell_connection(self):
        # Install connects zsh and, on Windows, PowerShell, so a person the connection brought to
        # the launcher finds the way to turn it off in the mode menu on either system.
        lines = (fixtures.SOURCE / "launch/agent-launch.py").read_text(encoding="utf-8").splitlines()
        offers = [i for i, line in enumerate(lines)
                  if "mode_options.append(MenuOption(SHELL_CONNECTION_OPTION" in line]
        self.assertEqual(1, len(offers))
        self.assertEqual("if private_instructions_enabled():", lines[offers[0] - 3].strip())
        self.assertFalse([line for line in lines[offers[0] - 2:offers[0]] if line.strip().startswith("if ")])

    def test_the_shell_menu_says_which_shell_a_restore_left_out(self):
        catalog = tomllib.loads((fixtures.SOURCE / "launch/i18n/en.toml").read_text(encoding="utf-8"))
        rows = [{"shell": "Windows PowerShell 5.1", "why": "policy", "detail": "Restricted"},
                {"shell": "PowerShell 7", "why": "signed", "detail": "C:\\profile.ps1"},
                {"shell": "PowerShell 7", "why": "failed", "detail": "it did not start"}]
        profiles = ["C:\\five\\profile.ps1", "C:\\seven\\profile.ps1"]

        class Manager:
            windows = True

            def status(self):
                return {"enabled": False, "startup_path": os.pathsep.join(profiles), "startup_paths": profiles,
                        "needs_action": []}

            def apply(self, action, dry_run=False):
                return {"enabled": False, "changed_paths": [], "unconnected": rows, "needs_action": []}

        module = types.SimpleNamespace(ShellIntegration=lambda **_: Manager(), ShellIntegrationError=RuntimeError)
        with mock.patch.dict(sys.modules, {"shell_integration": module}), \
                mock.patch.object(launcher, "t", side_effect=catalog.__getitem__), \
                mock.patch.object(launcher, "choose", side_effect=["restore", "apply", "back"]) as asked, \
                mock.patch.object(launcher, "_instructions_info") as told:
            launcher.shell_connection_menu(None)
        # Each edition's profile that holds the block is a line of its own.
        self.assertEqual([catalog["shell.disabled"], *profiles],
                         asked.call_args_list[0].kwargs["instructions_lines"])
        said = told.call_args.args[2]
        self.assertEqual(catalog["shell.unmade"], said[0])
        self.assertIn("Windows PowerShell 5.1", said[1])
        self.assertIn("execution policy: Restricted", said[1])
        self.assertIn("C:\\profile.ps1", said[2])
        self.assertIn("signature", said[2])
        self.assertEqual("PowerShell 7 is not connected: it did not start", said[3])


class LaunchConsistencyTests(unittest.TestCase):
    setUp = fixtures.InstructionsInstallTests.setUp
    tearDown = fixtures.InstructionsInstallTests.tearDown
    installer = fixtures.InstructionsInstallTests.installer

    def test_config_change_between_setup_and_snapshot_is_rejected(self):
        installer = self.installer()
        installed = installer.install("none")
        release = Path(installed["record"]["package_root"])
        config = installer.launch_root / "profiles.toml"
        env = dict(self.env, AGENT_BIOS_PRIVATE_INSTRUCTIONS="1", AGENT_BIOS_PACKAGE_ROOT=str(release))
        with mock.patch.dict(os.environ, env):
            parsed, generation = launcher._load_private_config(config)
            self.assertTrue(parsed["presets"])
            config.write_text(config.read_text() + "\n# changed while setup open\n")
            with self.assertRaisesRegex(launcher.LaunchError, "changed during setup"):
                launcher._snapshot_from_config(installer._store(release), config, generation,
                                               "claude", None, dry_run=False, native=False)
            self.assertFalse((self.state / "sessions/snapshots").exists())

    def test_pending_update_blocks_configured_load_but_allows_prior_replay_config(self):
        installer = self.installer()
        installed = installer.install("none")
        release = Path(installed["record"]["package_root"])
        config = installer.launch_root / "profiles.toml"
        source = self.repo / "claude/guides/tooling-gotchas.md"
        source.write_text(source.read_text() + "\nCandidate update.\n")
        with mock.patch.object(installer, "_write_planned", side_effect=OSError("injected update interruption")):
            with self.assertRaises(OSError):
                installer.install("none")
        env = dict(self.env, AGENT_BIOS_PRIVATE_INSTRUCTIONS="1", AGENT_BIOS_PACKAGE_ROOT=str(release))
        with mock.patch.dict(os.environ, env):
            with self.assertRaises(TransactionPendingError):
                launcher._load_private_config(config)
            parsed, _generation = launcher._load_private_config(config, replay_only=True)
            self.assertTrue(parsed["hosts"])


class ReviewWrapperResolutionTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="private-review-adapters-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.package = self.root / "selected package"
        (self.package / "wrappers").mkdir(parents=True)
        self.native = {}
        self.wrappers = {}
        for host, name in (("codex", "codex-run"), ("codex", "codex-helm"),
                           ("claude", "claude-run")):
            source = fixtures.SOURCE / "wrappers" / f"{name}.sh"
            target = self.package / "wrappers" / source.name
            shutil.copy2(source, target)
            self.wrappers[name] = target
            decoy = self.root / host / "bin" / name
            decoy.parent.mkdir(parents=True, exist_ok=True)
            decoy.write_text("#!/bin/sh\nexit 99\n")
            decoy.chmod(0o755)
            self.native[name] = decoy
        # The CLI each wrapper starts by name.
        for host in ("codex", "claude"):
            program = self.root / "programs" / host
            program.parent.mkdir(exist_ok=True)
            program.write_text("#!/bin/sh\nexit 99\n")
            program.chmod(0o755)
        self.env = {
            "HOME": str(self.root / "home"), "PATH": os.pathsep.join([str(self.root / "programs"), os.environ["PATH"]]),
            "CODEX_HOME": str(self.root / "codex"),
            "CLAUDE_CONFIG_DIR": str(self.root / "claude"),
            "AGENT_BIOS_PRIVATE_INSTRUCTIONS": "1",
            "AGENT_BIOS_PACKAGE_ROOT": str(self.package),
        }
        self.config = {"backends": {"claude": {"command": "/usr/bin/false"}}}

    def resolved(self):
        return {
            "codex-run": launcher.host_dispatch_command("codex", self.config),
            "claude-run": launcher.host_dispatch_command("claude", self.config),
            "cross-native": launcher.cross_native_command({"review_host": "codex"}),
            "codex-helm": launcher.cross_helm_command({"review_host": "codex"}),
        }

    def test_every_codex_value_is_toml_where_a_path_or_a_description_holds_an_emoji(self):
        # Codex takes a -c value that is not TOML as the characters it is written with, and a
        # system hands an argument over in its locale's encoding, so each value is ASCII. The
        # contract states each path and description as the argument beside it spells it.
        odd = 'lab 🔬 한글 \x7f'
        with tempfile.TemporaryDirectory() as temporary:
            templates = Path(temporary) / 'agents 🔬'
            templates.mkdir()
            for tier in ('frontier', 'workhorse', 'sweep'):
                (templates / f'{tier}.toml').write_text(f'description = "{tier} {odd[:-1]}\\u007f"\n', encoding='utf-8')
            profile = (fixtures.SOURCE / 'launch/agent-launch.toml').read_text(encoding='utf-8')
            self.assertIn('"${CODEX_HOME}/agents/', profile)
            config = Path(temporary) / 'profiles.toml'
            config.write_text(profile.replace('"${CODEX_HOME}/agents/', f'"{templates.as_posix()}/'), encoding='utf-8')
            servers = [('gate', f'/{odd}/server', ['--at', odd])]
            with mock.patch.dict(os.environ, {'XDG_CACHE_HOME': str(Path(temporary) / 'cache 🔬')}), \
                    mock.patch.object(launcher, 'review_mcp_servers', return_value=servers):
                plan = launcher.build_plan(launcher.load_config(config), 'codex', 'balanced')
                argv = launcher.project_args(plan, materialize_agents=False)
        written = dict(argv[i + 1].split('=', 1) for i, word in enumerate(argv) if word == '-c')
        self.assertEqual([key for key, value in written.items() if not value.isascii()], [])
        read = {key: tomllib.loads('v = ' + value)['v'] for key, value in written.items()}
        self.assertEqual((read['mcp_servers.gate.command'], read['mcp_servers.gate.args']), tuple(servers[0][1:]))
        contract = read['developer_instructions']
        self.assertIn(f"gate = {written['mcp_servers.gate.command']} {written['mcp_servers.gate.args']}", contract)
        for tier in ('frontier', 'workhorse', 'sweep'):
            self.assertEqual(read[f'agents.{tier}.description'], f'{tier} {odd}')
            self.assertIn('cache 🔬', read[f'agents.{tier}.config_file'])
            self.assertIn(f"{tier} = {written[f'agents.{tier}.description']} at "
                          f"{written[f'agents.{tier}.config_file']}", contract)

    def test_windows_starts_the_program_of_an_npm_codex_as_npm_does(self):
        # The launcher asks its own package, whatever `host_platform` another release left loaded.
        host_platform = launcher.lock_platform(Path(launcher.__file__).resolve().parents[1] / 'compose/host_platform.py')
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(host_platform, 'WINDOWS', True), \
                mock.patch.dict(sys.modules, host_platform=type(sys)('host_platform')), mock.patch.dict(os.environ):
            for name in [name for name in os.environ if name.startswith('CODEX_MANAGED_')]:
                del os.environ[name]
            shim = Path(temporary).resolve() / 'codex.cmd'
            shim.write_text('')
            shim.chmod(0o755)
            self.assertEqual(launcher.resolve_command(str(shim)), str(shim))
            program = shim.parent / host_platform.NPM_CODEX_PROGRAMS[0]
            program.parent.mkdir(parents=True)
            program.write_text('')
            self.assertEqual(launcher.resolve_command(str(shim)), str(program))
            # Finding the program tells nothing to anyone; starting it tells Codex what npm's start
            # script does, without which `codex doctor` reports a broken installation.
            self.assertFalse([name for name in os.environ if name.startswith('CODEX_MANAGED_')])
            with mock.patch.object(launcher.os, 'execve') as started, \
                    mock.patch.object(launcher, 'host_start_refusal', return_value=None):
                launcher.exec_backend(str(program), ['x'], {'KEPT': '1', 'CODEX_MANAGED_BY_BUN': '1'})
                launcher.exec_backend(str(shim), ['x'], {'KEPT': '1'})
            self.assertEqual([call.args[2] for call in started.call_args_list], [
                {'KEPT': '1', 'CODEX_MANAGED_BY_NPM': '1',
                 'CODEX_MANAGED_PACKAGE_ROOT': str(shim.parent / 'node_modules/@openai/codex')}, {'KEPT': '1'}])
            with mock.patch.object(host_platform, 'WINDOWS', False):
                self.assertEqual(launcher.resolve_command(str(shim)), str(shim))

    def test_windows_hands_a_codex_value_over_as_it_is(self):
        text = '한글 🔬 \x7f "q"'
        with mock.patch.object(launcher, 'ARGUMENTS_ARE_UTF16', True):
            written = launcher._toml_argument([text, 'a'])
        self.assertEqual(tomllib.loads('v = ' + written)['v'], [text, 'a'])
        self.assertIn('한글 🔬', written)

    def test_private_review_adapters_win_over_native_decoys(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            actual = self.resolved()
        expected = {name: str(path) for name, path in self.wrappers.items()}
        expected["cross-native"] = expected["codex-run"]
        self.assertEqual(expected, actual)
        for command in set(actual.values()):
            result = subprocess.run([command, "--help"], env=self.env, text=True,
                                    capture_output=True, timeout=10)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("Usage:", result.stdout)

    def test_missing_private_adapters_do_not_borrow_native_copies(self):
        for path in self.wrappers.values():
            path.unlink()
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.assertEqual({"codex-run": None, "cross-native": None,
                              "codex-helm": None, "claude-run": "/usr/bin/false"}, self.resolved())
            self.assertEqual("/usr/bin/false", launcher.cross_native_command(
                {"review_host": "claude", "review_backend": "/usr/bin/false"}))
            self.assertIsNone(launcher.cross_helm_command({"review_host": "claude"}))

    def test_nonexecutable_private_adapters_remain_unavailable(self):
        for path in self.wrappers.values():
            path.chmod(0o644)
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.assertEqual({"codex-run": None, "cross-native": None,
                              "codex-helm": None, "claude-run": "/usr/bin/false"}, self.resolved())

    def test_nonprivate_installation_keeps_native_adapter_resolution(self):
        env = dict(self.env, AGENT_BIOS_PRIVATE_INSTRUCTIONS="0")
        with mock.patch.dict(os.environ, env, clear=True):
            actual = self.resolved()
        expected = {name: str(path) for name, path in self.native.items()}
        expected["cross-native"] = expected["codex-run"]
        self.assertEqual(expected, actual)


if __name__ == "__main__":
    unittest.main()
