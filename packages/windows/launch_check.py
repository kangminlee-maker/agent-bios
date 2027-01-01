"""A configured launch on Windows starts its host with what the launch composed.

Both Windows qualifications run this after a private install. The host is a stub that records its
arguments and ends (stub-host.cs), in the two forms a host CLI is installed in on Windows: a program,
which CreateProcess starts with a command line of at most 32,767 characters, and an npm `.cmd` shim,
which cmd.exe runs with at most 8,191 and reads by its own rules. No model is started.

A prompt the user forwards holds free text. On the shim it is tried both ways, on each path a launch
takes to its host: one cmd.exe takes as it is reaches the host once, as it was typed and with what
that path starts its host with, and one cmd.exe would read as its own syntax is refused before the
host starts. The installer's qualification runs this part; the script distribution's runs the
launches alone.

A launch writes its files into a new folder and renames it. Windows refuses to rename a folder while
a program holds a file inside it open, and a scanner opens each new file as it is closed: one launch
is started with a reader that does the same, and it starts its host once the reader is done.

The shell connection puts a block into each PowerShell edition's profile, which wraps the function
that reads each line of a session a person types into. The script distribution's qualification opens
such a session of each edition in a console of its own and types into it, with the block and without
it: `claude` or `codex` alone starts the launcher where the block is, and every other line reaches
the stub host as it was typed, with its arguments, its input and its exit status. A profile is the
person's file, so the qualification reads each one as it finds it and puts it back.
"""
from __future__ import annotations

import base64
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tomllib

# Every preset a packaged installation offers, which `shipped_presets` reads from the profile.
PRESETS = ("solo", "balanced", "deep-review", "fast-batch", "vanilla")
# Vanilla starts the host with nothing of the launch's; every other preset opens a session by id.
WITHOUT_A_SESSION = ("vanilla",)
PROFILE = Path(__file__).resolve().parents[2] / "launch/agent-launch.toml"
# Python quotes an argument that holds a space, and cmd.exe takes what stands between quotation
# marks as it is. A quotation mark inside the argument ends that, for the text up to the next one.
TAKEN = ("what & why > x | y ^ z", 'say "quoted" & done')
REFUSED = ("a&b", 'see "the & part" here', "100% sure")
SOURCE = Path(__file__).with_name("stub-host.cs")
CONNECTION = Path(__file__).resolve().parents[2] / "launch/shell_integration.py"
ANSWER = "agent-bios-connection-check="
# A profile a person wrote: UTF-8 with a byte order mark, CRLF lines, text outside ASCII, a
# function of their own that a session which loaded the profile can call, and, where the session has
# the line editor, a handler of their own on its Enter key.
OWN_PROFILE = ("\ufeff# 내 설정\r\nfunction Get-OwnProfileMark { 'kept' }\r\n"
               "if (Get-Module PSReadLine) { Set-PSReadLineKeyHandler -Chord Enter -BriefDescription OwnEnter "
               "-ScriptBlock { [Microsoft.PowerShell.PSConsoleReadLine]::AcceptLine() } }\r\n").encode("utf-8")
OWN_ENTER = "OwnEnter"
# What a scanner does to a folder that is being written: it opens the first file it finds there and
# keeps it open for a while. Says "held" once it has the file, and ends when it lets go.
READER = r"""
import os, sys, time
launches, hold = sys.argv[1], float(sys.argv[2])
print("watching", flush=True)
until = time.monotonic() + 240
while time.monotonic() < until:
    try:
        staged = [entry.path for entry in os.scandir(launches) if ".staging-" in entry.name]
    except OSError:
        staged = []
    for folder in staged:
        for base, _, names in os.walk(folder):
            for name in names:
                try:
                    held = open(os.path.join(base, name), "rb")
                except OSError:
                    continue
                print("held", flush=True)
                time.sleep(hold)
                held.close()
                raise SystemExit(0)
"""


