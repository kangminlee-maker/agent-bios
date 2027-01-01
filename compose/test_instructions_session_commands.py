"""What a session is told to type: the words a shell reads back, and the program they name."""
import contextlib
import dataclasses
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("launcher_session_commands", ROOT / "launch/agent-launch.py")
launcher = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = launcher
spec.loader.exec_module(launcher)
SHIPPED = ROOT / "launch/agent-launch.toml"


class WindowsWordsTests(unittest.TestCase):
    """The line both shells of a Windows session read alike. packages/windows/session-command-check.py
    types such lines into the real shells there."""

    def words(self, *parts):
        return launcher._windows_words(list(parts))

    def test_plain_paths_need_no_quotes_and_hold_no_backslash(self):
        self.assertEqual(self.words(r"C:\Users\민\python.exe", r"C:\a\agent-launch.py", "--review", r"D:\x y"),
                         "C:/Users/민/python.exe C:/a/agent-launch.py --review D:/'x y'")

    def test_a_program_is_never_a_quoted_first_word(self):
        # PowerShell takes one for text, and the `&` that makes it a command is an error in Bash.
        self.assertEqual(self.words(r"C:\Users\My Name\python.exe", "-x"), "C:/'Users/My Name/python.exe' -x")
        self.assertEqual(self.words("\\\\server\\my share\\python.exe"), "//'server/my share/python.exe'")

    def test_what_either_shell_would_read_is_quoted(self):
        for name in ("a&b", "a$b", "a(b)", "a,b", "a;b", "O'Brien", "O'Brien & Co/a$b", "O’Brien", "it's ’ both", "100%"):
            line = self.words("C:\\" + name)
            self.assertRegex(line, "^C:/['\"]")
            self.assertEqual(shlex.split(line), ["C:/" + name])
        self.assertEqual(self.words("x", "team's-model"), "x \"team's-model\"")
        self.assertEqual(self.words("\\\\?\\C:\\My Name\\a.exe", "\\\\?\\UNC\\srv\\d\\a"), "C:/'My Name/a.exe' //srv/d/a")
        for word in ("claude-opus[1m]", "@x", "#x", "~x", "-a.b", "a%b", "a b"):
            self.assertEqual(self.words("x", word), f"x '{word}'")


class RegisteredToolTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.config = launcher.load_config(SHIPPED)
        method = launcher.load_review_methods(self.config)["codex-exec"]
        binding = launcher.parse_review_binding({"provider": "openai", "tier": "frontier"}, self.config, "test")
        mechanism = launcher.derive_review_mechanism(method, binding, self.config)
        self.render = lambda template, command: launcher.render_review_method(
            dataclasses.replace(method, instructions=template),
            dataclasses.replace(mechanism, adapter=launcher.PANEL_ADAPTER, command=command))

    def tool(self, relative):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\nprintf '%s' \"$0\"\n")
        path.chmod(0o755)
        return str(path)

    def ran(self, row, **env):
        """What the shell started for the command of `row`, which stands between two marks."""
        line = row.split("<<", 1)[1].split(">>", 1)[0]
        result = subprocess.run(["/bin/sh", "-c", line], capture_output=True, text=True, cwd=self.root,
                                env={"PATH": os.environ["PATH"], **env})
        return result.stdout or (result.returncode, result.stderr)

    def test_the_shell_starts_the_registered_tool_whatever_its_path_holds(self):
        self.tool("tools/proof")
        for relative in ("tools$EDITION/proof", "my tools/proof", "tools it's/proof", "tools;x/proof", "t{x}/proof"):
            tool = self.tool(relative)
            for template in ("<< {command} >>", "<< {command} x >>", "<< ({command}) >>", "<< {command}; >>"):
                with self.subTest(tool=relative, template=template):
                    self.assertEqual(self.ran(self.render(template, tool)), tool)

    def test_a_slot_inside_other_text_holds_the_command_as_the_profile_spells_it(self):
        for template in ('send {{"tool": "{command}"}}', 'send {{"tool": "{command}" }}', "send '{command}' on",
                         'run "{command}"; then', 'run "{command}/run" now', "run {command}/run", "run {command}.sh",
                         'bash -c "\\"{command}\\" x"', """sh -c 'exec "{command}" x'"""):
            for command in ("/my tools/proof", "/a$b/proof", "~/proof"):
                self.assertIn(template.format(command=command), self.render(template, command))

    def test_the_tool_is_the_file_the_launch_found_behind_a_linked_folder(self):
        tool = self.tool("real/tools/proof")
        (self.root / "real/inner").mkdir()
        (self.root / "link").symlink_to(self.root / "real/inner")
        spelled = str(self.root / "link") + "/../tools/proof"
        self.assertTrue(os.path.samefile(launcher.resolve_command(spelled), tool))
        self.assertTrue(os.path.samefile(self.ran(self.render("<< {command} >>", spelled)), tool))

    def test_a_home_path_is_the_one_the_method_was_resolved_by(self):
        tool = self.tool("tools/proof")
        with mock.patch.dict(os.environ, {"HOME": str(self.root)}):
            self.assertEqual(self.ran(self.render("<< {command} >>", "~/tools/proof"), HOME="/nowhere"), tool)

    def test_a_relative_tool_is_the_one_found_at_the_launch_and_a_name_stays_a_name(self):
        tool = self.tool("tools/proof")
        with contextlib.chdir(self.root):
            row = self.render("<< {command} >>", "./tools/proof")
        self.assertIn(f"<< {shlex.quote(tool)} >>", row)
        self.assertIn("<< proof >>", self.render("<< {command} >>", "proof"))


