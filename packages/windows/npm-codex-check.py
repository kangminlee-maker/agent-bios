"""The Codex that npm installs on Windows, held to what a launch hands it.

npm's codex.cmd runs under cmd.exe, which takes 8,191 characters, and a launch that carries
instructions is longer, so the launcher starts the program inside npm's package
(compose/host_platform.py npm_codex_program). This installs the real package with npm into a folder
of its own and agent-bios from this checkout into a home of its own, composes each shipped preset
that starts a session, and asks that Codex what it read: `config/read` of its app-server returns the
instruction text it took from the command line. No account is signed in and no model is called.

    python packages/windows/npm-codex-check.py [--codex VERSION]
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "compose"), str(ROOT / "packages/windows")]
import host_platform
import instructions_session as session
import launch_check

CODEX = "0.180.0"
CMD_LINE = session.WINDOWS_CMD_LINE
KOREAN = "한국어 지침도 그대로 전달됩니다 — 🔬 \"인용\" \\ 100% & | <끝>\n"


def read_back(program: str, argv: list[str], cwd: Path, env: dict[str, str]) -> str:
    """The instruction text Codex holds when it is started with the settings of `argv`."""
    with session.CodexServer(program, session.config_flags(argv), cwd, env) as server:
        return server.call("config/read", {"cwd": str(cwd)})["config"]["developer_instructions"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--codex", default=CODEX)
    version = parser.parse_args().codex
    with tempfile.TemporaryDirectory(prefix="agent-bios npm codex ", ignore_cleanup_errors=True) as temporary:
        base = Path(temporary).resolve()
        npm, home, project = base / "npm", base / "home", base / "project"
        for folder in (npm, home, project, home / ".codex"):
            folder.mkdir()
        subprocess.run([shutil.which("npm"), "install", "--global", "--prefix", str(npm),
                        f"@openai/codex@{version}"], check=True)
        env = {name: value for name, value in os.environ.items()
               if not name.upper().startswith(("AGENT_BIOS_", "AGENT_LAUNCH_", "CODEX_", "CLAUDE_", "OPENAI_"))}
        env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / ".codex"),
                   CLAUDE_CONFIG_DIR=str(home / ".claude"), AGENT_BIOS_STATE_DIR=str(home / "state"),
                   AGENT_BIOS_INSTRUCTIONS_DIR=str(home / "personal"), AGENT_BIOS_UPDATE_CHECK="0",
                   PATH=str(npm) + os.pathsep + env["PATH"], PYTHONUTF8="1")

        def bios(*arguments: str) -> str:
            done = subprocess.run([sys.executable, str(ROOT / "compose/native_cli.py"), *arguments], cwd=project,
                                  env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
            if done.returncode:
                raise AssertionError({"arguments": arguments, "stdout": done.stdout[-2000:], "stderr": done.stderr[-3000:]})
            return done.stdout

        shim = shutil.which("codex", path=str(npm))
        program = host_platform.npm_codex_program(shim)
        assert program, {"no program in the package": sorted(str(path) for path in npm.rglob("codex.exe")), "shim": shim}
        # The path without an extension names npm's shell script, which Windows does not start.
        beside = Path(shim).with_suffix("")
        assert beside.is_file(), sorted(path.name for path in npm.iterdir())
        launcher = launch_check.load_launcher()
        assert Path(launcher.resolve_command(str(beside))) == Path(program), launcher.resolve_command(str(beside))
        bios("install", "--non-interactive")
        rows = []
        for preset in launch_check.PRESETS:
            if preset in launch_check.WITHOUT_A_SESSION:
                continue
            composed = launch_check.composed_argv(bios("launch", "--no-tui", "--preset", preset, "--yes", "--dry-run", "codex"))
            assert Path(composed[0]) == Path(program), composed[0]
            text = session.instruction_value(composed[1:], "codex")
            assert read_back(program, composed[1:], project, env) == text, {"Codex read another text": preset}
            rows.append({"preset": preset, "command_line_length": len(subprocess.list2cmdline(composed)),
                         "npm_shim_refused": bool(session.start_refusal(shim, composed[1:]))})
        assert any(row["command_line_length"] > CMD_LINE and row["npm_shim_refused"] for row in rows), rows
        longest = KOREAN * 600
        argv = session.replace_developer([], longest)
        assert session.start_refusal(program, argv) is None, session.start_refusal(program, argv)
        assert read_back(program, argv, project, env) == longest, "Codex read another Korean text"
        rows.append({"text": "Korean", "characters": len(longest), "command_line_length": len(subprocess.list2cmdline([program, *argv]))})
        print(json.dumps({"codex": version, "program": str(Path(program).relative_to(npm)), "launches": rows}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