def host_forms(folder: Path, host: str) -> dict[str, Path]:
    """The stub host as a program and as an npm shim, each alone in a directory for PATH."""
    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    program, shim = folder / "as a program", folder / "as an npm shim"
    forms = {"program": program, "npm shim": shim}
    if (shim / f"{host}.cmd").is_file():
        return forms
    for directory in (program, shim):
        directory.mkdir(parents=True)
    subprocess.run([str(csc), "/nologo", "/target:exe", "/out:" + str(program / f"{host}.exe"), str(SOURCE)],
                   check=True)
    # npm writes `<name>.cmd` beside the program it forwards to; %~dp0 is the shim's own directory.
    shutil.copy2(program / f"{host}.exe", shim / "stub-host.exe")
    (shim / f"{host}.cmd").write_text('@echo off\r\n"%~dp0stub-host.exe" %*\r\n', encoding="ascii")
    return forms


def shipped_presets() -> set[str]:
    """The presets of the shipped profile that are not the author's own."""
    with PROFILE.open("rb") as source:
        presets = tomllib.load(source)["presets"]
    return {name for name, preset in presets.items() if preset.get("audience") != "author"}


def composed_argv(output: str) -> list[str]:
    """The host command a dry run prints: its last line that is a JSON list of strings."""
    for line in reversed(output.splitlines()):
        line = line.strip()
        if line.startswith("["):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
                return value
    raise AssertionError({"no host command in the dry run": output[-3000:]})


def host_starts(log: Path) -> list[dict[str, object]]:
    """Every start of the stub that ran as the host, but the two questions a launch asks its host
    first: whether it accepts a plugin, and its version."""
    starts = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []
    return [row for row in starts if row["args"][:2] != ["plugin", "validate"] and row["args"] != ["--version"]]


def launch(start, env: dict[str, str], folder: Path, host: str, form: str, directory: Path,
           preset: str) -> dict[str, object]:
    """Start one preset on one form of the stub host; the host's arguments are what the dry run
    composed. The dry run and the launch write to a log each: the dry run starts no host."""
    previewed, launched = folder / f"{form} {preset} dry run.jsonl", folder / f"{form} {preset} launch.jsonl"
    scoped = dict(env, PATH=str(directory) + os.pathsep + env["PATH"])
    session = preset not in WITHOUT_A_SESSION
    command = ["--no-tui", "--preset", preset, "--yes"]
    planned = start([*command, "--dry-run", host], dict(scoped, STUB_HOST_LOG=str(previewed)))
    if planned.returncode:
        raise AssertionError({"dry run": [form, preset], "returncode": planned.returncode,
                              "stdout": planned.stdout[-600:], "stderr": planned.stderr[-1200:]})
    composed = composed_argv(planned.stdout)
    if host_starts(previewed):
        raise AssertionError({"dry run": [form, preset], "started the host": host_starts(previewed)})
    done = start([*command, host], dict(scoped, STUB_HOST_LOG=str(launched)))
    if done.returncode:
        raise AssertionError({"launch": [form, preset], "returncode": done.returncode,
                              "composed_length": len(subprocess.list2cmdline(composed)),
                              "stdout": done.stdout[-600:], "stderr": done.stderr[-1200:]})
    starts = host_starts(launched)
    if len(starts) != 1 or ("--session-id" in starts[0]["args"]) != session:
        raise AssertionError({"launch": [form, preset], "starts of the stub host": starts,
                              "want": "one start, by a session id" if session else "one start, without a session id"})
    started = {"args": list(starts[0]["args"]), "command_line_length": starts[0]["command_line_length"]}
    if session:
        at = started["args"].index("--session-id")
        del started["args"][at:at + 2]
    if started["args"] != composed[1:]:
        differing = [index for index, pair in enumerate(zip(started["args"], composed[1:])) if pair[0] != pair[1]]
        raise AssertionError({"launch": [form, preset], "arguments the host was started with": len(started["args"]),
                              "arguments the launch composed": len(composed) - 1,
                              "first differing argument": [
                                  (started["args"][index][:300], composed[1:][index][:300]) for index in differing[:1]]})
    return {"form": form, "preset": preset, "command_line_length": started["command_line_length"]}


