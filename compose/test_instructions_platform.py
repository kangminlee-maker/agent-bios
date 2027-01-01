"""OS-independent entrypoint contract and real local lock checks."""
import contextlib
import errno
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import host_platform
from instructions_transaction import TransactionError, transaction_lock, try_transaction_lock

# A child that holds an exclusive flock on argv[1] until it is killed.
# a child holding a lock that lets go after 8 s: a wait without a bound returns late and fails, never hangs
HOLD = "import fcntl,sys,time; f=open(sys.argv[1],'a'); fcntl.flock(f,fcntl.LOCK_EX); print('held',flush=True); time.sleep(8)"

ROOT=Path(__file__).resolve().parents[1]
class HostPlatformTests(unittest.TestCase):
    def test_windows_entrypoint_is_an_argv_not_shell_text(self):
        with patch.object(host_platform,'WINDOWS',True):
            argv=host_platform.cli_argv(Path('folder with spaces'),'instructions','show','한글 & value')
        self.assertEqual(argv,[sys.executable,str(Path('folder with spaces/compose/native_cli.py')),'instructions','show','한글 & value'])
    def test_the_posix_entrypoint_runs_the_bash_there_is(self):
        # NixOS and Guix have bash on PATH and no /bin/bash.
        for system, found in (('/bin/bash', '/bin/bash'), (None, '/run/current-system/sw/bin/bash')):
            with self.subTest(system=system), patch.object(host_platform,'WINDOWS',False), \
                    patch.object(host_platform.os,'access',lambda path, mode: path == system), \
                    patch.object(host_platform.shutil,'which',return_value='/run/current-system/sw/bin/bash'):
                self.assertEqual([found,str(Path('root/install.sh')),'update'],host_platform.cli_argv(Path('root'),'update'))
    def test_an_npm_codex_shim_gives_way_to_the_program_inside_its_package(self):
        # npm's codex.cmd runs under cmd.exe, which takes a quarter of the command line the program does.
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)
            for name in ('codex.CMD','codex.exe','claude.cmd'):(folder/name).write_text('')
            shim=str(folder/'codex.CMD')
            self.assertIsNone(host_platform.npm_codex_program(shim))
            for relative in reversed(host_platform.NPM_CODEX_PROGRAMS):
                program=folder/relative
                program.parent.mkdir(parents=True)
                program.write_text('')
                self.assertEqual(str(program),host_platform.npm_codex_program(shim))
            for relative in host_platform.NPM_CODEX_PROGRAMS:
                self.assertEqual({'A':'1','CODEX_MANAGED_BY_NPM':'1','CODEX_MANAGED_PACKAGE_ROOT':str(folder.resolve()/'node_modules/@openai/codex')},
                                 host_platform.npm_codex_environment(str(folder/relative),{'A':'1','CODEX_MANAGED_BY_PNPM':'1'}))
            self.assertEqual({'CODEX_MANAGED_BY_PNPM':'1'},host_platform.npm_codex_environment(shim,{'CODEX_MANAGED_BY_PNPM':'1'}))
            for other in ('codex.exe','claude.cmd'):
                self.assertIsNone(host_platform.npm_codex_program(str(folder/other)))
    def test_existing_lock_is_reentrant_without_creating_readonly_state(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'state'
            with try_transaction_lock(root) as held:self.assertFalse(held)
            self.assertFalse(root.exists())
            with transaction_lock(root):
                with try_transaction_lock(root) as held:self.assertTrue(held)
    def test_a_held_transaction_lock_is_refused_naming_its_setup_holder(self):
        # D-20261102-49b466: a writer waits at most the bound, says after the notice what it waits for,
        # and refuses naming the lock and the setup apply whose running receipt holds it. A receipt
        # whose recorded process identity no longer matches names nobody.
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'state'
            root.mkdir(mode=0o700)
            lock=root/'.corpus-store.lock'
            child=subprocess.Popen([sys.executable,'-c',HOLD,str(lock)],stdout=subprocess.PIPE,text=True)
            try:
                self.assertEqual(child.stdout.readline().strip(),'held')
                receipts=root/'setup/receipts'
                receipts.mkdir(parents=True)
                owner={'pid':child.pid,'process_identity':host_platform.process_identity(child.pid)}
                (receipts/'gone.json').write_text(json.dumps({'state':'running','review_id':'review-gone','created_at':0,
                                                              'owner':{**owner,'process_identity':'another process'}}))
                (receipts/'live.json').write_text(json.dumps({'state':'running','review_id':'review-live','created_at':0,'owner':owner}))
                said=io.StringIO()
                with patch.object(host_platform,'LOCK_WAIT_S',.6),patch.object(host_platform,'LOCK_NOTICE_S',.2),\
                        contextlib.redirect_stderr(said),self.assertRaises(TransactionError) as refused:
                    with transaction_lock(root):
                        self.fail('took a lock another process holds')
                self.assertIn(f'the instructions transaction lock ({lock}) is still held after 0.6 s, held by setup apply '
                              f'review-live, pid {child.pid}, started ',str(refused.exception))
                self.assertNotIn('review-gone',str(refused.exception))
                self.assertIn(f'waiting for the instructions transaction lock ({lock}), held by setup apply review-live',
                              said.getvalue())
            finally:
                child.kill()
                child.wait()
                child.stdout.close()

    def test_a_folder_rename_windows_refuses_is_asked_again_while_the_name_stays_free(self):
        # Windows refuses to rename a folder while a program holds a file inside it open, and a
        # scanner opens each new file as its writer closes it. The refusal is given here by a
        # rename that refuses a number of times, so the rule is driven on any system.
        import os
        rename,replace=os.rename,os.replace
        def refusing(times,through,taken=None):
            asked=[]
            def refused(source,target):
                asked.append(str(target))
                if len(asked)<=times:
                    if taken:
                        taken(Path(target))
                    raise PermissionError(errno.EACCES,'Access is denied',str(source),5,str(target))
                return through(source,target)
            return asked,refused
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            def written(name):
                folder=root/name
                folder.mkdir()
                (folder/'file').write_text('text')
                return folder
            for name,replacing,through in (('renamed',False,rename),('replaced',True,replace)):
                asked,refused=refusing(2,through)
                said=io.StringIO()
                with patch.object(host_platform,'WINDOWS',True),contextlib.redirect_stderr(said),\
                        patch.object(os,'replace' if replacing else 'rename',side_effect=refused):
                    host_platform.rename_folder(written(name+'.staging'),root/name,replace=replacing)
                self.assertEqual(([str(root/name)]*3,'text',''),(asked,(root/name/'file').read_text(),said.getvalue()))
            # A name that is taken meanwhile is the caller's to handle: raised as it came, at once.
            asked,refused=refusing(10**6,rename,taken=lambda target:target.mkdir(exist_ok=True))
            with patch.object(host_platform,'WINDOWS',True),patch.object(os,'rename',side_effect=refused),\
                    self.assertRaises(PermissionError) as raised:
                host_platform.rename_folder(written('taken.staging'),root/'taken')
            self.assertEqual((1,False),(len(asked),isinstance(raised.exception,host_platform.RenameWaitExpired)))
            # On another system a refusal is not a scanner's, and neither is any other error.
            asked,refused=refusing(10**6,rename)
            with patch.object(host_platform,'WINDOWS',False),patch.object(os,'rename',side_effect=refused),\
                    self.assertRaises(PermissionError):
                host_platform.rename_folder(written('elsewhere.staging'),root/'elsewhere')
            self.assertEqual(1,len(asked))
            with patch.object(host_platform,'WINDOWS',True),self.assertRaises(FileNotFoundError):
                host_platform.rename_folder(root/'never written',root/'named')
            # Still refused when the wait runs out: one line says what is awaited, then RenameWaitExpired.
            asked,refused=refusing(10**6,rename)
            said=io.StringIO()
            with patch.object(host_platform,'WINDOWS',True),patch.object(host_platform,'RENAME_WAIT_S',.4),\
                    patch.object(host_platform,'LOCK_NOTICE_S',.1),patch.object(os,'rename',side_effect=refused),\
                    contextlib.redirect_stderr(said),self.assertRaises(host_platform.RenameWaitExpired) as raised:
                host_platform.rename_folder(written('held.staging'),root/'held')
            self.assertGreater(len(asked),3)
            self.assertEqual(f"agent-bios: waiting for another program to close the files of {root/'held.staging'}; "
                             'giving up after 0.4 s\n',said.getvalue())
            self.assertEqual((str(root/'held'),True,False),
                             (raised.exception.filename2,(root/'held.staging/file').is_file(),(root/'held').exists()))
            # A stream that cannot take the line - closed, or a pipe nobody reads - does not end the wait.
            class Broken(io.StringIO):
                def write(self,text):
                    raise BrokenPipeError(errno.EPIPE,'Broken pipe')
            closed=io.StringIO()
            closed.close()
            for name,stream in (('unread',Broken()),('closed',closed)):
                began=[]
                def late(source,target):
                    began.append(time.monotonic())
                    if began[-1]-began[0]<.25:
                        raise PermissionError(errno.EACCES,'Access is denied',str(source),5,str(target))
                    return rename(source,target)
                with patch.object(host_platform,'WINDOWS',True),patch.object(host_platform,'LOCK_NOTICE_S',.1),\
                        patch.object(os,'rename',side_effect=late):
                    host_platform.rename_folder(written(name+'.staging'),root/name,stream=stream)
                self.assertEqual('text',(root/name/'file').read_text())

    def test_the_windows_lock_emulation_waits_no_longer_than_the_bound(self):
        # The emulation retried a blocking request forever; driven here through a primitive that
        # always reports the byte held, it raises LockWaitExpired at the bound, and BlockingIOError
        # at once for LOCK_NB.
        calls=[0]
        def held(fd,mode,size):
            # a retry without a bound is stopped after 5 s of tries rather than spinning forever
            calls[0]+=1
            if calls[0]>100:
                raise AssertionError('the emulation kept retrying past the bound')
            raise OSError(errno.EACCES,'held')
        with tempfile.TemporaryFile() as f,patch.object(host_platform,'LOCK_WAIT_S',.3):
            with self.assertRaises(host_platform.LockWaitExpired):
                host_platform.emulated_flock(f.fileno(),2,held,0,1)
            with self.assertRaises(BlockingIOError):
                host_platform.emulated_flock(f.fileno(),2|4,held,0,1)
            host_platform.emulated_flock(f.fileno(),2,lambda fd,mode,size:None,0,1)

    def test_native_version_does_not_install_or_require_bash(self):
        p=subprocess.run([sys.executable,str(ROOT/'compose/native_cli.py'),'--version'],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertRegex(p.stdout.strip(),r'^\d+\.\d+\.\d+$')

    def test_package_import_does_not_need_compose_on_pythonpath(self):
        p=subprocess.run([sys.executable, '-c', 'import compose.instructions_transaction; import compose.instructions_store'],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
