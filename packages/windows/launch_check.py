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
"""
from __future__ import annotations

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