def launches(start, env: dict[str, str], folder: Path, host: str = "claude") -> list[dict[str, object]]:
    """Start each shipped preset on each form of the stub host. `start(arguments, env)` runs the
    installed agent-launch and returns its CompletedProcess. Every form and preset is tried, so one
    run says which of them fail."""
    if shipped_presets() != set(PRESETS):
        raise AssertionError({"presets this check starts": sorted(PRESETS),
                              "presets the shipped profile offers": sorted(shipped_presets())})
    passed, failed = [], []
    for form, directory in host_forms(folder, host).items():
        for preset in PRESETS:
            try:
                passed.append(launch(start, env, folder, host, form, directory, preset))
            except AssertionError as failure:
                failed.append(failure.args[0])
    if failed:
        raise AssertionError({"launches that failed": failed, "launches that passed": passed})
    return passed


def read_meanwhile(start, env: dict[str, str], folder: Path, host: str = "claude", preset: str = "balanced",
                   hold: float = 6.0, tries: int = 8) -> dict[str, object]:
    """Start a preset whose launch folder is not written yet while a reader holds a file of the new
    folder open for `hold` seconds. The launcher says what it waits for after two seconds of
    refused renames, so its own line tells that the rename was refused, and the launch is to start
    its host all the same: with what the dry run composed, from a folder that stands whole under
    its name. The reader finds a file before the rename or not at all; a launch it was too late for
    is started again, up to `tries` times."""
    directory = host_forms(folder, host)["program"]
    scoped = dict(env, PATH=str(directory) + os.pathsep + env["PATH"])
    command = ["--no-tui", "--preset", preset, "--yes"]
    planned = start([*command, "--dry-run", host], dict(scoped, STUB_HOST_LOG=str(folder / "read meanwhile dry run.jsonl")))
    if planned.returncode:
        raise AssertionError({"read meanwhile": "dry run", "returncode": planned.returncode,
                              "stderr": planned.stderr[-1200:]})
    composed = composed_argv(planned.stdout)
    launch_folder = Path(composed[composed.index("--append-system-prompt-file") + 1]).parent
    if launch_folder.parent != Path(env["AGENT_BIOS_STATE_DIR"]) / "sessions" / "launches":
        raise AssertionError({"read meanwhile": "the launch folder is not under the state root",
                              "folder": str(launch_folder)})
    seen = []
    for attempt in range(1, tries + 1):
        # A folder that stands is used as it is: the launch writes one only where none stands.
        if launch_folder.exists():
            shutil.rmtree(launch_folder)
        log = folder / f"read meanwhile {attempt}.jsonl"
        reader = subprocess.Popen([sys.executable, "-c", READER, str(launch_folder.parent), str(hold)],
                                  stdout=subprocess.PIPE, text=True)
        try:
            reader.stdout.readline()
            began = time.monotonic()
            done = start([*command, host], dict(scoped, STUB_HOST_LOG=str(log)))
            took = time.monotonic() - began
        finally:
            reader.kill()
            reader.wait()
            held = "held" in reader.stdout.read()
            reader.stdout.close()
        starts = host_starts(log)
        waited = "waiting for another program to close the files of" in done.stderr
        seen.append({"attempt": attempt, "reader held a file": held, "launcher said it waits": waited,
                     "returncode": done.returncode, "starts of the stub host": len(starts),
                     "seconds": round(took, 1), "stderr": done.stderr[-600:] if done.returncode else ""})
        if done.returncode or len(starts) != 1:
            raise AssertionError({"read meanwhile": "the launch did not start its host", "launches": seen})
        started = list(starts[0]["args"])
        if "--session-id" in started:
            at = started.index("--session-id")
            del started[at:at + 2]
        left = sorted(entry.name for entry in launch_folder.parent.iterdir() if ".staging-" in entry.name)
        prompt = launch_folder / "system-prompt.md"
        if started != composed[1:] or not prompt.is_file() or not prompt.stat().st_size or left:
            raise AssertionError({"read meanwhile": "the host was not started from the launch folder as composed",
                                  "arguments as composed": started == composed[1:],
                                  "prompt file": prompt.is_file() and prompt.stat().st_size,
                                  "staging folders left": left, "launches": seen})
        if held and waited:
            if took < hold:
                raise AssertionError({"read meanwhile": "the launch ended before the reader let go", "launches": seen})
            return {"preset": preset, "attempt": attempt, "seconds": round(took, 1)}
    raise AssertionError({"read meanwhile": "no launch was caught while its folder was read", "launches": seen})


