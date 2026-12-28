"""A configured launch on Windows starts its host with what the launch composed.

Both Windows qualifications run this after a private install. The host is a stub that records its
arguments and ends (stub-host.cs), in the two forms a host CLI is installed in on Windows: a program,
which CreateProcess starts with a command line of at most 32,767 characters, and an npm `.cmd` shim,
which cmd.exe runs with at most 8,191 and reads by its own rules. No model is started.

A prompt the user forwards is the one argument of a launch that holds free text. On the shim it is
tried both ways: one cmd.exe takes as it is reaches the host as it was typed, and one cmd.exe would
read as its own syntax is refused before the host starts.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess

PRESETS = ("solo", "balanced", "deep-review", "fast-batch")
# Python quotes an argument that holds a space, and cmd.exe takes what stands between quotation
# marks as it is. A quotation mark inside the argument ends that, for the text up to the next one.
TAKEN = ("what & why > x | y ^ z", 'say "quoted" & done')
REFUSED = ("a&b", 'see "the & part" here', "100% sure")
SOURCE = Path(__file__).with_name("stub-host.cs")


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


def session_start(log: Path) -> dict[str, object]:
    """The one start of the stub that opened a session, without the id the launcher gave it."""
    starts = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []
    sessions = [row for row in starts if "--session-id" in row["args"]]
    if len(sessions) != 1:
        raise AssertionError({"session starts of the stub host": len(sessions), "starts": starts})
    args = list(sessions[0]["args"])
    at = args.index("--session-id")
    del args[at:at + 2]
    return {"args": args, "command_line_length": sessions[0]["command_line_length"]}


def launch(start, env: dict[str, str], folder: Path, host: str, form: str, directory: Path,
           preset: str) -> dict[str, object]:
    """Start one preset on one form of the stub host; the host's arguments are what the dry run composed."""
    log = folder / f"{form} {preset}.jsonl"
    scoped = dict(env, PATH=str(directory) + os.pathsep + env["PATH"], STUB_HOST_LOG=str(log))
    command = ["--no-tui", "--preset", preset, "--yes"]
    planned = start([*command, "--dry-run", host], scoped)
    if planned.returncode:
        raise AssertionError({"dry run": [form, preset], "returncode": planned.returncode,
                              "stdout": planned.stdout[-600:], "stderr": planned.stderr[-1200:]})
    composed = composed_argv(planned.stdout)
    done = start([*command, host], scoped)
    if done.returncode:
        raise AssertionError({"launch": [form, preset], "returncode": done.returncode,
                              "composed_length": len(subprocess.list2cmdline(composed)),
                              "stdout": done.stdout[-600:], "stderr": done.stderr[-1200:]})
    started = session_start(log)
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


def forwarded_prompts(start, env: dict[str, str], folder: Path, host: str = "claude") -> list[str]:
    """Forward each prompt of TAKEN and REFUSED to the npm shim form. `start` hands the launcher its
    arguments as they are given here."""
    directory = host_forms(folder, host)["npm shim"]
    command = ["--no-tui", "--preset", "solo", "--yes", host]
    passed, failed = [], []
    for prompt in (*TAKEN, *REFUSED):
        log = folder / f"forwarded {len(passed) + len(failed)}.jsonl"
        done = start([*command, prompt], dict(env, PATH=str(directory) + os.pathsep + env["PATH"],
                                              STUB_HOST_LOG=str(log)))
        starts = [json.loads(line)["args"] for line in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []
        sessions = [args for args in starts if "--session-id" in args]
        if prompt in TAKEN:
            holds = done.returncode == 0 and len(sessions) == 1 and prompt in sessions[0]
        else:
            holds = done.returncode == 2 and not starts and "cmd.exe" in done.stderr
        (passed if holds else failed).append({
            "prompt": prompt, "expected": "taken" if prompt in TAKEN else "refused",
            "returncode": done.returncode, "starts of the stub host": starts if not holds else len(starts),
            "stderr": done.stderr[-400:] if not holds else ""})
    if failed:
        raise AssertionError({"forwarded prompts that failed": failed, "forwarded prompts that passed": passed})
    return [f"{row['prompt']!r} is {row['expected']}" for row in passed]
