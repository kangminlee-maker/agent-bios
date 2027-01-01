"""Qualify signed Windows script assets on an ephemeral GitHub Actions runner.

This exercises the delivered bootstrap and command wrappers in Windows PowerShell
5.1 and PowerShell 7. It never changes execution policy or starts a model login.
The runner-only guard protects a developer's persistent PATH and PowerShell profiles
from test fixtures; the runner's own are put back as they were found.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
import zipfile

import launch_check


SOURCE = Path(__file__).resolve().parents[2]
MARKER = "AGENT_BIOS_SCRIPT_SMOKE_JSON="
# The patch release before the pinned one: what IT had deployed before updating it in place.
PREVIOUS_PATCH = {"url": "https://www.python.org/ftp/python/3.14.9/python-3.14.9-embed-amd64.zip",
                  "sha256": "3c01d7cfc666f746a6f064f60fb2156ab0ec464d3d738ab796371a46a9bb24a2", "size": 12609248}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def quote(value: object) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def inventory(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): digest(path)
            for path in root.rglob("*") if path.is_file()}


class Driver:
    def __init__(self, assets: Path, scratch: Path, existing_python: Path, *, unsigned_preview: bool = False):
        self.assets = assets
        self.scratch = scratch
        self.unsigned_preview = unsigned_preview
        self.existing_python = existing_python.resolve(strict=True)
        self.checks: list[dict[str, object]] = []
        self.scratch.mkdir(parents=True, exist_ok=True)
        self.bootstrap = assets / "install.ps1"
        self.manifest = assets / "release.json"
        self.release = json.loads(self.manifest.read_text(encoding="utf-8-sig"))
        self.localized = self.release["archive"]["url"].lower().startswith("https://")
        if self.localized:
            # A release bundle names assets by their public URL, which is not published
            # while it is being qualified. The same bytes are served from a local copy;
            # the pinned digests are unchanged, so the bootstrap judges the same content.
            local = self.scratch / "release-assets-served-locally"
            local.mkdir()
            manifest = dict(self.release)
            for key, filename in (("archive", "application.zip"), ("runtime", "runtime.zip")):
                shutil.copy2(assets / filename, local / filename)
                manifest[key] = {**manifest[key], "url": filename}
            self.manifest = self.write_manifest(local, manifest)
        self.shells = [Path(os.environ["WINDIR"]) / "System32/WindowsPowerShell/v1.0/powershell.exe",
                       Path(shutil.which("pwsh") or "")]
        if any(not shell.is_file() for shell in self.shells):
            raise AssertionError("Windows PowerShell 5.1 and PowerShell 7 must both be present")

    def checked(self, name: str, **detail: object) -> None:
        self.checks.append({"name": name, **detail})
        print(f"PASS: {name}", flush=True)

    def env(self, root: Path) -> dict[str, str]:
        home = root / "사용자 홈"
        home.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        for name in list(env):
            # PSModulePath: a pwsh 7 parent's value leaves Windows PowerShell 5.1 unable to
            # auto-load its Security module (Cert: drive, Get-AuthenticodeSignature).
            if name.startswith(("AGENT_BIOS_", "AGENT_LAUNCH_")) or name.upper() in {
                    "PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "CONDA_PREFIX", "ZDOTDIR", "PSMODULEPATH"}:
                env.pop(name, None)
        env.update(HOME=str(home), USERPROFILE=str(home),
                   APPDATA=str(home / "AppData/Roaming"), LOCALAPPDATA=str(home / "AppData/Local"),
                   AGENT_BIOS_STATE_DIR=str(home / "state"),
                   AGENT_BIOS_INSTRUCTIONS_DIR=str(home / "personal"),
                   CODEX_HOME=str(home / ".codex"), CLAUDE_CONFIG_DIR=str(home / ".claude"),
                   CODEX_THREAD_ID="windows-script-smoke", PYTHONUTF8="1",
                   PYTHONDONTWRITEBYTECODE="1")
        # Use absolute executable paths in the harness. Application discovery sees
        # neither the build Python nor Node/npm/GitHub CLI from the hosted image.
        process_only = home / "process-only toolchain"
        process_only.mkdir()
        env["PATH"] = str(process_only) + ";" + str(Path(os.environ["WINDIR"]) / "System32")
        for name in ("APPDATA", "LOCALAPPDATA", "CODEX_HOME", "CLAUDE_CONFIG_DIR"):
            Path(env[name]).mkdir(parents=True, exist_ok=True)
        # PowerShell keeps a profile under the person's Documents folder, which it finds through
        # USERPROFILE, and names no profile where that folder does not exist.
        (home / "Documents").mkdir(exist_ok=True)
        return env

    def ps(self, shell: Path, source: str, env: dict[str, str], *,
           expect_failure: bool = False, timeout: int = 240) -> subprocess.CompletedProcess[str]:
        prelude = ("$ErrorActionPreference = 'Stop'; "
                   "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); "
                   "$OutputEncoding = New-Object System.Text.UTF8Encoding($false); ")
        result = subprocess.run([str(shell), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
                                 prelude + source], env=env, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=timeout)
        if expect_failure == (result.returncode == 0):
            raise AssertionError({"shell": str(shell), "expected_failure": expect_failure,
                                  "returncode": result.returncode,
                                  "stdout": result.stdout[-6000:], "stderr": result.stderr[-6000:]})
        return result

    def cmd_shim(self, root: Path, env: dict[str, str]) -> None:
        """cmd.exe, which can run only an executable or a cmd file from PATH.

        The installed command is a cmd file naming the bound Python by an absolute or
        %~dp0-relative path, so a PATH holding nothing but bin/ is enough, and the
        command's exit status has to come back through it.
        """
        comspec = Path(os.environ.get("ComSpec") or Path(os.environ["WINDIR"]) / "System32/cmd.exe")
        # PATH carries the command directory and nothing else. That is the caller the
        # shim exists for, and it is also the control: everything the hop needs after
        # PATH resolves `agent-bios` -- the interpreter, then the bound Python -- has
        # to be reached by an absolute path or this fails with cmd's 9009.
        scoped = dict(env, PATH=str(root / "bin"))
        result = subprocess.run([str(comspec), "/d", "/c", "agent-bios", "--version"], env=scoped,
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
        if result.returncode != 0 or result.stdout.strip() != self.release["version"]:
            raise AssertionError({"comspec": str(comspec), "returncode": result.returncode, "path": scoped["PATH"],
                                  "stdout": result.stdout[-6000:], "stderr": result.stderr[-6000:]})
        refused = subprocess.run([str(comspec), "/d", "/c", "agent-bios", "no-such-command"], env=scoped,
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
        if refused.returncode != 2:
            raise AssertionError({"exit status lost through the cmd file": refused.returncode,
                                  "stderr": refused.stderr[-2000:]})
        self.checked("cmd.exe reaches the installed command on a PATH of one directory and gets its exit status")

    def restricted(self, shell: Path, root: Path, env: dict[str, str]) -> None:
        """A new PowerShell window under Windows' default Restricted policy.

        On 2026-12-01 `agent-bios` failed there with PSSecurityException: PowerShell picked
        the .ps1 beside its shim and the policy refused it. This runner's Server default
        allows local scripts, which is why nothing here saw it; the process scope makes
        this window the user's. The command is a cmd file running Python, so the policy
        has nothing to refuse, and its exit status has to come back through it.
        """
        source = ("Set-ExecutionPolicy -Scope Process -ExecutionPolicy Restricted -Force; "
                  "if ((Get-ExecutionPolicy) -ne 'Restricted') { throw 'the Restricted window is not in effect' }; "
                  f"$env:Path = {quote(root / 'bin')} + ';' + $env:Path; "
                  "$command = Get-Command agent-bios -ErrorAction Stop; "
                  "$version = agent-bios --version; "
                  "if ($LASTEXITCODE -ne 0) { throw ('agent-bios exit ' + $LASTEXITCODE) }; "
                  # Windows PowerShell 5.1 turns a native command's stderr into a terminating
                  # error under Stop; the exit status is what this asks about.
                  "$ErrorActionPreference = 'Continue'; agent-bios no-such-command 2>$null | Out-Null; "
                  "$refused = $LASTEXITCODE; $ErrorActionPreference = 'Stop'; ")
        report = self.ps_json(shell, source + self.emit(
            "@{ version = [string]$version; type = [string]$command.CommandType; source = [string]$command.Source; "
            "refused = $refused }"), env)
        assert report["version"].strip() == self.release["version"], report
        assert report["type"] == "Application" and Path(report["source"]).name.lower() == "agent-bios.cmd", report
        assert report["refused"] == 2, report
        self.checked("a new PowerShell window under the default Restricted policy runs agent-bios and returns its "
                     "exit status", shell=shell.name)

    def group_policy(self, shell: Path, root: Path, env: dict[str, str]) -> None:
        """A machine whose group policy turns script execution off.

        A policy set there outranks every -ExecutionPolicy argument, so a command that ran a
        script with the policy bypassed would fail on such a machine. The policy is written
        where Group Policy writes it, shown to refuse a bypassed script, and removed again;
        the installed command has to work in between.
        """
        import winreg
        key_path = r"SOFTWARE\Policies\Microsoft\Windows\PowerShell"
        probe = self.scratch / "group-policy-probe.ps1"
        probe.write_text("'ran'\n", encoding="ascii")
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key_path, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
            try:
                previous = winreg.QueryValueEx(key, "EnableScripts")
            except FileNotFoundError:
                previous = None
            winreg.SetValueEx(key, "EnableScripts", 0, winreg.REG_DWORD, 0)
        try:
            bypassed = subprocess.run([str(self.shells[0]), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(probe)],
                                      env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                      timeout=120)
            if bypassed.returncode == 0 or "ran" in bypassed.stdout:
                raise AssertionError({"group policy did not refuse a bypassed script": bypassed.stdout[-2000:],
                                      "stderr": bypassed.stderr[-2000:]})
            source = (f"$env:Path = {quote(root / 'bin')} + ';' + $env:Path; "
                      "$version = agent-bios --version; "
                      "if ($LASTEXITCODE -ne 0) { throw ('agent-bios exit ' + $LASTEXITCODE) }; ")
            version = self.ps_json(shell, source + self.emit("[string]$version"), env)
            assert str(version).strip() == self.release["version"], version
        finally:
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_SET_VALUE) as key:
                if previous is None:
                    winreg.DeleteValue(key, "EnableScripts")
                else:
                    winreg.SetValueEx(key, "EnableScripts", 0, previous[1], previous[0])
        self.checked("agent-bios runs where group policy turns script execution off and refuses a bypass",
                     shell=shell.name)

    def ps_json(self, shell: Path, source: str, env: dict[str, str]) -> object:
        result = self.ps(shell, source, env)
        rows = [line[len(MARKER):] for line in result.stdout.splitlines() if line.startswith(MARKER)]
        if len(rows) != 1:
            raise AssertionError(f"Expected one structured result: {result.stdout[-6000:]} {result.stderr[-1500:]}")
        return json.loads(rows[0])

    def emit(self, expression: str) -> str:
        return f"[Console]::WriteLine({quote(MARKER)} + (ConvertTo-Json -Depth 30 -Compress ({expression})))"

    def install_command(self, root: Path, *, python: Path | None = None,
                        manifest: Path | None = None, bootstrap: Path | None = None,
                        accept_unsigned: bool | None = None) -> str:
        selected = manifest or self.manifest
        command = (f"& {quote(bootstrap or self.bootstrap)} -ManifestPath {quote(selected)} "
                   f"-ManifestSha256 {quote(digest(selected))} -InstallRoot {quote(root)} -NoLaunch")
        if self.unsigned_preview if accept_unsigned is None else accept_unsigned:
            command += " -AcceptUnsignedPreview"
        return command + (f" -PythonPath {quote(python)} -NoRuntimeDownload" if python else " -PrivateRuntime")

    def install(self, shell: Path, root: Path, env: dict[str, str], *, python: Path | None = None,
                shadow: bool = False, setup: str = "") -> dict[str, object]:
        if shadow:
            setup += ("function global:Invoke-UserAgentBios { 'user-alias-preserved' }; "
                      "Set-Alias -Name agent-bios -Value Invoke-UserAgentBios -Scope Global; ")
        source = setup + "$beforePath = $env:PATH; $beforePreference = $ErrorActionPreference; "
        source += self.install_command(root, python=python) + "; "
        source += ("if ($ErrorActionPreference -cne $beforePreference) { throw 'bootstrap changed caller preferences' }; "
                   "foreach ($entry in $beforePath.Split(';')) { "
                   "if ($entry -and $env:PATH.Split(';') -notcontains $entry) { throw 'lost process PATH entry' } }; ")
        if shadow:
            source += ("if ((agent-bios) -cne 'user-alias-preserved' -or "
                       "(Get-Command agent-bios).CommandType -ne 'Alias') { throw 'user alias replaced' }; ")
        else:
            # PATH names bin/, which holds only the cmd commands, so the bare name has
            # exactly one installed answer and no script for PowerShell to prefer.
            source += ("$resolved = Get-Command agent-bios -ErrorAction Stop; "
                       f"if ($resolved.CommandType -ne 'Application' -or $resolved.Source -ine {quote(root / 'bin/agent-bios.cmd')}) "
                       "{ throw ('bare command did not resolve the installed shim: ' + $resolved.Source) }; ")
        source += self.emit("@{ path=$env:PATH; shell=$PSVersionTable.PSVersion.ToString() }")
        report = self.ps_json(shell, source, env)
        binding = json.loads((root / "deployment.json").read_text(encoding="utf-8"))
        assert binding["owner"] == "agent-bios-windows-script", binding
        assert binding["version"] == self.release["version"], binding
        integration = json.loads((root / "platform.json").read_text(encoding="utf-8"))
        assert integration["shortcuts"]
        for path, sha256 in integration["shortcuts"].items():
            shortcut = Path(path)
            assert shortcut.is_relative_to(Path(env["APPDATA"]))
            assert digest(shortcut) == sha256
        self.checked("bootstrap installs and returns to the same shell", shell=report["shell"],
                     runtime="external" if python else "private", shadow_preserved=shadow)
        return binding

    def cli(self, shell: Path, root: Path, env: dict[str, str], *args: str,
            as_json: bool = True, input_text: str | None = None) -> object:
        prefix = ""
        pipeline = ""
        if input_text is not None:
            # PowerShell's native pipeline uses OutputEncoding, set explicitly in ps().
            prefix = f"$payload = {quote(input_text)}; "
            pipeline = "$payload | "
        command = f"{pipeline}& {quote(root / 'bin/agent-bios.cmd')} " + " ".join(quote(arg) for arg in args)
        source = prefix + (f"$lines = @({command}); if ($LASTEXITCODE -ne 0) "
                           "{ throw ('agent-bios exit ' + $LASTEXITCODE + '; output: ' + ($lines -join ' | ')) }; ")
        source += "$result = $lines -join [Environment]::NewLine; "
        if as_json:
            source += "$result = $result | ConvertFrom-Json; "
        return self.ps_json(shell, source + self.emit("$result"), env)

    def raw_python(self, binding: dict[str, object], env: dict[str, str], script: Path,
                   *args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        package = Path(binding["application_root"])
        argv = [binding["python"]["path"], "-I", "-X", "utf8", str(package / "compose/runtime_entry.py"),
                "--dependencies", binding["dependencies_root"], "--script", str(script), *args]
        child_env = {**env, "AGENT_BIOS_WINDOWS_BINDING": str(Path(binding["commands_root"]).parent / "deployment.json")}
        result = subprocess.run(argv, env=child_env, input=input_text, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=180)
        if result.returncode:
            raise AssertionError({"argv": argv, "stdout": result.stdout[-4000:], "stderr": result.stderr[-4000:]})
        return result

    def bridge(self, binding: dict[str, object], env: dict[str, str], *args: str,
               input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        helper = Path(env["HOME"]) / ".agents/skills/agent-bios/scripts/bridge.py"
        # A real app helper does not inherit the wrapper's process-only exports.
        # Prove that its retained configuration supplies child dependency bindings.
        child_env = {key: value for key, value in env.items() if key not in {
            "AGENT_BIOS_WINDOWS_BINDING", "AGENT_BIOS_PYTHON_ENTRY", "AGENT_BIOS_PYTHON_DEPS"}}
        argv = [binding["python"]["path"], "-I", str(helper), *args]
        result = subprocess.run(argv, env=child_env, input=input_text, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=180)
        if result.returncode:
            raise AssertionError({"argv": argv, "stdout": result.stdout[-4000:], "stderr": result.stderr[-4000:]})
        return result

    def update_notice(self, shell: Path, root: Path, env: dict[str, str], binding: dict[str, object]) -> None:
        """The launcher's version line, and the lookup it starts in the background. The installation page may
        be out of reach here, so what has to hold is that the attempt is recorded where the launcher reads it."""
        told = self.cli(shell, root, env, "update", as_json=False)
        assert "/install.ps1 | iex" in told, told
        probe = Path(env["HOME"]) / "version-line.py"
        probe.write_text("""import importlib.util, json, pathlib, sys, time
