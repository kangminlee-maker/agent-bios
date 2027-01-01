#!/usr/bin/env python3
"""Explicit app discovery and per-task instructions context delivery.

The Codex app pulls through a registered skill; Claude Desktop pulls through a
generated `.mcpb` bundle whose server calls the session operations here.
"""
from __future__ import annotations
try:
    from host_platform import cli_argv, create_junction, python_argv, redirected, rename_folder, runtime_environment
except ImportError:
    from .host_platform import cli_argv, create_junction, python_argv, redirected, rename_folder, runtime_environment

import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import stat
import sys
import tempfile
import tomllib
import unicodedata
from typing import Any
import zipfile

try:
    from instructions_session import (APP_DEFAULTS_BLOCK_CLOSE, APP_DEFAULTS_BLOCK_OPEN, APP_DEFAULTS_RECORD,
                                      APP_DEFAULTS_TEXT, SessionError, tier_file)
    from instructions_store import InstructionsStore, InstructionsStoreError
    from instructions_transaction import (environment_value, require_absolute, TransactionError, confirmed_release, guard_pending,
                                    reject_symlink_ancestors, transaction_lock)
except ImportError:
    from .instructions_session import (APP_DEFAULTS_BLOCK_CLOSE, APP_DEFAULTS_BLOCK_OPEN, APP_DEFAULTS_RECORD,
                                      APP_DEFAULTS_TEXT, SessionError, tier_file)
    from .instructions_store import InstructionsStore, InstructionsStoreError
    from .instructions_transaction import (environment_value, require_absolute, TransactionError, confirmed_release, guard_pending,
                                     reject_symlink_ancestors, transaction_lock)


SCHEMA_VERSION = 1
BRIDGE_MEMBERS = ("SKILL.md", "agents/openai.yaml", "scripts/bridge.py",
                  "scripts/instructions_transaction.py", "scripts/host_platform.py", "bridge.json")
PREVIOUS_BRIDGE_MEMBERS = tuple(x for x in BRIDGE_MEMBERS if x != "scripts/host_platform.py")
LEGACY_BRIDGE_MEMBERS = ("SKILL.md", "agents/openai.yaml", "scripts/bridge.py",
                         "scripts/corpus_transaction.py", "bridge.json")
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}\Z")
# Desktop sends no conversation identity with a tool call (2.9939.4 and 2.16120.0,
# design/app-session-reach/2026-09-30T0645--20084c8--desktop-mcpb-qualification.md),
# so AppSessions mints one; the prefix keeps it apart from Codex task ids.
DESKTOP_SESSION_ID = re.compile(r"desktop-[a-f0-9]{32}\Z")
END_MARKER = re.compile(r"agent-bios end [a-f0-9]{12}\Z")
# Receipt host -> the snapshot host whose items it receives.
APP_HOSTS = {"codex": "codex", "claude-desktop": "claude"}
# The smallest inline boundary Desktop has shown (2.9939.4). 2.16120.0 inlined
# more, so crossing it is disclosed, never refused.
DESKTOP_INLINE_FLOOR = 49_152
DESKTOP_BUNDLE_MEMBERS = ("manifest.json", "server/desktop.json", "server/host_platform.py",
                          "server/instructions_transaction.py", "server/server.py")
# The hosts whose app default files this release renders.
APP_DEFAULT_HOSTS = ("claude", "codex")
# The line above each role app defaults adds to a person's Codex settings file.
CODEX_ROLE_COMMENT = ("# agent-bios app defaults. To remove these roles, run: "
                      "agent-bios app defaults off --host codex")
# The person's own instruction file in the Codex home, the file Codex reads instead of it
# where one is there, and the lines around the product's block in the first.
CODEX_INSTRUCTIONS = "AGENTS.md"
CODEX_OVERRIDE = "AGENTS.override.md"
CODEX_BLOCK_OPEN, CODEX_BLOCK_CLOSE = APP_DEFAULTS_BLOCK_OPEN, APP_DEFAULTS_BLOCK_CLOSE


class AppError(RuntimeError):
    pass


