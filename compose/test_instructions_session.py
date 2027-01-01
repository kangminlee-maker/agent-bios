"""Pin transitions and real installed Codex loader checks; no model turns."""
import json
import contextlib
import errno
import io
import os
import pathlib
from pathlib import Path
import re
import shutil
import sqlite3
from contextlib import closing
import subprocess
import sys
import tempfile
import time
import tomllib
import types
import unittest
import uuid
from unittest import mock

import instructions_session as session
from instructions_store import InstructionsStore


class PinTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='instructions-session-test-')
        self.root = Path(self.tmp.name)
        self.store = InstructionsStore(Path(__file__).resolve().parents[1], self.root, self.root / 'user')
        self.store.install([])
        self.snapshot = self.store.snapshot('codex')
        self.path = Path(self.snapshot['path'])

    def tearDown(self):
        self.tmp.cleanup()

    def test_prepared_intent_survives_without_pin(self):
        record = session.prepare(self.root, 'codex', self.snapshot, ['--model', 'test'])
        self.assertEqual(session.recover_activations(self.root)['pending'], [record['intent_id']])
        self.assertTrue(self.path.is_dir())
        with self.assertRaises(session.SessionError):
            session.read_pin(self.root, 'codex', 'not-observed')

    def test_observed_id_recovers_after_pin_crash(self):
        record = session.prepare(self.root, 'codex', self.snapshot, ['--model', 'test'])
        record.update(state='HOST_OBSERVED', session_id='observed-session', evidence={'method': 'test-control'})
        path = self.root / 'runtime/activations' / record['intent_id'] / 'journal.json'
        session.atomic_json(path, record)
        recovered = session.recover_activations(self.root)
        self.assertEqual(recovered['pinned'], ['observed-session'])
        pin = session.read_pin(self.root, 'codex', 'observed-session')
        self.assertEqual(pin['content_ref'], self.snapshot['content_ref'])
        self.assertEqual(json.loads(path.read_text())['state'], 'PINNED')

    def test_the_rollout_is_resolved_from_the_thread_path_then_the_index_then_not_at_all(self):
        # The three steps of the realization, each over a planted host home: F-22's resolution must
        # never rest on a time window or a cwd, so each step either names a file the host itself named
        # or hands over to the next.
        home = self.root / 'codex-home'
        sessions = home / 'sessions' / '2026' / '11' / '11'
        sessions.mkdir(parents=True)
        uuid_text = '01a1c690-591a-7eb3-a544-3fc15320efff'
        other_text = '01a1c6bb-f3d7-7a42-864d-d0a0e998792a'
        rollout = sessions / f'rollout-2026-11-11T02-45-11-{uuid_text}.jsonl'
        rollout.write_text(json.dumps({'type': 'session_meta', 'payload': {'id': 'thread-1'}}) + '\n',
                           encoding='utf-8')
        env = {'CODEX_HOME': str(home)}
        found = session.resolve_codex_rollout(self.root, uuid_text, {'path': str(rollout)}, env)
        self.assertEqual(('thread.path', uuid_text), (found['how'], found['id']))
        self.assertEqual(str(rollout.resolve()), found['path'])
        # A path alone is not an association (X r1 F2). Each of these is a rollout file that exists,
        # and none of them is PROVABLY this thread's, so each falls through to the index.
        stale = sessions / f'rollout-2026-11-10T09-00-00-{other_text}.jsonl'
        stale.write_text('{}\n', encoding='utf-8')
        fork = sessions / f'rollout-2026-11-11T02-45-11-{uuid_text}-{other_text}.jsonl'
        fork.write_text('{}\n', encoding='utf-8')
        foreign_home = self.root / 'another-home' / 'sessions'
        foreign_home.mkdir(parents=True)
        foreign = foreign_home / f'rollout-2026-11-11T02-45-11-{uuid_text}.jsonl'
        foreign.write_text('{}\n', encoding='utf-8')
        link = sessions / f'rollout-2026-11-11T02-45-12-{uuid_text}.jsonl'
        link.symlink_to(foreign)
        # The last candidate is the one every OTHER check accepts -- inside the sessions tree, one link,
        # a name carrying only this thread's id -- so that the `rollout-` name rule is what decides it.
        # Without such a file the home and link checks answer first and that rule is never tested.
        not_named = sessions / f'notes-{uuid_text}.jsonl'
        not_named.write_text('{}\n', encoding='utf-8')
        for label, candidate, rejection in (
                ("another thread's rollout", stale, "another thread's id"),
                ('a fork, whose name carries two ids', fork, 'carries 2 ids'),
                ('a link out of the configured home', link, 'outside the configured home'),
                ('a file this thread owns that is not named as a rollout', not_named,
                 'thread.path: no existing rollout file was named')):
            with self.subTest(candidate=label), contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertIsNone(session.resolve_codex_rollout(
                    self.root, uuid_text, {'path': str(candidate)}, env))
            self.assertIn(rejection, said.getvalue())
            self.assertIn('index: no existing rollout file was named', said.getvalue())
        # A path the host gives that is not a rollout hands over to the index, which names the rollout.
        # Its name carries a uuid and is not a rollout: the shape decides, not the presence of an id.
        not_a_rollout = home / 'threads' / f'thread-{uuid_text}.json'
        not_a_rollout.parent.mkdir(parents=True)
        not_a_rollout.write_text('{}', encoding='utf-8')
        with closing(sqlite3.connect(home / 'state_5.sqlite')) as index:
            index.execute('pragma journal_mode=wal')   # as the host keeps it: a direct read moves -shm
            index.execute('create table threads(id text, rollout_path text)')
            index.execute('insert into threads values (?, ?)', (uuid_text, str(rollout)))
            index.commit()
        by_index = session.resolve_codex_rollout(self.root, uuid_text, {'path': str(not_a_rollout)}, env)
        self.assertEqual(('index', uuid_text, str(rollout.resolve())),
                         (by_index['how'], by_index['id'], by_index['path']))
        # The index is read from a COPY, and the proof is that it still reads when the host's own
        # directory is not writable: a direct read-only open of a WAL database has to create `-shm`
        # and `-wal` beside it, which is both a write into a native home and a thing a read-only
        # directory refuses.
        home.chmod(0o500)
        self.addCleanup(lambda: home.exists() and home.chmod(0o700))
        unwritable = session.resolve_codex_rollout(self.root, uuid_text, {'path': str(not_a_rollout)}, env)
        self.assertEqual(('index', uuid_text), (unwritable['how'], unwritable['id']))
        self.assertEqual(['state_5.sqlite'], [path.name for path in sorted(home.glob('state_5.sqlite*'))])
        home.chmod(0o700)
        # Neither a hard link nor a sessions root pointing elsewhere makes a file this thread's, and the
        # name alone cannot say otherwise (X r2 F6).
        linked = sessions / f'rollout-2026-11-11T02-45-13-{uuid_text}.jsonl'
        os.link(rollout, linked)
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertIsNone(session.resolve_codex_rollout(self.root, uuid_text, {'path': str(linked)}, env))
        self.assertIn('it has 2 links', said.getvalue())
        linked.unlink()
        elsewhere = self.root / 'elsewhere' / 'sessions'
        elsewhere.mkdir(parents=True)
        planted = elsewhere / f'rollout-2026-11-11T02-45-14-{uuid_text}.jsonl'
        planted.write_text('{}\n', encoding='utf-8')
        pointing = self.root / 'pointing-home'
        pointing.mkdir()
        (pointing / 'sessions').symlink_to(elsewhere)
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertIsNone(session.resolve_codex_rollout(
                self.root, uuid_text, {'path': str(planted)}, {'CODEX_HOME': str(pointing)}))
        self.assertIn('resolves elsewhere', said.getvalue())
        # The authoritative database is the highest VERSION, not the last name in sort order: a
        # ten-numbered store sorts before a nine-numbered one as text (X r1 F7).
        newer = sessions / f'rollout-2026-11-12T09-00-00-{uuid_text}.jsonl'
        newer.write_text('{}\n', encoding='utf-8')
        home.chmod(0o700)
        for name, named in (('state_9.sqlite', rollout), ('state_10.sqlite', newer)):
            with closing(sqlite3.connect(home / name)) as index:
                index.execute('create table threads(id text, rollout_path text)')
                index.execute('insert into threads values (?, ?)', (uuid_text, str(named)))
                index.commit()
        self.assertEqual([home / 'state_10.sqlite', home / 'state_9.sqlite', home / 'state_5.sqlite'],
                         session.codex_state_databases(home))
        authoritative = session.resolve_codex_rollout(self.root, uuid_text, {'path': str(not_a_rollout)}, env)
        self.assertEqual((str(newer.resolve()), 'index'), (authoritative['path'], authoritative['how']))
        # And the highest database that could be read is the authority whether or not it holds the thread:
        # an older store's row for a thread the current one does not list is stale (X r2 F7).
        (home / 'state_10.sqlite').unlink()
        with closing(sqlite3.connect(home / 'state_10.sqlite')) as index:
            index.execute('create table threads(id text, rollout_path text)')
            index.execute('insert into threads values (?, ?)', (other_text, str(newer)))
            index.commit()
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertIsNone(session.resolve_codex_rollout(
                self.root, uuid_text, {'path': str(not_a_rollout)}, env))
        self.assertIn('index: no existing rollout file was named', said.getvalue())
        for name in ('state_9.sqlite', 'state_10.sqlite'):
            (home / name).unlink()
        # Neither step resolves an unknown thread, and the activation says which it tried.
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertIsNone(session.resolve_codex_rollout(self.root, other_text, {'path': None}, env))
        said_text = said.getvalue()
        self.assertIn('thread.path: no existing rollout file was named', said_text)
        self.assertIn('index: no existing rollout file was named', said_text)

    def test_a_codex_pin_says_whether_it_resolved_a_rollout_without_needing_a_host(self):
        # The keys are written whatever the seam returns, because their ABSENCE is what tells a reader
        # that a pin predates this binding (F-22). Checked here too, since the real-host case above is
        # skipped on a machine without the Codex CLI.
        record = session.prepare(self.root, 'codex', self.snapshot, ['--model', 'test'])
        self.assertIsNone(session.resolve_codex_rollout(self.root, 'thread-x', {}, {}))
        session.pin_codex_rollout(record, None)
        self.assertEqual((None, None, session.ROLLOUT_UNRESOLVED),
                         (record['rollout_path'], record['rollout_id'], record['rollout_method']))
        session.observe_and_pin(self.root, record, 'thread-x', {'method': 'test-control+' + record['rollout_method']})
        pinned = session.read_pin(self.root, 'codex', 'thread-x')
        self.assertEqual((None, None), (pinned['rollout_path'], pinned['rollout_id']))
        self.assertTrue(pinned['evidence']['method'].endswith('+rollout_unresolved'))
        resolved = session.pin_codex_rollout(dict(record), {'path': '/s/rollout-r1.jsonl', 'id': 'r1', 'how': 'index'})
        self.assertEqual(('/s/rollout-r1.jsonl', 'r1', 'index'),
                         (resolved['rollout_path'], resolved['rollout_id'], resolved['rollout_method']))

    def test_pin_cannot_reference_foreign_or_missing_snapshot(self):
        record = session.prepare(self.root, 'claude', self.snapshot, [])
        session.observe_and_pin(self.root, record, 'claude-session', {'method': 'test-control'})
        shutil.rmtree(self.path)
        with self.assertRaisesRegex(session.SessionError, 'missing'):
            session.read_pin(self.root, 'claude', 'claude-session')
        self.path.mkdir()
        pin_path = self.root / 'sessions/pins/claude/claude-session.json'
        pin = json.loads(pin_path.read_text())
        pin['snapshot_path'] = str(self.root.parent)
        session.atomic_json(pin_path, pin)
        with self.assertRaisesRegex(session.SessionError, 'unowned'):
            session.read_pin(self.root, 'claude', 'claude-session')

    def test_config_override_replaces_only_managed_key(self):
        args = ['-c', 'features.multi_agent=true', '--config=developer_instructions="old"', '-c', 'model="x"']
        result = session.replace_developer(args, 'new')
        self.assertIn('features.multi_agent=true', result)
        self.assertEqual(result.count('developer_instructions="new"'), 1)
        self.assertNotIn('--config=developer_instructions="old"', result)

    def test_a_codex_value_is_toml_that_reads_back_as_the_text(self):
        # Codex reads a -c value as TOML and takes one that is not TOML as the characters it is
        # written with, so one character TOML refuses costs the session its whole instruction text.
        # The value is ASCII, since a system hands an argument over in its locale's encoding.
        text = '한글 — 🔬 "quoted" \\ud83d \\ back\ttab\n\x7f\x01 end'
        result = session.replace_developer(['--model', 'm'], text)
        self.assertEqual(tomllib.loads('v = ' + result[-1].split('=', 1)[1])['v'], text)
        self.assertEqual(session.instruction_value(result, 'codex'), text)
        value = {'command': text, text: [text, 1, True]}
        written = session._toml_value(value)
        self.assertEqual(tomllib.loads('v = ' + written)['v'], value)
        self.assertTrue(result[-1].isascii() and written.isascii())
        # Windows hands an argument over in UTF-16, and a Korean letter there counts one, not six.
        with mock.patch.object(session, 'ARGUMENTS_ARE_UTF16', True):
            short = session.replace_developer(['--model', 'm'], text)
        self.assertEqual(text, session.instruction_value(short, 'codex'))
        self.assertIn('한글 — 🔬', short[-1])
        self.assertNotIn('\x7f', short[-1])
        # A folder name the locale cannot decode is held as a lone surrogate, which no TOML spells.
        with self.assertRaisesRegex(session.SessionError, 'developer_instructions .* not TOML'):
            session.instruction_value(session.replace_developer([], 'at /home/caf\udce9/x'), 'codex')

    def test_private_codex_cwd_overrides_fail_before_projection_or_native_access(self):
        forms = (["--cd", "/other-project"], ["--cd=/other-project"], ["-C", "/other-project"],
                 ["-C/other-project"], ["-C=/other-project"], ["--cd"], ["-C"])
        for argv in forms:
            with self.subTest(argv=argv), mock.patch.object(session, 'CodexServer') as server, \
                    mock.patch.object(session, 'recover_activations') as recovery, \
                    mock.patch.object(session.subprocess, 'call') as native, \
                    mock.patch.object(session.subprocess, 'run') as run:
                with self.assertRaisesRegex(session.SessionError, 'cd into the target directory first'):
                    session.compose_argv('not-invoked', argv, 'codex', self.snapshot, self.root, {})
                with self.assertRaisesRegex(session.SessionError, '--cd/-C'):
                    session.launch('not-invoked', argv, self.root, 'codex', self.snapshot, self.root, {})
                with self.assertRaisesRegex(session.SessionError, '--cd/-C'):
                    session.prepare(self.root, 'codex', self.snapshot, argv, self.root, {})
                with self.assertRaisesRegex(session.SessionError, '--cd/-C'):
                    session.create_codex_session('not-invoked', argv, self.root, {}, self.root, {})
                server.assert_not_called()
                recovery.assert_not_called()
                native.assert_not_called()
                run.assert_not_called()
        self.assertFalse((self.root / 'runtime/activations').exists())

    def test_directory_validation_preserves_ordinary_args_and_prompt_delimiter(self):
        for argv in (["--model", "test", "--add-dir", "/other-project", "--no-alt-screen"],
                     ["-c", 'developer_instructions="Discuss --cd and -C"'],
                     ["--", "--cd", "/other-project", "-Cattached"],
                     ["Explain the --cd option"]):
            before = list(argv)
            session.validate_working_directory_argv('codex', argv)
            self.assertEqual(before, argv)
        session.validate_working_directory_argv('claude', ["--cd", "/other-project"])

    def test_older_codex_cwd_override_pin_is_refused_before_recovery_or_native_calls(self):
        record = session.prepare(self.root, 'codex', self.snapshot, [], self.root, {})
        session.observe_and_pin(self.root, record, 'old-cwd-session', {'method': 'test-control'})
        path = self.root / 'sessions/pins/codex/old-cwd-session.json'
        stored = json.loads(path.read_text())
        for argv in (["--cd", "/other-project"], ["--cd=/other-project"], ["-Cother-project"]):
            session.atomic_json(path, {**stored, 'argv': argv})
            with self.subTest(argv=argv), mock.patch.object(session, 'CodexServer') as server, \
                    mock.patch.object(session, 'recover_activations') as recovery, \
                    mock.patch.object(session.subprocess, 'call') as native:
                with self.assertRaisesRegex(session.SessionError, '--cd/-C'):
                    session.read_pin(self.root, 'codex', 'old-cwd-session')
                with self.assertRaisesRegex(session.SessionError, '--cd/-C'):
                    session.launch('not-invoked', [], self.root, 'codex', self.snapshot,
                                   self.root, {}, resume_id='old-cwd-session')
                server.assert_not_called()
                recovery.assert_not_called()
                native.assert_not_called()

    def test_older_cwd_override_intents_remain_pending_without_native_recovery(self):
        ids = []
        for state in ('PREPARED', 'HOST_OBSERVED'):
            record = session.prepare(self.root, 'codex', self.snapshot, [], self.root, {})
            record.update(state=state, argv=['-C/other-project'], requested_session_id='old-cwd-session',
                          session_id='old-cwd-session', evidence={'method': 'test-control'})
            ids.append(record['intent_id'])
            session.atomic_json(self.root / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
        with mock.patch.object(session, 'CodexServer') as server, contextlib.redirect_stderr(io.StringIO()):
            result = session.recover_activations(self.root, command='not-invoked', host='codex', env={})
        server.assert_not_called()
        self.assertEqual(set(ids), set(result['pending']))
        self.assertEqual([], result['pinned'])
        self.assertFalse((self.root / 'sessions/pins').exists())

    def test_allowed_codex_resume_preserves_recorded_args_and_working_directory(self):
        argv = ['--model', 'test', '--add-dir', '/other-project', '--', '--cd', 'prompt-text']
        record = session.prepare(self.root, 'codex', self.snapshot, argv, self.root, {})
        session.observe_and_pin(self.root, record, 'allowed-cwd-session', {'method': 'test-control'})
        with mock.patch.object(session, 'validate_codex_hooks'), \
                mock.patch.object(session.subprocess, 'call', return_value=0) as native:
            self.assertEqual(0, session.launch('codex', [], self.root, 'codex', self.snapshot,
                                               self.root, {}, resume_id='allowed-cwd-session'))
        self.assertEqual(['codex', 'resume', 'allowed-cwd-session', *argv], native.call_args.args[0])
        self.assertEqual(str(self.root.resolve()), native.call_args.kwargs['cwd'])

    def test_the_session_does_not_start_beside_a_codex_server_still_running(self):
        # the launcher's SIGTERM and SIGHUP reach the user's session unchanged only while it owns no server
        record = session.prepare(self.root, 'codex', self.snapshot, ['--model', 'test'], self.root, {})
        session.observe_and_pin(self.root, record, 'beside-a-server', {'method': 'test-control'})
        protocol = session.codex_protocol_for(session.__file__)
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True)
        owned = protocol.Owned(child)
        try:
            with mock.patch.object(session, 'validate_codex_hooks'), \
                    mock.patch.object(session.subprocess, 'call', return_value=0) as native:
                with self.assertRaisesRegex(session.SessionError, rf'still running \(process {child.pid}\)'):
                    session.launch('codex', [], self.root, 'codex', self.snapshot, self.root, {},
                                   resume_id='beside-a-server')
            native.assert_not_called()
        finally:
            owned.end(0.5)
        self.assertEqual([], protocol.unreaped())

    def test_relative_launch_cwd_is_pinned_before_caller_moves(self):
        first, second = self.root / 'first', self.root / 'second'
        (first / 'project').mkdir(parents=True)
        (second / 'project').mkdir(parents=True)
        original = Path.cwd()
        try:
            os.chdir(first)
            record = session.prepare(self.root, 'claude', self.snapshot, [], Path('project'), {})
            session.observe_and_pin(self.root, record, 'cwd-session', {'method': 'test-control'})
            os.chdir(second)
            with mock.patch.object(session.subprocess, 'call', return_value=0) as native:
                session.launch('not-invoked', [], self.root, 'claude', {}, env={}, resume_id='cwd-session')
            self.assertEqual(native.call_args.kwargs['cwd'], str((first / 'project').resolve()))
            self.assertEqual(record['cwd'], str((first / 'project').resolve()))
        finally:
            os.chdir(original)

    def test_malformed_environment_cannot_fall_back_to_callers_values(self):
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root, {})
        for variables in ({'CLAUDE_CONFIG_DIR': None}, {'CLAUDE_CONFIG_DIR': {'state': 'unset'}},
                          {'CLAUDE_CONFIG_DIR': {'state': 'set', 'value': ''}}):
            with self.subTest(variables=variables), self.assertRaises(session.SessionError):
                session.restore_environment({**record, 'environment': {'schema_version': 1, 'variables': variables}}, {'CLAUDE_CONFIG_DIR': 'caller'})

    def test_legacy_relative_cwd_journals_stay_pending_without_host_access(self):
        expected = {'claude': set(), 'codex': set()}
        for host in ('claude', 'codex'):
            for state in ('PREPARED', 'HOST_OBSERVED'):
                record = session.prepare(self.root, host, self.snapshot, [], self.root, {})
                expected[host].add(record['intent_id'])
                record.update(cwd='relative-project', state=state, requested_session_id='legacy-relative-session',
                              session_id='legacy-relative-session', evidence={'method': 'test-control'})
                session.atomic_json(self.root / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
        with mock.patch.object(session, 'claude_evidence') as claude, mock.patch.object(session, 'CodexServer') as codex:
            for host in ('claude', 'codex', None):
                result = session.recover_activations(self.root, command='not-invoked', host=host, env={})
                wanted = expected[host] if host else expected['claude'] | expected['codex']
                self.assertEqual(set(result['pending']), wanted)
                self.assertEqual(result['pinned'], [])
        claude.assert_not_called()
        codex.assert_not_called()
        self.assertFalse((self.root / 'sessions/pins').exists())

    def test_journal_identity_cannot_redirect_recovery_writes(self):
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root, {})
        path = self.root / 'runtime/activations' / record['intent_id'] / 'journal.json'
        record.update(intent_id='../..', state='HOST_OBSERVED', session_id='wrong-directory-session', evidence={})
        session.atomic_json(path, record)
        with self.assertRaisesRegex(session.SessionError, 'identity'):
            session.recover_activations(self.root, env={})
        self.assertFalse((self.root / 'journal.json').exists())

    def test_legacy_symlink_cwd_cannot_follow_a_retargeted_directory(self):
        first, second, link = self.root / 'a', self.root / 'b', self.root / 'alias'
        first.mkdir(); second.mkdir(); link.symlink_to(first, target_is_directory=True)
        record = session.prepare(self.root, 'claude', self.snapshot, [], link, {})
        self.assertEqual(record['cwd'], str(first.resolve()))
        record.update(cwd=str(link), state='HOST_OBSERVED', session_id='legacy-symlink-session', evidence={})
        session.atomic_json(self.root / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
        link.unlink(); link.symlink_to(second, target_is_directory=True)
        with mock.patch.object(session, 'claude_evidence') as evidence:
            result = session.recover_activations(self.root, env={})
        evidence.assert_not_called()
        self.assertEqual(result['pending'], [record['intent_id']])
        self.assertEqual(result['pinned'], [])

    def test_prepared_claude_recovers_only_exact_native_evidence(self):
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native)}
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root, env)
        record['requested_session_id'] = '11111111-1111-4111-8111-111111111111'
        journal = self.root / 'runtime/activations' / record['intent_id'] / 'journal.json'
        session.atomic_json(journal, record)
        trace = native / 'projects/project' / (record['requested_session_id'] + '.jsonl')
        trace.parent.mkdir(parents=True)
        trace.write_text(json.dumps({'sessionId': 'unrelated-session', 'cwd': str(self.root)}) + '\n')
        self.assertEqual(session.recover_activations(self.root, env=env)['pinned'], [])
        trace.write_text(json.dumps({'sessionId': record['requested_session_id'], 'cwd': str(self.root)}) + '\n')
        recovered = session.recover_activations(self.root, env=env)
        self.assertEqual(recovered['pinned'], [record['requested_session_id']])
        self.assertEqual(session.read_pin(self.root, 'claude', record['requested_session_id'])['content_ref'], self.snapshot['content_ref'])

    def test_claude_profile_sharing_the_default_projects_directory(self):
        home = self.root / 'account'
        profile = home / 'profiles' / 'one'
        profile.mkdir(parents=True)
        projects = home / '.claude' / 'projects'
        projects.mkdir(parents=True)
        (profile / 'projects').symlink_to(projects, target_is_directory=True)
        env = {'HOME': str(home), 'CLAUDE_CONFIG_DIR': str(profile)}
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root, env)
        requested = '11111111-1111-4111-8111-111111111111'
        record['requested_session_id'] = requested
        session.atomic_json(self.root / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
        trace = projects / 'project' / f'{requested}.jsonl'
        trace.parent.mkdir()
        trace.write_text(json.dumps({'sessionId': requested}) + '\n'
                         + json.dumps({'sessionId': requested, 'cwd': str(profile)}) + '\n')
        self.assertIsNone(session.claude_evidence(record, env))
        with trace.open('a') as out:
            out.write(json.dumps({'sessionId': requested, 'cwd': str(self.root)}) + '\n')
        journal = self.root / 'runtime/activations' / record['intent_id'] / 'journal.json'
        before = journal.read_bytes()
        with mock.patch.object(session, 'claude_evidence', side_effect=AssertionError('unexpected Claude lookup')):
            other = session.recover_activations(self.root, host='codex', env=env)
        self.assertEqual(other, {'pinned': [], 'pending': []})
        self.assertEqual(journal.read_bytes(), before)
        result = session.recover_activations(self.root, host='claude', env=env)
        self.assertEqual(result, {'pinned': [requested], 'pending': []})
        pin = session.read_pin(self.root, 'claude', requested)
        self.assertEqual(pin['evidence']['path'], str(trace))
        self.assertEqual(session.restore_environment(pin, env)['CLAUDE_CONFIG_DIR'], str(profile))

    def test_other_transcript_links_remain_pending_without_blocking_launch_recovery(self):
        profile = self.root / 'profile'
        profile.mkdir()
        env = {'HOME': str(self.root), 'CLAUDE_CONFIG_DIR': str(profile)}
        pending = session.prepare(self.root, 'claude', self.snapshot, [], self.root, env)
        requested = '22222222-2222-4222-8222-222222222222'
        pending['requested_session_id'] = requested
        session.atomic_json(self.root / 'runtime/activations' / pending['intent_id'] / 'journal.json', pending)
        foreign = self.root / 'other' / 'project' / f'{requested}.jsonl'
        foreign.parent.mkdir(parents=True)
        foreign.write_text(json.dumps({'sessionId': requested, 'cwd': str(self.root)}) + '\n')
        link = profile / 'projects'
        link.symlink_to(foreign.parent.parent, target_is_directory=True)
        result = session.recover_activations(self.root, env=env)
        self.assertEqual(result, {'pinned': [], 'pending': [pending['intent_id']]})
        link.unlink()
        link.mkdir()
        (link / 'linked-project').symlink_to(foreign.parent, target_is_directory=True)
        (link / 'own-project').mkdir()
        (link / 'own-project' / foreign.name).symlink_to(foreign)
        self.assertIsNone(session.claude_evidence(pending, env))
        fresh = session.prepare(self.root, 'claude', self.snapshot, [], self.root, env)
        fresh['requested_session_id'] = '33333333-3333-4333-8333-333333333333'
        session.atomic_json(self.root / 'runtime/activations' / fresh['intent_id'] / 'journal.json', fresh)
        other = link / 'own-project' / (fresh['requested_session_id'] + '.jsonl')
        other.write_text(json.dumps({'sessionId': fresh['requested_session_id'], 'cwd': str(self.root)}) + '\n')
        result = session.recover_activations(self.root, env=env)
        self.assertEqual(result, {'pinned': [fresh['requested_session_id']], 'pending': [pending['intent_id']]})

    def _launch_fresh_claude(self, command, env, argv=()):
        with mock.patch.object(session, 'compose_argv', return_value=list(argv)), \
                mock.patch.object(session, 'validate_claude_plugins'), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            status = session.launch(command, [], self.root, 'claude', self.snapshot, self.root, env)
        return status, err.getvalue()

    def test_claude_exit_without_transcript_closes_its_activation(self):
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nexit 0\n')
        fake.chmod(0o755)
        status, err = self._launch_fresh_claude(str(fake), env)
        self.assertEqual(status, 0)
        self.assertIn('exited without creating session', err)
        self.assertEqual(list((self.root / 'runtime/activations').glob('*/journal.json')), [])
        self.assertEqual(session.recover_activations(self.root, env=env), {'pinned': [], 'pending': []})
        self.assertTrue(self.path.is_dir())

    def test_a_session_claude_started_in_the_background_is_said_to_run(self):
        env = {'CLAUDE_CONFIG_DIR': str(self.root / 'native'), 'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nexit "${FAKE_STATUS:-0}"\n')
        fake.chmod(0o755)
        for option in ('--bg', '--background'):
            status, err = self._launch_fresh_claude(str(fake), env, [option, 'task'])
            self.assertEqual(status, 0)
            self.assertIn('runs in the background with the instructions of this launch', err)
            self.assertIn('claude attach', err)
            self.assertNotIn('without creating', err)
            self.assertEqual(list((self.root / 'runtime/activations').glob('*/journal.json')), [])
        # One that failed, and the word behind the end of the options, which is a prompt.
        for argv, failed in ((['--bg', 'task'], '1'), (['--', '--bg'], '0')):
            status, err = self._launch_fresh_claude(str(fake), {**env, 'FAKE_STATUS': failed}, argv)
            self.assertEqual(status, int(failed))
            self.assertIn('exited without creating session', err)

    def test_a_new_session_pin_holds_the_launch_environment_it_was_started_with(self):
        native = self.root / 'recorded-launch'
        native.mkdir()
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', ''),
               'TRACE_CWD': str(self.root)}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nmkdir -p "$CLAUDE_CONFIG_DIR/projects/project"\n'
                        'printf \'{"sessionId":"%s","cwd":"%s"}\\n\' "$2" "$TRACE_CWD" '
                        '> "$CLAUDE_CONFIG_DIR/projects/project/$2.jsonl"\n')
        fake.chmod(0o755)
        carried = {'AGENT_LAUNCH_REVIEW': '{"schema":1}'}
        pins = self.root / 'sessions' / 'pins' / 'claude'
        before = set(pins.glob('*.json'))
        with mock.patch.object(session, 'compose_argv', return_value=[]), \
                mock.patch.object(session, 'validate_claude_plugins'), \
                contextlib.redirect_stderr(io.StringIO()):
            status = session.launch(str(fake), [], self.root, 'claude', self.snapshot, self.root, env,
                                    launch_environment=carried)
        self.assertEqual(status, 0)
        made = sorted(set(pins.glob('*.json')) - before)
        self.assertEqual(1, len(made))
        self.assertEqual(carried, session.pinned_launch_environment(self.root, 'claude', made[0].stem))

    def test_claude_exit_with_a_refused_transcript_retains_its_activation(self):
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nmkdir -p "$CLAUDE_CONFIG_DIR/projects/project"\n'
                        'printf \'{"sessionId":"%s","cwd":"%s"}\\n\' "$2" "$TRACE_CWD" '
                        '> "$CLAUDE_CONFIG_DIR/projects/project/$2.jsonl"\n')
        fake.chmod(0o755)
        for name, trace_cwd in (('foreign-cwd', '/'), ('linked-projects', str(self.root))):
            with self.subTest(name):
                native = self.root / name
                native.mkdir()
                if name == 'linked-projects':
                    target = self.root / 'elsewhere'
                    target.mkdir()
                    (native / 'projects').symlink_to(target, target_is_directory=True)
                env = {'HOME': str(self.root), 'CLAUDE_CONFIG_DIR': str(native), 'TRACE_CWD': trace_cwd,
                       'PATH': os.environ.get('PATH', '')}
                before = set((self.root / 'runtime/activations').glob('*/journal.json'))
                status, err = self._launch_fresh_claude(str(fake), env)
                self.assertEqual(status, 0)
                self.assertEqual(len(list(native.glob('projects/*/*.jsonl'))), 1)
                self.assertIn('retained for recovery', err)
                self.assertNotIn('exited without creating session', err)
                after = set((self.root / 'runtime/activations').glob('*/journal.json'))
                self.assertEqual(len(after - before), 1)

    def test_claude_transcript_written_at_exit_is_pinned_not_closed(self):
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        real_evidence = session.claude_evidence
        calls = []

        def evidence_after_first_poll(record, env):
            calls.append(record['requested_session_id'])
            return None if len(calls) == 1 else real_evidence(record, env)

        class ExitedChild:
            def __init__(self, args, cwd, env):
                session_id = args[args.index('--session-id') + 1]
                trace = native / 'projects/project' / f'{session_id}.jsonl'
                trace.parent.mkdir(parents=True)
                trace.write_text(json.dumps({'sessionId': session_id, 'cwd': str(cwd)}) + '\n')
                self.returncode = 0

            def poll(self):
                return 0

        with mock.patch.object(session, 'claude_evidence', side_effect=evidence_after_first_poll), \
                mock.patch.object(session.subprocess, 'Popen', ExitedChild):
            status, err = self._launch_fresh_claude('fake-claude', env)
        self.assertEqual(status, 0)
        self.assertEqual(len(calls), 2)
        self.assertNotIn('exited without creating session', err)
        self.assertEqual(session.read_pin(self.root, 'claude', calls[0])['content_ref'], self.snapshot['content_ref'])

    def test_claude_exit_keeps_the_activation_when_the_config_folder_link_moved(self):
        # The configuration folder is a link, and it is pointed at another folder while the
        # session runs. The transcript is in the folder the session started in, where the
        # exit check no longer looks; with the link put back, recovery pins the session.
        # The folder is reached both ways Claude reaches it: named by CLAUDE_CONFIG_DIR, and
        # as `.claude` under HOME with that variable unset.
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nrm "$LINK"\nln -s "$NEW" "$LINK"\n'
                        'mkdir -p "$OLD/projects/project"\n'
                        'printf \'{"sessionId":"%s","cwd":"%s"}\\n\' "$2" "$TRACE_CWD" '
                        '> "$OLD/projects/project/$2.jsonl"\n')
        fake.chmod(0o755)
        activations = self.root / 'runtime/activations'
        for reached in ('named by CLAUDE_CONFIG_DIR', 'the default under HOME'):
            with self.subTest(reached):
                base = self.root / reached.split()[0]
                home, old, new = base / 'home', base / 'profile-a', base / 'profile-b'
                for folder in (home, old, new):
                    folder.mkdir(parents=True)
                named = reached.startswith('named')
                link = base / 'config-link' if named else home / '.claude'
                link.symlink_to(old, target_is_directory=True)
                env = {'HOME': str(home), 'LINK': str(link), 'OLD': str(old), 'NEW': str(new),
                       'TRACE_CWD': str(self.root.resolve()), 'PATH': os.environ.get('PATH', '')}
                if named:
                    env['CLAUDE_CONFIG_DIR'] = str(link)
                before = set(activations.glob('*/journal.json'))
                status, err = self._launch_fresh_claude(str(fake), env)
                self.assertEqual(status, 0)
                self.assertEqual(link.resolve(), new.resolve())
                self.assertIn('retained for recovery', err)
                self.assertNotIn('exited without creating session', err)
                journals = list(set(activations.glob('*/journal.json')) - before)
                self.assertEqual(len(journals), 1)
                requested = json.loads(journals[0].read_text())['requested_session_id']
                link.unlink()
                link.symlink_to(old, target_is_directory=True)
                self.assertEqual(session.recover_activations(self.root, env=env),
                                 {'pinned': [requested], 'pending': []})

    def _aged(self, record, age):
        """The journal of an activation, written as one made `age` seconds ago."""
        record['created'] = time.time() - age
        session.atomic_json(self.root / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
        return record

    def _prepared_claude(self, native, age):
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root.resolve(),
                                 {'CLAUDE_CONFIG_DIR': str(native)})
        record['requested_session_id'] = str(uuid.uuid4())
        return self._aged(record, age)

    def _recover(self, env, host='claude'):
        with contextlib.redirect_stderr(io.StringIO()) as captured:
            result = session.recover_activations(self.root, host=host, env=env)
        return result, captured.getvalue()

    def test_recovery_closes_an_old_activation_whose_session_wrote_nothing(self):
        # The launcher was killed while its untouched Claude was open, so nothing closed the
        # activation. A day on, the first launch of Claude closes it and says so once.
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native)}
        activations = self.root / 'runtime/activations'
        (native / 'projects').mkdir(parents=True)
        for name in ('an empty projects folder', 'projects without the session'):
            with self.subTest(name):
                if name.startswith('projects'):
                    (native / 'projects/project').mkdir()
                    (native / 'projects/project/another-session.jsonl').write_text('{}\n')
                orphan = self._prepared_claude(native, 25 * 3600)
                recent = self._prepared_claude(native, 3600)
                result, err = self._recover(env)
                self.assertEqual(result, {'pinned': [], 'pending': [recent['intent_id']]})
                self.assertIn(f"activation {orphan['intent_id']} closed", err)
                self.assertFalse((activations / orphan['intent_id']).exists())
                self.assertEqual(self._recover(env), (result, ''))
                shutil.rmtree(activations / recent['intent_id'])

    def test_recovery_keeps_an_old_activation_a_transcript_may_belong_to(self):
        # What the exit check keeps, age does not close: a transcript that is there and is
        # refused, a configuration folder that is not the one recorded, a projects folder that
        # cannot be listed, and a record of the other host or with no time in it. Nor does it
        # close where the folder is out of reach, as on a volume that is not mounted, or where
        # the record itself is refused.
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native)}
        activations = self.root / 'runtime/activations'

        def refused(record):
            trace = native / 'projects/project' / f"{record['requested_session_id']}.jsonl"
            trace.parent.mkdir(parents=True)
            trace.write_text(json.dumps({'sessionId': record['requested_session_id'], 'cwd': '/'}) + '\n')

        def moved(record):
            record['config_home'] = str(self.root / 'the-folder-it-started-in')

        def unlisted(record):
            (native / 'projects').rmdir()
            (native / 'projects').write_text('not a folder')

        def codex(record):
            record['host'] = 'codex'
            record['environment'] = session.environment_provenance('codex', {'CODEX_HOME': str(native)})

        def untimed(record):
            record.pop('created')

        def no_folder_recorded(record):
            record.pop('config_home')

        def unmounted(record):
            shutil.rmtree(native)

        def mount_point_left(record):
            shutil.rmtree(native / 'projects')

        def refused_choice(record):
            record['include_global_instructions'] = False

        def refused_id(record):
            record['requested_session_id'] = '../x'

        for change in (refused, moved, unlisted, codex, untimed, no_folder_recorded, unmounted, mount_point_left,
                       refused_choice, refused_id):
            with self.subTest(change.__name__):
                (native / 'projects').mkdir(parents=True)
                record = self._prepared_claude(native, 25 * 3600)
                change(record)
                session.atomic_json(activations / record['intent_id'] / 'journal.json', record)
                result, _ = self._recover(env, host=record['host'])
                self.assertEqual(result, {'pinned': [], 'pending': [record['intent_id']]})
                shutil.rmtree(activations / record['intent_id'])
                shutil.rmtree(native, ignore_errors=True)

    def test_recovery_closes_an_old_activation_once_its_configuration_link_is_back(self):
        # Kept at the exit because the link led elsewhere, and that session wrote nothing.
        old, new, link = self.root / 'profile-a', self.root / 'profile-b', self.root / 'config-link'
        for folder in (old, new):
            (folder / 'projects').mkdir(parents=True)
        link.symlink_to(old, target_is_directory=True)
        env = {'CLAUDE_CONFIG_DIR': str(link)}
        record = self._prepared_claude(link, 25 * 3600)
        link.unlink()
        link.symlink_to(new, target_is_directory=True)
        self.assertEqual(self._recover(env)[0], {'pinned': [], 'pending': [record['intent_id']]})
        link.unlink()
        link.symlink_to(old, target_is_directory=True)
        self.assertEqual(self._recover(env)[0], {'pinned': [], 'pending': []})

    def test_an_open_session_outlives_the_closing_of_its_activation(self):
        # A session left open and untouched for over a day, whose launcher still runs, when
        # another launch closes its activation. Its first turn makes the record again and pins
        # it; left untouched to its end, its launcher finds the activation closed.
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        activations = self.root / 'runtime/activations'
        for used in (True, False):
            with self.subTest(used=used):
                (native / 'projects').mkdir(parents=True)
                class OpenClaude:
                    returncode = None

                    def __init__(child, args, cwd, env):
                        child.requested, child.polls = args[args.index('--session-id') + 1], 0

                    def poll(child):
                        child.polls += 1
                        if child.polls == 1:
                            journal, = activations.glob('*/journal.json')
                            self._aged(json.loads(journal.read_text()), 25 * 3600)
                            self.assertEqual(session.recover_activations(self.root, host='claude', env=env),
                                             {'pinned': [], 'pending': []})
                            self.assertFalse(journal.parent.exists())
                            if used:
                                trace = native / 'projects/project' / f'{child.requested}.jsonl'
                                trace.parent.mkdir(parents=True)
                                trace.write_text(json.dumps({'sessionId': child.requested,
                                                             'cwd': str(self.root.resolve())}) + '\n')
                        if child.polls == 3:
                            child.returncode = 0
                        return child.returncode

                with mock.patch.object(session.subprocess, 'Popen', OpenClaude):
                    status, err = self._launch_fresh_claude('fake-claude', env)
                self.assertEqual(status, 0)
                self.assertNotIn('could not be', err)
                journals = [json.loads(journal.read_text()) for journal in activations.glob('*/journal.json')]
                self.assertEqual([journal['state'] for journal in journals], ['PINNED'] if used else [])
                if used:
                    session.read_pin(self.root, 'claude', journals[0]['session_id'])
                    shutil.rmtree(activations / journals[0]['intent_id'])
                    shutil.rmtree(native)

    def test_recovery_passes_an_activation_another_launcher_closed(self):
        # Two launchers at once: one lists the activations, the other closes its untouched
        # Claude session's activation before the first reads it. The listing launcher has
        # its own work to do and the vanished record is no part of it.
        # A launch of either host reads every journal before it keeps its own host's, so
        # the Codex launch meets the vanished Claude record as well.
        kept = session.prepare(self.root, 'claude', self.snapshot, [])
        activations = self.root / 'runtime/activations'
        real_read = Path.read_text
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        for host, pending in (('claude', [kept['intent_id']]), ('codex', [])):
            with self.subTest(host):
                closed = session.prepare(self.root, 'claude', self.snapshot, [])

                def read_after_the_other_launcher_closed_it(path, *args, **kwargs):
                    if path.parent.name == closed['intent_id']:
                        shutil.rmtree(path.parent)
                    return real_read(path, *args, **kwargs)

                with mock.patch.object(Path, 'read_text', read_after_the_other_launcher_closed_it):
                    result = session.recover_activations(self.root, host=host, env=env)
                self.assertEqual(result, {'pinned': [], 'pending': pending})
                self.assertFalse((activations / closed['intent_id']).exists())

    def test_claude_exit_status_survives_an_activation_that_cannot_be_removed(self):
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nexit 3\n')
        fake.chmod(0o755)
        # An error of the base class: the status survives whatever the system refused.
        with mock.patch.object(session.shutil, 'rmtree', side_effect=OSError(errno.EIO, 'Input/output error')):
            status, err = self._launch_fresh_claude(str(fake), env)
        self.assertEqual(status, 3)
        self.assertIn('could not be removed and stays pending', err)
        self.assertNotIn('closed', err)
        journals = list((self.root / 'runtime/activations').glob('*/journal.json'))
        self.assertEqual(len(journals), 1)
        self.assertEqual(session.recover_activations(self.root, env=env)['pending'], [journals[0].parent.name])

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'root writes where the mode forbids it')
    def test_claude_exit_reports_an_activation_closed_when_only_its_folder_is_left(self):
        # The folder that holds the activations cannot be written, so the removal deletes
        # the journal and then fails on the activation's own folder. Nothing is pending
        # then, and the report says the activation is closed with its folder left.
        native = self.root / 'native'
        activations = self.root / 'runtime/activations'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'ACTIVATIONS': str(activations),
               'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nchmod 555 "$ACTIVATIONS"\nexit 3\n')
        fake.chmod(0o755)
        try:
            status, err = self._launch_fresh_claude(str(fake), env)
        finally:
            activations.chmod(0o755)
        self.assertEqual(status, 3)
        self.assertIn('closed, and its folder could not be removed', err)
        self.assertNotIn('stays pending', err)
        self.assertEqual(list(activations.glob('*/journal.json')), [])
        self.assertEqual(len(list(activations.iterdir())), 1)
        self.assertEqual(session.recover_activations(self.root, env=env), {'pinned': [], 'pending': []})

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'root writes where the mode forbids it')
    def test_a_pin_that_cannot_be_written_leaves_claude_running(self):
        # The host writes its transcript and the launcher cannot write the pin. The session
        # is the person's: it runs to its own end with its own status, the failure is said
        # once, and a later launch pins the session from the activation that stayed.
        native = self.root / 'native'
        activations = self.root / 'runtime/activations'
        marker = self.root / 'reached-its-end'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'ACTIVATIONS': str(activations), 'MARKER': str(marker),
               'TRACE_CWD': str(self.root.resolve()), 'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nchmod 500 "$ACTIVATIONS"/*\n'
                        'mkdir -p "$CLAUDE_CONFIG_DIR/projects/project"\n'
                        'printf \'{"sessionId":"%s","cwd":"%s"}\\n\' "$2" "$TRACE_CWD" '
                        '> "$CLAUDE_CONFIG_DIR/projects/project/$2.jsonl"\n'
                        'sleep 1\n: > "$MARKER"\nexit 3\n')
        fake.chmod(0o755)
        try:
            status, err = self._launch_fresh_claude(str(fake), env)
        finally:
            for folder in activations.iterdir():
                folder.chmod(0o700)
        self.assertEqual(status, 3)
        self.assertTrue(marker.exists(), 'the host was ended before it reached its end')
        self.assertEqual(err.count('could not be kept'), 1, err)
        self.assertIn('PermissionError', err)
        self.assertNotIn('Traceback', err)
        journals = list(activations.glob('*/journal.json'))
        self.assertEqual(len(journals), 1)
        requested = json.loads(journals[0].read_text())['requested_session_id']
        self.assertEqual(session.recover_activations(self.root, env=env), {'pinned': [requested], 'pending': []})

    def test_a_working_directory_replaced_by_a_link_leaves_claude_running(self):
        # The evidence check refuses a working directory that became a link while the host
        # runs. The refusal is the launcher's own: the host runs on and its status comes back.
        native = self.root / 'native'
        work = self.root / 'work'
        work.mkdir()
        marker = self.root / 'reached-its-end'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'WORK': str(work.resolve()), 'MARKER': str(marker),
               'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nmv "$WORK" "$WORK.real"\nln -s "$WORK.real" "$WORK"\n'
                        'sleep 1\n: > "$MARKER"\nexit 3\n')
        fake.chmod(0o755)
        with mock.patch.object(session, 'compose_argv', return_value=[]), \
                mock.patch.object(session, 'validate_claude_plugins'), \
                contextlib.redirect_stderr(io.StringIO()) as captured:
            status = session.launch(str(fake), [], self.root, 'claude', self.snapshot, work, env)
        err = captured.getvalue()
        self.assertEqual(status, 3)
        self.assertTrue(marker.exists(), 'the host was ended before it reached its end')
        self.assertEqual(err.count('could not be kept'), 1, err)
        self.assertIn('no longer canonical', err)
        journals = list((self.root / 'runtime/activations').glob('*/journal.json'))
        self.assertEqual(len(journals), 1)
        self.assertEqual(session.recover_activations(self.root, env=env)['pending'], [journals[0].parent.name])

    def test_a_record_failure_after_claude_exited_returns_the_status_claude_gave(self):
        # The transcript lands between the last poll and the exit, and the record of it fails:
        # by the pin's write, or by the evidence check. Claude's status is what comes back.
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}

        class ExitedChild:
            def __init__(self, args, cwd, env):
                self.returncode = 3

            def poll(self):
                return 3

        refused = session.SessionError('session working directory is no longer canonical')
        for name, patches in (
                ('the pin is not written', {'claude_evidence': [None, {'method': 'native-session-log'}],
                                            'observe_and_pin': PermissionError(errno.EACCES, 'Permission denied')}),
                ('the evidence check refuses', {'claude_evidence': [None, refused]})):
            with self.subTest(name), contextlib.ExitStack() as stack:
                for target, effect in patches.items():
                    stack.enter_context(mock.patch.object(session, target, side_effect=effect))
                stack.enter_context(mock.patch.object(session.subprocess, 'Popen', ExitedChild))
                before = set((self.root / 'runtime/activations').glob('*/journal.json'))
                status, err = self._launch_fresh_claude('fake-claude', env)
                self.assertEqual(status, 3)
                self.assertEqual(err.count('could not be kept'), 1, err)
                self.assertIn('stays pending', err)
                left = set((self.root / 'runtime/activations').glob('*/journal.json')) - before
                self.assertEqual(len(left), 1)
                # The next case starts with nothing to recover, so its launch reads no evidence first.
                shutil.rmtree(left.pop().parent)

    def test_a_host_a_signal_ended_gives_the_status_a_shell_gives(self):
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\nkill -TERM $$\n')
        fake.chmod(0o755)
        status, _ = self._launch_fresh_claude(str(fake), env)
        self.assertEqual(status, 143)
        # A resume and a Codex session return through the same reading of the host's status.
        record = session.prepare(self.root, 'codex', self.snapshot, [])
        session.observe_and_pin(self.root, record, 'signalled-session', {'method': 'test-control'})
        def a_thread_was_made(command, argv, state_root, record, cwd, env):
            record['session_id'] = 'started-session'

        with mock.patch.object(session.subprocess, 'call', return_value=-15), \
                mock.patch.object(session, 'validate_codex_hooks'), \
                mock.patch.object(session, 'create_codex_session', side_effect=a_thread_was_made), \
                mock.patch.object(session, 'compose_argv', return_value=[]), \
                contextlib.redirect_stderr(io.StringIO()):
            resumed = session.launch('codex', [], self.root, 'codex', {}, resume_id='signalled-session')
            started = session.launch('codex', [], self.root, 'codex', self.snapshot, self.root, {})
        self.assertEqual((resumed, started), (143, 143))

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'root reads where the mode forbids it')
    def test_recovery_passes_over_a_record_it_cannot_read_and_says_why(self):
        # One activation whose journal cannot be read, or holds no JSON, is that activation's
        # trouble: a launch of either host lists it as pending with the reason and goes on.
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        activations = self.root / 'runtime/activations'
        for name, damage, reason in (
                ('unreadable', lambda journal: journal.chmod(0o000), 'PermissionError'),
                ('no JSON', lambda journal: journal.write_text('{"intent_id": '), 'JSONDecodeError')):
            with self.subTest(name):
                record = session.prepare(self.root, 'claude', self.snapshot, [])
                journal = activations / record['intent_id'] / 'journal.json'
                damage(journal)
                try:
                    for host in ('claude', 'codex'):
                        with contextlib.redirect_stderr(io.StringIO()) as captured:
                            result = session.recover_activations(self.root, host=host, env=env)
                        self.assertEqual(result, {'pinned': [], 'pending': [record['intent_id']]})
                        self.assertIn(f"activation {record['intent_id']} remains pending: {reason}",
                                      captured.getvalue())
                finally:
                    shutil.rmtree(journal.parent)

    def test_recovery_passes_over_a_codex_activation_whose_working_directory_is_gone(self):
        # The app server cannot start in a folder that is gone. The system's error is that
        # activation's reason to stay pending, and later Codex launches go on.
        gone = self.root / 'gone'
        gone.mkdir()
        record = session.prepare(self.root, 'codex', self.snapshot, [], gone.resolve())
        record['requested_session_id'] = 'thread-of-a-removed-folder'
        session.atomic_json(self.root / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
        gone.rmdir()
        protocol = session.codex_protocol_for(session.__file__)
        with mock.patch.object(protocol, 'ensure_schema'), \
                contextlib.redirect_stderr(io.StringIO()) as captured:
            result = session.recover_activations(self.root, command=sys.executable, host='codex',
                                                 env={'PATH': os.environ.get('PATH', '')})
        self.assertEqual(result, {'pinned': [], 'pending': [record['intent_id']]})
        self.assertIn(f"activation {record['intent_id']} remains pending: FileNotFoundError", captured.getvalue())

    def test_recovery_passes_over_an_activation_its_pin_or_snapshot_refuses(self):
        # The pin was written and the journal's last write was not, so recovery meets the pin
        # again. What refuses it there is that activation's trouble, and the launch goes on.
        env = {'CLAUDE_CONFIG_DIR': str(self.root / 'native'), 'PATH': os.environ.get('PATH', '')}
        snapshot = pathlib.Path(self.snapshot['path'])
        aside = self.root / 'aside'

        def another_activation(pin):
            pin.write_text(json.dumps({**json.loads(pin.read_text()), 'intent_id': 'f' * 32}))

        for name, damage, reason in (
                ('the pin holds no JSON', lambda pin: pin.write_text('{"host": '), 'JSONDecodeError'),
                ('the pin is of another activation', another_activation, 'SessionError'),
                ('the snapshot was edited', lambda pin: next(
                    f for f in sorted(snapshot.rglob('*')) if f.is_file()).write_text('edited'), 'Error'),
                ('the snapshot is gone', lambda pin: shutil.rmtree(snapshot), 'SessionError')):
            with self.subTest(name):
                shutil.copytree(snapshot, aside)
                record = session.prepare(self.root, 'claude', self.snapshot, [])
                session.observe_and_pin(self.root, record, 'half-recorded-session', {'method': 'test-control'})
                folder = self.root / 'runtime/activations' / record['intent_id']
                session.atomic_json(folder / 'journal.json', {**record, 'state': 'HOST_OBSERVED'})
                pin = self.root / 'sessions/pins/claude/half-recorded-session.json'
                damage(pin)
                damaged = pin.read_bytes()
                try:
                    with contextlib.redirect_stderr(io.StringIO()) as captured:
                        result = session.recover_activations(self.root, host='claude', env=env)
                    self.assertEqual(result, {'pinned': [], 'pending': [record['intent_id']]})
                    self.assertRegex(captured.getvalue(),
                                     f"activation {record['intent_id']} remains pending: \\w*{reason}: ")
                    self.assertEqual(pin.read_bytes(), damaged)
                finally:
                    shutil.rmtree(folder)
                    pin.unlink()
                    shutil.rmtree(snapshot, ignore_errors=True)
                    aside.rename(snapshot)

    def test_a_record_failure_that_passed_is_made_good_when_claude_exits(self):
        # One failed look or write while Claude runs, and none after. The exit check still
        # closes a session that wrote nothing and pins one that wrote its transcript.
        native = self.root / 'native'
        activations = self.root / 'runtime/activations'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'TRACE_CWD': str(self.root.resolve()),
               'PATH': os.environ.get('PATH', '')}
        fake = self.root / 'fake-claude'
        transcript = ('mkdir -p "$CLAUDE_CONFIG_DIR/projects/project"\n'
                      'printf \'{"sessionId":"%s","cwd":"%s"}\\n\' "$2" "$TRACE_CWD" '
                      '> "$CLAUDE_CONFIG_DIR/projects/project/$2.jsonl"\n')
        for name, body, target, fails in (
                ('no transcript', '', 'claude_evidence', lambda *args: True),
                ('the pin', transcript, 'atomic_json', lambda path, data: 'pins' in pathlib.Path(path).parts),
                ('the last journal write', transcript, 'atomic_json',
                 lambda path, data: data['state'] == 'PINNED')):
            with self.subTest(name):
                fake.write_text(f'#!/bin/sh\n{body}sleep 1\nexit 3\n')
                fake.chmod(0o755)
                real, failed = getattr(session, target), []

                def fails_once(*args):
                    if not failed and fails(*args):
                        failed.append(args)
                        raise OSError(errno.EIO, 'Input/output error')
                    return real(*args)

                with mock.patch.object(session, target, side_effect=fails_once):
                    status, err = self._launch_fresh_claude(str(fake), env)
                self.assertEqual(len(failed), 1)
                self.assertEqual(status, 3)
                self.assertNotIn('could not be kept', err)
                records = [json.loads(journal.read_text()) for journal in activations.glob('*/journal.json')]
                self.assertEqual([record['state'] for record in records], ['PINNED'] if body else [])
                if body:
                    session.read_pin(self.root, 'claude', records[0]['session_id'])
                    shutil.rmtree(activations / records[0]['intent_id'])

    def test_recovery_passes_an_activation_its_owner_closed_while_it_was_pinned(self):
        # The journal is rewritten while its owner removes the activation: the write finds no
        # folder. The record is gone with its owner's consent and is nothing to report.
        native = self.root / 'native'
        env = {'CLAUDE_CONFIG_DIR': str(native), 'PATH': os.environ.get('PATH', '')}
        closed = session.prepare(self.root, 'claude', self.snapshot, [])
        closed.update(state='HOST_OBSERVED', session_id='observed-session', evidence={'method': 'test-control'})
        folder = self.root / 'runtime/activations' / closed['intent_id']
        session.atomic_json(folder / 'journal.json', closed)

        def the_owner_closes_it_first(*args, **kwargs):
            shutil.rmtree(folder)
            raise FileNotFoundError(errno.ENOENT, 'No such file or directory', str(folder / 'journal.json'))

        with mock.patch.object(session, 'observe_and_pin', side_effect=the_owner_closes_it_first), \
                contextlib.redirect_stderr(io.StringIO()) as captured:
            result = session.recover_activations(self.root, host='claude', env=env)
        self.assertEqual(result, {'pinned': [], 'pending': []})
        self.assertEqual(captured.getvalue(), '')

    def test_pinned_snapshot_mutation_is_refused_before_resume(self):
        record = session.prepare(self.root, 'codex', self.snapshot, [])
        session.observe_and_pin(self.root, record, 'snapshot-session', {'method': 'test-control'})
        (self.path / 'bootstrap/SKILL.md').write_text('changed bytes')
        with self.assertRaisesRegex(RuntimeError, 'digest|integrity'):
            session.read_pin(self.root, 'codex', 'snapshot-session')

    def test_resume_restores_exact_claude_environment_representation(self):
        cases = [
            ('default-unset', {'HOME': str(self.root / 'record-home')}, None),
            ('explicit-default', {'HOME': str(self.root / 'record-home'), 'CLAUDE_CONFIG_DIR': str(self.root / 'record-home' / '.claude')}, str(self.root / 'record-home' / '.claude')),
            ('explicit-custom', {'HOME': str(self.root / 'record-home'), 'CLAUDE_CONFIG_DIR': str(self.root / 'custom')}, str(self.root / 'custom')),
            ('explicit-empty', {'HOME': str(self.root / 'record-home'), 'CLAUDE_CONFIG_DIR': ''}, ''),
        ]
        for name, original, expected in cases:
            with self.subTest(name=name):
                record = session.prepare(self.root, 'claude', self.snapshot, ['--permission-mode', 'plan'], self.root, original)
                host_id = f'claude-{name}'
                session.observe_and_pin(self.root, record, host_id, {'method': 'test-control'})
                drifted = {'HOME': str(self.root / 'drift-home'), 'CLAUDE_CONFIG_DIR': str(self.root / 'drift-config')}
                with mock.patch.object(session.subprocess, 'call', return_value=0) as call:
                    self.assertEqual(0, session.launch('claude', [], self.root, 'claude', self.snapshot,
                                                       self.root, drifted, resume_id=host_id))
                resumed = call.call_args.kwargs['env']
                if expected is None:
                    self.assertNotIn('CLAUDE_CONFIG_DIR', resumed)
                else:
                    self.assertEqual(expected, resumed['CLAUDE_CONFIG_DIR'])
                if 'HOME' in record['environment']['variables']:
                    self.assertEqual(original['HOME'], resumed['HOME'])
                else:
                    self.assertEqual(drifted['HOME'], resumed['HOME'])

    def test_resume_sets_the_launch_environment_its_pin_recorded(self):
        home = {'HOME': str(self.root / 'record-home')}
        carried = {'AGENT_LAUNCH_REVIEW': '{"schema":1}'}
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root, home,
                                 launch_environment=carried)
        self.assertEqual(carried, record['launch_environment'])
        session.observe_and_pin(self.root, record, 'claude-carried', {'method': 'test-control'})
        bare = session.prepare(self.root, 'claude', self.snapshot, [], self.root, home)
        self.assertNotIn('launch_environment', bare)
        session.observe_and_pin(self.root, bare, 'claude-bare', {'method': 'test-control'})
        caller = {**home, 'AGENT_LAUNCH_REVIEW': 'the-callers-own'}
        for host_id, expected in (('claude-carried', '{"schema":1}'), ('claude-bare', 'the-callers-own')):
            with self.subTest(pin=host_id):
                with mock.patch.object(session.subprocess, 'call', return_value=0) as call:
                    self.assertEqual(0, session.launch('claude', [], self.root, 'claude', self.snapshot,
                                                       self.root, caller, resume_id=host_id))
                # What the pin recorded is set; a pin that recorded nothing sets nothing,
                # so what the caller passes in decides there.
                self.assertEqual(expected, call.call_args.kwargs['env']['AGENT_LAUNCH_REVIEW'])

    def test_the_launch_environment_of_a_session_is_read_from_its_pin(self):
        home = {'HOME': str(self.root / 'record-home')}
        carried = {'AGENT_LAUNCH_REVIEW': '{"schema":1}'}
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root, home,
                                 launch_environment=carried)
        session.observe_and_pin(self.root, record, 'claude-carried', {'method': 'test-control'})
        self.assertEqual(carried, session.pinned_launch_environment(self.root, 'claude', 'claude-carried'))
        self.assertEqual({}, session.pinned_launch_environment(self.root, 'claude', 'claude-unknown'))
        self.assertEqual({}, session.pinned_launch_environment(self.root, 'codex', 'claude-carried'))
        pin = self.root / 'sessions' / 'pins' / 'claude' / 'claude-carried.json'
        stored = json.loads(pin.read_text())
        for label, change in (
            ('another session', {'session_id': 'claude-other'}),
            ('a value that is not text', {'launch_environment': {'AGENT_LAUNCH_REVIEW': 7}}),
            ('entries that are not a table', {'launch_environment': ['AGENT_LAUNCH_REVIEW']}),
        ):
            with self.subTest(pin=label):
                pin.write_text(json.dumps({**stored, **change}))
                with self.assertRaises(session.SessionError):
                    session.pinned_launch_environment(self.root, 'claude', 'claude-carried')
        with self.assertRaises(session.SessionError):
            session.prepare(self.root, 'claude', self.snapshot, [], self.root, home,
                            launch_environment={'AGENT_LAUNCH_REVIEW': 7})

    def test_old_or_wrong_shape_pin_environment_fails_before_native_invocation(self):
        record = session.prepare(self.root, 'claude', self.snapshot, [], self.root, {'HOME': str(self.root / 'home')})
        session.observe_and_pin(self.root, record, 'claude-old-pin', {'method': 'test-control'})
        pin_path = self.root / 'sessions/pins/claude/claude-old-pin.json'
        pin = json.loads(pin_path.read_text())
        pin.pop('environment')
        session.atomic_json(pin_path, pin)
        with mock.patch.object(session.subprocess, 'call', return_value=0) as call:
            with self.assertRaisesRegex(session.SessionError, 'environment provenance'):
                session.launch('claude', [], self.root, 'claude', self.snapshot, self.root,
                               {'HOME': str(self.root / 'drift')}, resume_id='claude-old-pin')
        call.assert_not_called()
        pin['environment'] = {'schema_version': 1, 'variables': {'CLAUDE_CONFIG_DIR': {'state': 'set'}}}
        session.atomic_json(pin_path, pin)
        with self.assertRaisesRegex(session.SessionError, 'invalid environment provenance'):
            session.restore_environment(pin, {'HOME': str(self.root / 'drift')})

    def test_legacy_prepared_without_provenance_remains_pending_without_blocking_recovery(self):
        legacy = session.prepare(self.root, 'claude', self.snapshot, [], self.root, {'HOME': str(self.root / 'old-home')})
        legacy['requested_session_id'] = 'legacy-prepared-session'
        legacy.pop('environment')
        session.atomic_json(self.root / 'runtime/activations' / legacy['intent_id'] / 'journal.json', legacy)
        fresh = session.prepare(self.root, 'claude', self.snapshot, [], self.root, {'HOME': str(self.root / 'fresh-home')})
        recovered = session.recover_activations(self.root, env={'HOME': str(self.root / 'caller-drift')})
        self.assertIn(legacy['intent_id'], recovered['pending'])
        self.assertIn(fresh['intent_id'], recovered['pending'])

    def test_relative_native_home_uses_recorded_cwd_not_recovery_cwd(self):
        recorded_cwd = self.root / 'recorded-cwd'
        recorded_cwd.mkdir()
        env = {'CLAUDE_CONFIG_DIR': 'relative-native', 'HOME': str(self.root / 'home')}
        record = session.prepare(self.root, 'claude', self.snapshot, [], recorded_cwd, env)
        expected = (recorded_cwd / 'relative-native').resolve()
        self.assertEqual(str(expected), record['config_home'])
        record['requested_session_id'] = 'relative-native-session'
        session.atomic_json(self.root / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
        trace = expected / 'projects/project' / (record['requested_session_id'] + '.jsonl')
        trace.parent.mkdir(parents=True)
        trace.write_text(json.dumps({'sessionId': record['requested_session_id'], 'cwd': str(recorded_cwd)}) + '\n')
        recovered = session.recover_activations(self.root, env={'CLAUDE_CONFIG_DIR': 'caller-relative', 'HOME': str(self.root / 'drift')})
        self.assertEqual([record['requested_session_id']], recovered['pinned'])


class GlobalInstructionFilesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='instructions-global-files-')
        self.root = Path(self.tmp.name).resolve()
        self.project = self.root / 'project'
        self.project.mkdir()
        self.home = self.root / 'home'
        (self.home / '.claude').mkdir(parents=True)
        self.global_file = self.home / '.claude/CLAUDE.md'
        self.global_file.write_text('GLOBAL instruction\n')
        (self.project / 'CLAUDE.md').write_text('PROJECT instruction\n')
        self.env = {'HOME': str(self.home)}
        self.store = InstructionsStore(Path(__file__).resolve().parents[1], self.root / 'state', self.root / 'user')
        self.store.install([])
        self.snapshot = self.store.snapshot('claude')
        self.argv = ['--model', 'test-model', '--permission-mode', 'plan',
                     '--append-system-prompt', 'launch contract', '--', 'user prompt']

    def tearDown(self):
        self.tmp.cleanup()

    def excluded_argv(self):
        version = subprocess.CompletedProcess(['claude', '--version'], 0, '2.1.263 (Claude Code)\n', '')
        with mock.patch.object(session.subprocess, 'run', return_value=version):
            return session.compose_argv('claude', self.argv, 'claude', self.snapshot,
                                        self.project, self.env, include_global_instructions=False,
                                        state_root=self.store.state_root)

    def test_default_inclusion_adds_no_native_settings_or_version_probe(self):
        with mock.patch.object(session.subprocess, 'run') as native:
            actual = session.compose_argv('not-invoked', self.argv, 'claude', self.snapshot,
                                          self.project, self.env, state_root=self.store.state_root)
        native.assert_not_called()
        prompt = Path(actual[5])
        self.assertEqual(['--model', 'test-model', '--permission-mode', 'plan',
                          '--append-system-prompt-file', str(prompt), '--', 'user prompt'], actual)
        self.assertEqual(self.snapshot['instruction_text'] + '\n\nlaunch contract',
                         prompt.read_bytes().decode('utf-8'))
        self.assertEqual(self.store.state_root / 'sessions/launches', prompt.parent.parent)

    def delegating_argv(self, **more):
        agents = {'frontier': {'description': 'FRONTIER tier: model-f/max', 'model': 'model-f', 'effort': 'max',
                               'prompt': 'Act as the bounded FRONTIER role.\n\n' + self.snapshot['instruction_text']},
                  'sweep': {'description': 'SWEEP tier: "model-s"', 'model': 'model-s[1m]',
                            'tools': ['Read', 'Glob', 'Grep'], 'prompt': 'Act as the bounded SWEEP role.'}}
        argv = self.argv[:4] + ['--agents', json.dumps(agents)] + self.argv[4:]
        return agents, session.compose_argv('not-invoked', argv, 'claude', self.snapshot, self.project,
                                            self.env, state_root=self.store.state_root, **more)

    def test_child_tiers_and_the_parent_text_reach_claude_as_files_of_one_launch_folder(self):
        # Windows starts a program with a command line of 32,766 characters and an npm shim, through
        # cmd.exe, with 8,191; the instruction text alone is longer than the second and three child
        # prompts that each hold it are longer than the first. The text goes by file and the command
        # line holds flags, identifiers and paths.
        agents, actual = self.delegating_argv()
        folder = Path(actual[actual.index('--append-system-prompt-file') + 1]).parent
        self.assertEqual(['--model', 'test-model', '--permission-mode', 'plan',
                          '--plugin-dir', str(folder / 'tier'),
                          '--disallowedTools', 'Agent(frontier) Agent(sweep)',
                          '--append-system-prompt-file', str(folder / 'system-prompt.md'),
                          '--', 'user prompt'], actual)
        self.assertEqual(self.snapshot['instruction_text'] + '\n\nlaunch contract\n\n'
                         "Spawn this launch's child tiers as the agent types tier:frontier, tier:sweep.",
                         (folder / 'system-prompt.md').read_bytes().decode('utf-8'))
        self.assertEqual('---\nname: frontier\ndescription: "FRONTIER tier: model-f/max"\nmodel: "model-f"\n'
                         'effort: "max"\n---\n\n' + agents['frontier']['prompt'].strip('\n') + '\n',
                         (folder / 'tier/agents/frontier.md').read_bytes().decode('utf-8'))
        self.assertEqual('---\nname: sweep\ndescription: "SWEEP tier: \\"model-s\\""\nmodel: "model-s[1m]"\n'
                         'tools: Read, Glob, Grep\n---\n\nAct as the bounded SWEEP role.\n',
                         (folder / 'tier/agents/sweep.md').read_bytes().decode('utf-8'))
        self.assertEqual('tier', json.loads((folder / 'tier/.claude-plugin/plugin.json').read_text())['name'])
        self.assertEqual({'system-prompt.md', 'tier/.claude-plugin/plugin.json', 'tier/agents/frontier.md',
                          'tier/agents/sweep.md'},
                         {path.relative_to(folder).as_posix() for path in folder.rglob('*') if path.is_file()})
        self.assertEqual(folder, session.launch_folder(self.store.state_root, actual))
        self.assertIsNone(session.launch_folder(self.store.state_root, self.argv))
        self.assertLess(max(map(len, actual)), 400)
        # A folder that is a link is refused, wherever it leads.
        elsewhere = self.root / 'elsewhere' / folder.name
        shutil.copytree(folder, elsewhere)
        shutil.rmtree(folder)
        folder.symlink_to(elsewhere, target_is_directory=True)
        with self.assertRaisesRegex(session.SessionError, 'launch files were changed'):
            session.launch_folder(self.store.state_root, actual)

    def test_a_session_whose_pin_names_a_prompt_file_of_the_users_is_resumed_as_recorded(self):
        # Up to 0.21.5 a launch passed a forwarded --append-system-prompt-file through and held its
        # own text inline. Such a pin names a file outside the launch files: it is the user's, and
        # the session is started with the arguments it recorded.
        mine = self.project / 'more.md'
        mine.write_text('MORE\n')
        for number, spelled in enumerate((['--append-system-prompt-file', './more.md'],
                                          ['--append-system-prompt-file', str(mine)],
                                          ['--append-system-prompt-file=./more.md'],
                                          ['--append-system-prompt-file', './more.md',
                                           '--append-system-prompt-file', str(mine)])):
            with self.subTest(spelled=spelled):
                argv = ['--model', 'test-model', *spelled, '--append-system-prompt', 'inline text', '--', 'user prompt']
                self.assertIsNone(session.launch_folder(self.store.state_root, argv))
                record = session.prepare(self.store.state_root, 'claude', self.snapshot, argv, self.project, self.env)
                session.observe_and_pin(self.store.state_root, record, f'earlier-pin-{number}', {'method': 'test-control'})
                with mock.patch.object(session.subprocess, 'run') as validated, \
                        mock.patch.object(session.subprocess, 'call', return_value=0) as native:
                    session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env,
                                   resume_id=f'earlier-pin-{number}')
                self.assertEqual(['claude', '--resume', f'earlier-pin-{number}', *argv], native.call_args.args[0])
                validated.assert_not_called()
        # Whose the file is does not turn on the folder the command is run from, nor on its name:
        # a session that holds its text inline was composed before a launch had files.
        launches = self.store.state_root / 'sessions/launches'
        launches.mkdir(parents=True, exist_ok=True)
        with contextlib.chdir(launches):
            self.assertIsNone(session.launch_folder(self.store.state_root, [
                '--append-system-prompt-file', './more.md', '--append-system-prompt', 'inline text']))
        named_as_a_launch_names_its_own = self.project / 'launches' / ('a' * 64) / 'system-prompt.md'
        named_as_a_launch_names_its_own.parent.mkdir(parents=True)
        named_as_a_launch_names_its_own.write_text('MINE\n')
        for number, spelled in enumerate((f"launches/{'a' * 64}/system-prompt.md", str(named_as_a_launch_names_its_own))):
            with self.subTest(spelled=spelled):
                argv = ['--append-system-prompt-file', spelled, '--append-system-prompt', 'inline text']
                record = session.prepare(self.store.state_root, 'claude', self.snapshot, argv, self.project, self.env)
                session.observe_and_pin(self.store.state_root, record, f'named-pin-{number}', {'method': 'test-control'})
                with mock.patch.object(session.subprocess, 'run') as validated, \
                        mock.patch.object(session.subprocess, 'call', return_value=0) as native:
                    session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env,
                                   resume_id=f'named-pin-{number}')
                self.assertEqual(['claude', '--resume', f'named-pin-{number}', *argv], native.call_args.args[0])
                validated.assert_not_called()

    def test_a_launch_names_its_files_by_absolute_path_and_a_session_is_held_to_this_stores_folder(self):
        # The host reads the files from the folder the session runs in, and a resume may be run from
        # another: a relative state root would be read from two places.
        _, argv = self.delegating_argv()
        agents = argv[argv.index('--plugin-dir') + 1]
        with contextlib.chdir(self.root):
            relative = session.compose_argv('not-invoked', self.argv[:4] + ['--agents', json.dumps(self.delegating_argv()[0])]
                                            + self.argv[4:], 'claude', self.snapshot, self.project, self.env,
                                            state_root=Path('state'), materialize=False)
        self.assertEqual(argv, relative)
        self.assertTrue(Path(argv[argv.index('--append-system-prompt-file') + 1]).is_absolute())
        self.assertTrue(Path(agents).is_absolute())
        self.assertEqual(self.store.state_root / 'sessions/launches', Path(agents).parent.parent)
        # A name recorded relative is read from the folder the host is started in.
        folder = session.launch_folder(self.store.state_root, argv)
        named = os.path.relpath(folder / 'system-prompt.md', self.project)
        self.assertEqual(folder.resolve(), session.launch_folder(
            self.store.state_root, ['--append-system-prompt-file', named], self.project).resolve())
        elsewhere = self.root / 'elsewhere' / 'deep'
        elsewhere.mkdir(parents=True)
        with self.assertRaisesRegex(session.SessionError, 'not owned by this private store'):
            session.launch_folder(self.store.state_root, ['--append-system-prompt-file', named], elsewhere)
        # A resume reads it from the folder the session recorded, whichever folder it is run from.
        alone = session.launch_files(self.store.state_root, {'system-prompt.md': 'ALONE'})
        recorded = ['--model', 'test-model', '--append-system-prompt-file',
                    os.path.relpath(alone / 'system-prompt.md', self.project)]
        record = session.prepare(self.store.state_root, 'claude', self.snapshot, recorded, self.project, self.env)
        session.observe_and_pin(self.store.state_root, record, 'relative-pin', {'method': 'test-control'})
        with contextlib.chdir(elsewhere), mock.patch.object(session.subprocess, 'run') as validated, \
                mock.patch.object(session.subprocess, 'call', return_value=0) as native:
            session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env, resume_id='relative-pin')
        self.assertEqual(['claude', '--resume', 'relative-pin', *recorded], native.call_args.args[0])
        validated.assert_not_called()
        # The files of another store, whole and under the name a launch gives them, are not this store's.
        other = self.root / 'other-state'
        theirs = session.launch_files(other, {'system-prompt.md': 'THEIRS'})
        self.assertEqual(theirs, session._verified_launch_files(other, theirs))
        with mock.patch.object(session.subprocess, 'run') as validated:
            with self.assertRaisesRegex(session.SessionError, 'not owned by this private store'):
                session.validate_launch_files('claude', self.store.state_root,
                                              ['--append-system-prompt-file', str(theirs / 'system-prompt.md')],
                                              self.project, self.env)
        validated.assert_not_called()

    def test_a_session_with_launch_files_is_held_to_its_folder_under_any_spelling_of_the_state_root(self):
        # A session a launch composed with files is held to this state root's folder of them,
        # however the state root is spelled when it is resumed and wherever the name leads by then.
        _, argv = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, argv)
        alias = self.root / 'another-name-for-the-state-root'
        alias.symlink_to(self.store.state_root, target_is_directory=True)
        self.assertEqual(folder, session.launch_folder(alias, argv))
        moved = self.root / 'moved'
        shutil.move(folder, moved)
        (moved / 'system-prompt.md').write_text('REVISED\n')
        folder.symlink_to(moved, target_is_directory=True)
        for spelled in (self.store.state_root, alias):
            with self.subTest(spelled=spelled):
                with self.assertRaisesRegex(session.SessionError, 'launch files were changed'):
                    session.launch_folder(spelled, argv)
                with mock.patch.object(session.subprocess, 'run') as validated:
                    with self.assertRaisesRegex(session.SessionError, 'launch files were changed'):
                        session.validate_launch_files('claude', spelled, argv, self.project, self.env)
                validated.assert_not_called()
        folder.unlink()
        with self.assertRaisesRegex(session.SessionError, 'launch files of this session are missing'):
            session.launch_folder(alias, argv)

    def test_a_resume_that_finds_something_else_where_its_launch_folder_stood_says_what_a_launch_would(self):
        _, argv = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, argv)
        whole, aside = self.root / 'whole', self.root / 'aside'
        shutil.copytree(folder, whole)
        aside.mkdir()

        def a_changed_file():
            (folder / 'system-prompt.md').write_text('REVISED\n')

        def an_emptied_folder():
            shutil.rmtree(folder)
            folder.mkdir()

        def a_file():
            shutil.rmtree(folder)
            folder.write_text('mine\n')

        def a_link_to_nowhere():
            shutil.rmtree(folder)
            folder.symlink_to(self.root / 'nowhere')

        def a_link_to_a_whole_copy():
            shutil.rmtree(folder)
            folder.symlink_to(whole, target_is_directory=True)

        for number, stands in enumerate((a_changed_file, an_emptied_folder, a_file, a_link_to_nowhere,
                                         a_link_to_a_whole_copy)):
            with self.subTest(stands=stands.__name__):
                stands()
                with mock.patch.object(session.subprocess, 'run') as validated:
                    with self.assertRaisesRegex(session.SessionError, re.escape(
                            f'launch files were changed: {folder}; move the launch folder away, then '
                            'start a new session')):
                        session.validate_launch_files('claude', self.store.state_root, argv, self.project, self.env)
                validated.assert_not_called()
                # A launch of the same files stops there too, and what the message says to do
                # clears both: a new session writes the folder, and the session is resumed with it.
                with self.assertRaisesRegex(session.SessionError, 'holds something else'):
                    self.delegating_argv()
                os.rename(folder, aside / str(number))
                self.assertEqual(argv, self.delegating_argv()[1])
                self.assertEqual(folder, session.launch_folder(self.store.state_root, argv))
        # Nothing under the name: a new session writes the folder, with nothing to move.
        shutil.rmtree(folder)
        with self.assertRaisesRegex(session.SessionError, re.escape(
                f'the launch files of this session are missing: {folder}; start a new session')):
            session.launch_folder(self.store.state_root, argv)

    def test_child_definitions_and_a_prompt_file_the_user_forwarded_are_not_taken_for_the_launch(self):
        mine = json.dumps({'mine': {'description': 'd', 'prompt': 'p', 'permissionMode': 'plan'}})
        argv = [*self.argv[:6], '--agents', mine, *self.argv[6:]]
        actual = session.compose_argv('not-invoked', argv, 'claude', self.snapshot, self.project, self.env,
                                      state_root=self.store.state_root, own=6)
        self.assertEqual(['--model', 'test-model', '--permission-mode', 'plan', '--agents', mine,
                          '--append-system-prompt-file', actual[7], '--', 'user prompt'], actual)
        agents = json.dumps({'sweep': {'description': 'SWEEP', 'model': 'model-s', 'prompt': 'role'}})
        argv = [*self.argv[:4], '--agents', agents, '--disallowedTools', 'Bash', '--plugin-dir', '/mine', *self.argv[4:]]
        actual = session.compose_argv('not-invoked', argv, 'claude', self.snapshot, self.project, self.env,
                                      state_root=self.store.state_root, own=6)
        folder = Path(actual[-3]).parent
        self.assertEqual(['--model', 'test-model', '--permission-mode', 'plan', '--disallowedTools', 'Bash',
                          '--plugin-dir', '/mine', '--plugin-dir', str(folder / 'tier'),
                          '--disallowedTools', 'Agent(sweep)',
                          '--append-system-prompt-file', str(folder / 'system-prompt.md'), '--', 'user prompt'], actual)
        for forwarded in (['--append-system-prompt-file', '/not-read/mine.md'],
                          ['--append-system-prompt-file=/not-read/mine.md']):
            with self.subTest(forwarded=forwarded):
                with self.assertRaisesRegex(session.SessionError, 'applies one --append-system-prompt-file'):
                    session.compose_argv('not-invoked', [*self.argv[:6], *forwarded, *self.argv[6:]], 'claude',
                                         self.snapshot, self.project, self.env,
                                         state_root=self.store.state_root, own=6)

    def test_a_preview_names_the_launch_folder_a_launch_writes_and_writes_nothing(self):
        _, previewed = self.delegating_argv(materialize=False)
        self.assertFalse((self.store.state_root / 'sessions/launches').exists())
        _, launched = self.delegating_argv()
        self.assertEqual(previewed, launched)
        _, again = self.delegating_argv()
        self.assertEqual(launched, again)
        self.assertEqual(1, len(list((self.store.state_root / 'sessions/launches').iterdir())))
        # A preview of a launch whose folder was changed leaves the folder as it found it.
        changed = session.launch_folder(self.store.state_root, launched) / 'tier/agents/sweep.md'
        changed.write_text('another prompt\n')
        self.assertEqual(launched, self.delegating_argv(materialize=False)[1])
        self.assertEqual('another prompt\n', changed.read_text())
        self.assertEqual(1, len(list((self.store.state_root / 'sessions/launches').iterdir())))

    def test_a_launch_folder_that_was_changed_or_removed_refuses_the_session(self):
        _, actual = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, actual)
        accepted = subprocess.CompletedProcess([], 0, '{"success":true,"manifest":{"errors":[],"warnings":[]}}', '')
        with mock.patch.object(session.subprocess, 'run', return_value=accepted) as native:
            session.validate_launch_files('claude', self.store.state_root, actual, self.project, self.env)
        self.assertEqual(['claude', 'plugin', 'validate', '--json', str(folder / 'tier')], native.call_args.args[0])
        (folder / 'tier/agents/sweep.md').write_text('another prompt\n')
        with mock.patch.object(session.subprocess, 'run') as native:
            with self.assertRaisesRegex(session.SessionError, 'launch files were changed'):
                session.validate_launch_files('claude', self.store.state_root, actual, self.project, self.env)
            shutil.rmtree(folder)
            with self.assertRaisesRegex(session.SessionError, 'launch files of this session are missing'):
                session.validate_launch_files('claude', self.store.state_root, actual, self.project, self.env)
        native.assert_not_called()

    def test_a_resumed_session_is_started_with_its_launch_files_as_they_were_written(self):
        _, argv = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, argv)
        record = session.prepare(self.store.state_root, 'claude', self.snapshot, argv, self.project, self.env)
        session.observe_and_pin(self.store.state_root, record, 'file-session', {'method': 'test-control'})
        accepted = subprocess.CompletedProcess([], 0, '{"success":true,"manifest":{"errors":[],"warnings":[]}}', '')
        with mock.patch.object(session.subprocess, 'run', return_value=accepted) as validated, \
                mock.patch.object(session.subprocess, 'call', return_value=0) as native:
            session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env, resume_id='file-session')
        self.assertEqual(['claude', '--resume', 'file-session', *argv], native.call_args.args[0])
        self.assertEqual(['claude', 'plugin', 'validate', '--json', str(folder / 'tier')], validated.call_args.args[0])
        # A resume is held to what Windows can start, as a new session is.
        refused = []
        with mock.patch.object(session, 'start_refusal',
                               side_effect=lambda command, arguments: refused.append(arguments) or 'cannot start'), \
                mock.patch.object(session.subprocess, 'run', return_value=accepted) as validated, \
                mock.patch.object(session.subprocess, 'call') as native:
            with self.assertRaisesRegex(session.SessionError, 'cannot start'):
                session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env, resume_id='file-session')
        self.assertEqual([['--resume', 'file-session', *argv]], refused)
        native.assert_not_called()
        validated.assert_not_called()
        (folder / 'system-prompt.md').write_text('another prompt\n')
        with mock.patch.object(session.subprocess, 'run', return_value=accepted), \
                mock.patch.object(session.subprocess, 'call') as native:
            with self.assertRaisesRegex(session.SessionError, 'launch files were changed'):
                session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env, resume_id='file-session')
        native.assert_not_called()

    def test_a_new_session_is_pinned_with_its_launch_files_and_resumed_with_them(self):
        # The whole path on a host that leaves what Claude leaves: a session started by id writes
        # its transcript, the launch pins it, and a resume starts the host with the arguments the
        # pin recorded, the files of the first start among them.
        calls = self.root / 'calls'
        calls.mkdir()
        fake = self.root / 'fake-claude'
        fake.write_text('#!/bin/sh\n'
                        'if [ "$1 $2" = "plugin validate" ]; then\n'
                        '  printf \'%s\\n\' "$4" >> "$CALLS/validated"\n'
                        """  echo '{"success":true,"manifest":{"errors":[],"warnings":[]}}'; exit 0\nfi\n"""
                        'printf \'%s\\0\' "$@" > "$CALLS/$1"\n'
                        'if [ "$1" = "--session-id" ]; then\n'
                        '  mkdir -p "$CLAUDE_CONFIG_DIR/projects/project"\n'
                        '  printf \'{"sessionId":"%s","cwd":"%s"}\\n\' "$2" "$TRACE_CWD" '
                        '> "$CLAUDE_CONFIG_DIR/projects/project/$2.jsonl"\nfi\n')
        fake.chmod(0o755)
        env = {**self.env, 'CLAUDE_CONFIG_DIR': str(self.root / 'native'), 'PATH': os.environ.get('PATH', ''),
               'TRACE_CWD': str(self.project), 'CALLS': str(calls)}
        agents = json.dumps({'sweep': {'description': 'SWEEP', 'model': 'model-s', 'prompt': 'role'}})
        mine = json.dumps({'mine': {'description': 'd', 'prompt': 'p'}})
        argv = [*self.argv[:4], '--agents', agents, *self.argv[4:6], '--agents', mine, *self.argv[6:]]
        with contextlib.redirect_stderr(io.StringIO()):
            status = session.launch(str(fake), argv, self.store.state_root, 'claude', self.snapshot,
                                    self.project, env, own=8)
        self.assertEqual(0, status)
        started = (calls / '--session-id').read_text().split('\0')[:-1]
        folder = session.launch_folder(self.store.state_root, started[2:])
        self.assertEqual(['--model', 'test-model', '--permission-mode', 'plan', '--agents', mine,
                          '--plugin-dir', str(folder / 'tier'), '--disallowedTools', 'Agent(sweep)',
                          '--append-system-prompt-file', str(folder / 'system-prompt.md'), '--', 'user prompt'],
                         started[2:])
        self.assertEqual([started[1] + '.json'],
                         [pin.name for pin in (self.store.state_root / 'sessions/pins/claude').iterdir()])
        # Claude was asked about the plugin the session is handed, once, before the session started.
        self.assertEqual([str(folder / 'tier')], (calls / 'validated').read_text().splitlines())
        with contextlib.redirect_stderr(io.StringIO()):
            status = session.launch(str(fake), [], self.store.state_root, 'claude', {}, env=env,
                                    resume_id=started[1])
        self.assertEqual(0, status)
        self.assertEqual(['--resume', started[1], *started[2:]],
                         (calls / '--resume').read_text().split('\0')[:-1])
        self.assertEqual([str(folder / 'tier')] * 2, (calls / 'validated').read_text().splitlines())
        (calls / '--resume').unlink()
        (folder / 'tier/agents/sweep.md').write_text('another prompt\n')
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(session.SessionError, 'launch files were changed'):
                session.launch(str(fake), [], self.store.state_root, 'claude', {}, env=env, resume_id=started[1])
        self.assertFalse((calls / '--resume').exists())

    def test_launch_files_changed_while_claude_validated_the_plugin_do_not_start_the_session(self):
        _, argv = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, argv)
        record = session.prepare(self.store.state_root, 'claude', self.snapshot, argv, self.project, self.env)
        session.observe_and_pin(self.store.state_root, record, 'late-change', {'method': 'test-control'})

        def validator(*unused, **also_unused):
            (folder / 'system-prompt.md').write_text('written while the plugin was validated\n')
            return subprocess.CompletedProcess([], 0, '{"success":true,"manifest":{"errors":[],"warnings":[]}}', '')

        with mock.patch.object(session.subprocess, 'run', side_effect=validator), \
                mock.patch.object(session.subprocess, 'call') as native:
            with self.assertRaisesRegex(session.SessionError, 'launch files were changed'):
                session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env, resume_id='late-change')
        native.assert_not_called()

    def test_a_session_without_child_tiers_is_resumed_with_its_prompt_file_as_written(self):
        argv = session.compose_argv('not-invoked', self.argv, 'claude', self.snapshot, self.project, self.env,
                                    state_root=self.store.state_root)
        folder = session.launch_folder(self.store.state_root, argv)
        record = session.prepare(self.store.state_root, 'claude', self.snapshot, argv, self.project, self.env)
        session.observe_and_pin(self.store.state_root, record, 'solo-session', {'method': 'test-control'})
        with mock.patch.object(session.subprocess, 'run') as validated, \
                mock.patch.object(session.subprocess, 'call', return_value=0) as native:
            session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env, resume_id='solo-session')
        self.assertEqual(['claude', '--resume', 'solo-session', *argv], native.call_args.args[0])
        validated.assert_not_called()
        written = {'system-prompt.md': self.snapshot['instruction_text'] + '\n\nlaunch contract'}
        for change in ('edited', 'renamed', 'an empty plugin folder beside it', 'a link to a copy of it'):
            with self.subTest(change=change):
                shutil.rmtree(folder)
                self.assertEqual(folder, session.launch_files(self.store.state_root, written))
                if change == 'edited':
                    (folder / 'system-prompt.md').write_text('another prompt\n')
                elif change == 'renamed':
                    (folder / 'system-prompt.md').rename(folder / 'prompt.md')
                elif change == 'an empty plugin folder beside it':
                    (folder / 'tier').mkdir()
                else:
                    copy = self.root / 'copy-of-the-prompt.md'
                    shutil.copy2(folder / 'system-prompt.md', copy)
                    (folder / 'system-prompt.md').unlink()
                    (folder / 'system-prompt.md').symlink_to(copy)
                with contextlib.redirect_stderr(io.StringIO()), \
                        mock.patch.object(session.subprocess, 'run') as validated, \
                        mock.patch.object(session.subprocess, 'call') as native:
                    with self.assertRaisesRegex(session.SessionError, 'launch files (were changed|of this session are missing)'):
                        session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env,
                                       resume_id='solo-session')
                native.assert_not_called()
                validated.assert_not_called()
        # Once its owner has moved the changed folder away, a launch of the same files writes it
        # again and the session resumes.
        shutil.rmtree(folder)
        self.assertEqual(folder, session.launch_files(self.store.state_root, written))
        with mock.patch.object(session.subprocess, 'call', return_value=0) as native:
            session.launch('claude', [], self.store.state_root, 'claude', {}, env=self.env, resume_id='solo-session')
        self.assertEqual(['claude', '--resume', 'solo-session', *argv], native.call_args.args[0])

    def test_a_junction_is_refused_where_a_symbolic_link_is(self):
        # Windows has a second kind of directory link. This platform makes none, so the answer of
        # Path.is_junction is given for one folder at a time.
        if not hasattr(pathlib.Path, 'is_junction'):
            self.skipTest('this Python does not tell a junction')
        _, argv = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, argv)
        activation = self.store.state_root / 'runtime/activations/one'
        activation.mkdir(parents=True)
        (activation / 'journal.json').write_text('{}')
        reads = {self.store.state_root / 'sessions': lambda: session.session_paths(self.store.state_root),
                 folder: lambda: session.launch_folder(self.store.state_root, argv),
                 folder / 'tier': lambda: session.launch_folder(self.store.state_root, argv),
                 activation: lambda: session.recover_activations(self.store.state_root, host='claude', env=self.env)}
        for junction, read in reads.items():
            with self.subTest(junction=junction), \
                    mock.patch.object(pathlib.Path, 'is_junction', lambda path: path == junction):
                with self.assertRaisesRegex(session.SessionError, 'link|launch files'):
                    read()
        with mock.patch.object(pathlib.Path, 'is_junction', lambda path: path == activation):
            with self.assertRaisesRegex(session.SessionError, 'link'):
                session.atomic_json(activation / 'journal.json', {})
        self.assertEqual('{}', (activation / 'journal.json').read_text())

    def test_a_launch_that_finds_something_else_under_its_folders_name_stops_and_changes_nothing(self):
        # The folder's name is the digest of what it holds, so a launch that composes the same files
        # knows what belongs there. Where something else stands under the name, the launch stops
        # and names it; it moves, replaces and removes nothing, and leaves nothing of its own.
        agents, actual = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, actual)
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'notes.md').write_text('mine\n')

        def standing_there():
            listed = sorted(str(path) for path in folder.parent.iterdir())
            if folder.is_symlink():
                return listed, os.lstat(folder).st_ino, os.readlink(folder)
            if folder.is_file():
                return listed, os.lstat(folder).st_ino, folder.read_bytes()
            return listed, os.lstat(folder).st_ino, sorted(
                (path.relative_to(folder).as_posix(), path.is_file() and os.access(path, os.R_OK) and path.read_bytes())
                for path in folder.rglob('*'))

        for standing in ('a changed file and one more', 'an emptied folder', 'a file', 'a link to nowhere',
                         'a link to a folder', 'a file nobody can read'):
            with self.subTest(standing=standing):
                if standing == 'a changed file and one more':
                    (folder / 'tier/agents/sweep.md').write_text('another prompt\n')
                    (folder / 'left-behind.md').write_text('not of this launch\n')
                elif standing == 'a file nobody can read':
                    os.chmod(folder / 'system-prompt.md', 0)
                    if os.access(folder / 'system-prompt.md', os.R_OK):
                        self.skipTest('this user reads every file')
                else:
                    shutil.rmtree(folder)
                    if standing == 'an emptied folder':
                        folder.mkdir()
                    elif standing == 'a file':
                        folder.write_text('a file where the folder goes\n')
                    else:
                        folder.symlink_to(outside if standing == 'a link to a folder' else self.root / 'nowhere',
                                          target_is_directory=True)
                before = standing_there()
                with contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaisesRegex(
                        session.SessionError, f'holds something else: {re.escape(str(folder))}; move it away, then start again'):
                    self.delegating_argv()
                self.assertEqual(before, standing_there())
                self.assertEqual('', said.getvalue())
                # Its owner moves it away, and the launch writes the folder.
                if standing == 'a file nobody can read':
                    os.chmod(folder / 'system-prompt.md', 0o600)
                folder.rename(self.root / f'moved away {standing}')
                self.assertEqual(actual, self.delegating_argv()[1])
                self.assertEqual(folder, session._verified_launch_files(self.store.state_root, folder))
                self.assertEqual([str(folder)], [str(path) for path in folder.parent.iterdir()])
        self.assertEqual('mine\n', (outside / 'notes.md').read_text())
        self.assertEqual(['notes.md'], [path.name for path in outside.iterdir()])

    def test_the_name_of_a_launch_folder_taken_while_a_launch_writes_it(self):
        agents, actual = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, actual)
        files = {path.relative_to(folder).as_posix(): path.read_text()
                 for path in folder.rglob('*') if path.is_file()}
        lexists, rename, write = os.path.lexists, os.rename, session.launch_files

        def free():
            if folder.is_dir() and not folder.is_symlink():
                shutil.rmtree(folder)
            elif lexists(folder):
                folder.unlink()

        def launch_while(arrives, at):
            """One launch of the files, with `arrives` run once at a point of it: its first look at
            the folder's name, its last look before it publishes, or the publication itself."""
            looks, arrived = [], []

            def once():
                if not arrived:
                    arrived.append(True)
                    arrives()

            def looked(path):
                if Path(path) == folder:
                    looks.append(path)
                    if (at, len(looks)) in (('the first look', 1), ('the last look', 2)):
                        once()
                return lexists(path)

            def published(source, target):
                if Path(target) == folder and at == 'the publication':
                    once()
                return rename(source, target)

            with mock.patch.object(os.path, 'lexists', side_effect=looked), \
                    mock.patch.object(os, 'rename', side_effect=published), \
                    contextlib.redirect_stderr(io.StringIO()) as said:
                try:
                    return self.delegating_argv()[1]
                finally:
                    self.assertEqual([True], arrived)
                    self.assertEqual('', said.getvalue())

        points = ('the first look', 'the last look', 'the publication')
        # Another launch of the same files publishes the folder: that folder is the one this
        # launch wanted, at whichever point the other overtakes it.
        for at in points:
            with self.subTest(arrives='another launch of the same files', at=at):
                free()
                competing = []
                self.assertEqual(actual, launch_while(lambda: competing.append(write(self.store.state_root, files)), at))
                self.assertEqual([folder], competing)
                self.assertEqual([str(folder)], [str(path) for path in folder.parent.iterdir()])
                self.assertEqual(folder, session._verified_launch_files(self.store.state_root, folder))

        # Something else takes the name meanwhile: the launch stops and names it, and that stays
        # as it is. An empty folder that arrives between the last look and the publication is
        # the one case left out: macOS and Linux let the rename take its place.
        def an_empty_folder():
            folder.mkdir()

        def a_folder_of_other_files():
            folder.mkdir()
            (folder / 'system-prompt.md').write_text('mine\n')

        def a_file():
            folder.write_text('put here meanwhile\n')

        def held():
            if folder.is_file():
                return folder.read_text()
            return sorted((path.name, path.read_text()) for path in folder.iterdir())

        for arrives, stays in ((an_empty_folder, []), (a_folder_of_other_files, [('system-prompt.md', 'mine\n')]),
                               (a_file, 'put here meanwhile\n')):
            for at in points:
                if arrives is an_empty_folder and at == 'the publication':
                    continue
                with self.subTest(arrives=arrives.__name__, at=at):
                    free()
                    put = []

                    def arrive():
                        arrives()
                        put.append(os.lstat(folder).st_ino)

                    with self.assertRaisesRegex(session.SessionError, re.escape(
                            f'holds something else: {folder}; move it away, then start again')):
                        launch_while(arrive, at)
                    self.assertEqual(put, [os.lstat(folder).st_ino])
                    self.assertEqual(stays, held())
                    self.assertEqual([str(folder)], [str(path) for path in folder.parent.iterdir()])
        # The folder cannot be published: the launch says so, and names no other folder.
        free()
        with mock.patch.object(os, 'rename', side_effect=PermissionError('not permitted')):
            with self.assertRaisesRegex(session.SessionError, 'could not be written at .*: not permitted'):
                self.delegating_argv()
        self.assertEqual([], list(folder.parent.iterdir()))

    def test_a_launch_folder_windows_refuses_to_rename_while_its_new_files_are_read(self):
        # Windows refuses to rename a folder while a program holds a file inside it open, and a
        # scanner opens each new file as it is closed: a launch renamed its folder right after
        # writing it and stopped there with WinError 5. The refusal is given here by the rename.
        import host_platform
        agents, actual = self.delegating_argv()
        folder = session.launch_folder(self.store.state_root, actual)
        rename = os.rename

        def read_meanwhile(times):
            asked = []

            def refusing(source, target):
                if Path(target) == folder:
                    asked.append(source)
                    if len(asked) <= times:
                        raise PermissionError(errno.EACCES, 'Access is denied', str(source), 5, str(target))
                return rename(source, target)
            return asked, refusing

        # The files are closed after a moment: the rename is asked again and the launch goes on.
        shutil.rmtree(folder)
        asked, refusing = read_meanwhile(3)
        with mock.patch.object(host_platform, 'WINDOWS', True), \
                mock.patch.object(os, 'rename', side_effect=refusing), \
                contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(actual, self.delegating_argv()[1])
        self.assertEqual(4, len(asked))
        self.assertEqual('', said.getvalue())
        self.assertEqual([str(folder)], [str(path) for path in folder.parent.iterdir()])
        self.assertEqual(folder, session._verified_launch_files(self.store.state_root, folder))

        # Another launch of the same files publishes the folder while this one waits: that folder
        # is the one this launch wanted.
        shutil.rmtree(folder)
        files = {'system-prompt.md': 'other'}
        asked, refusing = read_meanwhile(10 ** 6)
        published = []

        def overtaken(source, target):
            if Path(target) == folder and len(asked) == 2 and not published:
                with mock.patch.object(os, 'rename', rename):
                    published.append(self.delegating_argv()[1])
            return refusing(source, target)

        with mock.patch.object(host_platform, 'WINDOWS', True), \
                mock.patch.object(os, 'rename', side_effect=overtaken):
            self.assertEqual(actual, self.delegating_argv()[1])
        self.assertEqual([actual], published)
        self.assertEqual([str(folder)], [str(path) for path in folder.parent.iterdir()])

        # The files stay open past the wait: the launch stops, says where and what to do, and
        # leaves nothing under the folder's name.
        shutil.rmtree(folder)
        asked, refusing = read_meanwhile(10 ** 6)
        with mock.patch.object(host_platform, 'WINDOWS', True), \
                mock.patch.object(host_platform, 'RENAME_WAIT_S', .3), \
                mock.patch.object(host_platform, 'LOCK_NOTICE_S', .1), \
                mock.patch.object(os, 'rename', side_effect=refusing), \
                contextlib.redirect_stderr(io.StringIO()) as said, \
                self.assertRaises(session.SessionError) as stopped:
            self.delegating_argv()
        self.assertGreater(len(asked), 2)
        self.assertIn(f'the launch files could not be written at {folder}: ', str(stopped.exception))
        self.assertTrue(str(stopped.exception).endswith(
            '; Windows refuses this while another program, as a rule an antivirus reading new files, has a file '
            'of the new folder open: start again'), str(stopped.exception))
        self.assertEqual(1, said.getvalue().count('agent-bios: waiting for another program to close the files of '))
        self.assertEqual([], list(folder.parent.iterdir()))

        # On another system a refusal is no scanner's: it is raised at the first rename.
        asked, refusing = read_meanwhile(10 ** 6)
        with mock.patch.object(host_platform, 'WINDOWS', False), \
                mock.patch.object(os, 'rename', side_effect=refusing), \
                self.assertRaises(session.SessionError) as stopped:
            self.delegating_argv()
        self.assertEqual(1, len(asked))
        self.assertFalse(str(stopped.exception).endswith('start again'), str(stopped.exception))

    def test_a_child_definition_with_a_field_no_file_carries_is_refused(self):
        argv = self.argv[:4] + ['--agents', json.dumps({'sweep': {
            'description': 'SWEEP', 'model': 'model-s', 'prompt': 'role', 'permissionMode': 'plan'}})]
        with self.assertRaisesRegex(session.SessionError, "'sweep' has a field this launch cannot deliver"):
            session.compose_argv('not-invoked', argv, 'claude', self.snapshot, self.project, self.env,
                                 state_root=self.store.state_root)
        self.assertFalse((self.store.state_root / 'sessions/launches').exists())

    def test_a_command_line_windows_cannot_start_is_refused_by_name(self):
        program, shim = 'C:\\tools\\claude.exe', 'C:\\tools\\claude.cmd'
        fits = ['--model', 'test-model', '--plugin-dir', 'C:\\state folder\\tier (1)', '--', '한글 prompt']
        for command in (program, shim):
            self.assertIsNone(session.start_refusal(command, fits, windows=True))
        self.assertIsNone(session.start_refusal(shim, ['x' * 40000, 'a&b'], windows=False))
        self.assertIsNone(session.start_refusal(program, ['x' * 20000, 'a&b "c"'], windows=True))
        self.assertRegex(session.start_refusal(program, ['x' * 33000], windows=True), 'at most 32766 characters')
        self.assertRegex(session.start_refusal(shim, ['x' * 8000], windows=True), 'takes a command line of 8191')
        self.assertRegex(session.start_refusal(shim, ['a&b' * 3000], windows=True), 'takes a command line of 8191')
        # cmd.exe takes these as they are: quoted by the spaces they hold, or with no syntax of its own
        for safe in ('what & why', 'a < b | c > d ^ e', 'say "hi"', '{"model":"x","tools":["Read"]}', 'tier (1)'):
            with self.subTest(safe=safe):
                self.assertIsNone(session.start_refusal(shim, ['--model', safe], windows=True))
        # and these it would read as its own: syntax outside quotes, a quotation mark that leaves the
        # rest of the line unquoted, a percent sign, a line break
        for unsafe in ('a&b', 'a^b', 'a|b', 'a<b', 'a>b', '100% of it', 'line\nbreak', 'tab\there',
                       'half "quoted & rest'):
            with self.subTest(unsafe=unsafe):
                self.assertRegex(session.start_refusal(shim, ['--model', unsafe], windows=True),
                                 'cmd.exe, which reads .* in argument 2 ')
        self.assertRegex(session.start_refusal(shim, ['an "open quote', 'what & why'], windows=True),
                         "reads '&' in argument 2 ")
        self.assertRegex(session.start_refusal('C:\\R&D\\claude.cmd', [], windows=True), 'in its own path')
        # The shim names its own directory on a line without quotation marks.
        self.assertRegex(session.start_refusal('C:\\R & D\\claude.cmd', [], windows=True), 'in its own path')
        # Windows counts UTF-16 units: a character outside the Basic Multilingual Plane is two.
        self.assertIsNone(session.start_refusal(shim, ['\U0001F600' * 3000], windows=True))
        self.assertRegex(session.start_refusal(shim, ['\U0001F600' * 4200], windows=True), 'and this one has 84\\d\\d')
        self.assertRegex(session.start_refusal(program, ['\U0001F600' * 17000], windows=True), 'at most 32766')
        # The shim's last line holds its directory twice before the arguments, and cmd.exe takes
        # 8,191 for that line as well.
        deep = 'C:\\' + 'd' * 200 + '\\claude.cmd'
        self.assertIsNone(session.start_refusal(shim, ['x' * 7400], windows=True))
        self.assertRegex(session.start_refusal(deep, ['x' * 7400], windows=True),
                         'takes a command line of 8191 characters, 906 of them for the shim')
        # The line and the allowance together fill 8,191 and no more, each counted in UTF-16 units:
        # 20 for the shim and a space, 516 for its own line, and the argument.
        self.assertIsNone(session.start_refusal(shim, ['x' * 7655], windows=True))
        self.assertRegex(session.start_refusal(shim, ['x' * 7656], windows=True), '516 of them for the shim')
        wide = 'C:\\\U0001F600\\claude.cmd'
        self.assertIsNone(session.start_refusal(wide, ['x' * 7664], windows=True))
        self.assertRegex(session.start_refusal(wide, ['x' * 7665], windows=True), '510 of them for the shim')
        self.assertEqual([shim, *fits], session.host_command(shim, fits))
        # A preview and a launch are refused alike, and nothing is written for either.
        started = []
        with mock.patch.object(session, 'start_refusal',
                               side_effect=lambda command, arguments: started.append(arguments) or 'cannot start'):
            for materialize in (False, True):
                with self.assertRaisesRegex(session.SessionError, 'cannot start'):
                    self.delegating_argv(materialize=materialize)
        self.assertEqual(['--session-id', '00000000-0000-0000-0000-000000000000', '--model'], started[0][:3])
        self.assertEqual(started[0], started[1])
        self.assertFalse((self.store.state_root / 'sessions/launches').exists())
        # A preview is held to every host command the launch runs, the plugin validation among them.
        started.clear()
        with mock.patch.object(session, 'start_refusal',
                               side_effect=lambda command, arguments: started.append(arguments)):
            _, previewed = self.delegating_argv(materialize=False)
        tier = previewed[previewed.index('--plugin-dir') + 1]
        self.assertEqual([['--session-id', '00000000-0000-0000-0000-000000000000', *previewed],
                          ['plugin', 'validate', '--json', tier]], started)
        # A Codex composition is held to the same rule, on the line that holds its instruction text.
        server = mock.MagicMock()
        server.return_value.__enter__.return_value.protocol = types.SimpleNamespace(
            ProtocolError=RuntimeError, developer_instructions=lambda config: 'n' * 9000)
        real = session.start_refusal
        for command, refused in (('C:\\tools\\codex.exe', False), ('C:\\tools\\codex.cmd', True)):
            with self.subTest(command=command), mock.patch.object(session, 'CodexServer', server), \
                    mock.patch.object(session, '_codex_hook_config', return_value={}), \
                    mock.patch.object(session, '_with_codex_hooks', side_effect=lambda result, hooks, config: result), \
                    mock.patch.object(session, 'start_refusal',
                                      side_effect=lambda command, arguments: real(command, arguments, windows=True)):
                argv = ['--model', 'm', '-c', 'developer_instructions="contract"']
                if refused:
                    with self.assertRaisesRegex(session.SessionError, 'takes a command line of 8191 .*--instructions-domains'):
                        session.compose_argv(command, argv, 'codex', self.store.snapshot('codex'), self.project, self.env)
                else:
                    composed = session.compose_argv(command, argv, 'codex', self.store.snapshot('codex'),
                                                    self.project, self.env)
                    self.assertGreater(len(composed[-1]), 9000)
        # The questions a launch asks its host first are held to the rule before they are asked.
        with mock.patch.object(session, 'start_refusal', return_value='cannot start'), \
                mock.patch.object(session.subprocess, 'run') as asked:
            with self.assertRaisesRegex(session.SessionError, 'cannot start'):
                session._claude_exclusion_version('claude.cmd', self.project, self.env)
            with self.assertRaisesRegex(session.SessionError, 'cannot start'):
                session._claude_accepts_plugin('claude.cmd', self.root / 'tier', self.project, self.env, 'plugin')
            codex = session.CodexServer('codex.cmd', ['-c', 'features.apps=false'], self.project, self.env)
            with mock.patch.object(codex.protocol, 'ensure_schema') as schema:
                with self.assertRaisesRegex(session.SessionError, 'cannot start'):
                    codex.__enter__()
        asked.assert_not_called()
        schema.assert_not_called()
        # A Codex launch holds its text on the command line, and its refusal says what shortens it.
        with mock.patch.object(session, 'start_refusal', return_value='cannot start'):
            with self.assertRaisesRegex(session.SessionError, 'cannot start. A Codex launch .*--instructions-domains'):
                session._startable('codex.cmd', 'codex', ['-c', 'developer_instructions="x"'])

    def test_exclusion_adds_one_exact_path_and_preserves_other_arguments_and_files(self):
        before = {path: path.read_bytes() for path in (self.global_file, self.project / 'CLAUDE.md')}
        actual = self.excluded_argv()
        values = session._settings_values(actual)
        self.assertEqual([{'claudeMdExcludes': [str(self.global_file), str(self.home / '.claude/rules') + '/**']}],
                         [json.loads(x) for x in values])
        self.assertEqual(actual[:4], self.argv[:4])
        self.assertEqual(actual[-2:], ['--', 'user prompt'])
        self.assertEqual(before, {path: path.read_bytes() for path in before})

    def test_existing_settings_are_refused_instead_of_replaced(self):
        for settings in (['--settings', '/not-read/user.json'], ['--settings={"permissions":{}}']):
            with self.subTest(settings=settings), mock.patch.object(session.subprocess, 'run') as native:
                with self.assertRaisesRegex(session.SessionError, 'existing --settings'):
                    session.compose_argv('not-invoked', settings + self.argv, 'claude', self.snapshot,
                                         self.project, self.env, include_global_instructions=False)
                native.assert_not_called()

    def test_unsupported_codex_exclusion_never_reaches_a_host(self):
        with mock.patch.object(session, 'recover_activations') as recover, mock.patch.object(session, 'CodexServer') as native:
            with self.assertRaisesRegex(session.SessionError, 'not supported'):
                session.launch('not-invoked', [], self.store.state_root, 'codex', self.snapshot,
                               self.project, self.env, include_global_instructions=False)
            recover.assert_not_called()
            native.assert_not_called()

    def test_ambiguous_paths_fail_without_changing_environment(self):
        for value in ('', 'relative', str(self.home / 'glob[dir]')):
            env = {**self.env, 'CLAUDE_CONFIG_DIR': value}
            before = dict(env)
            with self.subTest(value=value), self.assertRaisesRegex(session.SessionError, 'relative|empty|metacharacters'):
                session._claude_global_instruction_patterns(env, self.project)
            self.assertEqual(env, before)
        alias = self.root / 'alias'
        alias.symlink_to(self.home / '.claude', target_is_directory=True)
        with self.assertRaisesRegex(session.SessionError, 'symlink'):
            session._claude_global_instruction_patterns({'CLAUDE_CONFIG_DIR': str(alias)}, self.project)

    def test_project_alias_cannot_be_silently_excluded(self):
        project = self.project / 'CLAUDE.md'
        project.unlink()
        project.symlink_to(self.global_file)
        with self.assertRaisesRegex(session.SessionError, 'same file'):
            session._claude_global_instruction_patterns(self.env, self.project)

    def test_native_lexical_path_normalization_precedes_symlink_resolution(self):
        outside = self.root / 'outside' / 'target'
        outside.mkdir(parents=True)
        (self.home / 'link').symlink_to(outside, target_is_directory=True)
        configured = str(self.home) + '/link/../.claude'
        # Native Claude uses path.join(configHome, 'CLAUDE.md'/'rules') before
        # filesystem access, so the discarded link component is never traversed.
        actual = session._claude_global_instruction_patterns(
            {**self.env, 'CLAUDE_CONFIG_DIR': configured}, self.project)
        self.assertEqual([str(self.global_file), str(self.home / '.claude/rules') + '/**'], actual)

    def test_project_alias_into_user_rules_cannot_be_silently_excluded(self):
        rule = self.home / '.claude/rules/example.md'
        rule.parent.mkdir()
        rule.write_text('SHARED instruction\n')
        self.global_file.unlink()
        project = self.project / 'CLAUDE.md'
        project.unlink()
        project.symlink_to(rule)
        with self.assertRaisesRegex(session.SessionError, 'same file'):
            session._claude_global_instruction_patterns(self.env, self.project)

    def test_config_root_that_is_also_project_instructions_is_refused(self):
        with self.assertRaisesRegex(session.SessionError, 'also belong'):
            session._claude_global_instruction_patterns(self.env, self.home / '.claude')
        configured = self.project / '.claude'
        configured.mkdir()
        (configured / 'CLAUDE.md').write_text('PROJECT AND GLOBAL\n')
        with self.assertRaisesRegex(session.SessionError, 'also belong'):
            session._claude_global_instruction_patterns({'CLAUDE_CONFIG_DIR': str(configured)}, self.project)

    def test_exclusion_choice_and_actual_settings_survive_resume(self):
        argv = self.excluded_argv()
        record = session.prepare(self.store.state_root, 'claude', self.snapshot, argv,
                                 self.project, self.env, include_global_instructions=False)
        session.observe_and_pin(self.store.state_root, record, 'excluded-session', {'method': 'test-control'})
        with mock.patch.object(session, '_claude_exclusion_version') as version, mock.patch.object(session.subprocess, 'call', return_value=0) as native:
            session.launch('claude', [], self.store.state_root, 'claude', {}, env={'HOME': str(self.root / 'other')},
                           resume_id='excluded-session')
        self.assertFalse(session.read_pin(self.store.state_root, 'claude', 'excluded-session')['include_global_instructions'])
        self.assertEqual(native.call_args.args[0], ['claude', '--resume', 'excluded-session', *argv])
        self.assertEqual(native.call_args.kwargs['env']['HOME'], str(self.home))
        version.assert_called_once()

    def test_pinning_observed_session_does_not_reinspect_mutable_user_rules(self):
        record = session.prepare(self.store.state_root, 'claude', self.snapshot, self.excluded_argv(),
                                 self.project, self.env, include_global_instructions=False)
        rules = self.home / '.claude/rules'
        rules.symlink_to(self.project, target_is_directory=True)
        session.observe_and_pin(self.store.state_root, record, 'rules-drift-session', {'method': 'test-control'})
        self.assertEqual('rules-drift-session', session.read_pin(self.store.state_root, 'claude', 'rules-drift-session')['session_id'])
        with mock.patch.object(session.subprocess, 'call') as native:
            with self.assertRaisesRegex(session.SessionError, 'symlinked user rules'):
                session.launch('not-invoked', [], self.store.state_root, 'claude', {}, resume_id='rules-drift-session')
            native.assert_not_called()

    def test_module_resume_refuses_an_exclusion_override_before_recovery(self):
        with mock.patch.object(session, 'recover_activations') as recover:
            with self.assertRaisesRegex(session.SessionError, 'recorded global instruction choice'):
                session.launch('not-invoked', [], self.store.state_root, 'claude', {},
                               resume_id='existing-session', include_global_instructions=False)
            recover.assert_not_called()

    def test_old_pins_default_to_inclusion_and_false_claims_are_rejected(self):
        record = session.prepare(self.store.state_root, 'claude', self.snapshot, self.argv, self.project, self.env)
        session.observe_and_pin(self.store.state_root, record, 'old-session', {'method': 'test-control'})
        path = self.store.state_root / 'sessions/pins/claude/old-session.json'
        pin = json.loads(path.read_text())
        pin.pop('include_global_instructions')
        session.atomic_json(path, pin)
        self.assertTrue(session._record_instruction_choice(session.read_pin(self.store.state_root, 'claude', 'old-session'), self.env))
        for value, message in ((False, 'declared global instruction exclusion'), ('false', 'boolean')):
            with self.subTest(value=value):
                session.atomic_json(path, {**pin, 'include_global_instructions': value})
                with self.assertRaisesRegex(session.SessionError, message):
                    session.read_pin(self.store.state_root, 'claude', 'old-session')

    def test_unknown_or_old_claude_version_refuses_exclusion(self):
        for output in ('2.1.262 (Claude Code)', 'not a native version'):
            result = subprocess.CompletedProcess(['claude', '--version'], 0, output, '')
            with self.subTest(output=output), mock.patch.object(session.subprocess, 'run', return_value=result):
                with self.assertRaisesRegex(session.SessionError, '2.1.263'):
                    session.compose_argv('claude', [], 'claude', self.snapshot, self.project, self.env,
                                         include_global_instructions=False)