spec = importlib.util.spec_from_file_location("launcher", pathlib.Path(sys.argv[1]) / "launch/agent-launch.py")
launcher = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = launcher
spec.loader.exec_module(launcher)
label, record = launcher.version_label(), launcher.UPDATE_CHECK_PATH
deadline = time.monotonic() + 90
while not record.exists() and time.monotonic() < deadline:
    time.sleep(0.1)
print(json.dumps({"label": label, "path": str(record), "record": json.loads(record.read_text()) if record.exists() else None}))
""", encoding="utf-8")
        package = str(binding["application_root"])
        seen = json.loads(self.raw_python(binding, {**env, "AGENT_BIOS_PACKAGE_ROOT": package,
                                                    "AGENT_BIOS_PRIVATE_INSTRUCTIONS": "1"}, probe, package).stdout)
        assert str(seen["label"]).startswith(f"agent-bios v{self.release['version']}"), seen
        assert seen["record"] and seen["record"]["current"] == self.release["version"], seen
        self.checked("the launcher shows its version and its background lookup records the attempt",
                     shell=shell.name, answer=seen["record"].get("latest"))

    def product(self, shell: Path, root: Path, env: dict[str, str], binding: dict[str, object]) -> dict[str, object]:
        home = Path(env["HOME"])
        project = home / "프로젝트 공백"
        project.mkdir()
        protected = {}
        for path in (home / ".codex/AGENTS.md", home / ".claude/CLAUDE.md", project / "AGENTS.md"):
            path.write_text("# Local instructions\nPreserve the user's selected environment.\n", encoding="utf-8")
            protected[str(path)] = digest(path)
        installed = self.cli(shell, root, env, "install", "--non-interactive")
        assert installed["stored"]
        # This runner runs local scripts, so the install connects every edition its PATH holds.
        assert installed["shell_connection"]["state"] == "connected", installed["shell_connection"]
        assert self.cli(shell, root, env, "verify")["stored"]
        assert self.cli(shell, root, env, "--version", as_json=False).strip() == self.release["version"]
        self.update_notice(shell, root, env, binding)
        start = self.cli(shell, root, env, "setup", "start", "--language", "ko")
        assert start["cli_argv"][0].casefold() == str(binding["python"]["path"]).casefold()
        dependencies = self.cli(shell, root, env, "setup", "inspect", "--language", "ko")["dependencies"]
        learning = next(row for row in dependencies if row["id"] == "jsonschema")
        assert learning["status"] == "available", learning
        assert not any(row["id"] == "bash" for row in dependencies)
        self.checked("real private install, version, verify and setup use the bound Python", shell=shell.name)
        if shell == self.shells[0]:
            comspec = Path(os.environ.get("ComSpec") or Path(os.environ["WINDIR"]) / "System32/cmd.exe")

            def start(arguments: list[str], scoped: dict[str, str]) -> subprocess.CompletedProcess[str]:
                return subprocess.run([str(comspec), "/d", "/c", "agent-launch", *arguments], cwd=project,
                                      env=dict(scoped, PATH=str(root / "bin") + os.pathsep + scoped["PATH"]),
                                      capture_output=True, text=True, encoding="utf-8", errors="replace",
                                      timeout=300)

            for row in launch_check.launches(start, env, home / "launch hosts"):
                self.checked("a configured launch starts its host with what it composed", **row)
            self.checked("a launch whose new folder another program reads meanwhile starts its host",
                         **launch_check.read_meanwhile(start, env, home / "launch hosts"))

        capture = self.cli(shell, root, env, "import", "capture", "--project", str(project),
                           "--path", str(project / "AGENTS.md"), "--json")
        evidence = capture["sources"][0]
        payload = {"operation": "import", "capture_id": capture["capture_id"], "candidates": [{
            "source_id": evidence["source_id"], "title": "Worker environment continuity",
            "body": "Preserve the user's selected environment.", "surface": "relevant", "kind": "guide",
            "reason": "Applies when adapting this project's environment.",
            "evidence": [{"start": 1, "end": evidence["line_count"]}]}]}
        plan = self.cli(shell, root, env, "import", "plan", "--json", input_text=json.dumps(payload))
        self.cli(shell, root, env, "import", "apply", plan["plan_id"],
                 "--expected-revision", plan["expected_revision"], "--json")
        self.checked("source capture and revision-checked import run against isolated private roots", shell=shell.name)

        snapshots = []
        for host in ("claude", "codex"):
            snapshot = self.cli(shell, root, env, "instructions", "snapshot", "--host", host, "--json")
            saved = Path(snapshot["path"])
            assert "korean-writing" in (saved / "router/relevant.md").read_text(encoding="utf-8")
            snapshots.append({"path": str(saved), "inventory": inventory(saved)})
        assert self.cli(shell, root, env, "app", "register", "--json")["registered"]
        status = json.loads(self.bridge(binding, env, "session", "status", "--json").stdout)
        assert status["enabled"] is False
        preview = json.loads(self.bridge(binding, env, "session", "preview", "--json").stdout)
        used = json.loads(self.bridge(binding, env, "session", "use", "--expected-content-ref",
                                     preview["content_ref"], "--json").stdout)
        assert used["enabled"] and used["instruction_text"]
        assert used["delivery"] == "returned-as-context"
        self.bridge(binding, env, "learn", "--host", "codex", "--no-upload",
                    input_text=json.dumps({"lesson": "Preserve a worker's selected environment during updates.",
                                           "domain": "unclassified", "supporting_sessions": ["codex:abcd1234"]}))
        events = Path(env["AGENT_BIOS_INSTRUCTIONS_DIR"]) / "learnings/codex/events.jsonl"
        assert len(events.read_text(encoding="utf-8").splitlines()) == 1
        self.checked("both host snapshots, app bridge children and learning capture use runtime binding", shell=shell.name)

        probe = home / "studio_probe.py"
        probe.write_text("import sys\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\n"
                         "from instructions_ui_runtime import activate_ui_runtime\n"
                         "activate_ui_runtime(Path(sys.argv[2]))\n"
                         "from instructions_ui import InstructionsStudio\n"
                         "from jsonschema import Draft202012Validator\n"
                         "Draft202012Validator.check_schema({'type': 'object'})\n"
                         "print('studio-and-validator-ok')\n", encoding="utf-8")
        package = Path(binding["application_root"])
        assert "studio-and-validator-ok" in self.raw_python(binding, env, probe, str(package / "compose"), str(package)).stdout
        for name, expected in protected.items():
            assert digest(Path(name)) == expected
        self.checked("Studio and ABI-specific validation dependencies import under isolated runtime", shell=shell.name)
        return {"protected": protected, "snapshots": snapshots, "events": str(events), "events_sha256": digest(events)}

    def connection(self, shell: Path, root: Path, env: dict[str, str], index: int) -> dict[str, object]:
        """The shell connection in both editions' profiles, after the private install made it.

        The first lifecycle gives each edition a profile a person wrote; the second takes the
        profiles as they are, which on a new account is none. Lines are typed at the prompt of a
        new session of each edition, in a console of its own: with the block, `claude` or `codex`
        alone starts the launcher and every other line reaches the CLI as it was typed, as does
        `codex` alone where it is npm's .cmd file with no package beside it; without
        it, every line reaches the CLI. `agent-bios shell remove` gives every profile back byte
        for byte and leaves the off record, and an install after it writes nothing. Returns what
        `disconnected` holds the profiles to once the application is uninstalled.
        """
        product = launch_check.connection()
        block = product.ShellIntegration._powershell_block().replace("\n", "\r\n").encode("ascii") + b"\r\n"
        record = Path(env["AGENT_BIOS_STATE_DIR"]) / "runtime/shell-connection.json"
        home = Path(env["HOME"])
        # A person's PATH holds PowerShell 7 where it is installed; this suite's holds none.
        person = dict(env, PATH=env["PATH"] + os.pathsep + str(self.shells[1].parent))

        def turned_off() -> bool:
            return record.is_file() and json.loads(record.read_text(encoding="utf-8")) == product.OFF

        def marked(row: dict[str, object]) -> bool:
            body = row["path"].read_bytes() if row["path"].is_file() else b""
            return product.START.strip() in body and product.END.strip() in body

        def commands(row: dict[str, object], profile: bool) -> dict[str, object]:
            """What a session that nobody types into finds for the two names and the person's own mark."""
            return launch_check.new_session(row["shell"], person, (
                "$answer = @{ claude = [string](Get-Command claude -ErrorAction SilentlyContinue | "
                "Select-Object -First 1).CommandType; "
                "codex = [string](Get-Command codex -ErrorAction SilentlyContinue | Select-Object -First 1).CommandType; "
                "own = $(if (Get-Command Get-OwnProfileMark -ErrorAction SilentlyContinue) "
                "{ [string](Get-OwnProfileMark) } else { '' }) }"), profile=profile)

        # The install wrote the profile of each edition on its PATH: Windows PowerShell 5.1 always,
        # and PowerShell 7 where PowerShell 7 ran the install, since it puts its own folder there.
        installed = launch_check.profiles(self.shells, person)
        assert [marked(row) for row in installed] == [True, shell == self.shells[1]], [
            (str(row["path"]), marked(row)) for row in installed]
        self.cli(shell, root, person, "shell", "remove")
        theirs = launch_check.profiles(self.shells, person)
        assert turned_off() and not any(marked(row) for row in theirs)
        if index == 0:
            for row in theirs:
                row["path"].parent.mkdir(parents=True, exist_ok=True)
                row["path"].write_bytes(launch_check.OWN_PROFILE)
        before = launch_check.profiles(self.shells, person)

        restored = self.cli(shell, root, person, "shell", "restore")
        assert restored["enabled"] and not restored["unconnected"], restored
        assert sorted(os.path.normcase(path) for path in restored["startup_paths"]) == sorted(
            os.path.normcase(str(row["path"])) for row in before), restored
        for row in before:
            assert marked(row), str(row["path"])
            if index == 0 or row["bytes"] is None:
                # The person's bytes stand as they were and the block follows them; a profile that
                # did not exist holds the block alone, in ASCII with CRLF lines.
                assert row["path"].read_bytes() == (row["bytes"] or b"") + block, str(row["path"])
            # The block defines no command: the two names are what they are without the profile,
            # also in a session that nobody types into, where the block does nothing.
            session, plain = commands(row, True), commands(row, False)
            assert (session["claude"], session["codex"]) == (plain["claude"], plain["codex"]), (session, plain)
            assert session["own"] == ("kept" if index == 0 else ""), session
        self.checked("each edition's profile holds the block after the person's own bytes, and it defines no "
                     "command", shell=shell.name,
                     profiles=["written beside a profile the person wrote" if row["bytes"] is not None
                               else "created with its folders" for row in before])

        hosts = home / "connection hosts"
        # The first lifecycle's profiles are the person's, which give Enter a handler of their own.
        theirs_enter = launch_check.OWN_ENTER if index == 0 else "AcceptLine"
        for number, row in enumerate(before):
            connected = launch_check.typed(row["shell"], person, hosts, home / "connection calls" / f"connected {number}")
            found = {name: connected[name] for name in launch_check.STARTED}
            assert found == launch_check.STARTED and connected["reader"] == "True", connected
            assert connected["enter"] == theirs_enter, connected
            assert len(connected["piped"]) == 1 and "first line" in connected["piped"][0] \
                and "second line" in connected["piped"][0], connected
            self.checked("typed at the prompt of a new session: claude or codex alone starts agent-launch, also "
                         "when recalled from the history; every other line reaches the CLI as typed, with its "
                         "arguments, piped input and exit status; a function the person names claude is "
                         "theirs; and the Enter key is as the person's profile left it",
                         edition=row["shell"].name, launcher=connected["launcher"], hosts=connected["hosts"],
                         notes=connected["notes"], enter=connected["enter"],
                         not_run=["the real launcher's menu, which a recording launcher stands in for"])
            shimmed = launch_check.typed(row["shell"], person, hosts, home / "connection calls" / f"npm codex {number}",
                                         lines=launch_check.TYPED_NPM, codex="npm shim")
            found = {name: shimmed[name] for name in launch_check.STARTED_NPM}
            assert found == launch_check.STARTED_NPM and shimmed["reader"] == "True", shimmed
            self.checked("typed where codex is the files npm writes without its package, a .cmd file first among programs: codex "
                         "alone starts the CLI as typed, and claude alone starts agent-launch",
                         edition=row["shell"].name, launcher=shimmed["launcher"], hosts=shimmed["hosts"],
                         first_program=shimmed["notes"],
                         not_run=["a Codex that npm installed, which the stub host stands in for"])
            packaged = launch_check.typed(row["shell"], person, hosts, home / "connection calls" / f"npm package {number}",
                                          lines=launch_check.TYPED_NPM, codex="npm package")
            found = {name: packaged[name] for name in launch_check.STARTED_NPM_PACKAGE}
            assert found == launch_check.STARTED_NPM_PACKAGE and packaged["reader"] == "True", packaged
            self.checked("typed where npm's Codex package is beside its .cmd file: codex alone starts agent-launch, "
                         "which starts the program in the package", edition=row["shell"].name,
                         launcher=packaged["launcher"], hosts=packaged["hosts"],
                         not_run=["a Codex that npm installed, which npm-codex-check.py starts"])

        self.cli(shell, root, person, "shell", "remove")
        assert turned_off() and all(launch_check.as_found(row) for row in before), [
            (str(row["path"]), launch_check.as_found(row)) for row in before]
        self.checked("agent-bios shell remove gives each profile back byte for byte and leaves the off record",
                     shell=shell.name)
        for number, row in enumerate(before):
            removed = launch_check.typed(row["shell"], person, hosts, home / "connection calls" / f"removed {number}")
            found = {name: removed[name] for name in launch_check.STARTED_WITHOUT}
            assert found == launch_check.STARTED_WITHOUT and removed["reader"] == "False", removed
            assert removed["enter"] == theirs_enter, removed
            self.checked("typed without the block, the same lines all reach the CLI and the line reader is "
                         "the edition's own", edition=row["shell"].name)

        again = self.cli(shell, root, person, "install", "--non-interactive")
        assert again["shell_connection"]["state"] == "off", again["shell_connection"]
        assert turned_off() and all(launch_check.as_found(row) for row in before)
        self.checked("an install after agent-bios shell remove writes no profile and keeps the off record",
                     shell=shell.name)
        # Connected again, so that uninstalling has both blocks to take out through the receipt.
        again = self.cli(shell, root, person, "shell", "restore")
        assert again["enabled"] and not again["unconnected"] and all(marked(row) for row in before), again
        return {"record": record, "before": before, "theirs": theirs}

    def disconnected(self, connection: dict[str, object]) -> None:
        """After uninstalling: no block, no record, and each profile as it was before the block."""
        assert not connection["record"].exists(), str(connection["record"])
        assert all(launch_check.as_found(row) for row in connection["before"]), [
            (str(row["path"]), launch_check.as_found(row)) for row in connection["before"]]
        launch_check.put_back(connection["theirs"])
        self.checked("uninstall takes the block out of both profiles and leaves no connection record")

    def preserve(self, evidence: dict[str, object]) -> None:
        for name, expected in evidence["protected"].items():
            assert digest(Path(name)) == expected
        for snapshot in evidence["snapshots"]:
            assert inventory(Path(snapshot["path"])) == snapshot["inventory"]
        assert digest(Path(evidence["events"])) == evidence["events_sha256"]

    def fixture(self, name: str) -> tuple[Path, dict[str, object]]:
        folder = self.scratch / "negative-assets" / name
        folder.mkdir(parents=True)
        manifest = json.loads(self.manifest.read_text(encoding="utf-8-sig"))
        for key, filename in (("archive", "application.zip"), ("runtime", "runtime.zip")):
            shutil.copy2(self.assets / filename, folder / filename)
            manifest[key]["url"] = filename
        return folder, manifest

    def write_manifest(self, folder: Path, manifest: dict[str, object]) -> Path:
        path = folder / "release.json"
        path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        return path

    def rejected(self, shell: Path, command: str, env: dict[str, str], reason: str) -> None:
        result = self.ps(shell, command, env, expect_failure=True)
        assert reason.casefold() in (result.stdout + result.stderr).casefold(), {
            "expected_reason": reason, "stdout": result.stdout[-3000:], "stderr": result.stderr[-3000:]}

    def negatives(self, shell: Path) -> None:
        root = self.scratch / "negative installs"
        root.mkdir()
        env = self.env(root)

        bad_hash = self.install_command(root / "wrong manifest hash").replace(digest(self.manifest), "0" * 64)
        self.rejected(shell, bad_hash, env, "SHA256")
        assert not (root / "wrong manifest hash/deployment.json").exists()
        self.checked("incorrect caller-pinned manifest hash refuses installation")

        for key in ("archive", "runtime"):
            folder, manifest = self.fixture("wrong-" + key + "-hash")
            manifest[key]["sha256"] = "0" * 64
            path = self.write_manifest(folder, manifest)
            target = root / ("wrong " + key)
            self.rejected(shell, self.install_command(target, manifest=path), env, "SHA256")
            assert not (target / "deployment.json").exists()
            self.checked("incorrect " + key + " hash refuses execution and active binding")

        folder, manifest = self.fixture("wrong-signer")
        manifest["script_signer_thumbprints"] = ["0" * 40]
        path = self.write_manifest(folder, manifest)
        self.rejected(shell, self.install_command(root / "wrong signer", manifest=path), env, "unapproved script signer")
        assert not (root / "wrong signer/deployment.json").exists()
        self.checked("unknown script signer cannot expand bootstrap trust")

        folder, manifest = self.fixture("zip-traversal")
        archive = folder / "application.zip"
        with zipfile.ZipFile(archive, "a", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("../escaped-by-zip.txt", "must not extract")
        manifest["archive"].update(sha256=digest(archive), size=archive.stat().st_size)
        path = self.write_manifest(folder, manifest)
        self.rejected(shell, self.install_command(root / "unsafe zip", manifest=path), env, "unsafe")
        assert not list(root.rglob("escaped-by-zip.txt"))
        assert not (root / "unsafe zip/deployment.json").exists()
        self.checked("correctly hashed ZIP with a traversal member is rejected")

        folder = self.scratch / "tampered-bootstrap"
        folder.mkdir()
        tampered = folder / "install.ps1"
        tampered.write_bytes(self.bootstrap.read_bytes() + b"\n# tampered signed bytes\n")
        self.rejected(shell, self.install_command(root / "tampered script", bootstrap=tampered), env, "signature")
        assert not (root / "tampered script/deployment.json").exists()
        self.checked("modified bootstrap fails its required Authenticode verification")

        occupied = root / "foreign destination"
        occupied.mkdir()
        foreign = occupied / "keep.txt"
        foreign.write_text("not owned by agent-bios", encoding="utf-8")
        before = inventory(occupied)
        self.rejected(shell, self.install_command(occupied), env, "unowned")
        assert inventory(occupied) == before
        self.checked("occupied unowned destination remains unchanged")

        invalid_python = root / "not-approved-python.exe"
        invalid_python.write_text("This is a non-executable signature rejection fixture.", encoding="utf-8")
        self.rejected(shell, self.install_command(root / "unapproved runtime", python=invalid_python), env, "signature")
        assert not (root / "unapproved runtime/deployment.json").exists()
        self.checked("explicit unapproved Python is rejected without automatic fallback")

        # The identity is both halves: the publisher's own usage and the root it descends from.
        for name, change in (("identity usage", {"eku": "1.3.6.1.4.1.311.97.1.2.3.4"}),
                             ("identity root", {"root": "0" * 40})):
            folder, manifest = self.fixture("wrong " + name)
            manifest["runtime"]["publisher_identities"] = [
                {**identity, **change} for identity in manifest["runtime"]["publisher_identities"]]
            path = self.write_manifest(folder, manifest)
            target = root / ("wrong " + name)
            result = self.ps(shell, self.install_command(target, manifest=path), env, expect_failure=True)
            output = result.stdout + result.stderr
            assert "Signature approval failed" in output and "Python Software Foundation" in output, output[-3000:]
            assert not (target / "deployment.json").exists()
        self.checked("a Python Software Foundation runtime file is refused under another identity usage or root")

        inno = root / "existing Inno installation"
        inno.mkdir()
        (inno / "unins000.exe").write_text("Unexecuted owned-installation fixture.", encoding="utf-8")
        before = inventory(inno)
        self.rejected(shell, self.install_command(inno), env, "Inno")
        assert inventory(inno) == before
        self.checked("existing Inno ownership is refused without overwriting files")

    def lifecycle(self, shell: Path, index: int) -> None:
        scope = self.scratch / f"shell-{index} 한글 공백"
        scope.mkdir()
        env = self.env(scope)
        root = scope / "managed install"
        binding = self.install(shell, root, env, shadow=index == 1)
        runtime = Path(binding["python"]["path"])
        assert binding["python"]["managed_root"]
        assert runtime.is_file()
        pth_files = list(runtime.parent.glob("python*._pth"))
        assert pth_files, "This branch must use the real embeddable isolated distribution"
        with zipfile.ZipFile(self.assets / "runtime.zip") as archive:
            for pth in pth_files:
                assert pth.read_bytes() == archive.read(pth.name), "Do not weaken upstream _pth isolation"
        self.cmd_shim(root, env)
        self.restricted(shell, root, env)
        if index == 0:
            self.group_policy(shell, root, env)
        evidence = self.product(shell, root, env, binding)
        connection = self.connection(shell, root, env, index)
        fresh = {key: value for key, value in env.items() if key not in {
            "AGENT_BIOS_STATE_DIR", "AGENT_BIOS_INSTRUCTIONS_DIR", "AGENT_BIOS_CORPUS_DIR",
            "CODEX_HOME", "CLAUDE_CONFIG_DIR"}}
        assert self.cli(shell, root, fresh, "verify")["stored"]
        observed = self.cli(shell, root, fresh, "status")
        assert Path(observed["package_root"]).is_relative_to(Path(env["AGENT_BIOS_STATE_DIR"]))
        source = (f"& {quote(root / 'bin/agent-bios.cmd')} status | Out-Null; "
                  "if ($LASTEXITCODE -ne 0) { throw 'fresh-shell status failed' }; "
                  "if (Test-Path Env:AGENT_BIOS_STATE_DIR) { throw ('saved roots leaked into caller environment: ' + "
                  "$env:AGENT_BIOS_STATE_DIR + ' / dotnet=' + [Environment]::GetEnvironmentVariable('AGENT_BIOS_STATE_DIR', 'Process')) }; "
                  "if (Test-Path Env:AGENT_BIOS_INSTRUCTIONS_DIR) { throw 'saved user root leaked into caller environment' }; ")
        self.ps(shell, source, fresh)
        self.checked("fresh shell restores saved custom roots for execution without changing caller environment", shell=shell.name)
        binding = self.install(shell, root, env)
        assert self.cli(shell, root, env, "verify")["stored"]
        self.preserve(evidence)
        self.checked("same-version repair retains source edits, native files and prior snapshots", shell=shell.name)

        # Move to an independently located approved interpreter with identical
        # upstream bytes. This detects launch receipts bound to sys.executable.
        external = scope / "approved external Python B"
        shutil.copytree(Path(binding["python"]["managed_root"]), external)
        python_b = external / runtime.name
        external_before = inventory(external)
        before_identity = binding["python"]["path"]
        binding = self.install(shell, root, env, python=python_b)
        assert str(binding["python"]["path"]).casefold() != str(before_identity).casefold()
        assert binding["python"]["managed_root"] is None
        assert self.cli(shell, root, env, "verify")["stored"]
        assert self.cli(shell, root, env, "app", "status", "--json")["registered"]
        bridge_status = json.loads(self.bridge(binding, env, "session", "status", "--json").stdout)
        assert bridge_status["enabled"]
        assert inventory(external) == external_before
        self.preserve(evidence)
        self.checked("interpreter A to B update preserves ownership, bridge and private state", shell=shell.name)

        platform_receipt = json.loads((root / "platform.json").read_text(encoding="utf-8"))
        removed = self.cli(shell, root, env, "uninstall")
        for name in ("bin/agent-bios.cmd", "bin/agent-launch.cmd"):
            assert not (root / name).exists(), name
        assert runtime.exists(), "Historical runtime was removed despite retained bridge/snapshot references"
        assert removed["retained_release_paths"]
        assert removed["retained_runtime_paths"]
        assert inventory(external) == external_before
        user_path = self.ps_json(shell, self.emit("[Environment]::GetEnvironmentVariable('Path', 'User')"), env)
        assert str(root / "bin") not in (user_path or "").split(";")
        assert all(not Path(path).exists() for path in platform_receipt["shortcuts"])
        self.preserve(evidence)
        self.checked("uninstall retains authoring, session pins, external Python and referenced old runtimes", shell=shell.name)
        self.disconnected(connection)

    def existing(self, shell: Path) -> None:
        scope = self.scratch / "preinstalled Python case"
        scope.mkdir()
        env = self.env(scope)
        root = scope / "install"
        python_before = digest(self.existing_python)
        # The release pins no certificate of this Python, so reusing it is the identity's work.
        own = self.ps_json(shell, self.emit(
            "[Security.Cryptography.X509Certificates.X509Certificate]::CreateFromSignedFile("
            f"{quote(self.existing_python)}).GetCertHashString()"), env)
        pinned = {str(value).upper() for value in self.release["runtime"]["publisher_thumbprints"]}
        assert str(own).upper() not in pinned, (own, sorted(pinned))
        site = self.existing_python.parent / "Lib/site-packages"
        site_before = inventory(site) if site.is_dir() else {}
        binding = self.install(shell, root, env, python=self.existing_python)
        assert Path(binding["python"]["path"]).resolve() == self.existing_python
        assert binding["python"]["managed_root"] is None
        assert self.cli(shell, root, env, "install", "--non-interactive")["stored"]
        assert self.cli(shell, root, env, "verify")["stored"]
        self.cli(shell, root, env, "uninstall")
        assert digest(self.existing_python) == python_before
        assert (inventory(site) if site.is_dir() else {}) == site_before
        self.checked("preinstalled approved Python is reused without runtime download or global package mutation")
        self.checked("an installed CPython whose certificate no release pins is approved by its publisher identity",
                     signer=own)

    def signer_agreement(self, shell: Path) -> None:
        """The bootstrap's reader and the application's give one verdict on real files.

        The bootstrap approves Python with Get-FileSigner and Assert-Publisher; the installed
        application re-approves a changed one with windows_signer, which starts no PowerShell.
        Two readers of one rule, so both judge the same files and every field must agree:
        the pinned runtime's native files, an installed Python, a catalog-signed Windows
        file, a file whose own signature fails, and a file with none.
        """
        spec = importlib.util.spec_from_file_location("windows_signer_under_test", SOURCE / "compose/windows_signer.py")
        reader = importlib.util.module_from_spec(spec)
        # A dataclass looks its module up by name, as an ordinary import would have left it.
        sys.modules[spec.name] = reader
        spec.loader.exec_module(reader)
        spec = importlib.util.spec_from_file_location("windows_release_builder", SOURCE / "packages/windows/build-script-bundle.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        runtime = self.release["runtime"]
        policy = {"series": "3.14", "publisher_thumbprints": list(runtime["publisher_thumbprints"]),
                  "publisher_identities": [dict(identity) for identity in runtime["publisher_identities"]]}
        scope = self.scratch / "signer agreement"
        scope.mkdir()
        env = self.env(scope)
        with zipfile.ZipFile(self.assets / "runtime.zip") as bundle:
            names = [name for name in bundle.namelist() if name.lower().endswith((".exe", ".dll", ".pyd"))]
            bundle.extractall(scope / "runtime", members=names)
        files = [scope / "runtime" / name for name in names]
        tampered = scope / "tampered python.exe"
        tampered.write_bytes((scope / "runtime/python.exe").read_bytes() + b"\0" * 16)
        unsigned = scope / "unsigned.dll"
        unsigned.write_bytes(b"MZ, but signed by nobody")
        files += [self.existing_python, Path(os.environ["WINDIR"]) / "System32/kernel32.dll", tampered, unsigned]
        source = (builder.installer_function("Get-FileSigner") + builder.installer_function("Assert-Publisher")
                  + f"$runtime = {quote(json.dumps(policy))} | ConvertFrom-Json; $rows = @(); "
                  + f"foreach ($path in @({', '.join(quote(path) for path in files)})) {{ "
                  "$s = Get-FileSigner $path; $ok = $true; "
                  "try { Assert-Publisher $path $runtime } catch { $ok = $false }; "
                  "$rows += [pscustomobject]@{ thumbprint = $(if ($s) { $s.Thumbprint } else { $null }); "
                  "root = $(if ($s) { $s.Root } else { $null }); usages = @(if ($s) { $s.Usages }); approved = $ok } }; ")
        rows = self.ps_json(shell, source + self.emit("$rows"), env)
        assert isinstance(rows, list) and len(rows) == len(files), rows

        def listed(value: object) -> list[str]:
            return sorted([] if value is None else [value] if isinstance(value, str) else list(value))

        verdicts, mismatches = {}, []
        for path, row in zip(files, rows):
            signer = reader.file_signer(path)
            python = {"thumbprint": signer.thumbprint, "root": signer.root, "usages": sorted(signer.usages),
                      "approved": reader.approves(signer, policy)}
            powershell = {"thumbprint": row["thumbprint"], "root": row["root"], "usages": listed(row["usages"]),
                          "approved": row["approved"]}
            verdicts[path] = (python["approved"], signer.status)
            if python != powershell:
                mismatches.append({"file": str(path), "status": signer.status, "python": python, "powershell": powershell})
        if mismatches:
            raise AssertionError({"the two readers disagree": mismatches})
        # Both outcomes occur, so agreement is not two readers refusing everything.
        assert verdicts[scope / "runtime/python.exe"] == (True, "Valid"), verdicts
        assert verdicts[self.existing_python][0] is True, verdicts
        # Windows reads the file with appended bytes as NotSigned, with no signer of its own,
        # not as HashMismatch (runs 46622414143, 46626539188); what matters is the refusal.
        assert verdicts[tampered][0] is False and verdicts[tampered][1] != "Valid", verdicts
        # kernel32.dll carries no signature of its own: Windows answers Valid from a catalog,
        # and both readers refuse it because no signer of the file's own exists.
        assert not verdicts[unsigned][0] and not verdicts[files[-3]][0], verdicts
        self.checked("the bootstrap's PowerShell reader and the application's Python reader agree on every file",
                     files=len(files), approved=sum(1 for approved, _ in verdicts.values() if approved))

    def in_place_update(self, shell: Path) -> None:
        """An IT-deployed CPython updated in place to the next patch release.

        The path stays and its files change. The command meets the changed python.exe at its
        next start and re-approves it by installation's rules, in the bound Python: the
        recorded policy applied by windows_signer, the series, the application probe. Then it
        re-links it. A changed file whose own signature no longer verifies is refused and
        stays unlinked. Neither path starts PowerShell.
        """
        scope = self.scratch / "IT-updated Python case"
        scope.mkdir()
        env = self.env(scope)
        archive = scope / "python-3.14.9-embed-amd64.zip"
        with urllib.request.urlopen(PREVIOUS_PATCH["url"], timeout=120) as response:
            archive.write_bytes(response.read())
        assert digest(archive) == PREVIOUS_PATCH["sha256"] and archive.stat().st_size == PREVIOUS_PATCH["size"]
        deployed = scope / "IT Python 3.14"
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(deployed)
        python = deployed / "python.exe"
        root = scope / "install"
        binding = self.install(shell, root, env, python=python)
        assert binding["python"]["managed_root"] is None, binding
        assert binding["python"]["approval"]["series"] == "3.14", binding
        assert binding["python"]["approval"]["publisher_identities"], binding
        recorded = binding["python"]["sha256"]
        with zipfile.ZipFile(self.assets / "runtime.zip") as bundle:
            bundle.extractall(deployed)
        assert digest(python) != recorded
        comspec = Path(os.environ.get("ComSpec") or Path(os.environ["WINDIR"]) / "System32/cmd.exe")
        scoped = dict(env, PATH=str(root / "bin"))

        def run(*args: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run([str(comspec), "/d", "/c", "agent-bios", *args], env=scoped, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=300)

        def bound() -> str:
            return json.loads((root / "deployment.json").read_text(encoding="utf-8"))["python"]["sha256"]

        updated = run("--version")
        if updated.returncode or updated.stdout.strip() != self.release["version"] or \
                "changed since installation" not in updated.stderr:
            raise AssertionError({"re-approval": updated.returncode, "stdout": updated.stdout[-3000:],
                                  "stderr": updated.stderr[-3000:]})
        assert bound() == digest(python)
        again = run("--version")
        assert again.returncode == 0 and "changed" not in again.stderr, (again.returncode, again.stderr[-2000:])
        self.checked("an approved Python updated in place is re-approved and re-linked at the next command",
                     before="3.14.9", after="3.14.10")

        # Bytes after the signature make Windows read the file as unsigned (NotSigned, no
        # signer of its own) while the file still runs.
        good = python.read_bytes()
        python.write_bytes(good + b"\0" * 16)
        refused = run("--version")
        if refused.returncode != 1 or "not approved" not in refused.stderr:
            raise AssertionError({"refusal": refused.returncode, "stdout": refused.stdout[-3000:],
                                  "stderr": refused.stderr[-3000:]})
        assert bound() == hashlib.sha256(good).hexdigest()
        python.write_bytes(good)
        removed = run("uninstall")
        assert removed.returncode == 0, removed.stderr[-2000:]
        # The verdict only: the path holds this runner's non-ASCII folder names, and the report
        # is printed to a console in the system code page.
        verdict = refused.stderr[refused.stderr.find("(") + 1:refused.stderr.find(")")]
        self.checked("a changed Python whose own signature fails is refused and left unlinked",
                     verdict=verdict.encode("ascii", "backslashreplace").decode("ascii"))

    def catalog(self, shell: Path) -> None:
        """A machine whose installed catalog lists the runtime's Visual C++ DLLs.

        Get-AuthenticodeSignature asks installed catalogs before a file's own signature, so
        where a catalog lists the same bytes it names that catalog's signer. A real PC did
        (2026-11-30): "Signature approval failed for ...\\python\\vcruntime140.dll (Valid)",
        while the DLL's own signer is in the approved list. This runner has no such catalog,
        so a function shadowing the cmdlet answers for those DLLs as that PC did: the file's
        own status, with the signer of a catalog-signed Windows file.
        """
        scope = self.scratch / "catalog-signed runtime case"
        scope.mkdir()
        env = self.env(scope)
        sample = scope / "vcruntime140.dll"
        with zipfile.ZipFile(self.assets / "runtime.zip") as bundle:
            sample.write_bytes(bundle.read("vcruntime140.dll"))
        catalog = (
            "function global:Get-AuthenticodeSignature { [CmdletBinding()] param("
            "[Parameter(Position = 0)][string]$FilePath, [string]$LiteralPath) "
            "$path = if ($LiteralPath) { $LiteralPath } else { $FilePath }; "
            "$own = Microsoft.PowerShell.Security\\Get-AuthenticodeSignature -LiteralPath $path; "
            "if ((Split-Path -Leaf $path) -notlike 'vcruntime140*.dll') { return $own }; "
            "$windows = Microsoft.PowerShell.Security\\Get-AuthenticodeSignature -LiteralPath "
            "(Join-Path $env:WINDIR 'System32\\kernel32.dll'); "
            "[pscustomobject]@{ Status = $own.Status; StatusMessage = 'answered from a catalog'; "
            "SignerCertificate = $windows.SignerCertificate; SignatureType = 'Catalog'; Path = $path } }; "
            # The shadow must be in effect and must name another signer, or this proves nothing.
            f"$answered = Get-AuthenticodeSignature -LiteralPath {quote(sample)}; "
            f"$own = Microsoft.PowerShell.Security\\Get-AuthenticodeSignature -LiteralPath {quote(sample)}; "
            "if ($answered.Status -ne 'Valid' -or $own.Status -ne 'Valid' -or "
            "$answered.SignerCertificate.Thumbprint -eq $own.SignerCertificate.Thumbprint) "
            "{ throw 'the catalog answer is not in effect' }; ")
        root = scope / "install"
        binding = self.install(shell, root, env, setup=catalog)
        assert binding["python"]["managed_root"], binding
        self.cli(shell, root, env, "uninstall")
        self.checked("a catalog naming another signer for the runtime's Visual C++ DLLs does not refuse them",
                     shell=shell.name)

    def https_runtime(self, shell: Path) -> None:
        folder, manifest = self.fixture("https-runtime")
        url = manifest["runtime"]["source_url"]
        assert url.startswith("https://www.python.org/ftp/python/")
        manifest["runtime"]["url"] = url
        path = self.write_manifest(folder, manifest)
        # Remove the local runtime: success must come through the normal HTTPS
        # acquisition code, using the same approved digest and publisher policy.
        (folder / "runtime.zip").unlink()
        scope = self.scratch / "https runtime install"
        scope.mkdir()
        env = self.env(scope)
        root = scope / "application"
        self.ps(shell, self.install_command(root, manifest=path), env)
        binding = json.loads((root / "deployment.json").read_text(encoding="utf-8"))
        assert binding["python"]["managed_root"]
        assert self.cli(shell, root, env, "install", "--non-interactive")["stored"]
        assert self.cli(shell, root, env, "verify")["stored"]
        self.cli(shell, root, env, "uninstall")
        self.checked("real HTTPS official runtime acquisition verifies hashes and publishers before deployment")

    def preview(self, signed: "Driver") -> None:
        """The unsigned preview channel: explicit acceptance, same hash policy, no silent path."""
        assert self.release["channel"] == "preview" and self.release["script_signer_thumbprints"] == []
        assert signed.release["script_signer_thumbprints"], "the signed bundle must carry a signer"
        assert self.localized, "preview assets carry release-pinned public URLs"
        scope = self.scratch / "unsigned preview route"
        scope.mkdir()
        env = self.env(scope)
        for index, shell in enumerate(self.shells):
            silent = scope / f"silent {index}"
            self.rejected(shell, self.install_command(silent, python=self.existing_python,
                                                      accept_unsigned=False), env, "unsigned preview")
            assert not (silent / "deployment.json").exists()
        self.checked("unsigned preview bootstrap refuses to run without explicit acceptance")
        for index, shell in enumerate(self.shells):
            root = scope / f"accepted {index}"
            result = self.ps(shell, self.install_command(root, python=self.existing_python), env)
            assert "unsigned preview build" in (result.stdout + result.stderr).casefold(), result.stdout[-3000:]
            binding = json.loads((root / "deployment.json").read_text(encoding="utf-8"))
            assert Path(binding["python"]["path"]).resolve() == self.existing_python
            # -NoLaunch leaves configuration pending; verify needs the private install record.
            assert self.cli(shell, root, env, "install", "--non-interactive")["stored"]
            assert self.cli(shell, root, env, "verify")["stored"]
            self.cli(shell, root, env, "uninstall")
        self.checked("accepted unsigned preview installs, configures, verifies and uninstalls in PowerShell 5.1 and 7 with a visible warning")

        shell = self.shells[0]
        folder, manifest = self.fixture("preview-with-signer")
        manifest["script_signer_thumbprints"] = ["0" * 40]
        path = self.write_manifest(folder, manifest)
        self.rejected(shell, self.install_command(scope / "signer in preview", manifest=path,
                                                  python=self.existing_python), env, "trust policy does not match")
        folder, manifest = self.fixture("preview-as-stable")
        manifest["channel"] = "stable"
        path = self.write_manifest(folder, manifest)
        self.rejected(shell, self.install_command(scope / "stable without signer", manifest=path,
                                                  python=self.existing_python), env, "trust policy does not match")
        self.checked("unsigned preview bootstrap accepts only a preview manifest with no signer")

        signed_scope = signed.scratch / "signed bundle refuses preview flag"
        signed_scope.mkdir()
        signed_env = signed.env(signed_scope)
        self.rejected(shell, signed.install_command(signed_scope / "flagged", python=self.existing_python,
                                                    accept_unsigned=True), signed_env, "applies only to unsigned preview")
        folder, manifest = signed.fixture("signed-without-signer")
        manifest["script_signer_thumbprints"] = []
        path = signed.write_manifest(folder, manifest)
        self.rejected(shell, signed.install_command(signed_scope / "unsigned manifest", manifest=path,
                                                    python=self.existing_python), signed_env, "trust policy does not match")
        self.checked("signed bootstrap rejects the preview flag and a manifest without signers")

    def caller_guards(self, shell: Path, index: int) -> None:
        """Execute the generated guard unchanged; replace only its download transport.

        The small fixture contains no self-verification. A changed download must
        therefore be refused by the caller before its marker can be written.
        """
        spec = importlib.util.spec_from_file_location("windows_release_builder", SOURCE / "packages/windows/build-script-bundle.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        scope = self.scratch / f"caller verification {index}"
        scope.mkdir()
        env = self.env(scope)
        marker = scope / "bootstrap-executed.txt"
        body = "param([switch]$AcceptUnsignedPreview)\n[IO.File]::WriteAllText(" + quote(marker) + ", 'executed')\n"
        approved = scope / "approved.ps1"
        approved.write_text(body, encoding="utf-8-sig")
        signers = self.release["script_signer_thumbprints"]
        assert signers
        self.ps(shell,
                "$c=Get-Item " + quote("Cert:\\CurrentUser\\My\\" + signers[0]) + "; "
                "$s=Set-AuthenticodeSignature -FilePath " + quote(approved) + " -Certificate $c -HashAlgorithm SHA256; "
                "if($s.Status -ne 'Valid'){throw 'fixture signing failed'}", env)
        replacement = scope / "replacement.ps1"
        replacement.write_text(body + "# replacement without verification\n", encoding="utf-8-sig")

        def execute(download, unsigned, expected, pins, *, failure=None):
            marker.unlink(missing_ok=True)
            line = builder.one_line_command("https://release.invalid/version", unsigned,
                                             bootstrap_sha256=expected, signer_thumbprints=pins)
            transport = ("function curl.exe { $position=[array]::IndexOf($args,'-o'); "
                         "if($position -lt 0){throw 'fixture output argument missing'}; "
                         "Copy-Item -LiteralPath " + quote(download) + " -Destination $args[$position+1]; "
                         "$global:LASTEXITCODE=0 }; ")
            # The generated command's scratch files are confined to this test.
            run_env = dict(env, TEMP=str(scope), TMP=str(scope))
            result = self.ps(shell, transport + line, run_env, expect_failure=failure is not None)
            if failure:
                assert failure in (result.stdout + result.stderr), result.stderr
                assert not marker.exists(), 'rejected bootstrap was executed'
            else:
                assert marker.read_text() == 'executed'

        execute(approved, False, digest(approved), signers)
        execute(replacement, False, digest(approved), signers, failure='bootstrap SHA256 mismatch')
        execute(approved, False, digest(approved), ['0' * 40], failure='bootstrap signer approval failed')
        execute(replacement, False, digest(replacement), signers, failure='bootstrap signer approval failed')
        execute(replacement, True, digest(replacement), [])
        execute(approved, True, digest(replacement), [], failure='bootstrap SHA256 mismatch')
        self.checked('generated one-line caller verifies digest and approved signer before any bootstrap code executes',
                     shell=str(shell), transport='fixture copy; generated validation and execution unchanged')

    def run(self) -> None:
        with zipfile.ZipFile(self.assets / "application.zip") as bundle:
            assert not any(name.lower().endswith(".exe") for name in bundle.namelist())
            assert "package/compose/runtime_entry.py" in bundle.namelist()
            assert "package/compose/windows_command.py" in bundle.namelist()
            assert not any(name.startswith("commands/") for name in bundle.namelist())
        self.checked("application ZIP contains the application and dependencies, no command scripts or custom EXEs")
        for index, shell in enumerate(self.shells):
            actual = self.ps_json(shell, self.emit("$PSVersionTable.PSVersion.Major"),
                                  {key: value for key, value in os.environ.items() if key.upper() != "PSMODULEPATH"})
            assert actual == (5 if index == 0 else 7), actual
            if index == 0:
                self.catalog(shell)
            self.caller_guards(shell, index)
            self.lifecycle(shell, index)
        self.existing(self.shells[1])
        self.signer_agreement(self.shells[0])
        self.in_place_update(self.shells[0])
        self.negatives(self.shells[0])
        self.https_runtime(self.shells[1])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=SOURCE / "dist/windows-script")
    parser.add_argument("--python-existing", type=Path, default=Path(sys.executable))
    parser.add_argument("--preview-assets", type=Path,
                        help="unsigned preview bundle; qualifies the explicit-acceptance path against --assets")
    args = parser.parse_args()
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Run on an ephemeral Windows GitHub Actions runner; this suite owns persistent test PATH entries.")
    import winreg
    assets = args.assets.resolve(strict=True)
    preview_assets = args.preview_assets.resolve(strict=True) if args.preview_assets else None
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ) as key:
        try:
            original_path, original_type = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            original_path, original_type = None, winreg.REG_EXPAND_SZ
    report: dict[str, object] = {"platform": sys.platform, "passed": False, "checks": []}
    started = time.monotonic()
    profiles: list[dict[str, object]] = []
    try:
        with tempfile.TemporaryDirectory(prefix="agent-bios 스크립트 검증 ") as temporary:
            # Resolve the scratch root once: the runner's TEMP may be an 8.3 short
            # path, and the deployment owner records resolved long paths.
            scratch = Path(temporary).resolve()
            driver = Driver(assets, scratch / "signed", args.python_existing)
            # An install writes the shell connection into the profile PowerShell names, which may
            # be this account's own whatever home a test gives the product.
            profiles = launch_check.profiles(driver.shells, dict(os.environ))
            report["checks"] = driver.checks
            report["assets_served_locally"] = driver.localized
            driver.run()
            if preview_assets:
                preview = Driver(preview_assets, scratch / "preview", args.python_existing, unsigned_preview=True)
                preview.checks = driver.checks
                preview.preview(driver)
            report["passed"] = True
    except BaseException:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        # This is an ephemeral CI account. Restore its exact prior registry value and
        # its profiles, even when a negative control interrupts a test before normal removal.
        try:
            launch_check.put_back(profiles)
        finally:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
                if original_path is None:
                    try:
                        winreg.DeleteValue(key, "Path")
                    except FileNotFoundError:
                        pass
                else:
                    winreg.SetValueEx(key, "Path", 0, original_type, original_path)
            report["elapsed_seconds"] = round(time.monotonic() - started, 2)
            (assets / "script-smoke-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
