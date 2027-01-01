"""The shell connection: a bare `claude` or `codex` typed in an interactive terminal opens the launcher.

zsh gets one marked block in `.zshrc` that sources a managed script. Windows PowerShell 5.1 and
PowerShell 7 each get one marked block in their own profile. `runtime/shell-connection.json` records
the choice: no file means none was made, a receipt of what was written means connected, and the off
record means the person turned the connection off. Native instruction files and instructions content
are never touched.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time

# By path, from this file's own package: in a session of another release, `host_platform` can be that
# release's module.
_spec = importlib.util.spec_from_file_location(
    "agent_bios_connection_platform", Path(__file__).resolve().parents[1] / "compose/host_platform.py")
_platform = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_platform)
NPM_CODEX_PROGRAMS = _platform.NPM_CODEX_PROGRAMS


START = b"# >>> agent-bios shell connection >>>\n"
END = b"# <<< agent-bios shell connection <<<\n"
# The first line of the managed zsh script, byte for byte: a script is recognised as managed by it.
SCRIPT_HEADER = b"# agent-bios optional shell connection; managed by agent-bios shell\n"
OFF = {"schema_version": 1, "connection": "off"}
HOSTS = ("claude", "codex")

# PowerShell. A fresh session runs a profile under the first of these scopes that defines a policy;
# the Process scope is left out because it belongs to the session that asks.
POLICY_SCOPES = ("MachinePolicy", "UserPolicy", "CurrentUser", "LocalMachine")
RUNS_LOCAL_SCRIPTS = ("RemoteSigned", "Unrestricted", "Bypass")
SIGNATURE = "# SIG # Begin signature block"
ANSWER = "agent-bios-connection:"
TIME_LIMIT = 60
ASK = ("'" + ANSWER + "profile=' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([string]$PROFILE)); "
       "foreach ($row in Get-ExecutionPolicy -List) "
       "{ '" + ANSWER + "' + [string]$row.Scope + '=' + [string]$row.ExecutionPolicy }")
# The word the block's line reader carries. The check answers it for an edition whose sessions read
# their lines through the connection, READER for one that reads them through PSReadLine alone, and
# nothing for one that has no line reader.
MARK = "AgentBiosConnection"
READER = "PSReadLine"
ANSWER_FILE = "AGENT_BIOS_CONNECTION_ANSWER"
ASK_READER = ("$found = ''; try { if (Test-Path -LiteralPath function:PSConsoleHostReadLine) { "
              "$found = if ($function:PSConsoleHostReadLine.ToString().Contains('" + MARK + "')) "
              "{ '" + MARK + "' } else { '" + READER + "' } } } catch { }; "
              "try { [IO.File]::WriteAllText($env:" + ANSWER_FILE + ", "
              "[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($found))) } catch { }; exit")
# The same text in every profile: it holds no path. It leaves `claude` and `codex` the commands they
# are and binds no key. It wraps PSConsoleHostReadLine, the function a PowerShell console calls for
# each line a person types and which PSReadLine defines: what that function returns is returned as
# it is, unless it is one of the two names alone, which is returned as `agent-launch <name>`. A name
# the person has an alias or a function for stays theirs, and so does a line typed for another
# computer's session. A name is compared character for character, which PowerShell's own operators
# do not do. A `codex` that is a .cmd or .bat file is returned as typed unless npm's package is beside
# it: the launcher hands Codex its instructions on the command line, which is longer than cmd.exe
# takes for such a file (compose/instructions_session.py start_refusal), and starts the program
# inside that package in its place (compose/host_platform.py npm_codex_program). Whatever goes
# wrong inside it, the line is returned as it was read.
POWERSHELL_BLOCK = (
    "# Typing claude or codex alone runs agent-launch claude or agent-launch codex. Every other line",
    "# runs as typed, and so does codex alone where codex is a .cmd or .bat file without npm's package.",
    "# agent-bios manages this block: agent-bios shell remove takes it out.",
    "& {",
    "    try {",
    "        if ($Host.Name -ne 'ConsoleHost') { return }",
    "        if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { return }",
    "        if (-not (Test-Path -LiteralPath function:PSConsoleHostReadLine)) { return }",
    "        $read = $function:PSConsoleHostReadLine",
    "        if ($read.ToString().Contains('" + MARK + "')) { return }",
    "        Set-Item -LiteralPath function:global:PSConsoleHostReadLine -Value {",
    "            [System.Diagnostics.DebuggerHidden()] param()",
    "            $lines = @(& $read)  # " + MARK,
    "            try {",
    "                if ($lines.Count -eq 1 -and $lines[0] -is [string] -and $env:AGENT_LAUNCH_TUI -ne '0' -and",
    "                        -not $Host.IsRunspacePushed) {",
    "                    $name = $lines[0].Trim().ToLowerInvariant()",
    "                    if ((" + " -or ".join("$name.Equals('" + host + "')" for host in HOSTS) + ") -and",
    "                            -not (Get-Command $name -CommandType Alias, Function"
    + " -ErrorAction SilentlyContinue) -and",
    "                            (Get-Command agent-launch.cmd, agent-launch.exe -CommandType Application"
    + " -ErrorAction SilentlyContinue)) {",
    "                        $form = ''",
    "                        if ($name.Equals('codex')) {",
    "                            $found = Get-Command codex -CommandType Application"
    + " -ErrorAction SilentlyContinue | Select-Object -First 1",
    "                            if ($found) { $form = ([string]$found.Extension).ToLowerInvariant() }",
    "                            if ($form.Equals('.cmd')) {",
    "                                $folder = [IO.Path]::GetDirectoryName([string]$found.Source)",
    "                                foreach ($program in " + ", ".join(
        "'" + program + "'" for program in NPM_CODEX_PROGRAMS) + ") {",
    "                                    if (Test-Path -LiteralPath ([IO.Path]::Combine($folder, $program))) "
    "{ $form = '' }",
    "                                }",
    "                            }",
    "                        }",
    "                        if (-not ($form.Equals('.cmd') -or $form.Equals('.bat'))) {",
    "                            $lines = @('agent-launch ' + $name)",
    "                        }",
    "                    }",
    "                }",
    "            } catch { }",
    "            $lines",
    "        }.GetNewClosure()",
    "    } catch { }",
    "}",
)


class ShellIntegrationError(RuntimeError):
    pass


class ShellIntegration:
    def __init__(self, environ=None, source_root=None, windows=None):
        self.env = dict(os.environ if environ is None else environ)
        self.windows = os.name == "nt" if windows is None else bool(windows)
        self.home = Path(self.env.get("HOME", str(Path.home()))).expanduser().absolute()
        self.zdotdir = Path(self.env.get("ZDOTDIR") or str(self.home)).expanduser().absolute()
        self.state = Path(self.env.get("AGENT_BIOS_STATE_DIR", str(self.home / ".local/share/agent-bios"))).expanduser().absolute()
        self.startup = self.zdotdir / ".zshrc"
        self.script = self.home / ".config/agent-launch/shell.zsh"
        self.receipt = self.state / "runtime/shell-connection.json"
        self.source = Path(source_root) if source_root else Path(__file__).resolve().parent.parent

    @staticmethod
    def _safe_ancestors(path):
        import sys
        compose = str(Path(__file__).resolve().parent.parent / "compose")
        if compose not in sys.path:
            sys.path.insert(0, compose)
        from instructions_transaction import reject_symlink_ancestors, TransactionError
        try:
            reject_symlink_ancestors(path)
        except TransactionError as exc:
            raise ShellIntegrationError(str(exc)) from exc

    @staticmethod
    def _safe(path):
        ShellIntegration._safe_ancestors(path)
        if path.exists() and not path.is_file():
            raise ShellIntegrationError(f"shell connection target is not a regular file: {path}")

    def _read(self, path):
        self._safe(path)
        return path.read_bytes() if path.exists() else None

    def _record(self, raw):
        """None for no record, OFF for the off record, otherwise this system's receipt."""
        if raw is None:
            return None
        try:
            value = json.loads(raw)
        except (ValueError, UnicodeError) as exc:
            raise ShellIntegrationError(f"invalid shell connection record: {self.receipt}") from exc
        if value == OFF:
            return OFF
        digest = re.compile(r"[0-9a-f]{64}")
        if self.windows:
            rows = value.get("profiles") if isinstance(value, dict) and value.get("schema_version") == 1 else None
            if not isinstance(rows, list) or not rows or not all(
                    isinstance(row, dict) and isinstance(row.get("path"), str) and Path(row["path"]).is_absolute()
                    and isinstance(row.get("existed"), bool) and isinstance(row.get("created"), list)
                    and all(isinstance(name, str) for name in row["created"])
                    and digest.fullmatch(str(row.get("sha256", ""))) for row in rows):
                raise ShellIntegrationError(f"invalid shell connection record: {self.receipt}")
            return value
        if (not isinstance(value, dict) or value.get("schema_version") != 1
                or value.get("startup") != str(self.startup)
                or value.get("script") != str(self.script)
                or not isinstance(value.get("startup_existed"), bool)
                or not digest.fullmatch(str(value.get("sha256", "")))):
            raise ShellIntegrationError(f"shell connection record does not match HOME/ZDOTDIR: {self.receipt}")
        return value

    def choice(self):
        """What the record says: None for no choice, "off" for turned off, "on" for a connection.

        A managed zsh script that lost its receipt is an interrupted connection and counts as "on".
        Its header is only a reason to inspect: plan still requires exact managed bytes or a valid
        receipt hash before it changes the script, and an ordinary startup file is never read here.
        """
        if self.receipt.exists() or self.receipt.is_symlink():
            with contextlib.suppress(ShellIntegrationError, OSError):
                if self._record(self._read(self.receipt)) == OFF:
                    return "off"
            return "on"
        if self.windows or not self.script.is_file():
            return None
        try:
            self._safe(self.script)
        except ShellIntegrationError:
            # Without a receipt this is not evidence of our ownership. Leave a
            # foreign symlink/directory alone; explicit shell actions still refuse it.
            return None
        current = self._read(self.script)
        return "on" if current is not None and current.startswith(SCRIPT_HEADER) else None

    def supported(self):
        """Whether a connection exists for the person's shell: zsh, and PowerShell on Windows."""
        return self.windows or Path(self.env.get("SHELL", "")).name == "zsh"

    def _block(self):
        path = shlex.quote(str(self.script))
        return START + f"[ -r {path} ] && source {path}\n".encode() + END

    def _strip(self, raw):
        body = raw or b""
        starts, ends = body.count(START.rstrip(b"\n")), body.count(END.rstrip(b"\n"))
        if not starts and not ends:
            return body, False
        block = self._block()
        if starts != 1 or ends != 1 or body.count(block) != 1:
            raise ShellIntegrationError(f"shell connection block was edited; preserve and reconcile it: {self.startup}")
        return body.replace(block, b"", 1), True

    def _script_body(self):
        source = self.source / "launch/agent-launch.zsh"
        body = self._read(source)
        if body is None:
            raise ShellIntegrationError(f"shell connection source missing: {source}")
        # The wrapper's subcommand lister stays in the package this connection was made from. Only values
        # every process derives alike go here: a script that is no longer these bytes, and has lost its
        # receipt, is not recognised as ours (the python that made it differs between the installer and
        # the launcher, so it is not one of them).
        return SCRIPT_HEADER + (
            f"typeset -g _agent_launch_private_connection={shlex.quote(str(self.script))}\n"
            f"typeset -g _agent_launch_claude_lister="
            f"{shlex.quote(str(self.source / 'launch' / 'claude_subcommands.py'))}\n").encode() + body

    def _launcher(self):
        launcher = self.home / ".local/bin" / ("agent-launch.cmd" if self.windows else "agent-launch")
        try:
            self._safe(launcher)
            return launcher, launcher.is_file() and os.access(launcher, os.X_OK)
        except ShellIntegrationError:
            return launcher, False

    def _require_installation(self, launcher, ready):
        installed = self._read(self.state / "runtime/private-install.json")
        try:
            private = json.loads(installed) if installed is not None else {}
        except (ValueError, UnicodeError) as exc:
            raise ShellIntegrationError("private installation record is invalid; run agent-bios verify") from exc
        if (not ready or not isinstance(private, dict) or private.get("mode") != "private-session-scoped"
                or not isinstance(private.get("launcher"), dict)
                or private["launcher"].get("path") != str(launcher)):
            raise ShellIntegrationError("restore needs a private installation; run agent-bios install or migrate first")

    def plan(self, action, *, installing=False):
        """What `action` would change. `remove` leaves the off record; `forget` leaves no record."""
        if action not in {"restore", "remove", "forget", "status"}:
            raise ShellIntegrationError(f"unknown shell connection action: {action}")
        if self.windows:
            return self._plan_powershell(action, installing)
        before = {path: self._read(path) for path in (self.startup, self.script, self.receipt)}
        record = self._record(before[self.receipt])
        off = record == OFF
        if off:
            record = None
        remaining, connected = self._strip(before[self.startup])
        expected = self._script_body()
        current = before[self.script]
        unowned = current is not None and current != expected and (
            record is None or hashlib.sha256(current).hexdigest() != record["sha256"])
        # With the off record nothing at the script's place is the connection's, so a removal leaves
        # such a file where it is; every other action refuses to replace it.
        leaves = unowned and off and action in {"remove", "forget"}
        if unowned and not leaves:
            raise ShellIntegrationError(f"shell connection will not replace an unowned or edited file: {self.script}")
        launcher, launcher_ready = self._launcher()
        active = connected and current is not None and record is not None and launcher_ready
        needs_action = []
        if not active and (connected or current is not None or record is not None):
            needs_action.append("shell connection is incomplete; run agent-bios shell restore or remove")
        if action == "restore":
            if not installing:
                self._require_installation(launcher, launcher_ready)
            receipt = {"schema_version": 1, "startup": str(self.startup), "script": str(self.script),
                       "sha256": hashlib.sha256(expected).hexdigest(),
                       "startup_existed": record["startup_existed"] if record else before[self.startup] is not None}
            receipt_body = (json.dumps(receipt, sort_keys=True) + "\n").encode()
            # Persist ownership of a first connection before publishing the script/hook.
            # On updates, retain the old hash until the new script is published:
            # either old recorded bytes or current source bytes remain recoverable.
            after = {self.receipt: receipt_body} if record is None else {}
            after.update({self.script: expected,
                          self.startup: before[self.startup] if connected else self._block() + remaining,
                          self.receipt: receipt_body})
        elif action in {"remove", "forget"}:
            after = {self.startup: remaining if before[self.startup] is not None else None,
                     **({} if leaves else {self.script: None}),
                     self.receipt: self._off_body() if action == "remove" else None}
            if record and not record["startup_existed"] and not remaining:
                after[self.startup] = None
        else:
            after = {}
        changes = [{"path": path, "before": before[path], "after": body,
                    "mode": path.stat().st_mode & 0o777 if before[path] is not None else 0o600}
                   for path, body in after.items() if before[path] != body]
        return {"enabled": active, "startup_path": str(self.startup), "shell_path": str(self.script),
                "startup_paths": [str(self.startup)] if active else [],
                "needs_action": needs_action, "unconnected": [], "changes": changes}

    @staticmethod
    def _off_body():
        return (json.dumps(OFF, sort_keys=True) + "\n").encode()

    # PowerShell

    def _powershells(self):
        """The editions on this PC as (name, program): Windows PowerShell 5.1 at its fixed place,
        PowerShell 7 when a folder of PATH holds pwsh.exe."""
        held = {key.upper(): value for key, value in self.env.items()}
        found = []
        if held.get("SYSTEMROOT"):
            program = Path(held["SYSTEMROOT"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            if program.is_file():
                found.append(("Windows PowerShell 5.1", str(program)))
        for folder in held.get("PATH", "").split(os.pathsep):
            if folder and (Path(folder) / "pwsh.exe").is_file():
                found.append(("PowerShell 7", str(Path(folder) / "pwsh.exe")))
                break
        return found

    def _powershell(self, program, switches, script):
        """Run one statement in an edition and return the answers it marked, by name.

        The child gets neither PSExecutionPolicyPreference, which would carry a caller's one-process
        policy into the answer, nor PSModulePath, which a PowerShell 7 caller sets to folders that
        leave Windows PowerShell 5.1 unable to load its own modules. It gets no console window, so
        what a profile does to its screen stays off the caller's.
        """
        env = {key: value for key, value in self.env.items()
               if key.upper() not in {"PSEXECUTIONPOLICYPREFERENCE", "PSMODULEPATH"}}
        try:
            done = subprocess.run([program, "-NoLogo", *switches, "-NonInteractive", "-Command", script], env=env,
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=TIME_LIMIT,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise ShellIntegrationError(f"{program} did not answer within {TIME_LIMIT} seconds") from exc
        except OSError as exc:
            raise ShellIntegrationError(f"{program} did not start: {exc}") from exc
        answers = {}
        for line in done.stdout.splitlines():
            name, marked, value = line.strip().partition("=")
            if marked and name.startswith(ANSWER):
                answers[name[len(ANSWER):]] = value
        if not answers:
            detail = (done.stderr or done.stdout).strip().replace("\r\n", " ")[:300]
            raise ShellIntegrationError(f"{program} gave no answer (exit {done.returncode}): {detail}")
        return answers

    @staticmethod
    def _decoded(value):
        try:
            return base64.b64decode(value or "", validate=True).decode("utf-8")
        except (ValueError, UnicodeError) as exc:
            raise ShellIntegrationError("PowerShell gave an answer that is not base64 text") from exc

    def _ask(self, program):
        """An edition's profile path and its execution policy by scope, asked without loading a profile."""
        answers = self._powershell(program, ["-NoProfile"], ASK)
        return {"profile": self._decoded(answers.get("profile")),
                "policy": {scope: answers.get(scope, "Undefined") for scope in POLICY_SCOPES}}

    def _reader(self, program):
        """What reads the lines of a session of the edition that a person types into, once the
        edition has loaded its line editor and then its profile: MARK for the connection, READER
        for PSReadLine alone, nothing where the session has no line reader.

        An edition loads the line editor only into a session that has a console and stays open, so
        the session gets a console of its own that is not shown, writes its answer to a file and
        ends itself. One that does not end, as where a profile waits for an answer, is ended at the
        time limit.
        """
        env = {key: value for key, value in self.env.items()
               if key.upper() not in {"PSEXECUTIONPOLICYPREFERENCE", "PSMODULEPATH"}}
        hidden = None
        if os.name == "nt":
            hidden = subprocess.STARTUPINFO()
            hidden.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            hidden.wShowWindow = 0
        with tempfile.TemporaryDirectory(prefix="agent-bios-connection-", ignore_cleanup_errors=True) as folder:
            answer = Path(folder) / "answer"
            env[ANSWER_FILE] = str(answer)
            try:
                subprocess.run([program, "-NoLogo", "-NoExit", "-Command", ASK_READER], env=env, timeout=TIME_LIMIT,
                               startupinfo=hidden, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            except subprocess.TimeoutExpired as exc:
                raise ShellIntegrationError(f"{program} did not answer within {TIME_LIMIT} seconds") from exc
            except OSError as exc:
                raise ShellIntegrationError(f"{program} did not start: {exc}") from exc
            try:
                told = answer.read_text(encoding="ascii", errors="replace")
            except OSError as exc:
                raise ShellIntegrationError(f"{program} gave no answer") from exc
            return self._decoded(told.strip())

    @staticmethod
    def _powershell_block():
        return "\n".join([START.decode().rstrip("\n"), *POWERSHELL_BLOCK, END.decode().rstrip("\n")])

    @staticmethod
    def _profile_text(raw, path):
        """A profile as (byte order mark, codec, text). UTF-16 is read by its mark; every other profile
        is taken byte for byte, which keeps UTF-8 with or without a mark, and any single-byte code
        page, exactly as it is around an ASCII block."""
        if raw.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
            raise ShellIntegrationError(f"PowerShell profile is UTF-32, which the connection does not edit: {path}")
        for mark, codec in ((b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be")):
            if raw.startswith(mark):
                try:
                    return mark, codec, raw[2:].decode(codec, "surrogatepass")
                except UnicodeDecodeError as exc:
                    raise ShellIntegrationError(f"PowerShell profile is not valid UTF-16: {path}") from exc
        if b"\x00" in raw:
            raise ShellIntegrationError(
                f"PowerShell profile is neither UTF-8 nor UTF-16 with a byte order mark: {path}")
        return b"", "latin-1", raw.decode("latin-1")

    @staticmethod
    def _profile_bytes(mark, codec, text):
        return mark + text.encode(codec, "surrogatepass" if codec.startswith("utf-16") else "strict")

    def _block_span(self, text, path, recorded):
        """Where the block sits in a profile's text, as (start, stop), or None when it holds none.

        The block is ours when it is the current text or the text the receipt recorded; any other
        text between the marks is the person's edit and is refused.
        """
        start, end = START.decode().rstrip("\n"), END.decode().rstrip("\n")
        if start not in text and end not in text:
            return None
        first = text.find(start)
        stop = text.find(end, first) + len(end) if first >= 0 else -1
        span = "\n".join(text[first:stop].splitlines()) if first >= 0 and stop >= len(end) else ""
        if text.count(start) != 1 or text.count(end) != 1 or not span or (
                span != self._powershell_block()
                and hashlib.sha256(span.encode("utf-8", "replace")).hexdigest() != recorded):
            raise ShellIntegrationError(f"shell connection block was edited; preserve and reconcile it: {path}")
        return first, stop

    def _without_block(self, text, path, recorded):
        """The profile's text without the block, and whether it held one.

        The line ending after the closing mark belongs to the block; where the block ends the file,
        the one before the opening mark does, so removal gives back the bytes the block was added to.
        """
        span = self._block_span(text, path, recorded)
        if span is None:
            return text, False
        if SIGNATURE in text:
            raise ShellIntegrationError(f"PowerShell profile carries a signature and is left as it is: {path}")
        head, tail = text[:span[0]], text[span[1]:]
        for ending in ("\r\n", "\n"):
            if tail.startswith(ending):
                return head + tail[len(ending):], True
        for ending in ("\r\n", "\n"):
            if head.endswith(ending):
                return head[:-len(ending)], True
        return head + tail, True

    def _plan_powershell(self, action, installing):
        before = {self.receipt: self._read(self.receipt)}
        record = self._record(before[self.receipt])
        rows = {} if record is None or record == OFF else {row["path"]: row for row in record["profiles"]}
        after, prune, checks, unconnected, holding = {}, {}, [], [], []
        launcher, launcher_ready = self._launcher()
        # A restore reads each profile through its edition below, so one profile it cannot take
        # leaves the other edition's connection standing.
        for raw_path, row in ([] if action == "restore" else list(rows.items())):
            path = Path(raw_path)
            before[path] = self._read(path)
            if before[path] is None:
                continue
            mark, codec, text = self._profile_text(before[path], path)
            remaining, held = self._without_block(text, path, row["sha256"])
            if held:
                holding.append(raw_path)
            if action in {"remove", "forget"} and held:
                emptied = not row["existed"] and not remaining
                after[path] = None if emptied else self._profile_bytes(mark, codec, remaining)
                prune[path] = row["created"] if emptied else []
        needs_action = []
        if action != "restore" and rows and (not launcher_ready or len(holding) != len(rows)):
            needs_action.append("shell connection is incomplete; run agent-bios shell restore or remove")
        if action in {"remove", "forget"}:
            after[self.receipt] = self._off_body() if action == "remove" else None
        elif action == "restore":
            if not installing:
                self._require_installation(launcher, launcher_ready)
            block = self._powershell_block()
            digest = hashlib.sha256(block.encode("ascii")).hexdigest()
            editions = self._powershells()
            if not editions:
                unconnected.append({"shell": "PowerShell", "why": "failed",
                                    "detail": "no PowerShell program was found on this PC"})
            for name, program in editions:
                try:
                    answer = self._ask(program)
                    policy = next((answer["policy"][scope] for scope in POLICY_SCOPES
                                   if answer["policy"][scope] != "Undefined"), "Undefined")
                    if policy not in RUNS_LOCAL_SCRIPTS:
                        unconnected.append({"shell": name, "why": "policy", "detail": policy})
                        continue
                    path = Path(answer["profile"])
                    if not path.is_absolute():
                        raise ShellIntegrationError(
                            f"{name} names no profile location, as it does where the Documents folder does not exist")
                    if path not in before:
                        before[path] = self._read(path)
                    raw, row = before[path], rows.get(str(path))
                    if raw is None:
                        missing = [folder for folder in reversed(path.parents) if not folder.exists()]
                        body = (block.replace("\n", "\r\n") + "\r\n").encode("ascii")
                        row = row or {"path": str(path), "existed": False, "created": [str(folder) for folder in missing]}
                    else:
                        mark, codec, text = self._profile_text(raw, path)
                        if SIGNATURE in text:
                            unconnected.append({"shell": name, "why": "signed", "detail": str(path)})
                            continue
                        span = self._block_span(text, path, row["sha256"] if row else None)
                        ending = "\r\n" if "\r\n" in text or "\n" not in text else "\n"
                        written = block.replace("\n", ending)
                        # A block the profile already holds is rewritten where it stands. A new one
                        # goes last, so it wraps the line reader as everything else in the profile left it.
                        joined = (text[:span[0]] + written + text[span[1]:] if span
                                  else written + ending if not text
                                  else text + written + ending if text.endswith(("\n", "\r"))
                                  else text + ending + written)
                        body = self._profile_bytes(mark, codec, joined)
                        row = row or {"path": str(path), "existed": True, "created": []}
                    rows[str(path)] = {**row, "sha256": digest}
                    if body != raw:
                        after[path] = body
                        prune[path] = rows[str(path)]["created"] if raw is None else []
                        checks.append({"shell": name, "program": program, "path": path})
                    if str(path) not in holding:
                        holding.append(str(path))
                except (ShellIntegrationError, OSError, ValueError) as exc:
                    unconnected.append({"shell": name, "why": "failed", "detail": str(exc)})
            if rows:
                receipt = self._receipt_body(rows.values())
                # A first connection records its ownership before a profile is touched; an update
                # keeps the recorded text's hash until the profiles hold the current text.
                after = {self.receipt: receipt, **after} if record in (None, OFF) else {**after, self.receipt: receipt}
        changes = [{"path": path, "before": before[path], "after": body, "prune": prune.get(path, []),
                    "mode": path.stat().st_mode & 0o777 if before[path] is not None else 0o600}
                   for path, body in after.items() if before[path] != body]
        written = sorted(holding) if action in {"restore", "status"} else []
        return {"enabled": bool(written) and launcher_ready and (action == "restore" or not needs_action),
                "startup_path": os.pathsep.join(sorted(rows)), "shell_path": None, "startup_paths": written,
                "needs_action": needs_action, "unconnected": unconnected, "changes": changes, "checks": checks}

    @staticmethod
    def _receipt_body(rows):
        receipt = {"schema_version": 1, "profiles": sorted(rows, key=lambda row: row["path"])}
        return (json.dumps(receipt, sort_keys=True) + "\n").encode()

    def _settle_powershell(self, changes, checks):
        """Keep each written profile only if a new session of its edition reads its lines through the
        connection. A profile that fails gets back exactly what it held, and the receipt keeps the
        rows of the profiles that stand. Returns the rows of what was put back and why."""
        written = {row["path"]: row for row in changes}
        failed, gone = [], set()
        for check in checks:
            path, reason, joined = check["path"], None, ", so "
            try:
                found = self._reader(check["program"])
                if found != MARK:
                    reason = (f"a new {check['shell']} session does not read its lines through the connection"
                              if found else
                              f"a new {check['shell']} session reads its lines without PSReadLine, "
                              f"which the connection needs")
            except ShellIntegrationError as exc:
                reason, joined = str(exc), "; "
            if reason is None:
                continue
            row = written[path]
            if self._read(path) == row["after"]:
                self._put(row, row["before"])
                gone.add(str(path))
                outcome = f"{path} was put back as it was"
            else:
                # Someone wrote the profile while its edition was started on it. Their bytes stand,
                # and the row stays in the receipt so that a removal still finds the block.
                outcome = (f"{path} changed meanwhile and still holds the block, "
                           f"which agent-bios shell remove takes out")
            failed.append({"shell": check["shell"], "why": "failed", "detail": reason + joined + outcome})
        if failed and self.receipt in written:
            receipt = written[self.receipt]
            earlier = self._record(receipt["before"])
            kept = {row["path"]: row for row in json.loads(receipt["after"])["profiles"] if row["path"] not in gone}
            if earlier not in (None, OFF):
                kept.update({row["path"]: row for row in earlier["profiles"] if row["path"] in gone})
            self._write(self.receipt, self._receipt_body(kept.values()) if kept else receipt["before"], receipt["mode"])
        return failed

    def status(self):
        try:
            result = self.plan("status")
            for name in ("changes", "checks", "unconnected"):
                result.pop(name, None)
            return result
        except (ShellIntegrationError, OSError) as exc:
            return {"enabled": False, "startup_path": "" if self.windows else str(self.startup),
                    "shell_path": None if self.windows else str(self.script), "startup_paths": [],
                    "needs_action": [str(exc)]}

    @staticmethod
    def _write(path, body, mode):
        if body is None:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(body)
                output.flush()
                os.fsync(output.fileno())
            os.chmod(name, mode)
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)

    def _put(self, row, body):
        """Write one planned state of a file; a removed file takes the empty folders made for it along."""
        self._write(row["path"], body, row["mode"])
        if body is None:
            for folder in reversed(row.get("prune", [])):
                with contextlib.suppress(OSError):
                    Path(folder).rmdir()

    def apply(self, action, dry_run=False):
        # One writer lock is shared with install/reset/migrate. Imports stay lazy so
        # status and help do not create state or require an installed instructions.
        import sys
        compose = str(Path(__file__).resolve().parent.parent / "compose")
        if compose not in sys.path:
            sys.path.insert(0, compose)
        from instructions_transaction import transaction_lock, guard_pending
        lock = contextlib.nullcontext() if dry_run else transaction_lock(self.state)
        with lock:
            guard_pending(self.state)
            plan = self.plan(action)
            changes, checks = plan.pop("changes"), plan.pop("checks", [])
            result = {**plan, "preview": dry_run, "action": action,
                      "changed_paths": [str(row["path"]) for row in changes]}
            if dry_run or not changes:
                return result
            for row in changes:
                if self._read(row["path"]) != row["before"]:
                    raise ShellIntegrationError(f"shell file changed during planning: {row['path']}")
            backups = self.state / "runtime/shell-backups"
            self._safe_ancestors(backups)
            backups.mkdir(parents=True, exist_ok=True, mode=0o700)
            backup = Path(tempfile.mkdtemp(prefix=f"{int(time.time())}-", dir=backups))
            metadata = []
            for index, row in enumerate(changes):
                saved = backup / str(index)
                if row["before"] is not None:
                    self._write(saved, row["before"], 0o600)
                    if saved.read_bytes() != row["before"]:
                        raise ShellIntegrationError(f"shell backup did not verify: {saved}")
                metadata.append({"path": str(row["path"]), "existed": row["before"] is not None,
                                 "file": str(index), "mode": row["mode"]})
            self._write(backup / "paths.json", (json.dumps(metadata) + "\n").encode(), 0o600)
            completed = []
            try:
                for row in changes:
                    if self._read(row["path"]) != row["before"]:
                        raise ShellIntegrationError(f"shell file changed during apply: {row['path']}")
                    completed.append(row)
                    self._put(row, row["after"])
                for row in changes:
                    if self._read(row["path"]) != row["after"]:
                        raise ShellIntegrationError(f"shell change did not verify: {row['path']}")
                failed = self._settle_powershell(changes, checks) if checks else []
            except BaseException:
                # Roll back only our exact writes; retain concurrent user edits and
                # the durable originals for recovery rather than overwriting them.
                for row in reversed(completed):
                    with contextlib.suppress(OSError, ShellIntegrationError):
                        if self._read(row["path"]) == row["after"]:
                            self._put(row, row["before"])
                raise ShellIntegrationError(f"shell connection apply interrupted; originals saved at {backup}")
            return {**result, **self.status(), "backup_root": str(backup),
                    "unconnected": [*result["unconnected"], *failed],
                    "changed_paths": [str(row["path"]) for row in changes
                                      if not failed or self._read(row["path"]) != row["before"]]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "restore", "remove"), nargs="?", default="status")
    parser.add_argument("--dry-run", action="store_true", help="preview without editing shell files")
    args = parser.parse_args(argv)
    manager = ShellIntegration()
    try:
        result = manager.status() if args.action == "status" else manager.apply(args.action, args.dry_run)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        # A restore that left no connection, as where no edition's policy runs scripts, is a failure.
        unmade = args.action == "restore" and not args.dry_run and not result.get("enabled")
        return 1 if result.get("needs_action") or unmade else 0
    except (ShellIntegrationError, OSError, RuntimeError) as exc:
        print(f"shell connection: {exc}", file=__import__("sys").stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
