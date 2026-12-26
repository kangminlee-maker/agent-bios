#!/usr/bin/env python3
"""Instructions-version state: project status for the launcher, and list.

Instructions versions are CONTENT versions of the instruction library (globals,
guides, hooks), distinct from deployment/system versions. Git is the content
store: design/session-distill/versions.json maps each closed mining window
to the repo commit whose instructions reflects it.

Subcommands:
  project   write ~/.local/share/agent-bios/corpus-status.json from the
            repo ledger + versions registry
  list      print registered instructions versions
  rollback  refused by name: a private library is rolled back through
            `agent-bios instructions plan`
"""
import argparse
import datetime
import io
import json
import contextlib
try:
    from host_platform import LockWaitExpired, lock_within
except ImportError:
    from .host_platform import LockWaitExpired, lock_within
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

# compose/ travels as one directory — checkout and npm package alike — so the sibling
# assembler is present wherever this script is, and it owns the payload's one
# temp-write + os.replace primitive. Imported rather than copied: a second copy is a
# second thing that can disagree, and gates/ code is not importable from shipped code.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from instructions_transaction import environment_value
from assemble import replace_atomically  # noqa: E402

STATE_DIR = pathlib.Path.home() / ".local/share/agent-bios"
STATUS = pathlib.Path(
    environment_value(os.environ, "AGENT_BIOS_INSTRUCTIONS_STATUS", "AGENT_BIOS_CORPUS_STATUS", str(STATE_DIR / "corpus-status.json"))
)


def repo_root(explicit: str | None) -> pathlib.Path:
    if explicit:
        return pathlib.Path(explicit).resolve()
    return pathlib.Path(__file__).resolve().parents[1]


# The mining registries are author-side and deliberately outside `package.json` files[]:
# they carry curation history, and an npm rollback would still lack the git history it
# needs. So a packaged install has the DOMAIN half of this projection and not the VERSION
# half, and the two must not fail together. `None` means "this install cannot know", which
# is not `[]`/`{}` ("known, and empty") — the same distinction `domains_projection` already
# draws for `applied`. Consumers must render None as unavailable rather than as zero;
# `_instructions_summary_lines` in the launcher keys on `versions is None` for exactly that.
def load_versions(repo: pathlib.Path) -> dict | None:
    path = repo / "design/session-distill/versions.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def require_versions(repo: pathlib.Path, command: str) -> list | None:
    """For the commands that are ABOUT versions. They cannot degrade — a rollback with no
    version registry and no git history has nothing to roll back to — so they refuse by
    name instead of dying on a FileNotFoundError the caller has to decode."""
    doc = load_versions(repo)
    if doc is None:
        print(f"instructions-state {command}: the instructions version registry is not part of a "
              f"packaged install, and a rollback needs the repository history as well — "
              f"run this from a checkout", file=sys.stderr)
        return None
    return doc["versions"]


def ledger_summary(repo: pathlib.Path) -> dict | None:
    path = repo / "design/session-distill/ledger.json"
    if not path.is_file():
        return None
    ledger = json.loads(path.read_text())
    entries = ledger["entries"]
    by_status: dict[str, int] = {}
    by_layer: dict[str, int] = {}
    for e in entries:
        by_status[e["status"]] = by_status.get(e["status"], 0) + 1
        if e["status"] == "placed":
            layer = (e.get("classification") or {}).get("layer") or "?"
            by_layer[layer] = by_layer.get(layer, 0) + 1
    return {"entries": len(entries), "by_status": by_status, "placed_by_layer": by_layer}


def domains_projection(repo: pathlib.Path) -> dict:
    """Available domains from the manifest, applied selection from the state dir.

    The launcher's instructions checklist reads BOTH from here rather than from repo
    paths it cannot know: the installer owns this file, and every install run
    rewrites the projection, so a stale list is impossible without a stale
    install. `applied` is null (never []) when no selection was ever assembled —
    "nothing chosen yet" and "core+infra only" must not read the same."""
    available = sorted(
        json.loads((repo / "compose" / "domains.json").read_text())["domains"]
    )
    applied = None
    selection = STATE_DIR / "selection.json"
    if selection.is_file():
        try:
            applied = sorted(json.loads(selection.read_text())["domains"])
        except (ValueError, KeyError):
            applied = None
    return {"available": available, "applied": applied}