class CodexHomeAbsent(AppError):
    pass


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _read_json(path: Path) -> dict[str, Any]:
    reject_symlink_ancestors(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AppError(f"unreadable app state: {path}") from exc
    if not isinstance(value, dict):
        raise AppError(f"invalid app state: {path}")
    return value


def _write_json(path: Path, value: dict[str, Any]) -> None:
    _write_bytes(path, _json_bytes(value))


def _write_bytes(path: Path, data: bytes, mode: int | None = None, last_check: Any = None) -> None:
    """Put `data` at `path` as one replacement. `last_check` runs when the new file is complete,
    as the last step before it takes the place of `path`; where it raises, `path` stays."""
    reject_symlink_ancestors(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if mode is not None:
            os.chmod(temporary, mode)
        if last_check:
            last_check()
        os.replace(temporary, path)
    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)


def _tree_digest(members: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for relative, data in sorted(members.items()):
        digest.update(relative.encode("utf-8") + b"\0" + data + b"\0")
    return digest.hexdigest()


def _roots(environ: dict[str, str] | None) -> tuple[dict[str, str], Path, Path, Path]:
    env = dict(os.environ if environ is None else environ)
    require_absolute(env)
    home = Path(env.get("HOME", str(Path.home()))).expanduser().absolute()
    state = Path(env.get("AGENT_BIOS_STATE_DIR", str(home / ".local/share/agent-bios"))).expanduser().absolute()
    user = Path(environment_value(env, "AGENT_BIOS_INSTRUCTIONS_DIR", "AGENT_BIOS_CORPUS_DIR", str(home / ".config/agent-bios/corpus"))).expanduser().absolute()
    return env, home, state, user


class AppBridge:
    """Own one explicit-only skill symlink; retain immutable private generations."""

    def __init__(self, repo: Path, environ: dict[str, str] | None = None):
        self.repo = Path(repo).absolute()
        self.env, self.home, self.state_root, self.user_root = _roots(environ)
        self.target = self.home / ".agents/skills/agent-bios"
        self.generations = self.state_root / "runtime/app-bridges"

    def _base_config(self) -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, "home": str(self.home),
                "state_root": str(self.state_root), "user_root": str(self.user_root),
                "discovery_path": str(self.target)}

    def _config(self) -> dict[str, Any]:
        config = self._base_config()
        if "AGENT_LAUNCH_VENV" in self.env:
            value = self.env["AGENT_LAUNCH_VENV"]
            config["launch_venv"] = str(Path(value).expanduser().absolute()) if value else ""
        else:
            current = self._owned_target()
            if current is not None:
                saved = _read_json(current / "bridge.json")
                if "launch_venv" in saved:
                    config["launch_venv"] = saved["launch_venv"]
                if "python_binding" in saved:
                    config["python_binding"] = saved["python_binding"]
        if "AGENT_BIOS_PYTHON" in self.env:
            # A registration made by a bound command (the standalone route) keeps that
            # interpreter, so the bridge's install.sh children run under it; unbound
            # registrations carry nothing and keep resolving python3 as before.
            value = self.env["AGENT_BIOS_PYTHON"]
            if value:
                if not Path(value).is_absolute():
                    raise AppError("AGENT_BIOS_PYTHON must be an absolute interpreter path")
                config["python"] = value
        else:
            current = self._owned_target()
            saved = _read_json(current / "bridge.json") if current is not None else {}
            if isinstance(saved.get("python"), str):
                config["python"] = saved["python"]
        binding = runtime_environment(self.env)
        if binding:
            config["python_binding"] = binding
        return config

    def _source_members(self) -> dict[str, bytes]:
        reject_symlink_ancestors(self.state_root)
        guard_pending(self.state_root)
        release = confirmed_release(self.state_root)
        source = release / "compose/app_bridge"
        members = {}
        canonical = (release / "compose/instructions_transaction.py").is_file()
        inventory = BRIDGE_MEMBERS if canonical else LEGACY_BRIDGE_MEMBERS
        for name in inventory:
            if name == "bridge.json":
                members[name] = _json_bytes(self._config())
                continue
            path = release / "compose" / Path(name).name if name in {
                "scripts/instructions_transaction.py", "scripts/corpus_transaction.py", "scripts/host_platform.py"
            } else source / name
            reject_symlink_ancestors(path)
            if not path.is_file():
                raise AppError(f"installed release has no app bridge member: {path}")
            members[name] = path.read_bytes()
            if os.name == "nt" and name == "SKILL.md":
                interpreter = sys.executable.replace("'", "''")
                command = python_argv(Path('$BRIDGE'))
                prefix = '& ' + ' '.join(('"$BRIDGE"' if word == '$BRIDGE' else "'" + word.replace("'", "''") + "'") for word in command)
                text = members[name].decode("utf-8").replace('python3 "$BRIDGE"', prefix)
                text += "\nOn Windows use PowerShell and the bundled interpreter shown above. Set $BRIDGE to the absolute scripts/bridge.py path beside this skill. Follow returned command argument arrays for setup; do not translate them into Bash commands.\n"
                members[name] = text.encode("utf-8")
        return members

    def _owned_target(self) -> Path | None:
        reject_symlink_ancestors(self.target.parent)
        if not os.path.lexists(self.target):
            return None
        if not (self.target.is_symlink() or (os.name == "nt" and self.target.is_junction())):
            raise AppError(f"preserving unowned app skill: {self.target}")
        raw = self.target.resolve() if os.name == "nt" else Path(os.readlink(self.target))
        reject_symlink_ancestors(self.generations)
        same_parent = raw.parent.resolve() == self.generations.resolve() if os.name == "nt" else raw.parent == self.generations
        if not raw.is_absolute() or not same_parent or not re.fullmatch(r"[a-f0-9]{64}", raw.name):
            raise AppError(f"preserving unowned app skill link: {self.target}")
        if os.name == "nt":
            # Keep the saved root spelling: canonicalizing the record itself would
            # invalidate its exact ownership/context checks. Only compare locations.
            raw = self.generations / raw.name
        reject_symlink_ancestors(raw)
        if not raw.is_dir():
            raise AppError(f"owned app skill generation is unavailable: {raw}")
        paths = list(raw.rglob("*"))
        if any(path.is_symlink() for path in paths):
            raise AppError(f"preserving redirected app skill generation: {raw}")
        files = {path.relative_to(raw).as_posix(): path.read_bytes() for path in paths if path.is_file()}
        if set(files) not in (set(BRIDGE_MEMBERS), set(PREVIOUS_BRIDGE_MEMBERS), set(LEGACY_BRIDGE_MEMBERS)) or _tree_digest(files) != raw.name:
            raise AppError(f"preserving changed app skill generation: {raw}")
        config = _read_json(raw / "bridge.json")
        base = self._base_config()
        if (any(config.get(key) != value for key, value in base.items())
                or set(config) - set(base) - {"launch_venv", "python_binding", "python"}
                or ("python" in config and (not isinstance(config["python"], str)
                    or not Path(config["python"]).is_absolute()))
                or ("launch_venv" in config and (not isinstance(config["launch_venv"], str)
                    or (config["launch_venv"] and not Path(config["launch_venv"]).is_absolute())))):
            raise AppError(f"app skill belongs to different private root settings: {self.target}")
        return raw

    def status(self) -> dict[str, Any]:
        try:
            target = self._owned_target()
            return {"registered": target is not None, "discovery_path": str(self.target),
                    "generation": str(target) if target else None, "implicit_invocation": False,
                    "native_discovery": "unverified", "session_activation": "explicit-use-only"}
        except (AppError, OSError, TransactionError) as exc:
            return {"registered": False, "discovery_path": str(self.target), "needs_action": [str(exc)],
                    "native_discovery": "unverified", "session_activation": "explicit-use-only"}

    def has_owned_registration(self) -> bool:
        """Identify our link namespace without opening unrelated skill contents."""
        try:
            reject_symlink_ancestors(self.target.parent)
            if not (self.target.is_symlink() or (os.name == "nt" and self.target.is_junction())):
                return False
            target = self.target.resolve() if os.name == "nt" else Path(os.readlink(self.target))
            reject_symlink_ancestors(self.generations)
            same_parent = target.parent.resolve() == self.generations.resolve() if os.name == "nt" else target.parent == self.generations
            return target.is_absolute() and same_parent
        except (OSError, TransactionError):
            return False

    def managed_status(self) -> dict[str, Any]:
        """Lifecycle view: foreign native paths are outside this installer."""
        if not self.has_owned_registration():
            return {"registered": False, "managed": False, "discovery_path": str(self.target)}
        return {**self.status(), "managed": True}

    def register(self, dry_run: bool = False) -> dict[str, Any]:
        reject_symlink_ancestors(self.state_root)
        if dry_run:
            before = self._owned_target()
            members = self._source_members()
            generation = self.generations / _tree_digest(members)
            return {"registered": before is not None, "dry_run": True, "changed": before != generation,
                    "discovery_path": str(self.target), "generation": str(generation),
                    "implicit_invocation": False, "native_discovery": "unverified",
                    "session_activation": "explicit-use-only"}
        with transaction_lock(self.state_root):
            before = self._owned_target()
            members = self._source_members()
            generation = self.generations / _tree_digest(members)
            result = {"registered": True, "dry_run": False, "changed": before != generation,
                      "discovery_path": str(self.target), "generation": str(generation),
                      "implicit_invocation": False, "native_discovery": "unverified",
                      "session_activation": "explicit-use-only"}
            reject_symlink_ancestors(generation)
            if generation.exists():
                paths = list(generation.rglob("*"))
                actual = {path.relative_to(generation).as_posix(): path.read_bytes()
                          for path in paths if path.is_file() and not path.is_symlink()}
                if any(path.is_symlink() for path in paths) or actual != members:
                    raise AppError(f"app bridge generation collision: {generation}")
            else:
                self.generations.mkdir(parents=True, exist_ok=True, mode=0o700)
                temporary = Path(tempfile.mkdtemp(prefix=".bridge-", dir=self.generations))
                try:
                    for relative, data in members.items():
                        path = temporary / relative
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
                        path.chmod(0o600)
                    rename_folder(temporary, generation, replace=True)
                finally:
                    if temporary.exists():
                        shutil.rmtree(temporary)
            self.target.parent.mkdir(parents=True, exist_ok=True)
            if self._owned_target() != before:
                raise AppError("app skill changed while preparing registration")
            descriptor, temporary = tempfile.mkstemp(prefix=".agent-bios-link-", dir=self.target.parent)
            os.close(descriptor)
            os.unlink(temporary)
            try:
                if os.name == "nt":
                    create_junction(Path(temporary), generation)
                    if before is not None:
                        self.target.rmdir()
                else:
                    os.symlink(str(generation), temporary)
                os.replace(temporary, self.target)
            finally:
                if os.path.lexists(temporary):
                    os.rmdir(temporary) if os.name == "nt" and Path(temporary).is_junction() else os.unlink(temporary)
            return result

    def unregister(self, dry_run: bool = False) -> dict[str, Any]:
        reject_symlink_ancestors(self.state_root)
        if dry_run or not os.path.lexists(self.target):
            before = self._owned_target()
            return {"registered": before is not None, "dry_run": dry_run, "changed": before is not None,
                    "discovery_path": str(self.target), "retained_private_generations": True}
        with transaction_lock(self.state_root):
            before = self._owned_target()
            if before is not None:
                self.target.rmdir() if os.name == "nt" else self.target.unlink()
            return {"registered": False, "dry_run": False, "changed": before is not None,
                    "discovery_path": str(self.target), "retained_private_generations": True}

    def refresh_registration(self) -> dict[str, Any]:
        """Refresh an existing owned registration; installation never opts in."""
        status = self.managed_status()
        if not status["registered"]:
            return status
        try:
            return {**self.register(), "managed": True}
        except (AppError, OSError, TransactionError) as exc:
            return {**self.managed_status(), "needs_action": [str(exc)]}


class AppSessions:
    """Record returned context, separately from native launch pins and host proof."""

    def __init__(self, repo: Path, environ: dict[str, str] | None = None, host: str = "codex"):
        if host not in APP_HOSTS:
            raise AppError(f"unsupported app host: {host}")
        self.repo = Path(repo).absolute()
        self.host = host
        self.env, self.home, self.state_root, self.user_root = _roots(environ)

    @property
    def desktop(self) -> bool:
        return self.host == "claude-desktop"

    def _session(self, session: str | None, *, mint: bool = False) -> str:
        if self.desktop:
            if session is None and mint:
                return "desktop-" + secrets.token_hex(16)
            if not isinstance(session, str) or not DESKTOP_SESSION_ID.fullmatch(session):
                raise AppError("Desktop session requires the session_id that preview or use returned in this conversation")
            return session
        value = session if session is not None else self.env.get("CODEX_THREAD_ID")
        if not isinstance(value, str) or not SESSION_ID.fullmatch(value):
            raise AppError("app session requires CODEX_THREAD_ID or --session with a valid task id")
        return value

    def _cwd(self, cwd: Path | None) -> Path:
        if not self.desktop:
            return Path(cwd or Path.cwd()).absolute()
        if cwd is not None:
            raise AppError("Desktop delivery has no project scope; it does not take a working directory")
        # Desktop names no project: the filesystem root lies inside no imported project scope.
        return Path(os.path.abspath(os.sep))

    def _path(self, session: str) -> Path:
        return self.state_root / "sessions/app-context" / f"{session}.json"

    def _read(self, session: str) -> dict[str, Any]:
        path = self._path(session)
        reject_symlink_ancestors(path)
        if not path.exists():
            return {"schema_version": SCHEMA_VERSION, "host": self.host, "session_id": session,
                    "enabled": False, "deliveries": []}
        record = _read_json(path)
        if (record.get("schema_version") != SCHEMA_VERSION or record.get("host") != self.host
                or record.get("session_id") != session or not isinstance(record.get("enabled"), bool)
                or not isinstance(record.get("deliveries"), list)):
            raise AppError(f"invalid app session receipt: {path}")
        for delivery in record["deliveries"]:
            if (not isinstance(delivery, dict) or delivery.get("delivery") != "returned-as-context"
                    or not isinstance(delivery.get("content_ref"), str)
                    or not re.fullmatch(r"[a-f0-9]{64}", delivery["content_ref"])
                    or ("end_marker" in delivery and not (isinstance(delivery["end_marker"], str)
                                                          and END_MARKER.fullmatch(delivery["end_marker"])))
                    or ("confirmed_at" in delivery and not isinstance(delivery["confirmed_at"], str))):
                raise AppError(f"invalid app session delivery: {path}")
        return record

    @staticmethod
    def _view(record: dict[str, Any]) -> dict[str, Any]:
        delivered = bool(record["deliveries"])
        view = {**record, "ever_delivered": delivered,
                "active_content_ref": record["deliveries"][-1]["content_ref"] if delivered and record["enabled"] else None,
                "native_activation": False, "host_loading": "unverified",
                "context_retracted": False,
                "clean_exclusion_requires_new_session": delivered and not record["enabled"]}
        if record["host"] == "claude-desktop":
            # A marker reported back proves the end was read, never inline delivery.
            view["latest_end_confirmed"] = bool(delivered and record["deliveries"][-1].get("confirmed_at"))
            view["project_scope"] = "none"
        return view

    def status(self, session: str | None = None, *, end_marker_seen: str | None = None) -> dict[str, Any]:
        session = self._session(session)
        if end_marker_seen is None:
            return self._view(self._read(session))
        reject_symlink_ancestors(self.state_root)
        with transaction_lock(self.state_root):
            record = self._read(session)
            latest = record["deliveries"][-1] if record["deliveries"] else None
            if latest is None or latest.get("end_marker") != end_marker_seen.strip():
                raise AppError("that end marker is not the latest delivery's in this session; read the delivered text to its last line")
            latest.setdefault("confirmed_at", datetime.now(timezone.utc).isoformat())
            _write_json(self._path(session), record)
            return {**self._view(record), "message": "The end of the latest delivery was read. This does not show whether the host kept it inline or saved it to a file."}

    def off(self, session: str | None = None) -> dict[str, Any]:
        session = self._session(session)
        reject_symlink_ancestors(self.state_root)
        with transaction_lock(self.state_root):
            record = self._read(session)
            record["enabled"] = False
            _write_json(self._path(session), record)
            result = self._view(record)
            result["message"] = (
                "Instructions delivery is off. Previously returned text remains in conversation context; "
                "start a new session for clean exclusion."
                if record["deliveries"] else "Instructions delivery is off; this bridge has returned no instructions text to this session."
            )
            return result

    def _snapshot(self, *, selection: list[str] | None, selection_mode: str | None,
                  cwd: Path | None, dry_run: bool) -> dict[str, Any]:
        reject_symlink_ancestors(self.state_root)
        guard_pending(self.state_root)
        release = confirmed_release(self.state_root)
        store = InstructionsStore(release, self.state_root, self.user_root)
        if selection is not None and selection_mode is None:
            selection_mode = "selected"
        return store.snapshot(host=APP_HOSTS[self.host], selection=selection, selection_mode=selection_mode,
                              cwd=self._cwd(cwd), dry_run=dry_run, native=False)

    def _runtime_commands(self) -> dict[str, Any]:
        release = confirmed_release(self.state_root)
        bridge = AppBridge(self.repo, self.env)
        result = {"package_root": str(release),
                  "learn_argv": cli_argv(release, "learn"),
                  "environment": {"AGENT_BIOS_PACKAGE_ROOT": str(release),
                                  "AGENT_BIOS_STATE_DIR": str(self.state_root),
                                  "AGENT_BIOS_INSTRUCTIONS_DIR": str(self.user_root),
                                  "AGENT_BIOS_CORPUS_DIR": str(self.user_root),
                                  "AGENT_BIOS_PRIVATE_CORPUS": "1",
                                  "AGENT_BIOS_PRIVATE_INSTRUCTIONS": "1", "AGENT_BIOS_LEGACY_INSTALL": "0"}}
        result["environment"].update(runtime_environment())
        registered = bridge.managed_status().get("registered")
        if "AGENT_LAUNCH_VENV" in self.env or "AGENT_BIOS_PYTHON" in self.env or registered:
            config = bridge._config()
            if "launch_venv" in config:
                result["environment"]["AGENT_LAUNCH_VENV"] = config["launch_venv"]
            if "python" in config:
                result["environment"]["AGENT_BIOS_PYTHON"] = config["python"]
        if registered:
            result["bridge_learn_argv"] = python_argv(bridge.target / "scripts/bridge.py", "learn")
        return result

    def _desktop_size(self, text: str) -> dict[str, Any]:
        size = len(text.encode("utf-8"))
        return {"instruction_bytes": size, "project_scope": "none",
                "host_may_save_to_file": size > DESKTOP_INLINE_FLOOR}

    def preview(self, session: str | None = None, *, selection: list[str] | None = None,
                selection_mode: str | None = None, cwd: Path | None = None) -> dict[str, Any]:
        session = self._session(session, mint=True)
        if selection_mode == "none":
            return {"session_id": session, "selection_mode": "none", "content_ref": None,
                    "instruction_characters": 0, "delivery": "preview-only", "native_activation": False}
        snapshot = self._snapshot(selection=selection, selection_mode=selection_mode, cwd=cwd, dry_run=True)
        result = {"session_id": session, "content_ref": snapshot["content_ref"], "revision": snapshot["revision"],
                  "instruction_characters": len(snapshot["instruction_text"]),
                  "unavailable": snapshot.get("unavailable", []), "selection": selection,
                  "selection_mode": snapshot.get("selection_mode", selection_mode),
                  "delivery": "preview-only", "native_activation": False}
        if self.desktop:
            result.update(self._desktop_size(snapshot["instruction_text"]))
        return result

    def use(self, session: str | None = None, *, selection: list[str] | None = None,
            selection_mode: str | None = None, cwd: Path | None = None,
            expected_content_ref: str | None = None) -> dict[str, Any]:
        session = self._session(session, mint=True)
        if selection_mode == "none":
            return self.off(session)
        reject_symlink_ancestors(self.state_root)
        with transaction_lock(self.state_root):
            record = self._read(session)
            snapshot = self._snapshot(selection=selection, selection_mode=selection_mode, cwd=cwd, dry_run=False)
            if expected_content_ref is not None and snapshot["content_ref"] != expected_content_ref:
                raise AppError("instructions preview changed; preview again before using this session selection")
            if not snapshot["instruction_text"].strip():
                return self.off(session)
            latest = record["deliveries"][-1] if record["deliveries"] else None
            # Desktop retries a failing call without telling the model, and a retry exists
            # exactly when the first result may not have arrived: return the same text and
            # receipt again rather than recording a second delivery.
            repeat = (self.desktop and record["enabled"] and latest is not None
                      and latest["content_ref"] == snapshot["content_ref"])
            runtime = None if self.desktop else self._runtime_commands()
            if not repeat:
                delivery = {"at": datetime.now(timezone.utc).isoformat(), "content_ref": snapshot["content_ref"],
                            "snapshot_path": snapshot["path"], "revision": snapshot["revision"],
                            "cwd": str(self._cwd(cwd)), "delivery": "returned-as-context",
                            "instruction_sha256": hashlib.sha256(snapshot["instruction_text"].encode("utf-8")).hexdigest()}
                if self.desktop:
                    delivery["end_marker"] = "agent-bios end " + secrets.token_hex(6)
                record["deliveries"].append(delivery)
                record["enabled"] = True
                _write_json(self._path(session), record)
                latest = delivery
            result = {**self._view(record), "delivery": "returned-as-context",
                      "content_ref": snapshot["content_ref"], "instruction_text": snapshot["instruction_text"],
                      "unavailable": snapshot.get("unavailable", []),
                      "message": "Returned the selected immutable instructions as task context. This receipt is not proof of model reading or native startup activation."}
            if self.desktop:
                result.update(self._desktop_size(snapshot["instruction_text"]))
                result.update({"repeat": repeat, "end_marker": latest["end_marker"]})
            else:
                result["runtime"] = runtime
            return result


def _zip_bytes(members: dict[str, bytes]) -> bytes:
    """Byte-stable archive: fixed order, times and modes, so equal members give equal files."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, members[name])
    return buffer.getvalue()


class DesktopBundle:
    """Write one content-addressed Claude Desktop bundle; installing it is the user's step.

    Desktop resolves a bare `python3` through the user's login-shell PATH, which on
    stock macOS reaches 3.9, so the manifest names the interpreter running agent-bios.
    Nothing here writes into Desktop's own directories.
    """

    def __init__(self, repo: Path, environ: dict[str, str] | None = None):
        self.repo = Path(repo).absolute()
        self.env, self.home, self.state_root, self.user_root = _roots(environ)
        self.bundles = self.state_root / "runtime/desktop-bundles"

    def _interpreter(self, binding: dict[str, str]) -> str:
        if binding:
            return binding["AGENT_BIOS_PYTHON_EXECUTABLE"]
        if sys.version_info < (3, 12):
            raise AppError(f"the Desktop bundle needs Python 3.12 or newer; this is {sys.version.split()[0]} at {sys.executable}")
        if not sys.executable or not Path(sys.executable).is_absolute():
            raise AppError("cannot name an absolute Python interpreter for the Desktop bundle")
        return sys.executable

    @staticmethod
    def _tools(server: Path) -> list[dict[str, str]]:
        spec = importlib.util.spec_from_file_location("agent_bios_desktop_server", server)
        if spec is None or spec.loader is None:
            raise AppError(f"cannot read the Desktop server tools: {server}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return [{"name": tool["name"], "description": tool["description"]} for tool in module.TOOLS]

    def _members(self) -> tuple[dict[str, bytes], str]:
        reject_symlink_ancestors(self.state_root)
        guard_pending(self.state_root)
        release = confirmed_release(self.state_root)
        binding = runtime_environment(self.env)
        interpreter = self._interpreter(binding)
        sources = {"server/server.py": release / "compose/app_desktop/server.py",
                   "server/instructions_transaction.py": release / "compose/instructions_transaction.py",
                   "server/host_platform.py": release / "compose/host_platform.py"}
        members: dict[str, bytes] = {}
        for name, source in sources.items():
            reject_symlink_ancestors(source)
            if not source.is_file():
                raise AppError(f"installed release has no Desktop bundle member: {source}")
            members[name] = source.read_bytes()
        config: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "home": str(self.home),
                                  "state_root": str(self.state_root), "user_root": str(self.user_root)}
        if binding:
            config["python_binding"] = binding
        members["server/desktop.json"] = _json_bytes(config)
        version = _read_json(release / "package.json").get("version")
        if not isinstance(version, str):
            raise AppError("installed release has no package version")
        manifest = {
            "manifest_version": "0.3", "name": "agent-bios", "display_name": "agent-bios", "version": version,
            "description": "Pull your selected agent-bios work environment into a conversation when you ask for it.",
            "author": {"name": "agent-bios"},
            "server": {"type": "python", "entry_point": "server/server.py",
                       "mcp_config": {"command": interpreter, "args": ["-I", "${__dirname}/server/server.py"]}},
            "tools": self._tools(release / "compose/app_desktop/server.py"),
            "compatibility": {"platforms": ["darwin"]},
        }
        members["manifest.json"] = _json_bytes(manifest)
        if set(members) != set(DESKTOP_BUNDLE_MEMBERS):
            raise AppError("Desktop bundle member inventory changed")
        return members, interpreter

    def build(self, dry_run: bool = False) -> dict[str, Any]:
        members, interpreter = self._members()
        path = self.bundles / _tree_digest(members) / "agent-bios.mcpb"
        result = {"path": str(path), "dry_run": dry_run, "interpreter": interpreter,
                  "desktop_installation": "unverified",
                  "next_step": "Open this file with Claude Desktop and confirm its installation dialog; "
                               "agent-bios does not write into Desktop."}
        reject_symlink_ancestors(path)
        if dry_run:
            return {**result, "changed": not path.exists()}
        with transaction_lock(self.state_root):
            if path.exists():
                with zipfile.ZipFile(path) as archive:
                    if {name: archive.read(name) for name in archive.namelist()} != members:
                        raise AppError(f"Desktop bundle collision: {path}")
                return {**result, "changed": False}
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            descriptor, temporary = tempfile.mkstemp(prefix=".agent-bios-", suffix=".mcpb", dir=path.parent)
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(_zip_bytes(members))
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, path)
            finally:
                if os.path.lexists(temporary):
                    os.unlink(temporary)
            return {**result, "changed": True}


def _launcher_module(release: Path):
    """The confirmed release's launcher, loaded for its preset resolution and tier definitions."""
    path = release / "launch/agent-launch.py"
    reject_symlink_ancestors(path)
    spec = importlib.util.spec_from_file_location("agent_bios_app_launcher", path)
    if not path.is_file() or spec is None or spec.loader is None:
        raise AppError(f"installed release has no launcher: {path}")
    module = importlib.util.module_from_spec(spec)
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    # Its dataclasses look their module up by name while it loads.
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _person_bytes(path: Path) -> bytes | None:
    """A file of the person's as it is, or None where there is none."""
    reject_symlink_ancestors(path)
    if not os.path.lexists(path):
        return None
    if not path.is_file():
        raise AppError(f"{path}: not a regular file; put a regular file there, then run again")
    return path.read_bytes()


def _settings_text(data: bytes | None, path: Path) -> tuple[str, dict[str, Any]]:
    """The file's text and what it parses to. Neither error nor cause quotes the file."""
    try:
        text = (data or b"").decode("utf-8")
        return text, tomllib.loads(text.removeprefix("\ufeff"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise AppError(f"{path}: does not parse as TOML; correct it, then run again") from None


def _same_settings(expected: dict[str, Any], text: str) -> bool:
    """Whether `text` parses to `expected`; an empty `agents` table and none are the same."""
    def canonical(data: dict[str, Any]) -> str:
        return json.dumps({key: value for key, value in data.items() if key != "agents" or value},
                          sort_keys=True, default=repr)
    try:
        return canonical(tomllib.loads(text.removeprefix("\ufeff"))) == canonical(expected)
    except tomllib.TOMLDecodeError:
        return False


def _role_lines(name: str, description: str, config_file: str, eol: str) -> str:
    def string(value: str) -> str:
        return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")
    return eol.join([CODEX_ROLE_COMMENT, f"[agents.{name}]", f"description = {string(description)}",
                     f"config_file = {string(config_file)}"]) + eol


def _line_end(text: str) -> str:
    first = text.find("\n")
    return "\r\n" if first > 0 and text[first - 1] == "\r" else "\n"


def _run(text: str, lines: str) -> tuple[int, int] | None:
    """Where `lines` first stand in `text` as one run that begins a line, or None."""
    start = text.find(lines)
    while start >= 0:
        if start == 0 or text[start - 1] in "\n\ufeff":
            return start, start + len(lines)
        start = text.find(lines, start + 1)
    return None


def _role_span(text: str, lines: str) -> tuple[int, int] | None:
    """Where `lines` stand in `text` as one run with nothing added to its table, or None."""
    found = _run(text, lines)
    if found is None:
        return None
    following = next((line.strip() for line in text[found[1]:].split("\n")
                      if line.strip() and not line.strip().startswith("#")), "[")
    return found if following.startswith("[") else None


def _recorded_table(entry: dict[str, str]) -> Any:
    """The table the recorded lines of one role make."""
    return (tomllib.loads(entry["lines"]).get("agents") or {}).get(entry["name"])


def _role_states(text: str, parsed: dict[str, Any], entries: list[dict[str, str]]) -> dict[str, Any]:
    """Each recorded role as the file holds it: the span of its lines, "edited" or "gone". A role
    whose table holds more than its recorded lines give it, a table below it included, is edited."""
    agents = parsed.get("agents")

    def state(entry: dict[str, str]) -> Any:
        if not isinstance(agents, dict) or entry["name"] not in agents:
            return "gone"
        span = _role_span(text, entry["lines"])
        return span if span and agents[entry["name"]] == _recorded_table(entry) else "edited"

    return {entry["name"]: state(entry) for entry in entries}


def _with_roles(data: bytes | None, path: Path, held: dict[str, Any] | None,
                roles: dict[str, tuple[str, str]]) -> tuple[bytes, dict[str, Any]]:
    """The settings file with `roles` ({name: (description, config file)}), and the record of
    the lines that are the product's. `held` is the record of lines already in this file: a run
    still as written is rewritten in place, and a missing one is added at the end."""
    text, parsed = _settings_text(data, path)
    eol = _line_end(text)
    states = _role_states(text, parsed, held["entries"]) if held else {}
    agents = parsed.get("agents") if isinstance(parsed.get("agents"), dict) else {}
    for name in roles:
        if states.get(name) == "edited":
            raise AppError(f"{path}: the lines of [agents.{name}] were changed since app defaults wrote them; "
                           "remove that role, then run again")
        if name in agents and not isinstance(states.get(name), tuple):
            raise AppError(f"{path}: it already has a role named {name}; rename or remove [agents.{name}] first")
    lines = {name: _role_lines(name, *role, eol) for name, role in roles.items()}
    standing = {name: span for name, span in states.items() if isinstance(span, tuple)}
    # A recorded role that is none of `roles` goes with its lines.
    retired = [name for name in standing if name not in roles]
    new = text
    for (start, stop), name in sorted(((span, name) for name, span in standing.items()), reverse=True):
        new = new[:start] + lines.get(name, "") + new[stop:]
    # The line end added before the recorded lines is the product's while one of them stands.
    added = held["added_line_end"] if standing else ""
    missing = [name for name in roles if name not in standing]
    if missing:
        if new.removeprefix("\ufeff") and not new.endswith("\n"):
            new, added = new + eol, eol
        new += "".join(lines[name] for name in missing)
    expected = {**parsed, "agents": {**{name: value for name, value in agents.items() if name not in retired}, **{
        name: {"description": description, "config_file": config_file}
        for name, (description, config_file) in roles.items()}}}
    if not _same_settings(expected, new):
        raise AppError(f"{path}: the three roles cannot be added at its end without changing other "
                       "settings; write `agents` as tables ([agents.name]), then run again")
    return new.encode("utf-8"), {
        "kind": "settings", "path": str(path), "added_line_end": added,
        "created": data is None or bool(held and held["created"]),
        "entries": [{"name": name, "lines": lines[name]} for name in roles]}


def _without_roles(data: bytes | None, path: Path,
                   held: dict[str, Any]) -> tuple[bytes | None, list[str], list[str]]:
    """The settings file without the recorded runs that are still as written: (its bytes, None
    for no file; the roles taken out; the roles that stay because their lines were changed, a
    role under another name that still names a recorded role file among them)."""
    if data is None:
        return None, [], []
    text, parsed = _settings_text(data, path)
    states = _role_states(text, parsed, held["entries"])
    spans = sorted(state for state in states.values() if isinstance(state, tuple))
    taken = [name for name, state in states.items() if isinstance(state, tuple)]
    recorded = [_recorded_table(entry) for entry in held["entries"]]
    files = {table.get("config_file") for table in recorded if isinstance(table, dict)} - {None}
    agents = parsed.get("agents") if isinstance(parsed.get("agents"), dict) else {}
    kept = [*(name for name, state in states.items() if state == "edited"),
            *(name for name, table in agents.items()
              if name not in states and isinstance(table, dict)
              and isinstance(table.get("config_file"), str) and table["config_file"] in files)]
    new, at = "", 0
    for start, stop in spans:
        new, at = new + text[at:start], stop
    new += text[at:]
    added = held["added_line_end"]
    if spans and added and new == text[:spans[0][0]] and new.endswith(added):
        new = new[:-len(added)]
    expected = parsed if not taken else {**parsed, "agents": {
        name: value for name, value in parsed["agents"].items() if name not in taken}}
    if not _same_settings(expected, new):
        raise AppError(f"{path}: removing the recorded lines would change other settings; "
                       "remove the roles by hand, then run again")
    if held["created"] and not new.strip():
        return None, taken, kept
    return new.encode("utf-8"), taken, kept


def _instructions_text(data: bytes | None, path: Path) -> str:
    try:
        return (data or b"").decode("utf-8")
    except UnicodeDecodeError:
        raise AppError(f"{path}: not UTF-8 text; save it as UTF-8, then run again") from None


def _block(text: str, eol: str) -> str:
    """The product's block around `text`, every line of it ended with `eol`."""
    body = text.replace("\r\n", "\n").rstrip("\n").split("\n")
    return eol.join([CODEX_BLOCK_OPEN, *body, CODEX_BLOCK_CLOSE]) + eol


def _holds_line(text: str, line: str) -> bool:
    return any(found.removeprefix("\ufeff").rstrip("\r") == line for found in text.split("\n"))


def _block_state(text: str, held: dict[str, Any]) -> tuple[int, int] | str:
    """The recorded block as the file holds it: the span of its lines, "edited" or "gone"."""
    found = _run(text, held["block"])
    if found:
        return found
    marked = _holds_line(text, CODEX_BLOCK_OPEN) or _holds_line(text, CODEX_BLOCK_CLOSE)
    return "edited" if marked else "gone"


def _with_block(data: bytes | None, path: Path, held: dict[str, Any] | None,
                text: str) -> tuple[bytes, dict[str, Any]]:
    """The instruction file with the product's block around `text`, and the record of that block.
    `held` is the record of a block in this file: one still as written is rewritten in place,
    and a missing one is added at the end."""
    body = _instructions_text(data, path)
    state = _block_state(body, held) if held else "gone"
    if state == "edited":
        raise AppError(f"{path}: the agent-bios block was changed since app defaults wrote it; "
                       "remove that block, then run again")
    stands = isinstance(state, tuple)
    start, stop = state if stands else (len(body), len(body))
    rest = body[:start] + body[stop:]
    if _holds_line(rest, CODEX_BLOCK_OPEN) or _holds_line(rest, CODEX_BLOCK_CLOSE):
        raise AppError(f"{path}: it holds a line of an agent-bios block that app defaults "
                       "did not record; remove that block, then run again")
    if stands:
        block = _block(text, "\r\n" if held["block"].endswith("\r\n") else "\n")
        new, added = body[:start] + block + body[stop:], held["added_line_end"]
    else:
        eol, added = _line_end(body), ""
        block = _block(text, eol)
        if body.removeprefix("\ufeff") and not body.endswith("\n"):
            body, added = body + eol, eol
        new = body + block
    return new.encode("utf-8"), {
        "kind": "instructions", "path": str(path), "added_line_end": added,
        "created": data is None or bool(held and held["created"]), "block": block}


def _without_block(data: bytes | None, path: Path,
                   held: dict[str, Any]) -> tuple[bytes | None, bool, bool]:
    """The instruction file without the recorded block where it is still as written: (its bytes,
    None for no file; whether the block was taken out; whether a changed one, or a second
    one, stays)."""
    if data is None:
        return None, False, False
    body = _instructions_text(data, path)
    state = _block_state(body, held)
    if not isinstance(state, tuple):
        return data, False, state == "edited"
    start, stop = state
    new = body[:start] + body[stop:]
    # A second block, or a line of one, is no part of the record: it stays, and is named.
    more = _holds_line(new, CODEX_BLOCK_OPEN) or _holds_line(new, CODEX_BLOCK_CLOSE)
    added = held["added_line_end"]
    if added and new == body[:start] and new.endswith(added):
        new = new[:-len(added)]
    if held["created"] and not new.strip():
        return None, True, False
    return new.encode("utf-8"), True, more


def _override_refusal(home: Path) -> str | None:
    if not os.path.lexists(home / CODEX_OVERRIDE):
        return None
    return (f"{home / CODEX_OVERRIDE}: Codex reads this file and leaves {CODEX_INSTRUCTIONS} unread; "
            "move its text into AGENTS.md and remove it, then run again")


def _settled(path: Path, rewrite: Any) -> tuple[bytes | None, Any]:
    """(the file's bytes, `rewrite` of them), from a read that a second read still agrees with."""
    for _ in range(2):
        before = _person_bytes(path)
        planned = rewrite(before)
        if _person_bytes(path) == before:
            return before, planned
    raise AppError(f"{path}: another program is changing this file; close it there, then run again")


def _replace_person(path: Path, before: bytes | None, after: bytes | None, new_mode: int = 0o600,
                    agreed: Any = None) -> None:
    """Put `after` where `before` was read, keeping the file's mode; None removes the file. The
    file is read once more as the last step before it is replaced or removed, so what another
    program saves while the new file is prepared stays. `agreed` runs once that last read agrees."""
    def still_as_read(last: bool = False) -> None:
        if _person_bytes(path) != before:
            raise AppError(f"{path}: another program is changing this file; close it there, then run again")
        if last and agreed:
            agreed()

    if after == before:
        return
    still_as_read()
    if after is None:
        still_as_read(True)
        path.unlink(missing_ok=True)
        return
    if not path.parent.is_dir():
        raise AppError(f"{path.parent}: there is no Codex home here")
    _write_bytes(path, after, new_mode if before is None else stat.S_IMODE(path.stat().st_mode),
                 lambda: still_as_read(True))


def _refuse_unwritable(folders: Any) -> None:
    """Refuse where a folder that is to lose or take a file takes no change."""
    for folder in sorted(set(folders)):
        if folder.is_dir() and not os.access(folder, os.W_OK | os.X_OK):
            raise AppError(f"{folder}: this folder takes no change; make it writable, then run again")


@contextlib.contextmanager
def _all_or_nothing(own: list[Path]):
    """Yields `_replace_person` for the person's files. Where the body raises, those replaced go
    back, and so do `own`, the product's files."""
    written = {path: path.read_bytes() if path.is_file() else None for path in own}
    replaced: list[tuple[Path, bytes | None, bytes | None, int]] = []

    def replace(path: Path, before: bytes | None, after: bytes | None, new_mode: int = 0o600) -> None:
        mode = new_mode if before is None else stat.S_IMODE(path.stat().st_mode)
        # Noted once the last read agrees, as the step before the replacement: a stop in the
        # middle of it is undone, and a file whose last read refused the call is another's.
        _replace_person(path, before, after, new_mode, lambda: replaced.append((path, before, after, mode)))

    try:
        yield replace
    except BaseException:
        try:
            for path, old, new, mode in replaced:
                if _person_bytes(path) == new:
                    _replace_person(path, new, old, mode)
        finally:
            for path, data in written.items():
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    _write_bytes(path, data)
        raise


class AppDefaults:
    """Own what gives sessions started without the launcher one preset's child tiers and the
    saved instructions selection: files of the product's and, for Codex, lines in the person's
    settings file and a block in their home instruction file. The record holds each host that is
    on; absent means off."""

    def __init__(self, repo: Path, environ: dict[str, str] | None = None):
        self.repo = Path(repo).absolute()
        self.env, self.home, self.state_root, self.user_root = _roots(environ)
        self.record = self.state_root / APP_DEFAULTS_RECORD

    def _release(self) -> Path:
        reject_symlink_ancestors(self.state_root)
        try:
            guard_pending(self.state_root)
            return confirmed_release(self.state_root)
        except TransactionError as exc:
            raise AppError(f"no confirmed release under {self.state_root}: {exc}") from exc

    def _claude_folder(self) -> Path:
        configured = self.env.get("CLAUDE_CONFIG_DIR", str(self.home / ".claude"))
        if not configured or not Path(configured).is_absolute():
            raise AppError(f"CLAUDE_CONFIG_DIR is not an absolute path: {configured!r}")
        return Path(os.path.normpath(unicodedata.normalize("NFC", configured)))

    def _plan(self, host: str, preset: str | None) -> tuple[Path, Any, str, dict[str, Any], Path]:
        """The release, its launcher, the preset's name, its plan for `host` and the launch
        settings file read; refused where the preset gives no child tiers."""
        release = self._release()
        launcher = _launcher_module(release)
        config_path = launcher.default_config_path(self.env, self.home)
        try:
            config = launcher.load_config(config_path)
            if host == "codex" and "codex" in config["hosts"]:
                # The templates a private launch reads: the release's own.
                config["hosts"]["codex"]["agent_templates"] = {
                    tier: str(release / "codex/agents" / f"{tier}.toml") for tier in launcher.SPAWNABLE_TIERS}
            name = preset if preset is not None else launcher.mode_default_preset(
                config["presets"], launcher.DEFAULT_PRESET_MODE)
            if name is None:
                raise AppError(f"{config_path}: no default preset; name one")
            plan = launcher.build_plan(config, host, name)
            if launcher.plan_projects_nothing(plan) or not plan["delegation"]:
                raise AppError(f"{config_path}: preset {name} defines no child tiers (delegation is off)")
        except launcher.LaunchError as exc:
            raise AppError(f"{config_path}: {exc}") from exc
        return release, launcher, name, plan, config_path

    def _selection(self, host: str, *, dry_run: bool, wanted_by: Path) -> tuple[str, str]:
        """(ContentRef, text) of the saved selection for `host`, as delivered to an app that
        names no project."""
        desktop = host == "claude"
        snapshot = AppSessions(self.repo, self.env, host="claude-desktop" if desktop else "codex")._snapshot(
            selection=None, selection_mode=None, cwd=None if desktop else Path(os.path.abspath(os.sep)),
            dry_run=dry_run)
        if not snapshot["instruction_text"].strip():
            raise AppError(f"the saved instructions selection is empty: there is no text for {wanted_by}")
        return snapshot["content_ref"], snapshot["instruction_text"]

    def _render(self, host: str, preset: str | None, folder: Path, *,
                dry_run: bool) -> tuple[str, str, dict[Path, bytes]]:
        """Claude's app default files under `folder`: (preset name, ContentRef, {path: bytes}).
        A dry run writes nothing; otherwise the snapshot whose files the text names is published."""
        _, launcher, name, plan, config_path = self._plan(host, preset)
        try:
            agents = json.loads(launcher.claude_agents(plan))
        except launcher.LaunchError as exc:
            raise AppError(f"{config_path}: {exc}") from exc
        text_path = folder / APP_DEFAULTS_TEXT
        content_ref, text = self._selection(host, dry_run=dry_run, wanted_by=text_path)
        spawn = f"Spawn child tiers as the agent types {', '.join(agents)}."
        items = {text_path: (text.rstrip("\n") + f"\n\n{spawn}\n").encode("utf-8")}
        for tier, definition in agents.items():
            items[folder / "agents" / f"{tier}.md"] = tier_file(tier, definition).encode("utf-8")
        return name, content_ref, items

    def _render_codex(self, preset: str | None, home: Path, *, dry_run: bool) -> tuple[
            str, str, dict[Path, bytes], dict[str, tuple[str, str]], str]:
        """What a launch of the preset gives Codex: (preset name, ContentRef, {role file: bytes},
        {role: (description, role file)}, the text of the block in `home`'s instruction file).
        The role files are the product's. What a child's file holds is decided here alone; the
        writer puts these bytes."""
        _, launcher, name, plan, config_path = self._plan("codex", preset)
        folder = self.state_root / "runtime/app-defaults/codex"
        content_ref, text = self._selection("codex", dry_run=dry_run, wanted_by=home / CODEX_INSTRUCTIONS)
        try:
            # The plan holds no selection text: a child reads it from the home instruction file.
            registrations = launcher.child_agent_registrations(plan)
        except launcher.LaunchError as exc:
            raise AppError(f"{config_path}: {exc}") from exc
        files = {folder / f"{tier}.toml": content.encode("utf-8") for tier, _, _, content in registrations}
        roles = {tier: (description, str(folder / f"{tier}.toml")) for tier, description, _, _ in registrations}
        spawn = f"Spawn child tiers as the agent roles {', '.join(roles)}."
        return name, content_ref, files, roles, text.rstrip("\n") + f"\n\n{spawn}"

    def _codex_settings(self) -> Path:
        """The settings file of the Codex home this environment names, which is never made."""
        # The home the installer reads Codex from: CODEX_HOME, else .codex under this environment's home.
        configured = self.env.get("CODEX_HOME", str(self.home / ".codex"))
        if not configured or not os.path.isabs(configured):
            raise AppError(f"CODEX_HOME is not an absolute path: {configured!r}")
        folder = Path(os.path.normpath(configured))
        if not folder.is_dir():
            raise CodexHomeAbsent(f"{folder}: there is no Codex home here; start Codex once, then run again")
        return folder / "config.toml"

    def _record(self) -> dict[str, Any] | None:
        reject_symlink_ancestors(self.record)
        if not os.path.lexists(self.record):
            return None
        value = _read_json(self.record)

        def absolute(path: Any) -> bool:
            return isinstance(path, str) and Path(path).is_absolute()

        def files(entry: Any) -> bool:
            return (isinstance(entry, dict) and isinstance(entry.get("preset"), str)
                    and isinstance(entry.get("content_ref"), str) and isinstance(entry.get("items"), list)
                    and all(isinstance(item, dict) and absolute(item.get("path"))
                            and isinstance(item.get("sha256"), str) for item in entry["items"]))

        def claude(entry: Any) -> bool:
            return (files(entry) and absolute(entry.get("folder"))
                    and isinstance(entry.get("created_dirs"), list)
                    and all(absolute(folder) for folder in entry["created_dirs"]))

        def person(held: Any, kind: str) -> bool:
            return (isinstance(held, dict) and held.get("kind") == kind
                    and absolute(held.get("path")) and isinstance(held.get("created"), bool)
                    and held.get("added_line_end") in ("", "\n", "\r\n"))

        def codex(entry: Any) -> bool:
            if not (files(entry) and isinstance(entry.get("person_files"), list)
                    and len(entry["person_files"]) == 2):
                return False
            settings, instructions = entry["person_files"]
            return (person(settings, "settings") and isinstance(settings.get("entries"), list)
                    and all(isinstance(role, dict) and isinstance(role.get("name"), str)
                            and isinstance(role.get("lines"), str) and role["lines"]
                            for role in settings["entries"])
                    and person(instructions, "instructions")
                    and isinstance(instructions.get("block"), str) and bool(instructions["block"]))

        hosts = value.get("hosts")
        if (value.get("schema_version") != SCHEMA_VERSION
                or not isinstance(hosts, dict) or set(hosts) - set(APP_DEFAULT_HOSTS)
                or not all((claude if host == "claude" else codex)(entry) for host, entry in hosts.items())):
            raise AppError(f"invalid app defaults record: {self.record}")
        return value

    @staticmethod
    def _owned(entry: dict[str, Any]) -> dict[Path, str]:
        return {Path(item["path"]): item["sha256"] for item in entry["items"]}

    @staticmethod
    def _unchanged(path: Path, digest: str) -> bool:
        try:
            reject_symlink_ancestors(path)
        except TransactionError:
            return False
        return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest

    @staticmethod
    def _emptied(folders: list[str], gone: list[Path]) -> list[Path]:
        """The folders that hold nothing once `gone` is removed, deepest first."""
        removed, result = set(gone), []
        for folder in sorted(map(Path, folders), key=lambda path: len(path.parts), reverse=True):
            if folder.is_dir() and not redirected(folder) and all(child in removed for child in folder.iterdir()):
                removed.add(folder)
                result.append(folder)
        return result

    def _refuse_target(self, path: Path, owned: dict[Path, str]) -> None:
        reject_symlink_ancestors(path)
        parent = next(parent for parent in path.parents if os.path.lexists(parent))
        if not parent.is_dir():
            raise AppError(f"{parent}: a file is where a folder belongs")
        if not os.path.lexists(path):
            return
        if path not in owned:
            raise AppError(f"{path}: a file is there that app defaults did not write; move it away first")
        if not self._unchanged(path, owned[path]):
            raise AppError(f"{path}: changed since app defaults wrote it; move it away first")

    def _refuse_targets(self, items: dict[Path, bytes], owned: dict[Path, str]) -> None:
        for path in sorted({*items, *(path for path in owned if os.path.lexists(path))}):
            self._refuse_target(path, owned)

    def _use_host(self, host: str, preset: str | None, dry_run: bool, *,
                  in_place: bool = False) -> dict[str, Any]:
        """Write one host's items and record them. `in_place` keeps to the folder the record
        names, whatever this process's environment says; otherwise the environment names it."""
        self._release()  # A refusal here leaves the state folder without a lock file.
        with contextlib.nullcontext() if dry_run else transaction_lock(self.state_root):
            if in_place:
                # A refresh follows the record as it is now: a host turned off since the refresh
                # began stays off, and a preset chosen since then is the one written.
                held = ((self._record() or {}).get("hosts") or {}).get(host)
                if held is None:
                    return {"state": "off"}
                preset = held["preset"]
            if host == "codex":
                return self._use_codex(preset, dry_run, in_place=in_place)
            record = self._record()
            entry = (record or {}).get("hosts", {}).get(host)
            owned = self._owned(entry) if entry else {}
            previous_folders = entry["created_dirs"] if entry else []
            target = Path(entry["folder"]) if in_place and entry else self._claude_folder()
            name, content_ref, items = self._render(host, preset, target, dry_run=True)
            self._refuse_targets(items, owned)
            if not dry_run:
                name, content_ref, items = self._render(host, name, target, dry_run=False)
            # Recorded paths that this rendering no longer has: the configuration folder moved.
            stale = [path for path in owned if path not in items and os.path.lexists(path)]
            emptied = self._emptied([folder for folder in previous_folders
                                     if not any(path.is_relative_to(folder) for path in items)], stale)
            result = {"preset": name, "content_ref": content_ref, "write": [str(path) for path in items],
                      "remove": [str(path) for path in [*stale, *emptied]]}
            if dry_run:
                return {"state": "on" if entry else "off", **result}
            missing = {folder for path in items for folder in path.parents if not os.path.lexists(folder)}
            created = (set(previous_folders) - set(map(str, emptied))) | set(map(str, missing))
            before = {path: path.read_bytes() if path.is_file() else None for path in [*items, *stale]}
            previous_record = self.record.read_bytes() if record else None
            updated = {"schema_version": SCHEMA_VERSION,
                       "hosts": {**(record["hosts"] if record else {}), host: {
                           "preset": name, "folder": str(target), "content_ref": content_ref,
                           "created_dirs": sorted(created),
                           "items": [{"path": str(path), "sha256": hashlib.sha256(data).hexdigest()}
                                     for path, data in items.items()]}}}
            _write_json(self.record, updated)
            changed: list[Path] = []

            def last(path: Path) -> None:
                # Noted once the last look agrees: a stop in the middle of the change is undone,
                # and a file whose last look refused the call is another's.
                self._refuse_target(path, owned)
                changed.append(path)

            try:
                for path, data in items.items():
                    _write_bytes(path, data, last_check=lambda path=path: last(path))
                    if path.read_bytes() != data:
                        raise AppError(f"{path}: reads back differently from what was written")
                for path in stale:
                    last(path)
                    path.unlink(missing_ok=True)  # Gone already where another program took it.
                for folder in emptied:
                    folder.rmdir()
            except BaseException:
                # Undo what this call changed. A write that failed left its file as it was, so a
                # folder that takes no write is left alone and the record still goes back.
                try:
                    for path in changed:
                        if path in items:
                            # Only a file that holds what this call wrote goes back.
                            if not (path.is_file() and path.read_bytes() == items[path]):
                                continue
                            if before[path] is None:
                                path.unlink(missing_ok=True)
                            else:
                                _write_bytes(path, before[path])
                        elif before[path] is not None and not os.path.lexists(path):
                            _write_bytes(path, before[path])
                    for folder in self._emptied([str(folder) for folder in missing], []):
                        folder.rmdir()
                finally:
                    if previous_record is None:
                        self.record.unlink(missing_ok=True)
                    else:
                        _write_bytes(self.record, previous_record)
                raise
            return {"state": "on", **result}

    def _use_codex(self, preset: str | None, dry_run: bool, *, in_place: bool) -> dict[str, Any]:
        """Write Codex's role files, add their roles to the settings file and the block to the
        home instruction file, and record all of it."""
        record = self._record()
        entry = (record or {}).get("hosts", {}).get("codex")
        held, held_block = entry["person_files"] if entry else (None, None)
        target = Path(held["path"]) if in_place and held else self._codex_settings()
        home = target.parent
        if not home.is_dir():
            raise AppError(f"{home}: there is no Codex home here; start Codex once, then run again")
        instructions = home / CODEX_INSTRUCTIONS
        name, content_ref, files, roles, text = self._render_codex(preset, home, dry_run=True)
        same = bool(held) and Path(held["path"]) == target
        # The recorded files of another Codex home, which the lines and the block leave.
        moved = [] if same or not held else [Path(held["path"]), Path(held_block["path"])]

        def add_roles(data: bytes | None) -> tuple[bytes, dict[str, Any]]:
            return _with_roles(data, target, held if same else None, roles)

        def add_block(data: bytes | None) -> tuple[bytes, dict[str, Any]]:
            return _with_block(data, instructions, held_block if same else None, text)

        def leave_roles(data: bytes | None) -> bytes | None:
            after, _, kept = _without_roles(data, moved[0], held)
            if kept:
                raise AppError(f"{moved[0]}: the lines of [agents.{kept[0]}] were changed since app defaults "
                               "wrote them; remove that role, then run again")
            return after

        def leave_block(data: bytes | None) -> bytes | None:
            after, _, kept = _without_block(data, moved[1], held_block)
            if kept:
                raise AppError(f"{moved[1]}: the agent-bios block was changed since app defaults wrote it; "
                               "remove that block, then run again")
            return after

        leaving = list(zip(moved, (leave_roles, leave_block)))
        # Every refusal of either file comes before anything is written to either.
        override = _override_refusal(home)
        if override:
            raise AppError(override)
        before, (after, _) = _settled(target, add_roles)
        text_before, (text_after, _) = _settled(instructions, add_block)
        for path, leave in leaving:
            _settled(path, leave)
        changes = [str(path) for path, old, new in ((target, before, after), (instructions, text_before, text_after))
                   if old != new]
        result = {"preset": name, "content_ref": content_ref, "write": [*map(str, files), *changes],
                  "remove": [str(path) for path in moved], "roles": list(roles)}
        if dry_run:
            return {"state": "on" if entry else "off", **result}
        name, content_ref, files, roles, text = self._render_codex(name, home, dry_run=False)
        # The recorded role file of a role this release has no more.
        retired = [item for item in (self._owned(entry) if entry else {})
                   if item not in files and os.path.lexists(item)]
        with _all_or_nothing([*files, *retired, self.record]) as replace:
            for path, data in files.items():
                _write_bytes(path, data)
            for item in retired:
                item.unlink()
            before, (after, lines) = _settled(target, add_roles)
            text_before, (text_after, block) = _settled(instructions, add_block)
            hosts = record["hosts"] if record else {}
            _write_json(self.record, {
                "schema_version": SCHEMA_VERSION,
                "hosts": {**hosts, "codex": {
                    "preset": name, "content_ref": content_ref, "person_files": [lines, block],
                    "items": [{"path": str(path), "sha256": hashlib.sha256(data).hexdigest()}
                              for path, data in files.items()]}}})
            replace(target, before, after)
            replace(instructions, text_before, text_after)
            for path, leave in leaving:
                old, gone = _settled(path, leave)
                replace(path, old, gone)
        return {"state": "on", **result}

    def use(self, preset: str | None = None, *, host: str | None = None,
            dry_run: bool = False) -> dict[str, Any]:
        results = {}
        for name in (host,) if host else APP_DEFAULT_HOSTS:
            try:
                results[name] = self._use_host(name, preset, dry_run)
            except CodexHomeAbsent as exc:
                # A host that was not asked for by name is only reported.
                results[name] = {"state": "refused" if host else "absent", "reason": str(exc)}
            except (AppError, InstructionsStoreError, SessionError, TransactionError, OSError) as exc:
                results[name] = {"state": "refused", "reason": str(exc)}
        return {"dry_run": dry_run, "record": str(self.record), "hosts": results}

    def refresh(self) -> dict[str, Any]:
        """`use` again with the recorded preset, in the folder the record names, for every host
        the record holds."""
        results = {}
        try:
            record = self._record()
        except (OSError, RuntimeError, ValueError) as exc:
            record = None
            results = {host: {"state": "refused", "reason": str(exc)} for host in APP_DEFAULT_HOSTS}
        for host in APP_DEFAULT_HOSTS:
            if record and host in record["hosts"]:
                preset = record["hosts"][host]["preset"]
                try:
                    results[host] = self._use_host(host, preset, False, in_place=True)
                except (OSError, RuntimeError, ValueError) as exc:
                    # A refusal changes nothing, so the record still holds the preset it read.
                    with contextlib.suppress(OSError, RuntimeError, ValueError):
                        preset = ((self._record() or {}).get("hosts") or {}).get(host, {}).get("preset") or preset
                    results[host] = {"state": "refused", "preset": preset, "reason": str(exc)}
        return {"record": str(self.record), "hosts": results}

    def status(self) -> dict[str, Any]:
        record = self._record()
        results = {}
        for host in APP_DEFAULT_HOSTS:
            entry = record["hosts"].get(host) if record else None
            if entry is None:
                results[host] = {"state": "off"}
                continue
            if host == "codex":
                results[host] = self._status_codex(entry)
                continue
            owned = self._owned(entry)
            view = {"preset": entry["preset"], "content_ref": entry["content_ref"],
                    "items": [str(path) for path in owned]}
            changed = [str(path) for path, digest in owned.items() if not self._unchanged(path, digest)]
            if changed:
                results[host] = {"state": "changed", **view, "changed": changed}
                continue
            try:
                _, content_ref, items = self._render(host, entry["preset"], Path(entry["folder"]), dry_run=True)
                current = content_ref == entry["content_ref"] and owned == {
                    path: hashlib.sha256(data).hexdigest() for path, data in items.items()}
                results[host] = {"state": "on" if current else "behind", **view}
            except (AppError, InstructionsStoreError, SessionError, TransactionError) as exc:
                results[host] = {"state": "behind", **view, "reason": str(exc)}
        return {"record": str(self.record), "hosts": results}

    def _status_codex(self, entry: dict[str, Any]) -> dict[str, Any]:
        held, held_block = entry["person_files"]
        path, instructions = Path(held["path"]), Path(held_block["path"])
        owned = self._owned(entry)
        view = {"preset": entry["preset"], "content_ref": entry["content_ref"],
                "items": [str(item) for item in owned], "settings": str(path),
                "instructions": str(instructions), "roles": [role["name"] for role in held["entries"]]}
        differs = [str(item) for item, digest in owned.items() if not self._unchanged(item, digest)]
        try:
            text, parsed = _settings_text(_person_bytes(path), path)
            differs += [f"{path}: [agents.{name}] was {'removed' if state == 'gone' else 'edited'}"
                        for name, state in _role_states(text, parsed, held["entries"]).items()
                        if not isinstance(state, tuple)]
            data = _person_bytes(instructions)
            state = _block_state(_instructions_text(data, instructions), held_block)
            if not isinstance(state, tuple):
                differs.append(f"{instructions}: the agent-bios block was "
                               f"{'removed' if state == 'gone' else 'edited'}")
            override = _override_refusal(instructions.parent)
            if override:
                differs.append(override)
            if not differs:
                _, _, files, roles, selected = self._render_codex(entry["preset"], path.parent, dry_run=True)
                behind = [str(item) for item, content in files.items()
                          if owned.get(item) != hashlib.sha256(content).hexdigest()]
                lines = {role["name"]: role["lines"] for role in held["entries"]}
                behind += [f"{path}: [agents.{name}]" for name, role in roles.items()
                           if lines.get(name, "").replace("\r\n", "\n") != _role_lines(name, *role, "\n")]
                _, block = _with_block(data, instructions, held_block, selected)
                if block["block"] != held_block["block"]:
                    behind.append(f"{instructions}: the agent-bios block")
                differs = [f"{item}: behind; run {use_command('codex', entry['preset'])}" for item in behind]
        except (AppError, InstructionsStoreError, SessionError, TransactionError, OSError) as exc:
            differs.append(str(exc))
        return {"state": "changed", **view, "changed": differs} if differs else {"state": "on", **view}

    def _off_claude(self, entry: dict[str, Any], dry_run: bool, forget: Any) -> dict[str, Any]:
        """Take the files that are still as written away, then `forget` the host: all of it, or
        none of it."""
        owned = self._owned(entry)
        for path in [*owned, *map(Path, entry["created_dirs"])]:
            if os.path.lexists(path):
                reject_symlink_ancestors(path)
        remove = [path for path, digest in owned.items() if self._unchanged(path, digest)]
        kept = [str(path) for path in owned if path not in remove and os.path.lexists(path)]
        folders = self._emptied(entry["created_dirs"], remove)
        _refuse_unwritable([*(item.parent for item in [*remove, *folders]), self.record.parent])
        if not dry_run:
            before = {path: path.read_bytes() for path in remove}
            gone: list[Path] = []
            try:
                for path in remove:
                    if not self._unchanged(path, owned[path]):
                        raise AppError(f"{path}: changed since app defaults wrote it; run again")
                    gone.append(path)
                    path.unlink()
                for folder in folders:
                    folder.rmdir()
                forget()
            except BaseException:
                for path in gone:
                    if not os.path.lexists(path):
                        _write_bytes(path, before[path])
                raise
        return {"remove": [str(path) for path in [*remove, *folders]], "kept": kept}

    def _off_codex(self, entry: dict[str, Any], dry_run: bool, forget: Any) -> dict[str, Any]:
        """Take the lines, the block and the role files away, then `forget` the host."""
        held, held_block = entry["person_files"]
        path, instructions = Path(held["path"]), Path(held_block["path"])
        before, (after, taken, stay) = _settled(path, lambda data: _without_roles(data, path, held))
        text_before, (text_after, cut, changed) = _settled(
            instructions, lambda data: _without_block(data, instructions, held_block))
        # Every role file goes. Changed lines that stay then name a file that is gone, and Codex
        # leaves such a role out.
        remove = [item for item in self._owned(entry) if os.path.lexists(item)]
        for item in remove:
            reject_symlink_ancestors(item)
            if not item.is_file():
                raise AppError(f"{item}: a role file belongs here and something else is there; "
                               "remove it, then run again")
        _refuse_unwritable([*(item.parent for item in remove), self.record.parent,
                            *(name.parent for name, old, new in ((path, before, after),
                                                                 (instructions, text_before, text_after))
                              if old != new)])
        if not dry_run:
            with _all_or_nothing(remove) as replace:
                replace(path, before, after)
                replace(instructions, text_before, text_after)
                for item in remove:
                    item.unlink()
                forget()
            for folder in (self.state_root / "runtime/app-defaults/codex", self.state_root / "runtime/app-defaults"):
                with contextlib.suppress(OSError):
                    folder.rmdir()
        deleted = [str(name) for name, old, new in ((path, before, after), (instructions, text_before, text_after))
                   if old is not None and new is None]
        return {"remove": [*(f"{path}: [agents.{name}]" for name in taken),
                           *([f"{instructions}: the agent-bios block"] if cut else []),
                           *map(str, remove), *deleted],
                "kept": [*(f"{path}: [agents.{name}]" for name in stay),
                         *([f"{instructions}: the agent-bios block"] if changed else [])]}

    def off(self, *, host: str | None = None, dry_run: bool = False) -> dict[str, Any]:
        reject_symlink_ancestors(self.record)
        hosts = (host,) if host else APP_DEFAULT_HOSTS
        results = {name: {"state": "off"} for name in hosts}
        report = {"dry_run": dry_run, "record": str(self.record), "hosts": results}
        if not os.path.lexists(self.record):
            return report
        with contextlib.nullcontext() if dry_run else transaction_lock(self.state_root):
            record = self._record()
            for name in hosts:
                entry = record["hosts"].get(name) if record else None
                if entry is None:
                    continue
                def forget(name: str = name) -> None:
                    remaining = {key: value for key, value in record["hosts"].items() if key != name}
                    if remaining:
                        _write_json(self.record, {**record, "hosts": remaining})
                    else:
                        self.record.unlink()
                    record["hosts"] = remaining

                try:
                    if name == "claude":
                        removal = self._off_claude(entry, dry_run, forget)
                    else:
                        removal = self._off_codex(entry, dry_run, forget)
                    results[name] = {"state": "on" if dry_run else "off", **removal}
                except (AppError, TransactionError, OSError) as exc:
                    results[name] = {"state": "refused", "reason": str(exc)}
        return report


def use_command(host: str, preset: str | None) -> str:
    """The command that writes one host's app defaults again, as a POSIX shell takes it."""
    return shlex.join(["agent-bios", "app", "defaults", "use", *([preset] if preset else []), "--host", host])


def refresh_refusals(report: dict[str, Any] | None) -> list[tuple[str, str, str]]:
    """For each host a refresh refused: the host, the reason, and the command that brings that
    host, and no other, up to date once the reason is settled."""
    hosts = (report or {}).get("hosts") or {}
    return [(host, str(entry.get("reason")), use_command(host, entry.get("preset")))
            for host, entry in hosts.items() if entry.get("state") == "refused"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agent-bios app", description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--state-dir", type=Path)
    parser.add_argument("--user-dir", type=Path)
    parser.add_argument("--json", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("register", "unregister", "status"):
        command = commands.add_parser(name)
        if name != "status":
            command.add_argument("--dry-run", action="store_true")
    desktop = commands.add_parser("desktop", help="write the Claude Desktop bundle; installing it stays a Desktop step")
    desktop.add_argument("--dry-run", action="store_true")
    defaults = commands.add_parser("defaults", help="give sessions started without the launcher the child tiers and the saved instructions")
    operations = defaults.add_subparsers(dest="operation", required=True)
    use = operations.add_parser("use")
    use.add_argument("preset", nargs="?", help="a launcher preset; defaults to the launcher's default preset")
    use.add_argument("--host", choices=APP_DEFAULT_HOSTS)
    use.add_argument("--dry-run", action="store_true")
    operations.add_parser("status")
    off = operations.add_parser("off")
    off.add_argument("--host", choices=APP_DEFAULT_HOSTS)
    off.add_argument("--dry-run", action="store_true")
    session = commands.add_parser("session", help="explicitly preview, use or stop instructions delivery in one app task")
    operations = session.add_subparsers(dest="operation", required=True)
    for name in ("preview", "use", "off", "status"):
        command = operations.add_parser(name)
        command.add_argument("--session", help="defaults to CODEX_THREAD_ID; Desktop preview and use mint one")
        command.add_argument("--host", choices=sorted(APP_HOSTS), default="codex")
        if name == "status":
            command.add_argument("--end-marker-seen", help="Desktop: the delivery's last line, as the model read it")
        if name in {"preview", "use"}:
            selection = command.add_mutually_exclusive_group()
            selection.add_argument("--domains", help="comma-separated qualified instructions selection")
            selection.add_argument("--no-instructions", "--no-corpus", action="store_true")
            command.add_argument("--cwd", type=Path)
            if name == "use":
                command.add_argument("--expected-content-ref", help="require the exact previously previewed snapshot")
    return parser


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in raw
    args = build_parser().parse_args([token for token in raw if token != "--json"])
    env = dict(os.environ)
    if args.state_dir is not None:
        env["AGENT_BIOS_STATE_DIR"] = str(args.state_dir.expanduser().absolute())
    if args.user_dir is not None:
        env["AGENT_BIOS_INSTRUCTIONS_DIR"] = str(args.user_dir.expanduser().absolute())
    try:
        if args.command == "session":
            manager = AppSessions(args.repo, env, host=args.host)
            options = {}
            if args.operation == "status" and args.end_marker_seen is not None:
                options["end_marker_seen"] = args.end_marker_seen
            if args.operation in {"preview", "use"}:
                selected = None
                if args.domains is not None:
                    selected = [value.strip() for value in args.domains.split(",") if value.strip()]
                    if not selected:
                        raise AppError("--domains requires a nonempty instructions selection; use --no-instructions to keep instructions off")
                options = {"selection": selected,
                           "selection_mode": "none" if args.no_instructions else "selected" if selected is not None else None,
                           "cwd": args.cwd}
                if args.operation == "use":
                    options["expected_content_ref"] = args.expected_content_ref
            result = getattr(manager, args.operation)(session=args.session, **options)
        elif args.command == "defaults":
            manager = AppDefaults(args.repo, env)
            if args.operation == "use":
                result = manager.use(args.preset, host=args.host, dry_run=args.dry_run)
            elif args.operation == "off":
                result = manager.off(host=args.host, dry_run=args.dry_run)
            else:
                result = manager.status()
        elif args.command == "desktop":
            result = DesktopBundle(args.repo, env).build(dry_run=args.dry_run)
        else:
            manager = AppBridge(args.repo, env)
            options = {} if args.command == "status" else {"dry_run": args.dry_run}
            result = getattr(manager, args.command)(**options)
        if not as_json and isinstance(result.get("instruction_text"), str):
            metadata = {key: value for key, value in result.items() if key != "instruction_text"}
            print(json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True), file=sys.stderr)
            print(result["instruction_text"], end="")
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        refused = {host: entry["reason"] for host, entry in result.get("hosts", {}).items()
                   if entry["state"] == "refused"} if args.command == "defaults" else {}
        for host, reason in refused.items():
            print(f"agent-bios app: {host}: {reason}", file=sys.stderr)
        # What a person changed stays where it is: off is then not complete, for either host.
        left = {host: entry["kept"] for host, entry in result.get("hosts", {}).items()
                if entry.get("kept")} if args.command == "defaults" and args.operation == "off" else {}
        for host, items in left.items():
            print(f"agent-bios app: {host}: left in place, remove by hand: {'; '.join(items)}", file=sys.stderr)
        return 2 if refused or left else 0
    except (AppError, InstructionsStoreError, TransactionError, OSError) as exc:
        print(f"agent-bios app: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