@unittest.skipUnless(shutil.which('codex'), 'installed Codex CLI required for real loader probe')
class RealCodexTests(unittest.TestCase):
    def test_real_config_and_prompt_preserve_native_sources(self):
        command = shutil.which('codex')
        with tempfile.TemporaryDirectory(prefix='instructions-real-loader-') as tmp:
            root = Path(tmp)
            home, project = root / 'host', root / 'project'
            home.mkdir(); project.mkdir()
            (home / 'config.toml').write_text('developer_instructions = "NATIVE_DEV_CANARY"\n')
            (home / 'custom.config.toml').write_text('developer_instructions = "PROFILE_DEV_CANARY"\n')
            (home / 'AGENTS.md').write_text('USER_GLOBAL_CANARY\n')
            (project / 'AGENTS.md').write_text('PROJECT_CANARY\n')
            before = {p: p.read_bytes() for p in (home / 'config.toml', home / 'custom.config.toml', home / 'AGENTS.md', project / 'AGENTS.md')}
            env = dict(os.environ, CODEX_HOME=str(home))
            snapshot = {'instruction_text': 'PRIVATE_INSTRUCTIONS_CANARY'}
            projected = session.compose_argv(command, ['-c', 'developer_instructions="LAUNCH_CANARY"'], 'codex', snapshot, project, env)
            probe = subprocess.run([command, 'debug', 'prompt-input', *projected], cwd=project, env=env,
                                   capture_output=True, text=True, timeout=45)
            self.assertEqual(probe.returncode, 0, probe.stderr[-1000:])
            for marker in ('NATIVE_DEV_CANARY', 'USER_GLOBAL_CANARY', 'PROJECT_CANARY', 'PRIVATE_INSTRUCTIONS_CANARY', 'LAUNCH_CANARY'):
                self.assertIn(marker, probe.stdout)
            vanilla = subprocess.run([command, 'debug', 'prompt-input'], cwd=project, env=env,
                                     capture_output=True, text=True, timeout=45)
            self.assertEqual(vanilla.returncode, 0)
            self.assertNotIn('PRIVATE_INSTRUCTIONS_CANARY', vanilla.stdout)
            # Codex 0.153.4 accepts this profile for runtime commands but rejects
            # it for app-server.  The private adapter must fail before it could
            # silently read base config instead of profile config.
            rejected = subprocess.run([command, '--profile', 'custom', 'app-server', '--stdio'],
                                      cwd=project, env=env, capture_output=True, text=True, timeout=45)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('--profile only applies to runtime commands', rejected.stderr)
            with self.assertRaisesRegex(session.SessionError, 'profile.*private instructions activation'):
                session.compose_argv(command, ['--profile', 'custom'], 'codex', snapshot, project, env)
            self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_real_host_session_id_is_persisted_and_readable(self):
        command = shutil.which('codex')
        with tempfile.TemporaryDirectory(prefix='instructions-real-session-') as tmp:
            env = dict(os.environ, CODEX_HOME=str(Path(tmp) / 'host'))
            Path(env['CODEX_HOME']).mkdir()
            state = Path(tmp) / 'private'
            store = InstructionsStore(Path(__file__).resolve().parents[1], state, Path(tmp) / 'user')
            store.install([])
            snapshot = store.snapshot('codex')
            record = session.prepare(state, 'codex', snapshot,
                                     ['-c','developer_instructions="PIN_CANARY"'], tmp, env)
            host_id = session.create_codex_session(command, record['argv'], state, record, tmp, env)
            pin = session.read_pin(state, 'codex', host_id)
            self.assertEqual(pin['content_ref'], snapshot['content_ref'])
            # F-22: a Codex activation always records what rollout it resolved and how, so a reader can
            # tell a pin that tried and could not from one written before this binding existed.
            self.assertEqual({'rollout_path', 'rollout_id', 'rollout_method'} & set(pin),
                             {'rollout_path', 'rollout_id', 'rollout_method'})
            self.assertTrue(pin['evidence']['method'].endswith('+' + pin['rollout_method']))
            self.assertEqual(pin['rollout_id'] is None, pin['rollout_method'] == session.ROLLOUT_UNRESOLVED)
            # What the installed host offers a rollout join, measured under THIS temporary CODEX_HOME and
            # nowhere else (F-22, candidates 1 and 2). Names, counts and booleans; printed so an umbrella
            # run records them, and asserted only where the pin already claims it.
            host_home = Path(env['CODEX_HOME'])
            thread_path = pin['evidence'].get('thread_path')
            rollouts = [p for p in host_home.rglob('rollout-*.jsonl*') if p.is_file()]
            by_name = [p.name for p in rollouts if host_id in p.name]
            indexed = []
            for db in host_home.rglob('*.sqlite*'):
                try:
                    with closing(sqlite3.connect(f'file:{db}?mode=ro', uri=True)) as conn:
                        if conn.execute("select name from sqlite_master where type='table' and name='threads'").fetchone():
                            indexed += [row[0] for row in conn.execute(
                                'select rollout_path from threads where id = ?', (host_id,)) if row[0]]
                except sqlite3.Error:
                    continue
            meta_ids = []
            for rollout in rollouts:
                try:
                    first = json.loads(rollout.read_text(encoding='utf-8').splitlines()[0])
                except (OSError, ValueError, IndexError):
                    continue
                payload = first.get('payload') if isinstance(first.get('payload'), dict) else first
                meta_ids.append(payload.get('id'))
            real = {str(Path(p).resolve()) for p in rollouts}
            print(f"F22-PROBE thread_path_is_a_rollout="
                  f"{bool(thread_path) and str(Path(thread_path).resolve()) in real} "
                  f"thread_path_name={Path(thread_path).name if thread_path else None} "
                  f"rollout_meta_id_is_thread_id={meta_ids.count(host_id)}/{len(meta_ids)} "
                  f"index_rollout_is_the_rollout={sum(1 for row in indexed if str(Path(row).resolve()) in real)}")
            # With the installed host the rollout IS resolved, and by its name alone: the pin's id is the
            # uuid in the rollout's file name, and that is the id the rollout's own first record carries,
            # which is what a reader joins on. A host that stopped giving a usable path would fall to the
            # index and still resolve; one that gave neither would fail here, which is the point.
            self.assertIn(pin['rollout_method'], ('thread.path', 'index'))
            self.assertIsNotNone(pin['rollout_id'], pin['evidence'])
            self.assertEqual([str(Path(pin['rollout_path']).resolve())], [str(p.resolve()) for p in rollouts])
            self.assertIn(pin['rollout_id'], Path(pin['rollout_path']).name)
            self.assertEqual([pin['rollout_id']], [i for i in meta_ids if i == pin['rollout_id']])
            print(f"F22-PROBE thread_path_set={thread_path is not None} "
                  f"thread_path_exists={bool(thread_path) and Path(thread_path).exists()} "
                  f"rollouts_under_home={len(rollouts)} rollout_named_by_thread_id={len(by_name)} "
                  f"index_rows_for_thread={len(indexed)} "
                  f"index_rollout_exists={sum(1 for row in indexed if Path(row).exists())}")
            with session.CodexServer(command, cwd=tmp, env=env) as server:
                read = server.call('thread/read', {'threadId': host_id, 'includeTurns': False})
                self.assertEqual(read['thread']['id'], host_id)
            # Real host persisted the thread, but simulate process loss before pin publication.
            (state / 'sessions/pins/codex' / f'{host_id}.json').unlink()
            record['state'] = 'PREPARED'
            session.atomic_json(state / 'runtime/activations' / record['intent_id'] / 'journal.json', record)
            recovered = session.recover_activations(state, command, 'codex', env)
            self.assertEqual(recovered['pinned'], [host_id])
            replaced = session.read_pin(state, 'codex', host_id)
            self.assertEqual(replaced['content_ref'], snapshot['content_ref'])
            # A recovered activation records the rollout too; a pin it wrote without these keys would
            # read as one written before the binding existed.
            self.assertIn('rollout_id', replaced)
            self.assertTrue(replaced['evidence']['method'].endswith('+' + replaced['rollout_method']))


if __name__ == '__main__':
    unittest.main()
