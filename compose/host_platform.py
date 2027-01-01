"""Small OS boundary shared by the native entrypoint, installer and launcher."""
from __future__ import annotations
import errno
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

WINDOWS = os.name == 'nt'

# Every exclusive lock a writer takes waits at most LOCK_WAIT_S, says after LOCK_NOTICE_S what it waits
# for, and then refuses naming the lock (D-20261102-49b466). Read at each call, so a control can scale
# them. Measured holds: an install 0.38 s, verify 0.034 s, a launcher preset save under 1 ms; only a
# setup apply holds the transaction lock for minutes, and the refusal names it.
LOCK_WAIT_S = 30.0
LOCK_NOTICE_S = 2.0
LOCK_RETRY_S = 0.05


# Windows refuses to rename a folder while any program holds a file inside it open, whatever
# sharing that program asked for, and a scanner opens each new file as its writer closes it. A
# folder renamed right after its files were written is refused with PermissionError until the
# scanner is done with them (a launch folder on a Windows PC, 2026-12-28, WinError 5; the snapshot
# and the release of the same installation, renamed after a pass over their files, went through).
# rename_folder asks again every RENAME_RETRY_S for at most RENAME_WAIT_S, and after
# LOCK_NOTICE_S says what it waits for.
RENAME_WAIT_S = 10.0
RENAME_RETRY_S = 0.02


class LockWaitExpired(TimeoutError):
    """An exclusive lock another process still held when the wait bound ran out."""


class RenameWaitExpired(PermissionError):
    """The rename of a new folder that Windows still refused when RENAME_WAIT_S ran out."""


def emulated_flock(fd, operation, locking, unlock_mode, try_mode) -> None:
    """flock's LOCK_EX/LOCK_NB/LOCK_UN over a byte-range `locking` call (msvcrt on Windows), retried
    every LOCK_RETRY_S. A blocking request used to retry forever; it now waits no longer than
    lock_within would and raises LockWaitExpired. Takes the primitive as arguments so a control can
    drive it on any OS."""
    position = os.lseek(fd, 0, os.SEEK_CUR)
    began = time.monotonic()
    try:
        while True:
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                locking(fd, unlock_mode if operation & 8 else try_mode, 1)
                return
            except OSError as exc:
                if operation & 8 or exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                if operation & 4:
                    raise BlockingIOError(exc.errno, str(exc)) from exc
                if time.monotonic() - began >= LOCK_WAIT_S:
                    raise LockWaitExpired(f"a file lock is still held after {LOCK_WAIT_S:g} s") from exc
                time.sleep(LOCK_RETRY_S)
    finally:
        os.lseek(fd, position, os.SEEK_SET)


if not WINDOWS:
    import fcntl as file_locks
else:
    import msvcrt

    class file_locks:
        LOCK_EX, LOCK_NB, LOCK_UN = 2, 4, 8

        @staticmethod
        def flock(file, operation):
            fd = file if isinstance(file, int) else file.fileno()
            emulated_flock(fd, operation, msvcrt.locking, msvcrt.LK_UNLCK, msvcrt.LK_NBLCK)



def lock_within(file, name, holder=None, stream=None) -> None:
    """Take an exclusive lock on `file` (a descriptor or an object with fileno()), waiting at most
    LOCK_WAIT_S. `name` says what the lock guards and where, as "<what> (<path>)". After LOCK_NOTICE_S
    one line on stderr says what is awaited; at the bound LockWaitExpired names the lock and, where
    `holder()` can tell, who holds it. A writer used to block in flock with no deadline, so one stuck
    holder hung every later command without a word."""
    began = time.monotonic()
    noticed = False
    while True:
        try:
            file_locks.flock(file, file_locks.LOCK_EX | file_locks.LOCK_NB)
            return
        except BlockingIOError:
            pass
        waited = time.monotonic() - began
        if waited >= LOCK_WAIT_S or (not noticed and waited >= LOCK_NOTICE_S):
            held = _holder_text(holder)
            by = f", held by {held}" if held else ""
            if waited >= LOCK_WAIT_S:
                raise LockWaitExpired(f"{name} is still held after {LOCK_WAIT_S:g} s{by}")
            print(f"agent-bios: waiting for {name}{by}; giving up after {LOCK_WAIT_S:g} s",
                  file=stream or sys.stderr, flush=True)
            noticed = True
        time.sleep(LOCK_RETRY_S)