def forwarded_prompts(start, env: dict[str, str], folder: Path, host: str = "claude") -> list[str]:
    """Forward each prompt of TAKEN and REFUSED to the npm shim form, on each path a launch takes
    to its host: a preset that opens a session, the preset that projects nothing, and no preset.
    `start` hands the launcher its arguments as they are given here."""
    directory = host_forms(folder, host)["npm shim"]
    with PROFILE.open("rb") as source:
        bare = tomllib.load(source)["backends"][host]["bare_launch_args"]
    if not bare:
        raise AssertionError({"forwarded prompts": "the shipped profile gives a launch with no preset nothing "
                                                   "that tells it from the vanilla preset", "host": host})
    # What each path starts its host with: a session by id that ends with the file holding its
    # text, the prompt alone, and the shipped arguments of a launch with no preset, then the prompt.
    paths = {"a preset": (["--no-tui", "--preset", "solo", "--yes", host],
                          lambda args, prompt: args[:1] == ["--session-id"]
                          and args[-2:-1] == ["--append-system-prompt-file"] and args.count(prompt) == 1),
             "the vanilla preset": (["--no-tui", "--preset", "vanilla", "--yes", host],
                                    lambda args, prompt: args == [prompt]),
             "no preset": (["--no-tui", host], lambda args, prompt: args == [*bare, prompt])}
    passed, failed = [], []
    for path, (command, started_as) in paths.items():
        for prompt in (*TAKEN, *REFUSED):
            log = folder / f"forwarded {len(passed) + len(failed)}.jsonl"
            done = start([*command, prompt], dict(env, PATH=str(directory) + os.pathsep + env["PATH"],
                                                  STUB_HOST_LOG=str(log)))
            starts = [row["args"] for row in host_starts(log)]
            if prompt in TAKEN:
                holds = done.returncode == 0 and len(starts) == 1 and started_as(starts[0], prompt)
            else:
                holds = done.returncode == 2 and not starts and "cmd.exe" in done.stderr
            (passed if holds else failed).append({
                "path": path, "prompt": prompt, "expected": "taken" if prompt in TAKEN else "refused",
                "returncode": done.returncode, "starts of the stub host": starts if not holds else len(starts),
                "stderr": done.stderr[-400:] if not holds else ""})
    if failed:
        raise AssertionError({"forwarded prompts that failed": failed, "forwarded prompts that passed": passed})
    return [f"{row['prompt']!r} with {row['path']} is {row['expected']}" for row in passed]


