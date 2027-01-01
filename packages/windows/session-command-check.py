"""The commands a session is told to type, typed into the shells a session has on Windows.

A Codex session there types into PowerShell, and a Claude session into PowerShell, into Git Bash or
into both, so the launcher writes one line that they read alike (launch/agent-launch.py
`_windows_words`). This starts a program from a folder with a space in its name through such a line
in Windows PowerShell, PowerShell 7 and Git Bash, and compares the words the program was given.

    python packages/windows/session-command-check.py
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[2]
ECHO = "import json, sys\nsys.stdout.reconfigure(encoding='utf-8')\nprint(json.dumps(sys.argv[1:]))\n"
FOLDERS = ("plain", "My Name", "민수 폴더", "O'Brien & Co", "a$HOME (x86)", "it’s, 100%", "O'Brien $HOME")
WORDS = ("--run-reviewer", "codex", "claude-opus[1m]", "a b", "@x", "a;b", "#x", "-a.b", "$HOME", "한글", "team's")


def launcher():
    spec = importlib.util.spec_from_file_location("launcher_session_command_check", ROOT / "launch/agent-launch.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def shells() -> dict[str, list[str]]:
    """Each shell with the arguments it takes a line by. `bash` on PATH can be the one of WSL, so Git's
    is the one beside git."""
    git = Path(shutil.which("git")).resolve()
    bash = next(folder / "bin/bash.exe" for folder in git.parents if (folder / "bin/bash.exe").is_file())
    found = {"Windows PowerShell": [shutil.which("powershell"), "-NoProfile", "-Command"],
             "PowerShell 7": [shutil.which("pwsh"), "-NoProfile", "-Command"], "Git Bash": [str(bash), "-c"]}
    assert all(argv[0] for argv in found.values()), found
    return found


def main() -> int:
    module, rows = launcher(), []
    with tempfile.TemporaryDirectory(prefix="agent-bios commands ", ignore_cleanup_errors=True) as temporary:
        for name in FOLDERS:
            folder = Path(temporary).resolve() / name
            venv.EnvBuilder(with_pip=False).create(folder)
            (folder / "echo.py").write_text(ECHO, encoding="utf-8")
            line = module.shell_words([str(folder / "Scripts/python.exe"), str(folder / "echo.py"), str(folder), *WORDS])
            want = [str(folder).replace("\\", "/"), *WORDS]
            for shell, argv in shells().items():
                done = subprocess.run([*argv, line], capture_output=True, timeout=60)
                said = done.stdout.decode("utf-8", "replace").strip()
                got = json.loads(said) if done.returncode == 0 and said.startswith("[") else None
                rows.append({"folder": name, "shell": shell, "read": got == want, "line": line,
                             **({} if got == want else {"got": got, "stderr": done.stderr.decode("utf-8", "replace")[-600:]})})
    print(json.dumps(rows, indent=1))
    assert len(rows) == len(FOLDERS) * 3
    return 0 if all(row["read"] for row in rows) else 1


if __name__ == "__main__":
    os.environ.pop("PYTHONHOME", None)
    raise SystemExit(main())