def rename_folder(source, target, replace=False, stream=None) -> None:
    """Give a folder that was just written its name, by os.rename or with `replace` by os.replace,
    asked again on Windows while it is refused with PermissionError and nothing stands under the
    target's name.
    Any other refusal, a refusal on another system and a name that is taken are raised as they
    came; the refusal still standing after RENAME_WAIT_S is raised as RenameWaitExpired."""
    began = time.monotonic()
    noticed = False
    while True:
        try:
            (os.replace if replace else os.rename)(source, target)
            return
        except PermissionError as refused:
            waited = time.monotonic() - began
            if not WINDOWS or os.path.lexists(target):
                raise
            if waited >= RENAME_WAIT_S:
                raise RenameWaitExpired(refused.errno, refused.strerror, refused.filename,
                                     getattr(refused, 'winerror', None), refused.filename2) from refused
            if not noticed and waited >= LOCK_NOTICE_S:
                noticed = True
                try:  # the line is for a person who waits; a stream that cannot take it changes nothing
                    print(f"agent-bios: waiting for another program to close the files of {source}; "
                          f"giving up after {RENAME_WAIT_S:g} s", file=stream or sys.stderr, flush=True)
                except (OSError, ValueError):
                    pass
            time.sleep(RENAME_RETRY_S)


def _holder_text(holder):
    """What `holder()` says about who holds a lock, or None: naming the holder is a courtesy, and a
    holder that cannot be read must not turn the wait into a different error."""
    if holder is None:
        return None
    try:
        return holder()
    except Exception:
        return None


def process_identity(pid: int) -> str | None:
    """A token that tells process `pid` from a later process reusing the number: its start time."""
    if WINDOWS:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return None
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            if not kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
                return None
            return str((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime)
        finally:
            kernel.CloseHandle(handle)
    if sys.platform.startswith("linux"):
        try:
            fields = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
            return fields[19]
        except (OSError, IndexError):
            return None
    try:
        result = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "lstart="], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=3,
                                env={**os.environ, "LC_ALL": "C", "TZ": "UTC"})
        return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


_jsonl_lines = {}


def jsonl_lines_for(anchor) -> object:
    """The JSONL splitter of the package root that holds `anchor`, a consuming module's own
    `__file__`: <root>/wrappers/jsonl_lines.py, loaded by path under a name of its own and kept
    out of sys.modules. A private release's module that imported this file from another root
    still reads with its own root's splitter, and fails naming its path when that is missing."""
    path = Path(anchor).resolve().parents[1] / "wrappers" / "jsonl_lines.py"
    module = _jsonl_lines.get(path)
    if module is None:
        if not path.is_file():
            raise FileNotFoundError(f"the package's JSONL splitter is missing: {path}")
        import hashlib
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "agent_bios_jsonl_lines_" + hashlib.sha256(str(path).encode()).hexdigest()[:12], path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _jsonl_lines[path] = module
    return module


_codex_protocol = {}


def codex_protocol_for(anchor) -> object:
    """The Codex app-server protocol module of the package root that holds `anchor`:
    <root>/wrappers/codex_protocol.py, loaded by path under a name of its own, as jsonl_lines_for
    loads the splitter. It lives in wrappers/ because codex_frame_filter.py loads it from beside
    itself, where the compatibility install deploys the two together."""
    path = Path(anchor).resolve().parents[1] / "wrappers" / "codex_protocol.py"
    module = _codex_protocol.get(path)
    if module is None:
        if not path.is_file():
            raise FileNotFoundError(f"the package's Codex protocol module is missing: {path}")
        import hashlib
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "agent_bios_codex_protocol_" + hashlib.sha256(str(path).encode()).hexdigest()[:12], path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _codex_protocol[path] = module
    return module


# The Codex program inside the package npm installs, from the folder that holds npm's codex.cmd. npm
# puts the package of the machine's processor under Codex's own or beside it.
NPM_CODEX_PROGRAMS = tuple(
    f'node_modules/@openai/{holder}codex-win32-{processor}/vendor/{target}-pc-windows-msvc/bin/codex.exe'
    for holder in ('codex/node_modules/@openai/', '')
    for processor, target in (('x64', 'x86_64'), ('arm64', 'aarch64')))


def npm_codex_program(command: str) -> str | None:
    """The program npm's `codex.cmd` ends up running, or None where `command` is another file or its
    package is laid out otherwise. cmd.exe, which runs a .cmd file, takes a command line a quarter as
    long as a program does and reads some characters of it as its own syntax."""
    shim = Path(command)
    if shim.name.lower() != 'codex.cmd':
        return None
    programs = (shim.parent / relative for relative in NPM_CODEX_PROGRAMS)
    return next((str(program) for program in programs if program.is_file()), None)