def cmd_project(args: argparse.Namespace) -> int:
    """Project the instructions status."""
    repo = repo_root(args.repo)
    versions_doc = load_versions(repo)
    versions = versions_doc["versions"] if versions_doc is not None else None
    current = STATUS_current_override = None
    last_apply = None
    deployed_instructions = None
    # Read and write under one lock: unlocked, a concurrent projection landing
    # between this read and the write below is reverted whole.
    with _status_lock():
        if STATUS.is_file():
            try:
                prior = json.load(STATUS.open())
                STATUS_current_override = prior.get("rolled_back_to")
                # An older release recorded these; a reprojection carries what it
                # did not write rather than erasing it.
                last_apply = prior.get("last_apply")
                deployed_instructions = prior.get("deployed_corpus")
            except ValueError as exc:
                # Quarantined, never discarded: an unreadable status is where the
                # rollback/apply record LIVES, and a projection that shrugs over it
                # replaces "the instructions are at v1" with "the instructions are at latest"
                # without a word. The bytes move aside so a person can still read
                # what the record held, and the loss is reported, not silent.
                quarantine = STATUS.with_name(
                    STATUS.name
                    + f".corrupt-{datetime.datetime.now():%Y%m%d-%H%M%S}"
                )
                os.replace(STATUS, quarantine)
                print(
                    f"instructions status at {STATUS} was unreadable ({exc}); the damaged "
                    f"file is quarantined at {quarantine}, and any rollback/apply "
                    "state it held could not be carried into this projection",
                    file=sys.stderr,
                )
        latest = versions[-1]["version"] if versions else None
        current = STATUS_current_override or latest
        status = {
            "repo": str(repo),
            "current_version": current,
            "latest_version": latest,
            "rolled_back_to": STATUS_current_override,
            "versions": versions,
            "summary": ledger_summary(repo),
            "domains": domains_projection(repo),
            "last_apply": last_apply,
            "deployed_corpus": deployed_instructions,
            "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        _write_status(status)
    print(f"instructions-status written: {STATUS} (current={current}, latest={latest})")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    versions = require_versions(repo_root(args.repo), "list")
    if versions is None:
        return 2
    for v in versions:
        print(f"{v['version']}  commit={v['commit'][:12]}  closed={v['closed']}  {v.get('summary', '')}")
    return 0


def cmd_rollback(args: argparse.Namespace) -> int:
    print("instructions-state rollback: global rollback is retired; use agent-bios instructions plan with op=rollback and a private baseline_ref", file=sys.stderr)
    return 2


@contextlib.contextmanager
def _flock(lock_path: pathlib.Path, name: str):
    """Exclusive advisory lock at `lock_path`, held for the with-block. Waits at most the shared
    bound (host_platform.lock_within), then refuses naming `name` and the path."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    # O_NOFOLLOW and no truncation: a "w" open follows a planted symlink and
    # truncates its target merely by running the command.
    fd = os.open(str(lock_path), os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w") as handle:
        try:
            lock_within(handle, f"{name} ({lock_path})")
        except LockWaitExpired as exc:
            raise SystemExit(f"instructions-state: {exc}") from exc
        yield


def _status_lock():
    """Exclusive advisory lock over instructions-status writes. `project`
    read-modify-writes the whole file; unlocked, whichever of two writes second
    silently reverts the other's fields."""
    return _flock(STATUS.with_name(STATUS.name + ".lock"), "the instructions status lock")


def _write_status(status: dict) -> None:
    """Every status write goes through the shared temp-write + os.replace: a
    plain write_text truncates first and fills after, so an interrupted writer
    left `{"current_version":` as the record and the next projection silently
    replaced what it could not read."""
    replace_atomically(STATUS, json.dumps(status, ensure_ascii=False, indent=1) + "\n")


def self_test() -> int:
    """The status record survives what goes wrong around it: damaged bytes are quarantined and reported,
    an interrupted write leaves the prior record whole, a held lock is refused by name."""
    problems = []
    root = pathlib.Path(tempfile.mkdtemp(prefix="agent-bios-state-selftest-"))
    try:
        repo, home = root / "repo", root / "home"
        (repo / "compose").mkdir(parents=True)
        home.mkdir()
        shutil.copy2(pathlib.Path(__file__).resolve().parent / "domains.json", repo / "compose")
        status_path = root / "corpus-status.json"
        env = {**os.environ, "HOME": str(home), "AGENT_BIOS_INSTRUCTIONS_STATUS": str(status_path)}
        env.pop("AGENT_BIOS_CORPUS_STATUS", None)

        def run_cli(*argv):
            return subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), *argv, "--repo", str(repo)],
                                  capture_output=True, text=True, env=env)

        # A tree without the author registries: the domain half is real, and the version half says it
        # cannot know - null, never a zero that reads as a count.
        project = run_cli("project")
        first = json.loads(status_path.read_text()) if project.returncode == 0 else {}
        if not first.get("domains", {}).get("available"):
            problems.append(f"project wrote no domains (exit {project.returncode}): {project.stderr.strip()[:200]}")
        elif first["versions"] is not None or first["summary"] is not None:
            problems.append("a tree without registries projected versions or a ledger summary")
        listed = run_cli("list")
        if listed.returncode != 2 or "not part of a packaged install" not in listed.stderr:
            problems.append(f"list over a tree without registries did not refuse by name: {listed.stderr.strip()[:200]}")
        rollback = run_cli("rollback", "--version", "t1")
        if rollback.returncode != 2 or "global rollback is retired" not in rollback.stderr:
            problems.append("rollback did not refuse by name")

        # ---- An unreadable status is quarantined and reported, never discarded. ----
        status_path.write_bytes(b'{"current_version":')
        reproject = run_cli("project")
        quarantines = sorted(root.glob("corpus-status.json.corrupt-*"))
        if reproject.returncode != 0:
            problems.append(f"project over a truncated status failed: {reproject.stderr.strip()[:200]}")
        else:
            if not quarantines or quarantines[-1].read_bytes() != b'{"current_version":':
                problems.append("projecting over a truncated status silently discarded the damaged "
                                "bytes instead of quarantining them")
            if "unreadable" not in reproject.stderr:
                problems.append("the projection did not report the unreadable status")

        # ---- An interrupted status write must not truncate the record. ----
        seeded_status = {"current_version": "t2", "latest_version": "t2"}
        saved_status, saved_write = globals()["STATUS"], pathlib.Path.write_text
        globals()["STATUS"] = root / "interrupted" / "corpus-status.json"
        STATUS.parent.mkdir()
        STATUS.write_text(json.dumps(seeded_status))

        def truncating(self, text, *wargs, **kw):
            # The failure a plain write_text really has: truncate, fill partway, die.
            if self.name.startswith("corpus-status.json"):
                with open(self, "w") as handle:
                    handle.write(text[:19])
                raise OSError("self-test write interruption")
            return saved_write(self, text, *wargs, **kw)

        pathlib.Path.write_text = truncating
        try:
            _write_status({**seeded_status, "current_version": "t3"})
            problems.append("the planted interruption was not reached")
        except OSError:
            pass
        finally:
            pathlib.Path.write_text = saved_write
        if STATUS.read_text() != json.dumps(seeded_status):
            problems.append("an interrupted status write altered the recorded status")
        globals()["STATUS"] = saved_status

        # ---- A lock held past the bound is refused BY NAME, not waited on forever. ----
        # The bounds are scaled; the holder is a child that lets go after 8 s, so a writer that
        # waits without a bound returns late and is caught here rather than hanging the suite.
        bounds = sys.modules[lock_within.__module__]
        saved_bounds = (bounds.LOCK_WAIT_S, bounds.LOCK_NOTICE_S)
        held_path = root / "held.lock"
        holder = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                                   "fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); time.sleep(8)",
                                   str(held_path)], stdout=subprocess.PIPE, text=True)
        notice = io.StringIO()
        try:
            holder.stdout.readline()
            bounds.LOCK_WAIT_S, bounds.LOCK_NOTICE_S = 0.6, 0.2
            with contextlib.redirect_stderr(notice), _flock(held_path, "the planted lock"):
                problems.append("a writer took a lock another holder still held")
        except SystemExit as exc:
            if f"the planted lock ({held_path}) is still held after 0.6 s" not in str(exc.code):
                problems.append(f"a lock held past the bound was refused without naming it: {exc.code!r}")
            if "waiting for the planted lock" not in notice.getvalue():
                problems.append("a writer waiting on a held lock did not say what it waited for")
        finally:
            bounds.LOCK_WAIT_S, bounds.LOCK_NOTICE_S = saved_bounds
            holder.kill()
            holder.wait()
            holder.stdout.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)

    for problem in problems:
        print(f"instructions-state --self-test: FAIL: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("instructions-state --self-test: OK (a damaged status is quarantined, status writes stay "
          "atomic, a held lock is refused by name)")
    return 0


def main() -> int:
    # Before argparse, because --self-test takes none of the subcommands' arguments and
    # every subcommand here is required.
    if "--self-test" in sys.argv[1:]:
        return self_test()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    commands = {name: sub.add_parser(name) for name in ("project", "list", "rollback")}
    for command in commands.values():
        command.add_argument("--repo", help="repo root (default: derived from this script's path)")
    commands["rollback"].add_argument("--version", required=True)
    commands["rollback"].add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    return {"project": cmd_project, "list": cmd_list, "rollback": cmd_rollback}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