def load_launcher():
    """The launcher of this checkout, as a module."""
    spec = importlib.util.spec_from_file_location("launcher_under_check", CONNECTION.with_name("agent-launch.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def connection():
    """The module that writes the shell connection, as this checkout has it: the block's text and
    the off record are read from it."""
    spec = importlib.util.spec_from_file_location("shell_integration_under_check", CONNECTION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def new_session(shell: Path, env: dict[str, str], source: str, *, profile: bool = True) -> object:
    """Run `source` in a new session of the edition and return what it left in $answer.

    The session starts as a new window does: its profiles are loaded, and neither a caller's
    one-process execution policy nor a caller's module path reaches it. Nothing is typed into it
    and its output is read here, so its console is redirected both ways."""
    scoped = {name: value for name, value in env.items()
              if name.upper() not in {"PSEXECUTIONPOLICYPREFERENCE", "PSMODULEPATH"}}
    told = ("; [Console]::WriteLine('" + ANSWER + "' + [Convert]::ToBase64String("
            "[Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -Depth 8 -Compress $answer))))")
    done = subprocess.run([str(shell), "-NoLogo", *([] if profile else ["-NoProfile"]), "-NonInteractive",
                           "-Command", source + told], env=scoped, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    rows = [line.strip()[len(ANSWER):] for line in done.stdout.splitlines() if line.strip().startswith(ANSWER)]
    if len(rows) != 1:
        raise AssertionError({"session": str(shell), "returncode": done.returncode,
                              "stdout": done.stdout[-3000:], "stderr": done.stderr[-3000:]})
    return json.loads(base64.b64decode(rows[0]).decode("utf-8"))


def profiles(shells: list[Path], env: dict[str, str]) -> list[dict[str, object]]:
    """Each edition's profile for the person `env` belongs to, as it stands: its bytes, or None
    with the folders above it that do not exist, nearest first."""
    found = []
    for shell in shells:
        path = Path(new_session(shell, env, "$answer = @{ profile = [string]$PROFILE }", profile=False)["profile"])
        if not path.is_absolute():
            raise AssertionError({"session": str(shell), "profile": str(path)})
        found.append({"shell": shell, "path": path, "bytes": path.read_bytes() if path.is_file() else None,
                      "missing": [folder for folder in path.parents if not folder.exists()]})
    return found


def as_found(row: dict[str, object]) -> bool:
    """Whether a profile is byte for byte what `profiles` found, with no folder left that was not there."""
    path = row["path"]
    if row["bytes"] is None:
        return not path.exists() and not any(folder.exists() for folder in row["missing"])
    return path.is_file() and path.read_bytes() == row["bytes"]


def put_back(found: list[dict[str, object]]) -> None:
    """Leave each profile as `profiles` found it."""
    for row in found:
        path = row["path"]
        if row["bytes"] is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(row["bytes"])
            continue
        with contextlib.suppress(FileNotFoundError):
            path.unlink()
        for folder in row["missing"]:
            with contextlib.suppress(OSError):
                folder.rmdir()


# In a list of typed lines: the up arrow, which recalls the line before.
UP = "\x00up"
# What a person types at the prompt of a session that holds the connection, and what starts.
TYPED = (
    "claude", "Claude", "  codex  ",
    "claude 'two words' '100% sure' 'a&b' --flag",
    "claude mcp add x -- npx -y pkg",
    "codex --tools Bash,Read -name:value",
    "$env:STUB_HOST_STDIN = '1'", "'first line', 'second line' | claude --print", "Remove-Item Env:STUB_HOST_STDIN",
    "$env:STUB_HOST_EXIT = '7'", "$kept = claude --resume",
    "Set-Content -LiteralPath $env:TYPED_NOTES -Value ([string]$LASTEXITCODE + ' ' + $? + ' ' + "
    "(Get-Command claude).CommandType + ' ' + $Host.IsRunspacePushed)",
    "Remove-Item Env:STUB_HOST_EXIT",
    "$env:AGENT_LAUNCH_TUI = '0'", "claude", "Remove-Item Env:AGENT_LAUNCH_TUI",
    UP, UP, "",
    "function claude { Add-Content -LiteralPath $env:TYPED_NOTES -Value 'theirs' }", "claude",
    "Remove-Item Function:claude",
)
STARTED = {
    "launcher": ["claude", "claude", "codex", "claude"],
    "hosts": [["two words", "100% sure", "a&b", "--flag"], ["mcp", "add", "x", "--", "npx", "-y", "pkg"],
              ["--tools", "Bash,Read", "-name:value"], ["--print"], ["--resume"], []],
    "notes": "7 False Application False theirs",
}
# The same lines where no profile holds the connection: every one of them starts the CLI.
STARTED_WITHOUT = {"launcher": [], "hosts": [[], [], [], *STARTED["hosts"], []], "notes": STARTED["notes"]}
# Typed where `codex` is the files npm installs, which the launcher would start through cmd.exe:
# `codex` alone starts the CLI as it was typed, and `claude` alone starts the launcher. The note is
# the extension of the first file the session finds for `codex` among programs, which the block reads.
TYPED_NPM = (
    "codex", "  Codex  ", "codex resume --last", "claude",
    "Set-Content -LiteralPath $env:TYPED_NOTES -Value ([string](Get-Command codex -CommandType Application | "
    "Select-Object -First 1).Extension)",
)
STARTED_NPM = {"launcher": ["claude"], "hosts": [[], [], ["resume", "--last"]], "notes": ".cmd"}
# The same lines where npm's package is beside the three files: the launcher starts the program in it.
STARTED_NPM_PACKAGE = {"launcher": ["codex", "codex", "claude"], "hosts": [["resume", "--last"]], "notes": ".cmd"}


def npm_files(shim: Path, host: str) -> Path:
    """The two files npm writes beside `<host>.cmd`: a shell script under the bare name, and a
    PowerShell script, which is the one a PowerShell session runs for the name."""
    script = shim / f"{host}.ps1"
    if not script.is_file():
        (shim / host).write_text('#!/bin/sh\nexec "$(dirname "$0")/stub-host.exe" "$@"\n', encoding="ascii",
                                 newline="\n")
        script.write_text("$basedir = Split-Path $MyInvocation.MyCommand.Definition -Parent\r\n"
                          'if ($MyInvocation.ExpectingInput) { $input | & "$basedir/stub-host.exe" $args } '
                          'else { & "$basedir/stub-host.exe" $args }\r\n'
                          "exit $LASTEXITCODE\r\n", encoding="ascii", newline="")
    return shim


def npm_package(shim: Path, folder: Path) -> Path:
    """The files of `shim` in `folder`, with a program where npm's Codex package holds one."""
    if not folder.is_dir():
        shutil.copytree(shim, folder)
        program = folder / connection().NPM_CODEX_PROGRAMS[0]
        program.parent.mkdir(parents=True)
        shutil.copy2(shim / "stub-host.exe", program)
    return folder


def typed(shell: Path, env: dict[str, str], hosts: Path, logs: Path, lines: tuple[str, ...] = TYPED,
          codex: str = "program") -> dict[str, object]:
    """Type `lines` at the prompt of a new session of the edition and return what started.

    The session is one a person opens: it has a console of its own, loads its profiles and the line
    editor, and takes each line from the keys written to its console. First on its PATH are a
    launcher that writes its arguments down where the real one would open a menu, and the stub
    host as `claude` and as `codex`: `codex` as a program, with `codex="npm shim"` as the three
    files npm writes, or with `codex="npm package"` as those beside the package they start. Another process types, so this one keeps its own console.

    Returns the launcher's starts, each start of a host with its arguments, what was piped to the
    one start that read its input, the notes the lines left (the exit status with `$?`, what kind
    of command `claude` is, whether the session is one into another computer, and what a function
    the person named `claude` wrote), what PSReadLine lists for the Enter key, whether the line
    reader is the connection's, and the screen."""
    forms = host_forms(hosts / "codex", "codex")
    programs = [host_forms(hosts / "claude", "claude")["program"], forms["program" if codex == "program" else "npm shim"]]
    if codex != "program":
        npm_files(programs[1], "codex")
    if codex == "npm package":
        programs[1] = npm_package(programs[1], hosts / "codex" / "as an npm package")
    stubs = hosts / "launcher"
    if not stubs.is_dir():
        stubs.mkdir()
        (stubs / "agent-launch.cmd").write_text('@echo off\r\necho %*>>"%TYPED_LAUNCHER_LOG%"\r\n', encoding="ascii")
    logs.mkdir(parents=True)
    scoped = {name: value for name, value in env.items()
              if name.upper() not in {"PSEXECUTIONPOLICYPREFERENCE", "PSMODULEPATH"}}
    scoped.update(PATH=os.pathsep.join([str(stubs), *map(str, programs), env["PATH"]]),
                  STUB_HOST_LOG=str(logs / "hosts.jsonl"), TYPED_LAUNCHER_LOG=str(logs / "launcher.txt"),
                  TYPED_NOTES=str(logs / "notes.txt"), TYPED_ENTER=str(logs / "enter.txt"),
                  TYPED_READER=str(logs / "reader.txt"))
    lines = [*lines, "Set-Content -LiteralPath $env:TYPED_ENTER -Value ([string](Get-PSReadLineKeyHandler -Bound | "
                     "Where-Object { $_.Key -eq 'Enter' } | Select-Object -First 1).Function)",
             "Set-Content -LiteralPath $env:TYPED_READER -Value "
             "([string]$function:PSConsoleHostReadLine.ToString().Contains('" + connection().MARK + "'))"]
    spec = logs / "typing.json"
    spec.write_text(json.dumps({"shell": str(shell), "env": scoped, "lines": lines,
                                "cwd": os.environ.get("SystemDrive", "C:") + "\\"}), encoding="utf-8")
    done = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--type", str(spec)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=900,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        result = json.loads(done.stdout)
    except ValueError:
        result = {"error": "the typing process gave no result"}
    if done.returncode != 0 or result.get("error") or result.get("exit") != 0:
        raise AssertionError({"session": str(shell), "typing": result, "returncode": done.returncode,
                              "stderr": done.stderr[-2000:]})

    def text(name: str) -> list[str]:
        path = logs / name
        return [line.strip() for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                if line.strip()] if path.is_file() else []

    rows = [json.loads(line) for line in text("hosts.jsonl")]
    return {"launcher": text("launcher.txt"), "hosts": [row["args"] for row in rows],
            "piped": [row["stdin"] for row in rows if "stdin" in row], "notes": " ".join(text("notes.txt")),
            "enter": " ".join(text("enter.txt")), "reader": " ".join(text("reader.txt")),
            "screen": result["screen"]}


def _type(spec: dict[str, object]) -> dict[str, object]:
    """Start the edition in a console of its own, type each line once the prompt before it stands
    alone on the last line, then `exit`. Returns the session's exit status and the screen, or what
    went wrong with the screen as it stood."""
    import ctypes
    import ctypes.wintypes as w

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32 = ctypes.WinDLL("user32", use_last_error=True)

    class Key(ctypes.Structure):
        _fields_ = [("down", w.BOOL), ("repeat", w.WORD), ("key", w.WORD), ("scan", w.WORD),
                    ("char", w.WCHAR), ("state", w.DWORD)]

    class Event(ctypes.Union):
        _fields_ = [("key", Key), ("pad", ctypes.c_byte * 16)]

    class Input(ctypes.Structure):
        _fields_ = [("type", w.WORD), ("event", Event)]

    class Coord(ctypes.Structure):
        _fields_ = [("x", w.SHORT), ("y", w.SHORT)]

    class Rect(ctypes.Structure):
        _fields_ = [("left", w.SHORT), ("top", w.SHORT), ("right", w.SHORT), ("bottom", w.SHORT)]

    class Info(ctypes.Structure):
        _fields_ = [("size", Coord), ("cursor", Coord), ("attributes", w.WORD), ("window", Rect), ("largest", Coord)]

    u32.VkKeyScanW.argtypes, u32.VkKeyScanW.restype = [w.WCHAR], ctypes.c_short
    u32.MapVirtualKeyW.argtypes, u32.MapVirtualKeyW.restype = [w.UINT, w.UINT], w.UINT
    k32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    k32.CreateFileW.restype = w.HANDLE
    k32.AttachConsole.argtypes = [w.DWORD]
    k32.WriteConsoleInputW.argtypes = [w.HANDLE, ctypes.POINTER(Input), w.DWORD, ctypes.POINTER(w.DWORD)]
    k32.GetConsoleScreenBufferInfo.argtypes = [w.HANDLE, ctypes.POINTER(Info)]
    k32.ReadConsoleOutputCharacterW.argtypes = [w.HANDLE, w.LPWSTR, w.DWORD, Coord, ctypes.POINTER(w.DWORD)]

    def press(handle, items: list[str]) -> bool:
        strokes = []
        for item in items:
            if item == UP:
                strokes.append((0x26, "\x00", 0x100))
                continue
            for char in item + "\r":
                scan = 0x0D if char == "\r" else u32.VkKeyScanW(char)
                strokes.append((0, char, 0) if scan == -1 else (scan & 0xFF, char, 0x10 if scan & 0x100 else 0))
        records = []
        for key, char, state in strokes:
            for down in (1, 0):
                record = Input()
                record.type = 1
                record.event.key = Key(down, 1, key, u32.MapVirtualKeyW(key, 0), char, state)
                records.append(record)
        batch, count = (Input * len(records))(*records), w.DWORD()
        return bool(k32.WriteConsoleInputW(handle, batch, len(records), ctypes.byref(count))) and count.value == len(records)

    def screen(handle) -> list[str]:
        info = Info()
        if not k32.GetConsoleScreenBufferInfo(handle, ctypes.byref(info)):
            return []
        lines = []
        for row in range(min(400, info.cursor.y + 1)):
            text, count = ctypes.create_unicode_buffer(info.size.x + 1), w.DWORD()
            k32.ReadConsoleOutputCharacterW(handle, text, info.size.x, Coord(0, row), ctypes.byref(count))
            lines.append(text.value.rstrip())
        return [line for line in lines if line]

    proc = subprocess.Popen([spec["shell"], "-NoLogo"], env=spec["env"], cwd=spec["cwd"],
                            creationflags=subprocess.CREATE_NEW_CONSOLE)
    shown: list[str] = []
    try:
        k32.FreeConsole()
        until = time.monotonic() + 60
        while not k32.AttachConsole(proc.pid):
            if time.monotonic() > until or proc.poll() is not None:
                return {"error": "the session's console could not be reached", "exit": proc.poll()}
            time.sleep(0.2)
        keys = k32.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)
        display = k32.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)

        def waits(prompts: int, limit: float) -> bool:
            """Whether the screen came to hold that many prompts, the last of them alone on its line."""
            nonlocal shown
            until = time.monotonic() + limit
            while time.monotonic() < until and proc.poll() is None:
                shown = screen(display)
                if (shown and sum(line.startswith("PS ") for line in shown) == prompts
                        and shown[-1].startswith("PS ") and shown[-1].endswith(">")):
                    return True
                time.sleep(0.2)
            return False

        if not waits(1, 120):
            return {"error": "the session showed no prompt", "screen": shown}
        lines, prompts, at = list(spec["lines"]), 1, 0
        while at < len(lines):
            stop = at + 1
            while lines[stop - 1] == UP:
                stop += 1
            prompts += 1
            if not press(keys, lines[at:stop]) or not waits(prompts, 90):
                return {"error": f"no prompt came back after line {at + 1}", "line": lines[stop - 1], "screen": shown}
            at = stop
        press(keys, ["exit"])
        try:
            return {"exit": proc.wait(timeout=60), "screen": shown}
        except subprocess.TimeoutExpired:
            return {"error": "the session did not end at exit", "screen": screen(display)}
    finally:
        if proc.poll() is None:
            proc.kill()
        k32.FreeConsole()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--type":
        print(json.dumps(_type(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))))
