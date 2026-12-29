"""App defaults for Claude: the files sessions started without the launcher read, their record and their removal."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import instructions_app
from instructions_app import AppDefaults
from instructions_install import InstallError, InstructionsInstaller
from instructions_setup import format_setup_result
from instructions_setup_i18n import translate
from instructions_session import TIER_PLUGIN, _tier_plugin
from instructions_store import InstructionsStore
from instructions_transaction import confirmed_release

SOURCE = Path(__file__).resolve().parents[1]
ITEMS = ("rules/agent-bios.md", "agents/frontier.md", "agents/workhorse.md", "agents/sweep.md")
SWEEP_BINDING = '[hosts.claude.tiers.sweep]\nmodel = "claude-haiku-5-5"'
REFUSED_LINE = ("App defaults for {host} were not updated: {reason}. Once that is settled, "
                "run the command {command}.")


def tree(root: Path) -> dict:
    """Every entry under `root`: a file's bytes, a link's target, None for a folder."""
    if not root.exists():
        return {}
    return {path.relative_to(root).as_posix(): os.readlink(path) if path.is_symlink()
            else None if path.is_dir() else path.read_bytes() for path in [root, *root.rglob("*")]}


class AppDefaultsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="agent-bios-app-defaults-")
        self.root = Path(self.temporary.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.state = self.root / "state"
        self.user = self.root / "instructions"
        self.claude = self.root / "claude-config"
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("AGENT_BIOS_", "AGENT_LAUNCH_", "GIT_"))}
        self.env.update(HOME=str(self.home), ZDOTDIR=str(self.home), SHELL="/bin/sh",
                        CLAUDE_CONFIG_DIR=str(self.claude), CODEX_HOME=str(self.home / ".codex"),
                        AGENT_BIOS_STATE_DIR=str(self.state), AGENT_BIOS_INSTRUCTIONS_DIR=str(self.user),
                        AGENT_BIOS_UPDATE_CHECK="0", AGENT_LAUNCH_LANG="en", PYTHONDONTWRITEBYTECODE="1")
        # A selection change reads the process environment, so it is the fixture's.
        environment = patch.dict(os.environ, self.env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.installer = InstructionsInstaller(SOURCE, self.env)
        self.first_install = self.installer.install("builder-base")
        self.profiles = self.home / ".config/agent-launch/profiles.toml"
        self.defaults = AppDefaults(SOURCE, self.env)
        self.record = self.state / "runtime/app-defaults.json"

    def tearDown(self):
        self.temporary.cleanup()

    def use(self, preset=None, **options):
        return self.defaults.use(preset, **options)["hosts"]["claude"]

    def off(self, **options):
        return self.defaults.off(**options)["hosts"]["claude"]

    def state_of(self):
        return self.defaults.status()["hosts"]["claude"]

    def apply(self, payload):
        store = InstructionsStore(confirmed_release(self.state), self.state, self.user)
        plan = store.plan(payload)
        store.apply(plan["plan_id"], expected_revision=plan["expected_revision"])

    def add_personal(self, text):
        """A selection change that app defaults have not followed yet."""
        with patch.object(AppDefaults, "refresh", return_value={"hosts": {}}):
            self.apply({"operation": "create", "item": {"title": "App defaults fixture", "body": text,
                        "surface": "always", "tier": "env-personal", "domains": ["personal"], "kind": "rule"}})

    def assert_refused(self, result, path):
        self.assertEqual("refused", result["state"], result)
        self.assertIn(str(path), result["reason"])

    def assert_nothing_written(self, before, preset=None, path=None):
        state = tree(self.state / "sessions")
        self.assert_refused(self.use(preset), path)
        self.assertEqual(before, tree(self.claude))
        self.assertFalse(self.record.exists())
        self.assertEqual(state, tree(self.state / "sessions"))

    def test_use_then_off_leaves_the_configuration_folder_as_it_was(self):
        for case in ("no folder", "empty folder", "the person's files"):
            with self.subTest(case=case):
                if case != "no folder":
                    self.claude.mkdir(exist_ok=True)
                if case == "the person's files":
                    for name in ("rules/mine.md", "agents/mine.md", "CLAUDE.md"):
                        target = self.claude / name
                        target.parent.mkdir(exist_ok=True)
                        target.write_bytes(b"the person's own " + name.encode())
                before = tree(self.claude)
                used = self.use()
                self.assertEqual("on", used["state"], used)
                self.assertEqual("balanced", used["preset"])
                for name in ITEMS:
                    self.assertTrue((self.claude / name).is_file(), name)
                self.assertEqual("off", self.off()["state"])
                self.assertEqual(before, tree(self.claude))
                self.assertEqual(case != "no folder", self.claude.exists())
                self.assertFalse(self.record.exists())

    def test_the_text_is_the_selection_followed_by_the_spawn_sentence(self):
        self.add_personal("UNIQUE-APP-DEFAULTS-CONTENT")
        used = self.use()
        text = (self.claude / "rules/agent-bios.md").read_text(encoding="utf-8")
        self.assertIn("UNIQUE-APP-DEFAULTS-CONTENT", text)
        self.assertTrue(text.endswith("\n\nSpawn child tiers as the agent types frontier, workhorse, sweep.\n"), text[-200:])
        snapshot = self.state / "sessions/snapshots" / used["content_ref"]
        named = text.split("Instructions management: invoke $agent-bios using ")[1].split("SKILL.md")[0]
        self.assertEqual(snapshot / "bootstrap", Path(named))
        self.assertTrue((snapshot / "bootstrap/SKILL.md").is_file())

    def test_a_file_the_record_does_not_own_is_refused(self):
        for name in ITEMS:
            with self.subTest(name=name):
                target = self.claude / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"the person's own\n")
                self.assert_nothing_written(tree(self.claude), path=target)
                target.unlink()

    def test_a_link_on_the_way_is_refused(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        for link, directory in ((self.claude, True), (self.claude / "rules", True),
                                (self.claude / "agents", True), (self.claude / "agents/sweep.md", False)):
            with self.subTest(link=link):
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(elsewhere if directory else elsewhere / "missing", target_is_directory=directory)
                before = tree(self.claude.parent / self.claude.name)
                self.assert_nothing_written(before, path=link)
                self.assertEqual({".": None}, tree(elsewhere))
                link.unlink()

    def test_a_preset_without_child_tiers_is_refused(self):
        for preset in ("solo", "vanilla", "no-such-preset"):
            with self.subTest(preset=preset):
                result = self.use(preset)
                self.assertIn(preset, result["reason"])
                self.assert_nothing_written({}, preset, path=self.profiles)

    def test_an_empty_selection_is_refused(self):
        self.apply({"operation": "select", "selection": [], "selection_mode": "none"})
        self.assert_nothing_written({}, path=self.claude / "rules/agent-bios.md")

    def test_a_state_without_a_confirmed_release_is_refused(self):
        state = self.root / "no-install"
        result = AppDefaults(SOURCE, {**self.env, "AGENT_BIOS_STATE_DIR": str(state)}).use()
        self.assert_refused(result["hosts"]["claude"], state)
        self.assertFalse(state.exists())
        self.assertFalse(self.claude.exists())

    def test_an_edited_item_survives_off_and_is_named(self):
        self.use()
        edited = self.claude / "agents/workhorse.md"
        edited.write_bytes(edited.read_bytes() + b"my note\n")
        kept = edited.read_bytes()
        result = self.off()
        self.assertEqual([str(edited)], result["kept"])
        self.assertEqual(kept, edited.read_bytes())
        self.assertEqual({".", "agents", "agents/workhorse.md"}, set(tree(self.claude)))
        self.assertFalse(self.record.exists())
        self.assertEqual("off", self.state_of()["state"])
        self.assertEqual({"state": "off"}, self.off())

    def test_dry_runs_change_no_byte(self):
        before = tree(self.root)
        planned = self.use(dry_run=True)
        self.assertEqual([str(self.claude / name) for name in ITEMS], planned["write"])
        self.assertEqual(before, tree(self.root))
        self.use()
        before = tree(self.root)
        self.assertEqual("on", self.use(dry_run=True)["state"])
        planned = self.off(dry_run=True)
        for name in (*ITEMS, "rules", "agents", ""):
            self.assertIn(str(self.claude / name), planned["remove"])
        self.assertEqual(before, tree(self.root))

    def test_status_names_off_on_behind_and_changed(self):
        self.profiles.with_name("presets.local.toml").write_text(
            '[presets.mine]\nlabel = "Mine"\ndescription = "d"\nmode = "builder"\nmain_tier = "helm"\n'
            'review_setup = "none"\ndelegation = true\ncodex_execution_policy = "standard"\n'
            'claude_permission_mode = "standard"\n', encoding="utf-8")
        self.assertEqual({"state": "off"}, self.state_of())
        used = self.use("mine")
        self.assertEqual("on", used["state"], used)
        on = self.state_of()
        self.assertEqual(("on", "mine", used["content_ref"], used["write"]),
                         (on["state"], on["preset"], on["content_ref"], on["items"]))

        self.add_personal("a later rule")
        self.assertEqual("behind", self.state_of()["state"])
        self.use("mine")
        self.assertEqual("on", self.state_of()["state"])

        shipped = self.profiles.read_text(encoding="utf-8")
        self.assertIn(SWEEP_BINDING, shipped)
        self.profiles.write_text(shipped.replace(
            SWEEP_BINDING, '[hosts.claude.tiers.sweep]\nmodel = "claude-sonnet-5-6"'), encoding="utf-8")
        self.assertEqual("behind", self.state_of()["state"])
        self.use("mine")
        self.assertEqual("on", self.state_of()["state"])

        sweep = self.claude / "agents/sweep.md"
        sweep.write_bytes(b"mine now\n")
        changed = self.state_of()
        self.assertEqual(("changed", [str(sweep)]), (changed["state"], changed["changed"]))

    def test_use_again_replaces_unchanged_items_and_refuses_an_edited_one(self):
        self.use()
        self.add_personal("SECOND-RENDERING")
        text = self.claude / "rules/agent-bios.md"
        self.assertNotIn(b"SECOND-RENDERING", text.read_bytes())
        self.assertEqual("on", self.use()["state"])
        self.assertIn(b"SECOND-RENDERING", text.read_bytes())

        self.add_personal("THIRD-RENDERING")
        edited = self.claude / "agents/frontier.md"
        edited.write_bytes(b"edited by the person\n")
        before, record = tree(self.claude), self.record.read_bytes()
        self.assert_refused(self.use(), edited)
        self.assertEqual(before, tree(self.claude))
        self.assertEqual(record, self.record.read_bytes())
        edited.unlink()
        self.assertEqual("on", self.use()["state"])

    def test_a_failed_write_leaves_the_host_as_it_was(self):
        write = instructions_app._write_bytes
        for existing in (False, True):
            with self.subTest(on=existing):
                if existing:
                    self.use()
                    self.add_personal("never published to the folder")
                before = tree(self.claude)
                record = self.record.read_bytes() if existing else None
                failed = []

                def failing(path, data):
                    if path.name == "workhorse.md" and not failed:
                        failed.append(path)
                        raise OSError(f"no space left: {path}")
                    write(path, data)

                with patch.object(instructions_app, "_write_bytes", failing):
                    self.assert_refused(self.use(), self.claude / "agents/workhorse.md")
                self.assertEqual(before, tree(self.claude))
                self.assertEqual(record, self.record.read_bytes() if self.record.exists() else None)

    def test_a_moved_configuration_folder_takes_the_items_with_it(self):
        self.use()
        moved = self.root / "moved-config"
        self.defaults = AppDefaults(SOURCE, {**self.env, "CLAUDE_CONFIG_DIR": str(moved)})
        self.assertEqual("on", self.use()["state"])
        self.assertEqual(sorted(str(moved / name) for name in ITEMS), sorted(self.state_of()["items"]))
        self.assertFalse(self.claude.exists())
        self.off()
        self.assertFalse(moved.exists())

    def test_a_refresh_and_status_keep_to_the_folder_the_items_are_in(self):
        self.use()
        before = tree(self.claude)
        another = self.root / "another-config"
        elsewhere = AppDefaults(SOURCE, {**self.env, "CLAUDE_CONFIG_DIR": str(another)})
        self.assertEqual("on", elsewhere.status()["hosts"]["claude"]["state"])
        self.assertEqual("on", elsewhere.refresh()["hosts"]["claude"]["state"])
        self.assertEqual(before, tree(self.claude))
        self.assertFalse(another.exists())

    def test_a_folder_that_takes_no_write_leaves_the_host_as_it_was(self):
        self.use()
        self.add_personal("never published to the folder")
        before, record = tree(self.claude), self.record.read_bytes()
        write = instructions_app._write_bytes

        def refusing(path, data):
            if path.is_relative_to(self.claude):
                raise PermissionError(f"read-only: {path}")
            write(path, data)

        with patch.object(instructions_app, "_write_bytes", refusing):
            self.assert_refused(self.use(), self.claude / "rules/agent-bios.md")
        self.assertEqual((before, record), (tree(self.claude), self.record.read_bytes()))
        self.assertEqual("behind", self.state_of()["state"])

    def test_a_captured_lesson_reaches_the_text_and_only_while_on(self):
        store = InstructionsStore(confirmed_release(self.state), self.state, self.user)

        def capture(index, lesson):
            return store.capture_learning("claude", {
                "schema_version": 1, "learning_id": f"{index:08d}-1111-4111-8111-111111111111",
                "lesson": lesson, "domain": "unclassified", "created": "2026-09-13T00:00:00Z",
                "supporting_sessions": ["claude:abcd1234"]})

        self.assertNotIn("app_defaults", capture(1, "LESSON-WHILE-OFF"))
        self.assertFalse(self.claude.exists())
        self.use()
        captured = capture(2, "LESSON-WHILE-ON")
        self.assertEqual("on", captured["app_defaults"]["hosts"]["claude"]["state"], captured)
        self.assertIn(b"LESSON-WHILE-ON", (self.claude / "rules/agent-bios.md").read_bytes())
        self.assertEqual("on", self.state_of()["state"])

    def test_the_record_has_exactly_its_shape(self):
        used = self.use()
        record = json.loads(self.record.read_bytes())
        self.assertEqual({
            "schema_version": 1, "preset": "balanced",
            "hosts": {"claude": {
                "folder": str(self.claude), "content_ref": used["content_ref"],
                "created_dirs": sorted(str(self.claude / name) for name in ("", "agents", "rules")),
                "items": [{"path": str(self.claude / name),
                           "sha256": hashlib.sha256((self.claude / name).read_bytes()).hexdigest()}
                          for name in ITEMS]}}}, record)

    def test_the_tier_files_are_a_launchs_without_its_instruction_text(self):
        self.use()
        launcher = instructions_app._launcher_module(confirmed_release(self.state))
        plan = launcher.build_plan(launcher.load_config(self.profiles), "claude", "balanced")
        plan["instructions_instruction_text"] = "TEXT A LAUNCH ADDS"
        files, names = _tier_plugin(launcher.claude_agents(plan))
        for name in names:
            launched = files[f"{TIER_PLUGIN}/agents/{name}.md"]
            self.assertIn("\n\nTEXT A LAUNCH ADDS", launched)
            self.assertEqual(launched.replace("\n\nTEXT A LAUNCH ADDS", "").encode("utf-8"),
                             (self.claude / f"agents/{name}.md").read_bytes())

    def test_the_command_reports_each_operation_and_exits_2_on_a_refusal(self):
        def command(*arguments):
            done = subprocess.run([sys.executable, str(SOURCE / "compose/instructions_app.py"), "--repo", str(SOURCE),
                                   "defaults", *arguments], env=self.env, cwd=self.home,
                                  text=True, capture_output=True, timeout=60)
            return done.returncode, json.loads(done.stdout)["hosts"]["claude"], done.stderr

        self.assertEqual((0, {"state": "off"}), command("off")[:2])
        code, result, _ = command("use", "solo", "--host", "claude")
        self.assertEqual((2, "refused"), (code, result["state"]))
        self.assertEqual("off", command("status", "--json")[1]["state"])
        self.assertEqual((0, "off"), (command("use", "--dry-run")[0], command("status")[1]["state"]))
        code, result, error = command("use", "balanced")
        self.assertEqual((0, "on"), (code, result["state"]), error)
        self.assertEqual("on", command("status")[1]["state"])
        self.assertEqual("off", command("off")[1]["state"])
        self.assertFalse(self.claude.exists())

    def release_with_another_sweep_model(self):
        """A copy of this package whose shipped SWEEP binding differs, to update to."""
        package = self.root / "next-release"
        listed = json.loads((SOURCE / "package.json").read_text(encoding="utf-8"))["files"]
        for relative in ["package.json", *(entry for entry in listed if not entry.startswith("!"))]:
            source, target = SOURCE / relative, package / relative
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            elif source.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        profiles = package / "launch/agent-launch.toml"
        shipped = profiles.read_text(encoding="utf-8")
        self.assertIn(SWEEP_BINDING, shipped)
        profiles.write_text(shipped.replace(
            SWEEP_BINDING, '[hosts.claude.tiers.sweep]\nmodel = "claude-sonnet-5-6"'), encoding="utf-8")
        return InstructionsInstaller(package, self.env)

    def test_an_update_brings_the_items_up_to_the_new_release(self):
        self.assertNotIn("app_defaults", self.first_install)
        self.assertNotIn("app_defaults", self.installer.install())
        self.use()
        sweep = self.claude / "agents/sweep.md"
        self.assertIn(b"claude-haiku-5-5", sweep.read_bytes())
        updated = self.release_with_another_sweep_model().install()
        self.assertEqual("on", updated["app_defaults"]["hosts"]["claude"]["state"], updated["app_defaults"])
        self.assertIn(b"claude-sonnet-5-6", sweep.read_bytes())
        self.assertEqual("on", self.state_of()["state"])

    def test_a_refused_refresh_leaves_the_update_a_success_and_is_summarized(self):
        self.use()
        edited = self.claude / "agents/workhorse.md"
        edited.write_bytes(b"edited by the person\n")
        before, record = tree(self.claude), self.record.read_bytes()
        updated = self.release_with_another_sweep_model().install()
        self.assertTrue(updated["stored"])
        refused = updated["app_defaults"]["hosts"]["claude"]
        self.assert_refused(refused, edited)
        self.assertEqual((before, record), (tree(self.claude), self.record.read_bytes()))
        finished = {"applied": True, "plan": {}, "installation": updated}
        unrecorded = {"applied": True, "plan": {}, "installation": self.first_install}
        for language in ("en", "ko", "ja"):
            line = translate(language, REFUSED_LINE, host="claude", reason=refused["reason"],
                             command="agent-bios app defaults use balanced")
            summary = format_setup_result(finished, language).split("\n")
            self.assertIn(line, summary)
            summary.remove(line)
            self.assertEqual(format_setup_result(unrecorded, language).split("\n"), summary)
            if language != "en":
                self.assertNotIn("App defaults for", line)

    def test_a_selection_change_rewrites_the_text_and_only_while_on(self):
        store = InstructionsStore(confirmed_release(self.state), self.state, self.user)

        def apply(text):
            plan = store.plan({"operation": "create", "item": {"title": "Selection change", "body": text,
                               "surface": "always", "tier": "env-personal", "domains": ["personal"], "kind": "rule"}})
            return store.apply(plan["plan_id"], expected_revision=plan["expected_revision"])

        self.assertNotIn("app_defaults", apply("WHILE-OFF"))
        self.assertFalse(self.claude.exists())
        self.use()
        changed = apply("WHILE-ON")
        self.assertEqual("on", changed["app_defaults"]["hosts"]["claude"]["state"], changed["app_defaults"])
        self.assertIn(b"WHILE-ON", (self.claude / "rules/agent-bios.md").read_bytes())
        self.assertEqual("on", self.state_of()["state"])

        (self.claude / "rules/agent-bios.md").write_bytes(b"edited by the person\n")
        refused = apply("AFTER-AN-EDIT")
        self.assertIn("revision", refused)
        self.assert_refused(refused["app_defaults"]["hosts"]["claude"], self.claude / "rules/agent-bios.md")

    def add_the_persons_files(self):
        for name in ("rules/mine.md", "agents/mine.md", "CLAUDE.md"):
            target = self.claude / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"the person's own " + name.encode())
        return tree(self.claude)

    def test_uninstall_removes_the_items_and_the_record(self):
        before = self.add_the_persons_files()
        self.use()
        everything = tree(self.root)
        preview = self.installer.uninstall(dry_run=True)
        self.assertEqual(everything, tree(self.root))
        self.assertLessEqual({str(self.claude / name) for name in ITEMS},
                             set(preview["app_defaults"]["hosts"]["claude"]["remove"]))
        result = self.installer.uninstall()
        self.assertEqual("off", result["app_defaults"]["hosts"]["claude"]["state"])
        self.assertEqual(before, tree(self.claude))
        self.assertFalse(self.record.exists())
        self.assertNotIn("app_defaults", self.installer.uninstall())

    def test_uninstall_leaves_an_edited_item_and_names_it(self):
        self.use()
        edited = self.claude / "agents/frontier.md"
        edited.write_bytes(b"edited by the person\n")
        result = self.installer.uninstall()
        self.assertEqual([str(edited)], result["app_defaults"]["hosts"]["claude"]["kept"])
        self.assertEqual(b"edited by the person\n", edited.read_bytes())
        self.assertFalse(self.record.exists())

    def test_uninstall_stops_before_removing_anything_where_off_is_refused(self):
        self.use()
        target = self.claude / "agents/sweep.md"
        target.unlink()
        target.symlink_to(self.root / "elsewhere")
        everything = tree(self.root)
        with self.assertRaises(InstallError) as refused:
            self.installer.uninstall()
        self.assertIn(str(target), str(refused.exception))
        self.assertEqual(everything, tree(self.root))

    def test_reset_lists_the_items_and_applying_removes_them(self):
        before = self.add_the_persons_files()
        self.assertNotIn("app_defaults", self.installer.reset())
        self.use()
        everything = tree(self.claude)
        preview = self.installer.reset()
        self.assertEqual(everything, tree(self.claude))
        self.assertLessEqual({str(self.claude / name) for name in ITEMS},
                             set(preview["app_defaults"]["hosts"]["claude"]["remove"]))

        sweep = self.claude / "agents/sweep.md"
        written = sweep.read_bytes()
        sweep.write_bytes(b"edited after the preview\n")
        with self.assertRaisesRegex(InstallError, "stale"):
            self.installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
        self.assertTrue(self.record.exists())
        sweep.write_bytes(written)

        result = self.installer.reset(apply=True, yes=True, expected_revision=preview["expected_revision"])
        self.assertEqual("off", result["app_defaults"]["hosts"]["claude"]["state"])
        self.assertEqual(before, tree(self.claude))
        self.assertFalse(self.record.exists())


if __name__ == "__main__":
    unittest.main()