class ReviewerReachTests(unittest.TestCase):
    """A reviewer a wrapper starts is there where the wrapper and the CLI it calls are."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.wrapper = self.root / "bin/codex-run"
        (self.root / "path").mkdir()
        self.program(self.wrapper)
        patched = mock.patch.dict(os.environ, {"CODEX_HOME": str(self.root), "PATH": str(self.root / "path"),
                                               "AGENT_BIOS_PRIVATE_INSTRUCTIONS": "0"})
        patched.start()
        self.addCleanup(patched.stop)
        self.config = launcher.load_config(SHIPPED)

    def program(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n")
        path.chmod(0o755)

    def note(self, provider, main="anthropic", method=None):
        return next(option.description for option in launcher.review_provider_options(self.config, main, method)
                    if option.value == provider)

    def test_a_backend_that_is_not_on_path_keeps_the_reviewer_of_its_host(self):
        self.program(self.root / "opt/codex")
        self.config["backends"]["codex"]["command"] = str(self.root / "opt/codex")
        plan = {"review_host": "codex", "review_backend": str(self.root / "opt/codex")}
        self.assertEqual(launcher.cross_native_command(plan), str(self.wrapper))
        self.assertEqual(launcher.host_dispatch_command("codex", self.config), str(self.wrapper))

    def test_the_picker_says_what_an_unreachable_reviewer_leads_to(self):
        self.assertIn("falls back to this session's main", self.note("openai"))
        self.assertIn("the launch would stop", self.note("openai", main="openai"))
        added = dataclasses.replace(launcher.load_review_methods(self.config)["codex-exec"], capability=None)
        self.assertIn("this reviewer is dropped", self.note("openai", method=added))

    def test_the_wrapper_alone_starts_no_reviewer(self):
        plan = {"review_host": "codex", "review_backend": "codex"}
        self.assertIsNone(launcher.cross_native_command(plan))
        self.assertIsNone(launcher.host_dispatch_command("codex", self.config))
        self.assertIn("No command on this machine starts a reviewer on codex", self.note("openai"))
        self.assertNotIn("Review runs on codex", self.note("openai"))
        self.program(self.root / "path/codex")
        self.assertEqual(launcher.cross_native_command(plan), str(self.wrapper))
        self.assertIn("Review runs on codex", self.note("openai"))
        self.wrapper.unlink()
        self.assertIn("No command on this machine starts a reviewer on codex", self.note("openai"))


class RelativeBackendTests(unittest.TestCase):
    def load(self, command):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary).resolve() / "profiles.toml"
            text = SHIPPED.read_text(encoding="utf-8")
            self.assertEqual(text.count('command = "claude"'), 1)
            profile.write_text(text.replace('command = "claude"', f"command = {json.dumps(command)}"), encoding="utf-8")
            (profile.parent / "bin").mkdir()
            (profile.parent / "bin/claude").write_text("")
            with contextlib.chdir(profile.parent):
                try:
                    return launcher.load_config(profile)["backends"]["claude"]["command"], str(profile.parent)
                except launcher.LaunchError as exc:
                    return str(exc), str(profile.parent)

    def test_a_relative_backend_command_is_refused_with_the_path_to_write(self):
        for command in ("./bin/claude", "bin/claude"):
            said, folder = self.load(command)
            self.assertIn("[backends.claude].command", said)
            self.assertIn(command, said)
            self.assertIn(f"{folder}/bin/claude", said)
        said, folder = self.load("../elsewhere/claude")
        self.assertIn("absolute path", said)
        self.assertNotIn("From this folder", said)

    def test_a_name_an_absolute_path_and_a_home_path_stay(self):
        for command in ("claude", "/opt/x/claude", "~/bin/claude"):
            self.assertEqual(self.load(command)[0], command)


class PrintedJsonTests(unittest.TestCase):
    def test_a_printed_command_keeps_its_text_in_any_output_encoding(self):
        argv = ["codex", "한국어 — 🔬"]
        for encoding in ("utf-8", "cp1252", "cp949", "ascii"):
            raw = io.BytesIO()
            stream = io.TextIOWrapper(raw, encoding=encoding, errors="replace")
            launcher.print_json(argv, stream)
            stream.flush()
            self.assertEqual(json.loads(raw.getvalue().decode(encoding)), argv, encoding)
            self.assertEqual("한국어" in raw.getvalue().decode(encoding), encoding == "utf-8")


if __name__ == "__main__":
    unittest.main()
