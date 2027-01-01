"""App defaults for Claude: the files sessions started without the launcher read, their record and their removal."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import instructions_app
import instructions_session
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


class AppDefaultsFixture:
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

    def use(self, preset=None, *, host=None, **options):
        hosts = self.defaults.use(preset, host=host, **options)["hosts"]
        return hosts[host or "claude"]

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


class AppDefaultsTests(AppDefaultsFixture, unittest.TestCase):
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

                def failing(path, data, *rest, **named):
                    if path.name == "workhorse.md" and not failed:
                        failed.append(path)
                        raise OSError(f"no space left: {path}")
                    write(path, data, *rest, **named)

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

        def refusing(path, data, *rest, **named):
            if path.is_relative_to(self.claude):
                raise PermissionError(f"read-only: {path}")
            write(path, data, *rest, **named)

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
            "schema_version": 1,
            "hosts": {"claude": {
                "preset": "balanced", "folder": str(self.claude), "content_ref": used["content_ref"],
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
                             command="agent-bios app defaults use balanced --host claude")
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

    def test_a_failed_removal_leaves_the_claude_host_on(self):
        self.use()
        before = (tree(self.claude), self.record.read_bytes())
        unlink = Path.unlink

        def failing(path, *rest, **named):
            if path.name == "sweep.md":
                raise PermissionError(f"read-only: {path}")
            unlink(path, *rest, **named)

        with patch.object(Path, "unlink", failing):
            self.assert_refused(self.off(), self.claude / "agents/sweep.md")
        self.assertEqual(before, (tree(self.claude), self.record.read_bytes()))
        self.assertEqual("off", self.off()["state"])
        self.assertFalse(os.path.lexists(self.record))

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "a folder's mode refuses nothing here")
    def test_a_claude_folder_that_takes_no_change_refuses_the_removal_in_its_preview(self):
        self.use()
        before = (tree(self.claude), self.record.read_bytes())
        folder = self.claude / "agents"
        folder.chmod(0o500)
        try:
            for options in ({"dry_run": True}, {}):
                self.assert_refused(self.off(**options), folder)
        finally:
            folder.chmod(0o700)
        self.assertEqual(before, (tree(self.claude), self.record.read_bytes()))

    def test_a_file_another_program_made_with_the_same_text_stays_when_the_call_is_refused(self):
        """It appears where a file is about to be written, between the first look and the last."""
        self.use()
        rule = self.claude / ITEMS[0]
        text = rule.read_bytes()
        self.assertEqual("off", self.off()["state"])
        look, made = AppDefaults._refuse_target, []

        def looking(manager, path, owned):
            # The first looks come before any write; the next look at the rule is the last one.
            if path == rule and len(made) == 1:
                rule.parent.mkdir(parents=True, exist_ok=True)
                rule.write_bytes(text)
            made.append(path) if path == rule else None
            return look(manager, path, owned)

        with patch.object(AppDefaults, "_refuse_target", looking):
            self.assert_refused(self.use(), rule)
        self.assertEqual(text, rule.read_bytes())
        self.assertFalse(os.path.lexists(self.record))

    def test_a_rule_edited_in_the_folder_left_behind_stays(self):
        """The configuration folder moved, and the old rule is edited while the new one is written."""
        self.use()
        old, moved = self.claude / ITEMS[0], self.root / "moved"
        before = self.record.read_bytes()
        other = AppDefaults(SOURCE, dict(self.env, CLAUDE_CONFIG_DIR=str(moved)))
        write = instructions_app._write_bytes

        def editing(path, data, *rest, **named):
            write(path, data, *rest, **named)
            if path == moved / ITEMS[0]:
                old.write_bytes(b"the person's edit\n")

        with patch.object(instructions_app, "_write_bytes", editing):
            self.assert_refused(other.use(host="claude")["hosts"]["claude"], old)
        self.assertEqual(b"the person's edit\n", old.read_bytes())
        self.assertEqual((before, {}), (self.record.read_bytes(), tree(moved)))

    def moved_while(self, during):
        """`use` after the configuration folder moved, with `during` run once the new rule is
        written; returns the old folder's rule, the new folder and the result."""
        old, moved = self.claude / ITEMS[0], self.root / "moved"
        other = AppDefaults(SOURCE, dict(self.env, CLAUDE_CONFIG_DIR=str(moved)))
        write = instructions_app._write_bytes

        def writing(path, data, *rest, **named):
            write(path, data, *rest, **named)
            if path == moved / ITEMS[0]:
                during()

        with patch.object(instructions_app, "_write_bytes", writing):
            return old, moved, other.use(host="claude")["hosts"]["claude"]

    def test_a_rule_another_program_removed_from_the_folder_left_behind_stays_gone(self):
        self.use()
        old, moved, result = self.moved_while(lambda: (self.claude / ITEMS[0]).unlink())
        self.assertEqual("on", result["state"], result)
        self.assertEqual(({}, set(ITEMS)), (tree(self.claude), {name for name, held in tree(moved).items() if held}))

    def test_a_stop_after_the_folder_left_behind_is_cleared_puts_its_files_back(self):
        """Another program puts a file of its own into the old folder, so the folder stays and the
        call stops after the rule in it is gone."""
        for taken_first in (False, True):
            with self.subTest(old_rule_taken_by_another_program=taken_first):
                self.defaults.off()
                self.use()
                before, record = tree(self.claude), self.record.read_bytes()
                another = self.claude / "rules/another.md"
                emptied, taken = AppDefaults._emptied, []

                def taking(folders, gone):
                    # After the files to remove are listed and before their bytes are kept.
                    result = emptied(folders, gone)
                    if taken_first and not taken:
                        taken.append((self.claude / ITEMS[0]).unlink())
                    return result

                with patch.object(AppDefaults, "_emptied", staticmethod(taking)):
                    old, moved, result = self.moved_while(lambda: another.write_bytes(b"another program's\n"))
                self.assert_refused(result, another.parent)
                another.unlink()
                if taken_first:
                    before.pop(ITEMS[0])
                self.assertEqual((before, record, {}), (tree(self.claude), self.record.read_bytes(), tree(moved)))

    def test_a_stop_right_after_a_file_is_replaced_puts_it_back(self):
        self.use()
        self.add_personal("never published to the folder")
        before, record = tree(self.claude), self.record.read_bytes()
        write, stopped = instructions_app._write_bytes, []

        def stopping(path, data, *rest, **named):
            write(path, data, *rest, **named)
            if path == self.claude / ITEMS[0] and not stopped:
                stopped.append(path)
                raise OSError(f"stopped after: {path}")

        with patch.object(instructions_app, "_write_bytes", stopping):
            self.assert_refused(self.use(), self.claude / ITEMS[0])
        self.assertEqual((before, record), (tree(self.claude), self.record.read_bytes()))

    def test_a_refused_refresh_names_the_preset_chosen_since_it_began(self):
        self.use()
        use_host, first = AppDefaults._use_host, []

        def chosen_first(manager, host, *rest, **named):
            if host == "claude" and not first:
                first.append(host)
                with patch.object(AppDefaults, "_use_host", use_host):
                    self.use("deep-review")
                (self.claude / ITEMS[0]).write_bytes(b"the person's edit\n")
            return use_host(manager, host, *rest, **named)

        with patch.object(AppDefaults, "_use_host", chosen_first):
            report = self.defaults.refresh()
        self.assertEqual(("refused", "deep-review"),
                         (report["hosts"]["claude"]["state"], report["hosts"]["claude"]["preset"]))
        self.assertEqual("agent-bios app defaults use deep-review --host claude",
                         instructions_app.refresh_refusals(report)[0][2])

    def test_a_refused_refresh_is_named_with_the_command_for_that_host_alone(self):
        report = {"hosts": {"claude": {"state": "on", "preset": "balanced"},
                            "codex": {"state": "refused", "preset": "deep-review", "reason": "why"}}}
        self.assertEqual([("codex", "why", "agent-bios app defaults use deep-review --host codex")],
                         instructions_app.refresh_refusals(report))
        self.assertEqual([], instructions_app.refresh_refusals(None))
        report["hosts"]["codex"]["preset"] = "work mode"
        self.assertEqual("agent-bios app defaults use 'work mode' --host codex",
                         instructions_app.refresh_refusals(report)[0][2])