def npm_codex_environment(command: str, env) -> dict[str, str]:
    """`env` for a start of `command`: where that is the program inside npm's package, with what npm's
    start script tells Codex, which is passed by. Codex's update notice names npm by the one value, and
    `codex doctor` checks the installation by the other."""
    program = Path(command)
    for relative in NPM_CODEX_PROGRAMS:
        depth = relative.count('/')
        if len(program.parents) > depth and program.parents[depth] / relative == program:
            package = (program.parents[depth] / 'node_modules/@openai/codex').resolve()
            return {**{name: value for name, value in env.items() if not name.startswith('CODEX_MANAGED_')},
                    'CODEX_MANAGED_BY_NPM': '1', 'CODEX_MANAGED_PACKAGE_ROOT': str(package)}
    return dict(env)


def cli_argv(root: Path, *args: str) -> list[str]:
    if WINDOWS:
        return python_argv(root / 'compose/native_cli.py', *args)
    # /bin/bash first: it outlives a bash on PATH that may be removed later. Some systems have only that one.
    bash = '/bin/bash' if os.access('/bin/bash', os.X_OK) else shutil.which('bash') or '/bin/bash'
    return [bash, str(root / 'install.sh'), *args]


def runtime_environment(environ=None) -> dict[str, str]:
    env = os.environ if environ is None else environ
    entry, deps = env.get('AGENT_BIOS_PYTHON_ENTRY'), env.get('AGENT_BIOS_PYTHON_DEPS')
    if bool(entry) != bool(deps):
        raise RuntimeError('application Python entry and dependencies must be bound together')
    if not entry:
        return {}
    if not Path(entry).is_absolute() or not Path(entry).is_file() or not Path(deps).is_absolute() or not Path(deps).is_dir():
        raise RuntimeError('application Python binding is unavailable; repair the script installation')
    executable = env.get('AGENT_BIOS_PYTHON_EXECUTABLE', sys.executable)
    if not Path(executable).is_absolute() or not Path(executable).is_file():
        raise RuntimeError('bound Python interpreter is unavailable')
    return {'AGENT_BIOS_PYTHON_ENTRY': str(entry), 'AGENT_BIOS_PYTHON_DEPS': str(deps), 'AGENT_BIOS_PYTHON_EXECUTABLE': str(executable)}


def python_argv(script: Path, *args: str, interpreter=None, environ=None) -> list[str]:
    binding = runtime_environment(environ)
    executable = str(interpreter or binding.get("AGENT_BIOS_PYTHON_EXECUTABLE") or sys.executable)
    if binding:
        return [executable, '-I', '-X', 'utf8', binding['AGENT_BIOS_PYTHON_ENTRY'],
                '--dependencies', binding['AGENT_BIOS_PYTHON_DEPS'], '--script', str(script), *args]
    return [executable, str(script), *args]


def sync_directory(path: Path) -> None:
    # Windows CRT cannot open directory descriptors. File bytes are flushed by
    # the writer; replace/restart tests establish process recovery, not power-loss durability.
    if WINDOWS:
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def redirected(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())


def create_junction(link: Path, target: Path) -> None:
    """Create a directory junction without shell expansion or symlink privileges."""
    if not WINDOWS:
        raise OSError('junction creation is Windows-only')
    import ctypes
    from ctypes import wintypes
    import struct
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    target = target.resolve(strict=True)
    substitute = ('\\??\\' + str(target)).encode('utf-16-le')
    display = str(target).encode('utf-16-le')
    names = substitute + b'\0\0' + display + b'\0\0'
    payload = struct.pack('<HHHH', 0, len(substitute), len(substitute)+2, len(display)) + names
    data = struct.pack('<IHH', 0xA0000003, len(payload), 0) + payload
    link.mkdir()
    handle = kernel.CreateFileW(str(link), 0x40000000, 0, None, 3, 0x02200000, None)
    try:
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        returned = wintypes.DWORD()
        buffer = ctypes.create_string_buffer(data)
        if not kernel.DeviceIoControl(handle, 0x000900A4, buffer, len(data), None, 0, ctypes.byref(returned), None):
            raise ctypes.WinError(ctypes.get_last_error())
    except BaseException:
        if handle != ctypes.c_void_p(-1).value:
            kernel.CloseHandle(handle)
            handle = ctypes.c_void_p(-1).value
        link.rmdir()
        raise
    finally:
        if handle != ctypes.c_void_p(-1).value:
            kernel.CloseHandle(handle)