SENTINEL = "sk-stand-in-credential-5c1f0d"
ROLES = ("frontier", "workhorse", "sweep")
SETTINGS = f"""model = "a-model"

[model_providers.mine]
experimental_bearer_token = "{SENTINEL}"
"""
PERSONAL = "# My rules\n\nAnswer briefly.\n"
SPAWN = "Spawn child tiers as the agent roles frontier, workhorse, sweep."
BLOCK_OPEN, BLOCK_CLOSE = instructions_app.CODEX_BLOCK_OPEN, instructions_app.CODEX_BLOCK_CLOSE



class CodexDefaultsTests(AppDefaultsFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.codex = self.home / ".codex"
        self.codex.mkdir()
        self.settings = self.codex / "config.toml"
        self.settings.write_bytes(SETTINGS.encode())
        self.settings.chmod(0o640)
        self.agents = self.codex / "AGENTS.md"
        self.agents.write_bytes(PERSONAL.encode())
        self.agents.chmod(0o604)
        self.role_files = [self.state / f"runtime/app-defaults/codex/{name}.toml" for name in ROLES]

    def use(self, preset=None, host="codex", **options):
        return self.checked(self.defaults.use(preset, host=host, **options))["hosts"]["codex"]

    def off(self, **options):
        return self.checked(self.defaults.off(host="codex", **options))["hosts"]["codex"]

    def state_of(self):
        return self.checked(self.defaults.status())["hosts"]["codex"]

    def checked(self, report):
        """No output, and nothing but the person's own file, holds what their file holds."""
        self.assertNotIn(SENTINEL, json.dumps(report))
        holding = [path for path in self.root.rglob("*") if path.is_file() and not path.is_symlink()
                   and SENTINEL.encode() in path.read_bytes()]
        self.assertLessEqual(len(holding), 1, holding)
        self.assertNotIn(self.record, holding)
        return report

    def block(self, before=PERSONAL.encode()):
        """The product's block as the instruction file holds it after `before`."""
        after = self.agents.read_bytes()
        self.assertTrue(after.startswith(before), after)
        added = after[len(before):].decode()
        self.assertTrue(added.startswith(BLOCK_OPEN) and added.rstrip("\r\n").endswith(BLOCK_CLOSE), added)
        return added

    def person_files(self):
        return tuple(path.read_bytes() if os.path.lexists(path) else None
                     for path in (self.settings, self.agents))

    def roles(self):
        return tomllib.loads(self.settings.read_bytes().decode().removeprefix("\ufeff")).get("agents", {})

    def test_use_appends_the_three_roles(self):
        before = self.settings.read_bytes()
        used = self.use()
        self.assertEqual("on", used["state"], used)
        after = self.settings.read_bytes()
        self.assertTrue(after.startswith(before), after)
        added = after[len(before):].decode()
        self.assertEqual(3, added.count(instructions_app.CODEX_ROLE_COMMENT + "\n[agents."))
        parsed, old = tomllib.loads(after.decode()), tomllib.loads(before.decode())
        self.assertEqual(old, {key: value for key, value in parsed.items() if key != "agents"})
        self.assertEqual(list(ROLES), list(parsed["agents"]))
        for name, path in zip(ROLES, self.role_files):
            self.assertEqual({"description", "config_file"}, set(parsed["agents"][name]))
            self.assertEqual(str(path), parsed["agents"][name]["config_file"])
            self.assertTrue(path.is_file(), path)
        self.assertEqual(0o640, self.settings.stat().st_mode & 0o777)
        self.assertEqual(["AGENTS.md", "config.toml"], sorted(path.name for path in self.codex.iterdir()))
        self.assertEqual("on", self.state_of()["state"])
        entry = json.loads(self.record.read_bytes())["hosts"]["codex"]
        self.assertEqual({"preset", "content_ref", "items", "person_files"}, set(entry))
        held, instructions = entry["person_files"]
        self.assertEqual(("settings", str(self.settings), False, ""),
                         (held["kind"], held["path"], held["created"], held["added_line_end"]))
        self.assertEqual(added, "".join(role["lines"] for role in held["entries"]))
        self.assertEqual({"kind": "instructions", "path": str(self.agents), "created": False,
                          "added_line_end": "", "block": self.block()}, instructions)

    def test_use_appends_one_block_holding_the_selection_and_the_role_names(self):
        self.add_personal("UNIQUE-CODEX-CONTENT")
        used = self.use()
        block = self.block()
        self.assertEqual(1, block.count(BLOCK_OPEN))
        self.assertIn("UNIQUE-CODEX-CONTENT", block)
        self.assertTrue(block.endswith(f"\n\n{SPAWN}\n{BLOCK_CLOSE}\n"), block[-300:])
        snapshot = self.state / "sessions/snapshots" / used["content_ref"]
        self.assertIn(str(snapshot / "bootstrap"), block)
        self.assertTrue((snapshot / "bootstrap/SKILL.md").is_file())
        self.assertEqual(0o604, self.agents.stat().st_mode & 0o777)
        for role in self.role_files:
            self.assertNotIn(b"UNIQUE-CODEX-CONTENT", role.read_bytes())
        self.assertEqual("on", self.state_of()["state"])

    def test_off_gives_the_instruction_file_back_byte_for_byte(self):
        cases = {"a line end": PERSONAL.encode(), "no line end": PERSONAL.rstrip("\n").encode(),
                 "CRLF": PERSONAL.replace("\n", "\r\n").encode(), "a byte order mark": b"\xef\xbb\xbf" + PERSONAL.encode(),
                 "empty": b"", "no file": None}
        for case, original in cases.items():
            with self.subTest(case=case):
                if original is None:
                    self.agents.unlink()
                else:
                    self.agents.write_bytes(original)
                self.assertEqual("on", self.use()["state"])
                written = self.agents.read_bytes()
                eol = b"\r\n" if case == "CRLF" else b"\n"
                added = eol if case == "no line end" else b""
                self.assertTrue(written.startswith((original or b"") + added + BLOCK_OPEN.encode() + eol), written[:300])
                self.assertTrue(written.endswith(SPAWN.encode() + eol + BLOCK_CLOSE.encode() + eol))
                if case == "CRLF":
                    self.assertNotIn(b"\n", written.replace(b"\r\n", b""))
                if original is None:
                    self.assertTrue(written.startswith(BLOCK_OPEN.encode()))
                    # A file app defaults make holds the person's selection: theirs alone to read.
                    self.assertEqual(0o600, self.agents.stat().st_mode & 0o777)
                self.assertEqual("on", self.state_of()["state"])
                self.assertEqual("off", self.off()["state"])
                self.assertEqual((SETTINGS.encode(), original), self.person_files())

    def test_off_takes_exactly_the_block_from_a_file_the_person_wrote_around_it(self):
        self.agents.write_bytes(PERSONAL.rstrip("\n").encode())
        self.use()
        edited = "New first line.\n" + self.agents.read_bytes().decode().replace("briefly", "plainly") + "Below the block.\n"
        self.agents.write_bytes(edited.encode())
        self.assertEqual("on", self.state_of()["state"])
        self.assertEqual([], self.off()["kept"])
        self.assertEqual("New first line.\n# My rules\n\nAnswer plainly.\nBelow the block.\n",
                         self.agents.read_text(encoding="utf-8"))

    def test_the_roles_are_a_launchs_for_the_preset(self):
        used = self.use()
        launcher = instructions_app._launcher_module(confirmed_release(self.state))
        config = launcher.load_config(self.profiles)
        config["hosts"]["codex"]["agent_templates"] = {
            name: str(confirmed_release(self.state) / f"codex/agents/{name}.toml") for name in ROLES}
        plan = launcher.build_plan(config, "codex", "balanced")
        store = InstructionsStore(confirmed_release(self.state), self.state, self.user)
        snapshot = store.snapshot("codex", cwd=Path(os.path.abspath(os.sep)), dry_run=True)
        self.assertEqual(used["content_ref"], snapshot["content_ref"])
        self.assertIn(snapshot["instruction_text"].rstrip("\n"), self.block())
        for name, description, _, content in launcher.child_agent_registrations(plan):
            self.assertEqual(description, self.roles()[name]["description"])
            self.assertEqual(content.encode(), Path(self.roles()[name]["config_file"]).read_bytes())

    def test_use_then_off_gives_the_file_back_byte_for_byte(self):
        cases = {"a line end": SETTINGS.encode(), "no line end": SETTINGS.rstrip("\n").encode(),
                 "CRLF": SETTINGS.replace("\n", "\r\n").encode(), "a byte order mark": b"\xef\xbb\xbf" + SETTINGS.encode(),
                 "empty": b"", "no file": None}
        for case, original in cases.items():
            with self.subTest(case=case):
                if original is None:
                    self.settings.unlink()
                else:
                    self.settings.write_bytes(original)
                self.assertEqual("on", self.use()["state"])
                self.assertEqual(set(ROLES), set(self.roles()))
                written = self.settings.read_bytes()
                if case == "CRLF":
                    self.assertNotIn(b"\n", written.replace(b"\r\n", b""))
                self.assertEqual("on", self.state_of()["state"])
                self.assertEqual("off", self.off()["state"])
                self.assertEqual(original, self.settings.read_bytes() if self.settings.exists() else None)
                self.assertFalse(self.record.exists())
                self.assertFalse((self.state / "runtime/app-defaults").exists())

    def test_what_the_app_writes_in_the_file_stays_through_off(self):
        def the_app_saves(text):
            text = 'approvals_reviewer = "user"\n' + text.replace('model = "a-model"', 'model = "another"')
            return (text + '\n[projects."/work"]\ntrust_level = "trusted"\n'
                    '\n[agents.mine]\ndescription = "mine"\n')

        self.use()
        self.settings.write_bytes(the_app_saves(self.settings.read_bytes().decode()).encode())
        self.assertEqual("on", self.state_of()["state"])
        self.assertEqual("off", self.off()["state"])
        self.assertEqual(the_app_saves(SETTINGS), self.settings.read_bytes().decode())

    def test_a_changed_entry_stays_and_is_named(self):
        changes = {
            "a changed line": lambda text: text.replace('description = "', 'description = "my ', 1),
            "a key below": lambda text: text.replace(
                '\n' + instructions_app.CODEX_ROLE_COMMENT + '\n[agents.workhorse]',
                '\n# mine\nnickname_candidates = ["f"]\n' + instructions_app.CODEX_ROLE_COMMENT + '\n[agents.workhorse]'),
        }
        for case, change in changes.items():
            with self.subTest(case=case):
                self.settings.write_bytes(SETTINGS.encode())
                self.use()
                edited = change(self.settings.read_bytes().decode())
                self.settings.write_bytes(edited.encode())
                self.assertEqual("changed", self.state_of()["state"])
                again = self.use()
                self.assert_refusal(again, "agents.frontier")
                self.assertEqual(edited.encode(), self.settings.read_bytes())
                report = self.checked(self.defaults.off(host="codex"))["hosts"]["codex"]
                self.assertEqual("off", report["state"])
                self.assertEqual([f"{self.settings}: [agents.frontier]"], report["kept"])
                self.assertEqual(["frontier"], list(self.roles()))
                self.assertEqual([False, False, False], [path.exists() for path in self.role_files])
                self.assertFalse(self.record.exists())
                self.assert_refusal(self.use(), "agents.frontier")

    def assert_refusal(self, result, *named):
        self.assertEqual("refused", result["state"], result)
        for word in named:
            self.assertIn(word, result["reason"])

    def assert_nothing_written(self, *named):
        before = (tree(self.codex), tree(self.state / "sessions"))
        self.assert_refusal(self.use(), *named)
        self.assertEqual(before, (tree(self.codex), tree(self.state / "sessions")))
        self.assertFalse(self.record.exists())
        self.assertFalse((self.state / "runtime/app-defaults").exists())

    def test_a_changed_block_stays_and_is_named(self):
        changes = {
            "a changed line": lambda text: text.replace(SPAWN, SPAWN + " Always."),
            "the opening line": lambda text: text.replace(BLOCK_OPEN, "<!-- mine -->"),
            "the closing line": lambda text: text.replace(BLOCK_CLOSE + "\n", ""),
        }
        for case, change in changes.items():
            with self.subTest(case=case):
                self.agents.write_bytes(PERSONAL.encode())
                self.use()
                edited = change(self.agents.read_text(encoding="utf-8")).encode()
                self.agents.write_bytes(edited)
                differs = self.state_of()
                self.assertEqual("changed", differs["state"])
                self.assertIn(f"{self.agents}: the agent-bios block was edited", differs["changed"])
                before = self.person_files()
                self.assert_refusal(self.use(), str(self.agents), "block")
                self.assertEqual(before, self.person_files())
                report = self.off()
                self.assertEqual("off", report["state"])
                self.assertEqual([f"{self.agents}: the agent-bios block"], report["kept"])
                self.assertEqual((SETTINGS.encode(), edited), self.person_files())
                self.assertEqual([False] * 3, [path.exists() for path in self.role_files])
                self.assertFalse(self.record.exists())
                if case == "a changed line":
                    self.assert_refusal(self.use(), str(self.agents), "block")

    def test_a_removed_block_is_added_again_at_the_end(self):
        self.use()
        block = self.block()
        self.agents.write_bytes(b"Only mine.")
        self.assertIn(f"{self.agents}: the agent-bios block was removed", self.state_of()["changed"])
        self.assertEqual("on", self.checked(self.defaults.refresh())["hosts"]["codex"]["state"])
        self.assertEqual(b"Only mine.\n" + block.encode(), self.agents.read_bytes())
        self.assertEqual("off", self.off()["state"])
        self.assertEqual(b"Only mine.", self.agents.read_bytes())

    def test_refusals_write_nothing(self):
        for case, content, named in (
                ("a role of the person's", SETTINGS + '\n[agents.frontier]\ndescription = "mine"\n', "frontier"),
                ("an inline agents table", "agents = { mine = { description = \"d\" } }\n" + SETTINGS, "tables"),
                ("not TOML", SETTINGS + f"api_key = {SENTINEL}\n", "does not parse")):
            with self.subTest(case=case):
                self.settings.write_bytes(content.encode())
                self.assert_nothing_written(str(self.settings), named)
        self.settings.unlink()
        self.settings.mkdir()
        self.assert_nothing_written(str(self.settings), "regular file")
        self.settings.rmdir()
        elsewhere = self.root / "dotfiles.toml"
        elsewhere.write_bytes(SETTINGS.encode())
        self.settings.symlink_to(elsewhere)
        self.assert_nothing_written(str(self.settings))
        self.assertEqual(SETTINGS.encode(), elsewhere.read_bytes())

    def test_a_refused_instruction_file_leaves_both_of_the_persons_files(self):
        override = self.codex / "AGENTS.override.md"
        override.write_bytes(b"read instead\n")
        self.assert_nothing_written(str(override), "unread")
        override.unlink()
        for case, content, named in (("not UTF-8", b"\xff\xfe not text", "UTF-8"),
                                     ("a block of no record", f"{PERSONAL}{BLOCK_OPEN}\nold\n".encode(), "did not record"),
                                     ("the last line of a block of no record",
                                      f"{PERSONAL}old\n{BLOCK_CLOSE}\n".encode(), "did not record")):
            with self.subTest(case=case):
                self.agents.write_bytes(content)
                self.assert_nothing_written(str(self.agents), named)
        elsewhere = self.root / "dotfiles.md"
        elsewhere.write_bytes(PERSONAL.encode())
        self.agents.unlink()
        self.agents.symlink_to(elsewhere)
        self.assert_nothing_written(str(self.agents))
        self.assertEqual(PERSONAL.encode(), elsewhere.read_bytes())

    def test_an_override_file_added_later_is_reported_and_off_still_works(self):
        self.use()
        used = self.person_files()
        override = self.codex / "AGENTS.override.md"
        override.write_bytes(b"read instead\n")
        self.assertIn(str(override), " ".join(self.state_of()["changed"]))
        self.assert_refusal(self.checked(self.defaults.refresh())["hosts"]["codex"], str(override))
        self.assertEqual(used, self.person_files())
        self.assertEqual("off", self.off()["state"])
        self.assertEqual((SETTINGS.encode(), PERSONAL.encode()), self.person_files())

    def test_a_file_that_keeps_changing_is_refused_and_one_change_is_read_again(self):
        read = instructions_app._person_bytes
        for changes, state in ((100, "refused"), (1, "on")):
            with self.subTest(changes=changes):
                seen = []

                def changing(path):
                    seen.append(path)
                    data = read(path)
                    if len(seen) % 2 == 0 and len(seen) <= 2 * changes:
                        return data + b"# saved meanwhile\n"
                    return data

                with patch.object(instructions_app, "_person_bytes", changing):
                    if state == "refused":
                        self.assert_nothing_written("changing this file")
                    else:
                        self.assertEqual("on", self.use()["state"])

    def test_a_failed_write_leaves_the_codex_host_as_it_was(self):
        write = instructions_app._write_bytes

        def held():
            return (self.person_files(), self.record.read_bytes() if self.record.exists() else None,
                    [path.read_bytes() if path.exists() else None for path in self.role_files])

        for state in ("off", "on"):
            if state == "on":
                self.use()
                self.add_personal("A-RULE-NOT-YET-DELIVERED")
            for target in (self.settings, self.agents):
                if state == "on" and target == self.settings:
                    continue  # A refresh after a selection change does not write the settings file.
                with self.subTest(state=state, failing=target.name):
                    before = held()

                    def failing(path, data, *rest, **named):
                        if path == target:
                            raise PermissionError(f"read-only: {path}")
                        write(path, data, *rest, **named)

                    with patch.object(instructions_app, "_write_bytes", failing):
                        self.assert_refusal(self.use("deep-review" if state == "on" else None), "read-only")
                    self.assertEqual(before, held())

    def test_a_save_made_while_the_new_file_is_prepared_stays(self):
        """Another program saves the settings file after this one wrote its new copy and before
        that copy takes the file's place."""
        chmod, saves = os.chmod, []

        def saving(path, *rest, **named):
            chmod(path, *rest, **named)
            if Path(path).name.startswith(".config.toml.") and saves:
                self.settings.write_bytes(saves.pop())

        late = SETTINGS.encode() + b'\n[projects."/late"]\ntrust_level = "trusted"\n'
        saves.append(late)
        with patch.object(os, "chmod", saving):
            self.assert_refusal(self.use(), str(self.settings), "another program is changing this file")
        self.assertEqual((late, PERSONAL.encode()), self.person_files())
        self.assertFalse(os.path.lexists(self.record))
        self.assertEqual("on", self.use()["state"])
        later = self.settings.read_bytes() + b'\n[projects."/later"]\ntrust_level = "trusted"\n'
        held = (self.agents.read_bytes(), self.record.read_bytes())
        saves.append(later)
        with patch.object(os, "chmod", saving):
            self.assert_refusal(self.off(), str(self.settings), "another program is changing this file")
        self.assertEqual((later, *held), (self.settings.read_bytes(), self.agents.read_bytes(),
                                          self.record.read_bytes()))

    def test_a_refresh_follows_the_record_as_it_is_once_it_may_write(self):
        self.defaults.use()
        use_host, first = AppDefaults._use_host, []

        def off_first(manager, host, *rest, **named):
            if not first:
                first.append(host)
                self.defaults.off()
            return use_host(manager, host, *rest, **named)

        with patch.object(AppDefaults, "_use_host", off_first):
            report = self.checked(self.defaults.refresh())
        self.assertEqual({"claude": "off", "codex": "off"},
                         {host: entry["state"] for host, entry in report["hosts"].items()})
        self.assertFalse(os.path.lexists(self.record))
        self.assertEqual(((SETTINGS.encode(), PERSONAL.encode()), {}), (self.person_files(), tree(self.claude)))
        self.use()
        first.clear()

        def chosen_first(manager, host, *rest, **named):
            if not first:
                first.append(host)
                with patch.object(AppDefaults, "_use_host", use_host):
                    self.use("deep-review")
            return use_host(manager, host, *rest, **named)

        with patch.object(AppDefaults, "_use_host", chosen_first):
            report = self.checked(self.defaults.refresh())
        self.assertEqual(("on", "deep-review"), (report["hosts"]["codex"]["state"], report["hosts"]["codex"]["preset"]))
        self.assertEqual("deep-review", json.loads(self.record.read_bytes())["hosts"]["codex"]["preset"])

    def test_a_save_equal_to_the_new_file_is_the_other_programs_and_stays(self):
        """While `off` prepares the file without its roles, another program saves exactly that."""
        self.use()
        held = (self.agents.read_bytes(), self.record.read_bytes())
        chmod, saves = os.chmod, [SETTINGS.encode()]

        def saving(path, *rest, **named):
            chmod(path, *rest, **named)
            if Path(path).name.startswith(".config.toml.") and saves:
                self.settings.write_bytes(saves.pop())

        with patch.object(os, "chmod", saving):
            self.assert_refusal(self.off(), str(self.settings), "another program is changing this file")
        self.assertEqual((SETTINGS.encode(), *held), (self.settings.read_bytes(), self.agents.read_bytes(),
                                                      self.record.read_bytes()))

    def test_a_role_of_the_persons_whose_file_name_is_no_text_stays_through_off(self):
        for value in ("[]", "{ a = 1 }", "7"):
            with self.subTest(value=value):
                mine = SETTINGS.encode() + f"\n[agents.mine]\nconfig_file = {value}\n".encode()
                self.settings.write_bytes(mine)
                self.assertEqual("on", self.use()["state"])
                gone = self.off()
                self.assertEqual(("off", []), (gone["state"], gone["kept"]))
                self.assertEqual(mine, self.settings.read_bytes())

    def test_a_stop_right_after_a_file_of_the_persons_is_replaced_puts_it_back(self):
        write = instructions_app._write_bytes

        def held():
            return self.person_files(), self.record.exists(), [path.exists() for path in self.role_files]

        for target in (self.settings, self.agents):
            with self.subTest(stopped_after=target.name):
                before, stopped = held(), []

                def stopping(path, data, *rest, **named):
                    write(path, data, *rest, **named)
                    if path == target and not stopped:
                        stopped.append(path)
                        raise OSError(f"stopped after: {path}")

                with patch.object(instructions_app, "_write_bytes", stopping):
                    self.assert_refusal(self.use(), "stopped after")
                self.assertEqual(before, held())

    def test_a_stop_after_the_persons_file_is_removed_puts_it_back(self):
        """`off` removes the instruction file that app defaults made, and its next step fails."""
        self.agents.unlink()
        self.use()

        def held():
            return self.person_files(), self.record.read_bytes(), [path.read_bytes() for path in self.role_files]

        before, unlink = held(), Path.unlink

        def failing(path, *rest, **named):
            if path == self.role_files[0]:
                raise PermissionError(f"held open: {path}")
            return unlink(path, *rest, **named)

        with patch.object(Path, "unlink", failing):
            self.assert_refusal(self.off(), "held open")
        self.assertEqual(before, held())
        self.assertEqual("on", self.state_of()["state"])

    def test_the_command_status_gives_is_one_a_shell_takes_as_shown(self):
        profile = self.profiles.read_text(encoding="utf-8")
        self.assertIn("[presets.balanced", profile)
        self.profiles.write_text(profile.replace("[presets.balanced", '[presets."work mode"'), encoding="utf-8")
        self.assertEqual("on", self.use("work mode")["state"])
        self.add_personal("A-RULE-FOR-EVERY-THREAD")
        self.assertIn(f"{self.agents}: the agent-bios block: behind; "
                      "run agent-bios app defaults use 'work mode' --host codex", self.state_of()["changed"])

    def test_a_refused_refresh_names_the_preset_chosen_since_it_began(self):
        self.use()
        use_host, first = AppDefaults._use_host, []

        def chosen_first(manager, host, *rest, **named):
            if host == "codex" and not first:
                first.append(host)
                with patch.object(AppDefaults, "_use_host", use_host):
                    self.use("deep-review")
                (self.codex / "AGENTS.override.md").write_text("an override\n")
            return use_host(manager, host, *rest, **named)

        with patch.object(AppDefaults, "_use_host", chosen_first):
            report = self.checked(self.defaults.refresh())
        self.assertEqual(("refused", "deep-review"),
                         (report["hosts"]["codex"]["state"], report["hosts"]["codex"]["preset"]))
        self.assertEqual("agent-bios app defaults use deep-review --host codex",
                         instructions_app.refresh_refusals(report)[0][2])

    def held_by_both(self):
        return tree(self.claude), self.person_files(), self.record.read_bytes()

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "a folder's mode refuses nothing here")
    def test_a_removal_that_a_folder_would_stop_is_refused_before_anything_goes(self):
        self.defaults.use()
        before = self.held_by_both()
        self.codex.chmod(0o500)
        try:
            self.assert_refusal(self.off(dry_run=True), str(self.codex), "takes no change")
            with self.assertRaisesRegex(InstallError, "takes no change"):
                self.installer.uninstall()
        finally:
            self.codex.chmod(0o700)
        self.assertEqual(before, self.held_by_both())

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "a folder's mode refuses nothing here")
    def test_a_record_folder_that_takes_no_change_refuses_the_removal_of_either_host(self):
        self.defaults.use()
        before = self.held_by_both()
        folder = self.record.parent
        folder.chmod(0o500)
        try:
            for options in ({"dry_run": True}, {}):
                report = self.checked(self.defaults.off(**options))
                for host in ("claude", "codex"):
                    with self.subTest(host=host, options=options):
                        self.assert_refusal(report["hosts"][host], str(folder), "takes no change")
        finally:
            folder.chmod(0o700)
        self.assertEqual(before, self.held_by_both())

    def test_a_role_file_that_is_no_file_refuses_the_removal_before_anything_goes(self):
        self.defaults.use()
        self.role_files[0].unlink()
        self.role_files[0].mkdir()
        before = self.held_by_both()
        self.assert_refusal(self.off(dry_run=True), str(self.role_files[0]), "a role file belongs here")
        with self.assertRaisesRegex(InstallError, "a role file belongs here"):
            self.installer.uninstall()
        self.assertEqual(before, self.held_by_both())

    def test_a_line_end_of_the_persons_stays_after_they_replaced_the_file(self):
        self.settings.write_bytes(b"x = 1")
        self.use()
        self.settings.write_bytes(b"x = 2\n")
        self.assertEqual("on", self.checked(self.defaults.refresh())["hosts"]["codex"]["state"])
        self.assertEqual("off", self.off()["state"])
        self.assertEqual(b"x = 2\n", self.settings.read_bytes())

    def test_a_table_added_below_a_role_makes_it_a_changed_role(self):
        self.use()
        self.settings.write_bytes(self.settings.read_bytes() + b"[agents.sweep.extra]\nn = 1\n")
        self.assertEqual("changed", self.state_of()["state"])
        self.assert_refusal(self.checked(self.defaults.refresh())["hosts"]["codex"], "[agents.sweep]", "were changed")
        gone = self.off()
        self.assertEqual(("off", [f"{self.settings}: [agents.sweep]"]), (gone["state"], gone["kept"]))
        self.assertEqual(({"sweep"}, {"n": 1}), (set(self.roles()), self.roles()["sweep"]["extra"]))

    def test_a_role_under_another_name_that_names_a_role_file_stays_and_is_named(self):
        self.use()
        self.settings.write_bytes(self.settings.read_bytes().replace(b"[agents.frontier]", b"[agents.my_frontier]"))
        gone = self.off()
        self.assertEqual(("off", [f"{self.settings}: [agents.my_frontier]"]), (gone["state"], gone["kept"]))
        self.assertEqual({"my_frontier"}, set(self.roles()))

    def test_a_second_block_stays_and_is_named(self):
        self.use()
        block = self.block().encode()
        self.agents.write_bytes(self.agents.read_bytes() + block)
        gone = self.off()
        self.assertEqual(("off", [f"{self.agents}: the agent-bios block"]), (gone["state"], gone["kept"]))
        self.assertEqual(PERSONAL.encode() + block, self.agents.read_bytes())

    def test_a_recorded_role_of_no_present_tier_goes_with_a_refresh(self):
        self.use()
        record = json.loads(self.record.read_bytes())
        lines = '# An earlier tier.\n[agents.legacy]\ndescription = "old"\nconfig_file = "/nowhere/legacy.toml"\n'
        self.settings.write_bytes(self.settings.read_bytes() + lines.encode())
        record["hosts"]["codex"]["person_files"][0]["entries"].append({"name": "legacy", "lines": lines})
        self.record.write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual("on", self.checked(self.defaults.refresh())["hosts"]["codex"]["state"])
        entries = json.loads(self.record.read_bytes())["hosts"]["codex"]["person_files"][0]["entries"]
        self.assertEqual((set(ROLES), set(ROLES)), (set(self.roles()), {entry["name"] for entry in entries}))
        self.assertEqual("off", self.off()["state"])
        self.assertEqual((SETTINGS.encode(), PERSONAL.encode()), self.person_files())

    def test_a_failed_removal_leaves_the_codex_host_on(self):
        self.use()
        before = (self.person_files(), self.record.read_bytes(), [path.read_bytes() for path in self.role_files])
        write = instructions_app._write_bytes

        def failing(path, data, *rest, **named):
            if path == self.agents:
                raise PermissionError(f"read-only: {path}")
            write(path, data, *rest, **named)

        with patch.object(instructions_app, "_write_bytes", failing):
            self.assert_refusal(self.off(), "read-only")
        self.assertEqual(before, (self.person_files(), self.record.read_bytes(),
                                  [path.read_bytes() for path in self.role_files]))
        self.assertEqual("on", self.state_of()["state"])

    def test_a_refresh_after_a_selection_change_rewrites_the_block_in_place(self):
        self.use()
        above, below = "Above the block.\n", "Below the block.\n"
        self.agents.write_bytes((above + self.agents.read_bytes().decode() + below).encode())
        before = (self.settings.read_bytes(), self.settings.stat().st_mtime_ns)
        roles = [path.read_bytes() for path in self.role_files]
        self.add_personal("A-RULE-FOR-EVERY-THREAD")
        differs = self.state_of()
        self.assertEqual("changed", differs["state"])
        self.assertIn(f"{self.agents}: the agent-bios block: behind", " ".join(differs["changed"]))
        self.assertEqual("on", self.checked(self.defaults.refresh())["hosts"]["codex"]["state"])
        self.assertEqual(before, (self.settings.read_bytes(), self.settings.stat().st_mtime_ns))
        self.assertEqual(roles, [path.read_bytes() for path in self.role_files])
        after = self.agents.read_text(encoding="utf-8")
        self.assertTrue(after.startswith(above + PERSONAL + BLOCK_OPEN), after[:300])
        self.assertTrue(after.endswith(BLOCK_CLOSE + "\n" + below), after[-300:])
        self.assertEqual(1, after.count(BLOCK_OPEN))
        self.assertIn("A-RULE-FOR-EVERY-THREAD", after)
        self.assertEqual("on", self.state_of()["state"])

    def test_each_host_is_chosen_on_its_own(self):
        claude = lambda: (tree(self.claude), self.defaults.status()["hosts"]["claude"])
        self.profiles.with_name("presets.local.toml").write_text(
            '[presets.mine]\nlabel = "Mine"\ndescription = "d"\nmode = "builder"\nmain_tier = "helm"\n'
            'review_setup = "none"\ndelegation = true\ncodex_execution_policy = "standard"\n'
            'claude_permission_mode = "standard"\n', encoding="utf-8")
        self.assertEqual(["claude"], list(self.defaults.use(host="claude")["hosts"]))
        self.assertEqual(SETTINGS.encode(), self.settings.read_bytes())
        held = claude()
        self.assertEqual("on", self.use("mine")["state"])
        self.assertEqual(held, claude())
        self.assertEqual(("mine", "on"), (self.state_of()["preset"], self.state_of()["state"]))
        self.assertEqual({"claude": "on", "codex": "on"},
                         {host: entry["state"] for host, entry in self.defaults.refresh()["hosts"].items()})
        self.assertEqual(held, claude())
        self.assertEqual("off", self.off()["state"])
        self.assertEqual(held, claude())
        self.assertEqual(SETTINGS.encode(), self.settings.read_bytes())
        self.assertEqual("on", self.use()["state"])
        codex = self.person_files()
        self.defaults.off(host="claude")
        self.assertEqual(codex, self.person_files())
        self.assertEqual("on", self.state_of()["state"])
        both = self.checked(self.defaults.use())["hosts"]
        self.assertEqual(["on", "on"], [both[host]["state"] for host in ("claude", "codex")])
        both = self.checked(self.defaults.off())["hosts"]
        self.assertEqual(["off", "off"], [both[host]["state"] for host in ("claude", "codex")])
        self.assertEqual(SETTINGS.encode(), self.settings.read_bytes())

    def test_a_missing_codex_home_is_reported_and_never_made(self):
        shutil.rmtree(self.codex)
        report = self.defaults.use()["hosts"]
        self.assertEqual(("on", "absent"), (report["claude"]["state"], report["codex"]["state"]))
        self.assert_refusal(self.use(), str(self.codex))
        self.assertFalse(self.codex.exists())

    def test_a_home_that_moved_takes_the_roles_with_it(self):
        self.use()
        moved = self.root / "other-codex"
        moved.mkdir()
        elsewhere = AppDefaults(SOURCE, {**self.env, "CODEX_HOME": str(moved)})
        self.assertEqual("on", elsewhere.refresh()["hosts"]["codex"]["state"])
        self.assertEqual([], list(moved.iterdir()))
        self.assertEqual("on", elsewhere.use(host="codex")["hosts"]["codex"]["state"])
        self.assertEqual((SETTINGS.encode(), PERSONAL.encode()), self.person_files())
        self.assertIn(BLOCK_OPEN, (moved / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn("agents", tomllib.loads((moved / "config.toml").read_text()))
        self.assertEqual("off", elsewhere.off()["hosts"]["codex"]["state"])
        self.assertEqual([], list(moved.iterdir()))

    def test_only_the_mapping_handed_in_names_the_codex_home(self):
        decoy = self.root / "decoy"
        (decoy / ".codex").mkdir(parents=True)
        (decoy / ".codex/config.toml").write_bytes(b"not = [ TOML")
        untouched = tree(decoy)
        for mapping in (self.env, {key: value for key, value in self.env.items() if key != "CODEX_HOME"}):
            with self.subTest(named="CODEX_HOME" in mapping), \
                    patch.dict(os.environ, HOME=str(decoy), CODEX_HOME=str(decoy / ".codex")):
                defaults = AppDefaults(SOURCE, mapping)
                for report in (defaults.use(host="codex"), defaults.status(), defaults.refresh()):
                    self.assertEqual("on", report["hosts"]["codex"]["state"], report)
                self.assertIn("agents", tomllib.loads(self.settings.read_text()))
                self.assertEqual("off", defaults.off(host="codex")["hosts"]["codex"]["state"])
                self.assertEqual(SETTINGS.encode(), self.settings.read_bytes())
                self.assertEqual(untouched, tree(decoy))

    def release_with_another_sweep_description(self):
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
        template = package / "codex/agents/sweep.toml"
        text = template.read_text(encoding="utf-8")
        self.assertIn('description = "Read-only checks', text)
        template.write_text(text.replace('description = "Read-only checks', 'description = "New checks'),
                            encoding="utf-8")
        return InstructionsInstaller(package, self.env)

    def test_an_update_rewrites_the_lines_that_changed(self):
        self.use()
        self.settings.write_bytes(self.settings.read_bytes() + b'\n[agents.mine]\ndescription = "mine"\n')
        before = self.settings.read_bytes().decode()
        updated = self.release_with_another_sweep_description().install()
        self.assertEqual("on", updated["app_defaults"]["hosts"]["codex"]["state"], updated["app_defaults"])
        after = self.settings.read_bytes().decode()
        self.assertEqual(before.replace('description = "Read-only checks', 'description = "New checks'), after)
        self.assertEqual("on", self.state_of()["state"])
        self.assertEqual("off", self.off()["state"])
        self.assertEqual(SETTINGS + '\n[agents.mine]\ndescription = "mine"\n', self.settings.read_bytes().decode())

    def test_a_refused_codex_refresh_is_summarized(self):
        self.use()
        self.settings.write_bytes(self.settings.read_bytes().replace(b'description = "', b'description = "my ', 1))
        updated = self.installer.install()
        refused = updated["app_defaults"]["hosts"]["codex"]
        self.assert_refusal(refused, "agents.frontier")
        line = translate("ko", REFUSED_LINE, host="codex", reason=refused["reason"],
                         command="agent-bios app defaults use balanced --host codex")
        self.assertIn(line, format_setup_result({"applied": True, "plan": {}, "installation": updated}, "ko"))

    def test_a_selection_change_and_a_captured_lesson_reach_the_block(self):
        self.use()
        with patch.dict(os.environ, self.env, clear=True):
            self.apply({"operation": "create", "item": {"title": "Applied", "body": "APPLIED-RULE",
                        "surface": "always", "tier": "env-personal", "domains": ["personal"], "kind": "rule"}})
            self.assertIn(b"APPLIED-RULE", self.agents.read_bytes())
            store = InstructionsStore(confirmed_release(self.state), self.state, self.user)
            captured = store.capture_learning("codex", {
                "schema_version": 1, "learning_id": "00000000-0000-4000-8000-000000000001",
                "lesson": "A-CAPTURED-LESSON", "domain": "personal", "created": "2026-01-01T00:00:00Z",
                "supporting_sessions": ["session"]})
        self.assertEqual("on", captured["app_defaults"]["hosts"]["codex"]["state"], captured)
        self.assertIn(b"A-CAPTURED-LESSON", self.agents.read_bytes())
        self.assertEqual("on", self.state_of()["state"])

    def test_uninstall_and_reset_remove_the_roles_and_the_block(self):
        for step in ("uninstall", "reset"):
            with self.subTest(step=step):
                self.use()
                before = tree(self.root)
                run = (lambda: self.installer.uninstall(dry_run=True)) if step == "uninstall" else self.installer.reset
                preview = self.checked(run())
                self.assertEqual(SETTINGS.encode(), self.settings.read_bytes()[:len(SETTINGS)])
                self.assertEqual(before[self.settings.relative_to(self.root).as_posix()], self.settings.read_bytes())
                listed = preview["app_defaults"]["hosts"]["codex"]["remove"]
                self.assertIn(f"{self.settings}: [agents.sweep]", listed)
                self.assertIn(f"{self.agents}: the agent-bios block", listed)
                done = self.checked(self.installer.uninstall() if step == "uninstall" else self.installer.reset(
                    apply=True, yes=True, expected_revision=preview["expected_revision"]))
                self.assertEqual("off", done["app_defaults"]["hosts"]["codex"]["state"])
                self.assertEqual((SETTINGS.encode(), PERSONAL.encode()), self.person_files())
                self.assertFalse(self.record.exists())
                if step == "uninstall":
                    self.installer.install("builder-base")

    def test_uninstall_names_what_is_kept_and_stops_where_a_file_is_refused(self):
        self.use()
        used = self.settings.read_bytes()
        self.settings.write_bytes(used + b"not toml [\n")
        everything = tree(self.root)
        with self.assertRaisesRegex(InstallError, "does not parse"):
            self.installer.uninstall()
        self.assertEqual(everything, tree(self.root))
        self.settings.write_bytes(used)
        block = self.agents.read_bytes()
        self.agents.write_bytes(b"\xff" + block)
        everything = tree(self.root)
        with self.assertRaisesRegex(InstallError, "UTF-8"):
            self.installer.uninstall()
        self.assertEqual(everything, tree(self.root))
        self.agents.write_bytes(block.replace(SPAWN.encode(), b"mine"))
        self.settings.write_bytes(used.replace(b'description = "', b'description = "my ', 1))
        result = self.checked(self.installer.uninstall())
        self.assertIn(f"{self.agents}: the agent-bios block", result["app_defaults"]["hosts"]["codex"]["kept"])
        self.assertIn(f"{self.settings}: [agents.frontier]", result["app_defaults"]["hosts"]["codex"]["kept"])
        self.assertEqual(["frontier"], list(self.roles()))

    def test_an_environment_without_a_home_reads_the_home_the_installer_reads(self):
        """Windows names no HOME; Codex then lives under the home the rest of the product finds."""
        env = {key: value for key, value in self.env.items() if key not in ("HOME", "CODEX_HOME")}
        with patch.object(Path, "home", return_value=self.home):
            self.assertEqual(self.settings, AppDefaults(SOURCE, env)._codex_settings())

    def test_a_file_changed_after_it_was_read_is_not_replaced(self):
        self.settings.write_bytes(b'model = "theirs"\n')
        with self.assertRaises(instructions_app.AppError):
            instructions_app._replace_person(self.settings, b'model = "read"\n', b'model = "ours"\n')
        self.assertEqual(b'model = "theirs"\n', self.settings.read_bytes())

    def test_two_hosts_each_keep_their_own_preset(self):
        self.use("deep-review")
        self.checked(self.defaults.use("balanced", host="claude"))
        self.checked(self.defaults.off(host="claude"))
        self.assertEqual("deep-review", self.state_of()["preset"])
        self.assertEqual("deep-review", self.checked(self.defaults.refresh())["hosts"]["codex"]["preset"])

    def test_the_command_takes_a_host_and_exits_2_where_something_stays(self):
        def command(*arguments):
            done = subprocess.run([sys.executable, str(SOURCE / "compose/instructions_app.py"), "--repo", str(SOURCE),
                                   "defaults", *arguments], env=self.env, cwd=self.home,
                                  text=True, capture_output=True, timeout=60)
            self.assertNotIn(SENTINEL, done.stdout + done.stderr)
            return done.returncode, json.loads(done.stdout)["hosts"], done.stderr

        code, hosts, _ = command("use", "--host", "codex")
        self.assertEqual((0, ["codex"]), (code, list(hosts)))
        self.settings.write_bytes(self.settings.read_bytes().replace(b'description = "', b'description = "my ', 1))
        code, hosts, error = command("off", "--host", "codex")
        self.assertEqual(2, code, hosts)
        self.assertIn("agents.frontier", error)
        self.settings.write_bytes(SETTINGS.encode())
        command("use", "--host", "codex")
        self.agents.write_bytes(self.agents.read_bytes().replace(SPAWN.encode(), b"mine"))
        code, hosts, error = command("off", "--host", "codex")
        self.assertEqual(2, code, hosts)
        self.assertIn(f"{self.agents}: the agent-bios block", error)
        code, hosts, _ = command("use", "--host", "claude")
        self.assertEqual((0, ["claude"]), (code, list(hosts)))
        text = self.claude / "rules/agent-bios.md"
        text.write_text("mine\n", encoding="utf-8")
        code, hosts, error = command("off", "--host", "claude")
        self.assertEqual(2, code, hosts)
        self.assertIn(str(text), error)
        text.unlink()
        shutil.rmtree(self.codex)
        code, hosts, _ = command("use")
        self.assertEqual((0, "absent"), (code, hosts["codex"]["state"]))
        self.assertEqual(2, command("use", "--host", "codex")[0])


FAKE_CLAUDE = """#!/bin/sh
if [ "$1 $2" = "plugin validate" ]; then echo '{"success":true,"manifest":{"errors":[],"warnings":[]}}'; exit 0; fi
if [ "$1" = "--version" ]; then echo '2.1.263 (Claude Code)'; exit 0; fi
printf '%s\\0' "$@" > "$CALLS/argv"
id=; previous=
for word in "$@"; do [ "$previous" = "--session-id" ] && id=$word; previous=$word; done
if [ -n "$id" ]; then
  mkdir -p "$CLAUDE_CONFIG_DIR/projects/project"
  printf '{"sessionId":"%s","cwd":"%s"}\\n' "$id" "$(pwd -P)" > "$CLAUDE_CONFIG_DIR/projects/project/$id.jsonl"
fi
"""
TIER_DENIES = ["Agent(frontier)", "Agent(sweep)", "Agent(workhorse)"]


@unittest.skipIf(os.name == "nt", "the stand-in hosts are shell scripts")
class LauncherDeliveryTests(AppDefaultsFixture, unittest.TestCase):
    """What the launcher hands a Claude process while app defaults are on, against a stand-in
    host in the temporary home."""

    def setUp(self):
        super().setUp()
        self.calls = self.root / "calls"
        self.calls.mkdir()
        os.environ["CALLS"] = str(self.calls)
        host = self.root / "stand-in-host"
        host.write_text(FAKE_CLAUDE, encoding="utf-8")
        host.chmod(0o755)
        shipped = self.profiles.read_text(encoding="utf-8")
        for name in ("claude", "codex"):
            command = f'command = "{name}"'
            self.assertIn(command, shipped)
            shipped = shipped.replace(command, f"command = {json.dumps(str(host))}")
        self.profiles.write_text(shipped, encoding="utf-8")
        project = self.root / "project"
        project.mkdir()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(project)
        spec = importlib.util.spec_from_file_location("agent_launch_under_app_defaults", SOURCE / "launch/agent-launch.py")
        self.launcher = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.launcher
        self.addCleanup(sys.modules.pop, spec.name)
        spec.loader.exec_module(self.launcher)
        self.text = str(self.claude / "rules/agent-bios.md")

    def launch(self, *words):
        """Run the launcher up to the host; returns what the host was handed and stderr."""
        (self.calls / "argv").unlink(missing_ok=True)
        replaced = []
        out, error = io.StringIO(), io.StringIO()

        def replace(command, args, env=None):
            replaced.append(list(args))
            raise SystemExit(0)

        with patch.object(self.launcher, "exec_backend", replace), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(error):
            try:
                self.assertEqual(0, self.launcher.main(["--config", str(self.profiles), *words]), error.getvalue())
            except SystemExit:
                pass
        if "--dry-run" in words:
            return json.loads(out.getvalue().splitlines()[-1])[1:], error.getvalue()
        if replaced:
            return replaced[0], error.getvalue()
        return (self.calls / "argv").read_text(encoding="utf-8").split("\0")[:-1], error.getvalue()

    @staticmethod
    def settings(argv):
        return [json.loads(value) for value in instructions_session._settings_values(argv)]

    @staticmethod
    def denies(argv):
        options = argv[:argv.index("--")] if "--" in argv else argv
        return sorted(word for word in instructions_session._denied_tools(options).split() if word.startswith("Agent("))

    def assert_given_once(self, argv):
        self.assertEqual([{"claudeMdExcludes": [self.text]}], self.settings(argv), argv)
        self.assertEqual(TIER_DENIES, self.denies(argv), argv)

    def test_a_state_folder_named_with_a_tilde_is_the_same_folder_to_every_launch(self):
        """The installer and the store read a leading tilde as the home, and so does each launch:
        it is handed what a launch under the folder's full name is handed."""
        self.use()
        kinds = {"configured": ("--preset", "balanced", "claude"), "vanilla": ("--preset", "vanilla", "claude"),
                 "no preset": ("--no-tui", "claude")}

        def options(argv):
            return sorted({word for word in argv if word.startswith("--")})

        def reviewer():
            done = subprocess.run([sys.executable, str(SOURCE / "launch/agent-launch.py"), "--config",
                                   str(self.profiles), "--run-reviewer", "claude", "a-model", "high"],
                                  input="packet", text=True, capture_output=True, timeout=60)
            self.assertEqual(0, done.returncode, done.stderr)
            return self.settings((self.calls / "argv").read_text(encoding="utf-8").split("\0")[:-1])

        named = {kind: options(self.launch(*words)[0]) for kind, words in kinds.items()}
        reviewed = reviewer()
        with patch.dict(os.environ, HOME=str(self.root), AGENT_BIOS_STATE_DIR="~/state"):
            for kind, words in kinds.items():
                with self.subTest(kind=kind):
                    argv, error = self.launch(*words)
                    self.assert_given_once(argv)
                    self.assertEqual(named[kind], options(argv))
                    self.assertNotIn("app default text", error)
            self.assertEqual(reviewed, reviewer())
        self.assertEqual([self.text], reviewed[0]["claudeMdExcludes"])

    def test_every_kind_of_session_is_handed_both_once(self):
        self.use()
        kinds = {"configured": ("--preset", "balanced", "claude"), "solo": ("--preset", "solo", "claude"),
                 "vanilla": ("--preset", "vanilla", "claude"), "no preset": ("--no-tui", "claude")}
        for kind, words in kinds.items():
            for preview in ((), ("--dry-run",)):
                if preview and kind == "no preset":
                    continue  # A preview of a bare launch is a configured one.
                with self.subTest(kind=kind, preview=bool(preview)):
                    argv, error = self.launch(*preview, *words)
                    self.assert_given_once(argv)
                    self.assertNotIn("app default text", error)
        with patch.dict(os.environ, AGENT_BIOS_PRIVATE_INSTRUCTIONS="0"):
            self.assert_given_once(self.launch("--preset", "solo", "claude")[0])

    def test_off_nothing_is_added_and_a_codex_launch_is_the_same_on_or_off(self):
        words = {"solo": ("--preset", "solo", "claude"), "vanilla": ("--preset", "vanilla", "claude"),
                 "bare": ("--no-tui", "claude"), "codex bare": ("--no-tui", "codex"),
                 "codex vanilla": ("--preset", "vanilla", "codex")}
        off = {kind: self.launch(*line)[0] for kind, line in words.items() if kind.startswith("codex")}
        for kind in ("solo", "vanilla", "bare"):
            argv = self.launch(*words[kind])[0]
            self.assertEqual(([], []), (self.settings(argv), self.denies(argv)), argv)
        (self.home / ".codex").mkdir()
        self.assertEqual("on", self.use(host="codex") and self.defaults.status()["hosts"]["codex"]["state"])
        # Roles for Codex alone tell a Claude session nothing.
        argv = self.launch(*words["solo"])[0]
        self.assertEqual(([], []), (self.settings(argv), self.denies(argv)), argv)
        self.assertEqual(["on", "on"], [entry["state"] for entry in self.defaults.use()["hosts"].values()])
        for kind, argv in off.items():
            self.assertEqual(argv, self.launch(*words[kind])[0], kind)

    def test_the_global_exclusion_and_the_app_text_share_one_settings_value_and_resume(self):
        self.use()
        argv, _ = self.launch("--preset", "solo", "--exclude-global-instructions", "claude")
        (settings,) = self.settings(argv)
        self.assertEqual([str(self.claude / "CLAUDE.md"), str(self.claude / "rules") + "/**", self.text],
                         settings["claudeMdExcludes"])
        (pin,) = (self.state / "sessions/pins/claude").iterdir()
        recorded = json.loads(pin.read_bytes())["argv"]
        self.assertNotIn(self.text, " ".join(recorded))
        resumed, _ = self.launch("--resume-session", pin.stem, "claude")
        self.assertEqual(settings, self.settings(resumed)[0])
        self.assertEqual(TIER_DENIES, self.denies(resumed))

    def test_a_dry_run_of_a_resume_prints_what_a_resume_starts_and_starts_nothing(self):
        self.launch("--preset", "balanced", "claude")
        (pin,) = (self.state / "sessions/pins/claude").iterdir()
        self.use()
        before = {path: path.read_bytes() for path in self.state.rglob("*") if path.is_file()}
        previewed, _ = self.launch("--dry-run", "--resume-session", pin.stem, "claude")
        self.assertFalse((self.calls / "argv").exists())
        self.assertEqual(before, {path: path.read_bytes() for path in self.state.rglob("*") if path.is_file()})
        resumed, _ = self.launch("--resume-session", pin.stem, "claude")
        self.assertEqual(pin.stem, previewed[previewed.index("--resume") + 1])
        self.assertEqual(resumed, previewed)

    def test_a_relative_state_directory_is_refused_with_the_path_it_stands_for(self):
        # A session's own commands inherit the variable and run in folders of their own.
        os.chdir(self.state.parent)
        meant = {self.state.name: f", or set it to {self.state.resolve()}", "": ""}
        for preset in ("solo", "vanilla"):
            for value, advice in meant.items():
                message = f"AGENT_BIOS_STATE_DIR must be an absolute path: unset it for the default place{re.escape(advice)}$"
                with self.subTest(preset=preset, value=value), \
                        patch.dict(os.environ, {"AGENT_BIOS_STATE_DIR": value}), \
                        self.assertRaisesRegex(RuntimeError, message):
                    self.launch("--preset", preset, "claude")
        self.assertFalse((self.calls / "argv").exists())
        self.assertEqual([], list((self.state / "sessions/pins/claude").glob("*")))

    def test_a_resume_follows_the_state_of_that_moment_and_leaves_the_pin_alone(self):
        for preset in ("balanced", "solo"):
            with self.subTest(preset=preset):
                self.launch("--preset", preset, "claude")
                pin = max((self.state / "sessions/pins/claude").iterdir(), key=lambda path: path.stat().st_mtime_ns)
                recorded = pin.read_bytes()
                self.use()
                self.assert_given_once(self.launch("--resume-session", pin.stem, "claude")[0])
                self.off()
                self.assertEqual([], self.settings(self.launch("--resume-session", pin.stem, "claude")[0]))
                self.assertEqual(recorded, pin.read_bytes())

    def test_a_forwarded_settings_object_keeps_its_keys(self):
        self.use()
        given = {"model": "mine", "claudeMdExcludes": ["/mine.md"]}
        merged = {"model": "mine", "claudeMdExcludes": ["/mine.md", self.text]}
        for forward in (("--settings", json.dumps(given)), (f"--settings={json.dumps(given)}",)):
            for words in (("--preset", "solo"), ("--preset", "vanilla"), ("--no-tui",)):
                with self.subTest(forward=forward, words=words):
                    argv, error = self.launch(*words, "claude", "--", *forward)
                    self.assertEqual([merged], self.settings(argv), argv)
                    self.assertEqual(TIER_DENIES, self.denies(argv))
                    self.assertNotIn("app default text", error)

    def test_a_settings_file_is_passed_on_unread(self):
        """What a settings file holds stays out of the command line, where other processes read it."""
        self.use()
        named = Path.cwd() / "mine.json"
        named.write_text(json.dumps({"env": {"A_KEY": "HELD-IN-THE-FILE"}}), encoding="utf-8")
        for forward in (("--settings", "mine.json"), ("--settings", str(named)), (f"--settings={named}",)):
            for preview in ((), ("--dry-run",)):
                with self.subTest(forward=forward, preview=bool(preview)):
                    argv, error = self.launch(*preview, "--preset", "vanilla", "claude", "--", *forward)
                    self.assertEqual(list(forward), argv[-len(forward):])
                    self.assertNotIn("HELD-IN-THE-FILE", "\0".join(argv))
                    self.assertEqual(TIER_DENIES, self.denies(argv))
                    self.assertEqual(1, error.count("also reads the app default text"), error)

    def test_settings_that_cannot_be_merged_are_passed_on_and_said(self):
        self.use()
        for forward in (("--settings", "no-such-file.json"), ("--settings", "[1]"),
                        ("--settings", '{"claudeMdExcludes":"one"}'), ("--settings", "{}", "--settings", "{}")):
            with self.subTest(forward=forward):
                argv, error = self.launch("--preset", "vanilla", "claude", "--", *forward)
                self.assertEqual(list(forward), argv[-len(forward):])
                self.assertEqual(len(forward) // 2, len(instructions_session._settings_values(argv)))
                self.assertEqual(TIER_DENIES, self.denies(argv))
                self.assertEqual(1, error.count("also reads the app default text"), error)

    def test_a_forwarded_deny_and_prompt_stay_as_they_are(self):
        self.use()
        argv, _ = self.launch("--preset", "vanilla", "claude", "--", "--disallowedTools", "Agent(sweep)", "Bash")
        self.assertEqual(TIER_DENIES, self.denies(argv))
        argv, _ = self.launch("--no-tui", "claude", "a prompt")
        self.assertEqual("a prompt", argv[-1])
        self.assert_given_once(argv)

    def test_a_path_claude_would_read_as_a_pattern_is_not_named(self):
        folder = self.root / "claude (config)"
        os.environ["CLAUDE_CONFIG_DIR"] = str(folder)
        self.defaults = AppDefaults(SOURCE, dict(os.environ))
        self.assertEqual("on", self.use()["state"])
        argv, error = self.launch("--preset", "solo", "claude")
        self.assertEqual([], self.settings(argv))
        self.assertEqual(TIER_DENIES, self.denies(argv))
        self.assertEqual(1, error.count("also reads the app default text"), error)

    def test_a_record_that_cannot_be_read_does_not_stop_a_launch(self):
        self.use()
        self.record.write_bytes(b"{")
        argv, error = self.launch("--preset", "solo", "claude")
        self.assertEqual(([], []), (self.settings(argv), self.denies(argv)))
        self.assertEqual(1, error.count("also reads the app default text"), error)

    def test_a_reviewer_leaves_the_text_out_while_on(self):
        def reviewer():
            done = subprocess.run([sys.executable, str(SOURCE / "launch/agent-launch.py"), "--config",
                                   str(self.profiles), "--run-reviewer", "claude", "a-model", "high"],
                                  input="packet", text=True, capture_output=True, timeout=60)
            self.assertEqual(0, done.returncode, done.stderr)
            return (self.calls / "argv").read_text(encoding="utf-8").split("\0")[:-1]

        off = reviewer()
        self.assertEqual(self.launcher.reviewer_argv("claude", "host", "a-model", "high", "folder")[1:], off)
        self.use()
        on = reviewer()
        (before,), (after,) = self.settings(off), self.settings(on)
        self.assertEqual({**before, "claudeMdExcludes": [self.text]}, after)
        self.assertEqual([], self.denies(on))


if __name__ == "__main__":
    unittest.main()
