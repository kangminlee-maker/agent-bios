#!/usr/bin/env bash
# agent-bios installer.
#
# Stores the instructions and runtime privately for explicitly activated sessions.
# Native global instructions and host discovery paths remain user-owned; `migrate` retires what an
# older release's global installation left there.
#
# Usage: agent-bios help
# Private roots: AGENT_BIOS_STATE_DIR, AGENT_BIOS_INSTRUCTIONS_DIR.
# Host/runtime overrides: CLAUDE_CONFIG_DIR, CODEX_HOME, AGENT_LAUNCH_VENV, ZDOTDIR.
set -euo pipefail

# Preserve caller input on fd 3 for payload-bearing subcommands (learn, instructions,
# understand, and cost); other child processes see /dev/null.
# The braces matter. `exec` with redirections and no command applies them to the
# SHELL, permanently — so the bare `exec 3<&0 2>/dev/null` this used to be sent
# every later error message on this script's stderr to /dev/null: bash's own
# set -e diagnostics, python tracebacks from deployed steps, and any `>&2` an
# author writes. Only stdout survived, which is why a failing install could stop
# with no reason on screen. The group scopes the suppression to the one command
# whose error is expected when a caller closed fd 0.
{ exec 3<&0; } 2>/dev/null || exec 3</dev/null   # tolerate a caller that closed fd 0
exec </dev/null

# Resolve this script through symlinks before locating the package: npm links the
# bin into node_modules/.bin and the global bin dir, so $0 is a link and its
# dirname is the link's directory, not the package. Without this the source tree
# resolves to the bin dir's parent (e.g. /opt/homebrew) and every deploy fails.
SOURCE="${BASH_SOURCE[0]}"
while [ -L "$SOURCE" ]; do
  LINKDIR="$(cd -P "$(dirname "$SOURCE")" && pwd)"
  SOURCE="$(readlink "$SOURCE")"
  case "$SOURCE" in
    /*) ;;
    *) SOURCE="$LINKDIR/$SOURCE" ;;
  esac
done
SELF="$(cd -P "$(dirname "$SOURCE")" && pwd)"
REPO="$SELF"

STATE_DIR="$HOME/.local/share/agent-bios"
DRY_RUN=0

# The interpreter every Python step below runs under. A command that bound one (the
# standalone route's ~/.local/bin/agent-bios exports AGENT_BIOS_PYTHON) is held to it,
# so a later PATH lookup cannot reach a different, older or missing python3; with the
# variable unset, PATH decides exactly as it always has.
if [ -n "${AGENT_BIOS_PYTHON:-}" ]; then
  case "$AGENT_BIOS_PYTHON" in
    /*) ;;
    *) printf 'agent-bios: AGENT_BIOS_PYTHON must be an absolute path, not %s\n' "$AGENT_BIOS_PYTHON" >&2; exit 2 ;;
  esac
  if [ -d "$AGENT_BIOS_PYTHON" ] || [ ! -x "$AGENT_BIOS_PYTHON" ]; then
    printf 'agent-bios: the bound Python %s is missing or not executable; rerun the install command to repair it\n' "$AGENT_BIOS_PYTHON" >&2
    exit 2
  fi
  PY="$AGENT_BIOS_PYTHON"
else
  PY=python3
fi

log()  { printf '%s\n' "$*"; }
run()  { if [ "$DRY_RUN" = 1 ]; then printf '  [dry-run] %s\n' "$*"; else "$@"; fi; }

json_field() {  # $1=file $2=key
  [ -f "$1" ] || return 1
  # -I: without it `-c` imports from the working directory, where a json.py can be anyone's.
  "$PY" -I -c 'import json,sys
try:
    v=json.load(open(sys.argv[1])).get(sys.argv[2])
except Exception:
    sys.exit(1)
sys.exit(0) if v is None else print(v)' "$1" "$2" 2>/dev/null
}

source_version() { json_field "$REPO/package.json" version; }

# The update check is a READ of a public version number: it sends the package name
# and nothing derived from this machine, which is the same class as provision-venv's
# PyPI fetch — see ENDPOINTS.md "Zero egress by default",
# whose claim is scoped to DATA egress. It delegates to `npm view` rather than naming
# a registry, so a private registry, a proxy, and the user's auth all keep working.
# Without npm it reads the project's own installation page (compose/install_page.py).
#
# `checked_at` is written even when the lookup FAILS. An offline machine that recorded
# nothing would retry on every launch, which is the opposite of once a day.
refresh_update_cache() {
  if [ "${AGENT_BIOS_UPDATE_CHECK:-1}" = "0" ]; then
    log "update check disabled (AGENT_BIOS_UPDATE_CHECK=0)"
    return 0
  fi
  local name latest now out
  name="$(json_field "$REPO/package.json" name)" || return 1
  [ -n "$name" ] || return 1
  now="$(date +%s)"
  latest=""
  # npm runs on node, which cannot start in a working directory deleted under the
  # shell. The lookup does not depend on the directory, so a vanished one is left for
  # $HOME rather than reported as an unreachable registry that was never asked.
  if ! pwd -P >/dev/null 2>&1; then
    cd "$HOME" 2>/dev/null || cd /
  fi
  local asked="registry"
  if command -v npm >/dev/null 2>&1; then
    # `|| latest=""` is not defensive noise: this file runs under `set -euo pipefail`,
    # so an npm that exits non-zero (offline, firewalled, private registry down) makes
    # the PIPELINE fail and `set -e` abort the function before it can record the
    # attempt — turning every offline launch into a retry and `update --check` into
    # exit 1.
    latest="$(npm view "$name" version 2>/dev/null | tr -d '[:space:]')" || latest=""
  else
    # The install command works without npm, so its absence is the normal case there. The
    # page that serves that command says which version it installs.
    asked="installation page"
    latest="$("$PY" "$REPO/compose/install_page.py" 2>/dev/null)" || latest=""
  fi
  mkdir -p "$STATE_DIR" || return 1
  out="$STATE_DIR/update-check.json"
  # The launcher reads the record where this names it.
  if [ -n "${AGENT_BIOS_UPDATE_CHECK_STATE:-}" ]; then out="$AGENT_BIOS_UPDATE_CHECK_STATE"; fi
  # Atomic: a half-written cache read by the launcher is a crash in the TUI.
  "$PY" "$REPO/compose/write-update-cache.py" "$out" "$now" "$latest" "$(source_version)" || return 1
  if [ -n "$latest" ]; then
    log "update check: latest $latest (installed $(source_version))"
  else
    log "update check: could not reach the $asked; recorded the attempt"
  fi
}

cmd_update() {
  if [ "${UPDATE_CHECK_ONLY:-0}" = 1 ]; then
    refresh_update_cache
    return $?
  fi
  if [ -e "$REPO/.git" ]; then
    log "Updating from git..."
    run git -C "$REPO" pull --ff-only
    run "$PY" "$REPO/compose/instructions_install.py" --repo "$REPO" install --non-interactive
  elif [ -n "${AGENT_BIOS_INSTALL_COMMAND:-}" ]; then
    # Set by the standalone command. Rerunning the install command is the update: it
    # installs the latest release beside this one and refreshes the private library.
    log "Installed by the install command. Update by running it again:"
    log "  $(printf '%s' "$AGENT_BIOS_INSTALL_COMMAND" | tr -d '\000-\037\177')"
    log "It keeps your saved selection and personal instructions."
  else
    log "Installed as an npm package. Update with:"
    log "  npm install -g agent-bios@latest && agent-bios install"
    log "Then confirm what actually landed — right after a publish the cached"
    log "packument can serve the PREVIOUS version at exit 0:"
    log "  npm ls -g agent-bios   # must show the version you expected"
  fi
}

usage() {
  cat <<'EOF'
agent-bios — manage private instructions content for explicitly activated sessions.

  agent-bios install                 open the Textual installation wizard
  agent-bios install --non-interactive --instructions none   store runtime with no active instructions
  agent-bios install --instructions selected --select @scope/package   select only that package
  agent-bios onboard     select domains for future activated sessions
  agent-bios setup start             report setup languages, execution target, and conversation guide
  agent-bios setup inspect --language ko   inspect dependencies and instructions choices as JSON
  agent-bios setup discover --project-root /path/to/project   list eligible instruction sources
  agent-bios setup plan --language ko --input request.json    preview selected setup effects as JSON
  agent-bios setup apply --input review.json --review-id ID --yes   apply the accepted review
  agent-bios setup status --review-id ID    inspect a recorded setup outcome
  agent-bios setup resume --review-id ID    re-probe and prepare a fresh review without applying
  agent-bios corpus      compatibility alias for instructions (existing scripts)
  agent-bios instructions      open Instructions Studio; list/show/plan/apply also work non-TTY
  agent-bios import      discover/capture/review local instructions; --help lists source-preserving steps
  agent-bios app         register an explicit Codex app bridge or manage per-task instructions input
  agent-bios app session use   return selected instructions as context for this Codex app task
  agent-bios app session off   stop future delivery; earlier context requires a new task to exclude
  agent-bios app desktop       write the Claude Desktop extension file; you install it in Desktop
  agent-bios understand  list instructions learning bundles; --help shows session/discovery commands
  agent-bios shell       show the shell connection status (zsh; PowerShell on Windows)
  agent-bios shell restore   make bare claude/codex open the launcher TUI
  agent-bios shell remove    return bare claude/codex to their native CLI; later installs keep it off
  agent-bios migrate     preview legacy global cleanup; --apply --yes applies it
  agent-bios reset       preview reset; --apply --yes --expected-revision REV applies it
  agent-bios verify      verify the private runtime, baseline, and managed files
  agent-bios learn       submit a session learning (reads the JSON record on
                         stdin; this is what the learn! flow calls, and it
                         works from any directory, unlike a repo-relative path)
  agent-bios status      show what is installed and where
  agent-bios cost        the session cost / context meter (session-cost.py), from any
                         directory: agent-bios cost [--context [--budget N]] <transcript>
  agent-bios update      git pull + reinstall (clone), or print the npm or install-command update line
  agent-bios update --check   ask the npm registry, or without npm the installation
                      page, for the latest version and cache it for the launcher's
                      badge; sends nothing about you or this machine, runs at most
                      daily, AGENT_BIOS_UPDATE_CHECK=0 disables it
  agent-bios uninstall   remove the private runtime; preserve personal and session data
  agent-bios help

Launcher (run in an interactive terminal):
  agent-launch claude    open the Claude launch TUI
  agent-launch codex     open the Codex launch TUI
  agent-launch --instructions  open Instructions Studio directly
  agent-launch --understand BUNDLE claude   start an instruction understanding session
  agent-launch --preset balanced claude   launch with a named preset

Install makes the shell connection when your shell is zsh and you have not turned
it off. It changes only zsh startup wiring, not global AGENTS.md/CLAUDE.md.
Restore/remove it from the TUI's Shell connection menu or the commands above.
After restoring, open a new terminal or reload .zshrc.

Flags: --dry-run       print actions without changing anything
       --interactive open the Textual installation wizard (default)
       --non-interactive opt out of the wizard and return JSON; required without a terminal
       --instructions / --select seed wizard choices; --dry-run previews without Apply
       --instructions none  deliver no instructions, including core and management bootstrap
       --instructions all   select all instructions; --instructions selected uses repeated --select targets
                      Library assets remain in the private runtime; these choices govern delivery.
       --domains a,b  select named domains for future activated snapshots, plus
                      implicit core+infra; '--domains none' keeps that core-only meaning. Saved selections
                      survive installs/updates. Without a saved selection or flag,
                      installation selects every domain.
Env:   AGENT_BIOS_STATE_DIR, AGENT_BIOS_INSTRUCTIONS_DIR (private runtime and user roots)
       CLAUDE_CONFIG_DIR, CODEX_HOME (native host configuration)
       AGENT_LAUNCH_VENV, ZDOTDIR
       AGENT_BIOS_PYTHON (absolute interpreter every Python step uses; default: python3 on PATH)
EOF
  printf '\nRecover: agent-bios instructions history --json; submit an operation=rollback request\n'
  printf '         through agent-bios instructions plan/apply for a baseline_ref or history_id.\n'
}

# ---- dispatch ------------------------------------------------------------
CMD="${1:-help}"
if [ $# -gt 0 ]; then shift; fi

# An environment that still selects the retired global installer is told so: running the private
# command in its place would do something other than what was asked.
if [ "${AGENT_BIOS_LEGACY_INSTALL:-0}" = 1 ] && [[ " install onboard update verify status uninstall " == *" $CMD "* ]]; then
  log "AGENT_BIOS_LEGACY_INSTALL=1 selects the global installer, which this release does not have."
  log "Unset it. To retire what that installer deployed: agent-bios migrate (a preview), then"
  log "agent-bios migrate --apply --yes"
  exit 2
fi
if [ "$CMD" = "instructions" ] || [ "$CMD" = "corpus" ]; then
  exec "$PY" "$REPO/compose/instructions.py" --repo "$REPO" "$@" <&3
fi
if [ "$CMD" = "shell" ]; then
  exec "$PY" "$REPO/launch/shell_integration.py" "$@" <&3
fi
if [ "$CMD" = "understand" ]; then
  exec "$PY" "$REPO/compose/instructions_understand.py" --repo "$REPO" "$@" <&3
fi
if [ "$CMD" = "app" ]; then
  exec "$PY" "$REPO/compose/instructions_app.py" --repo "$REPO" "$@" <&3
fi
if [ "$CMD" = "import" ]; then
  exec "$PY" "$REPO/compose/instructions_import.py" --repo "$REPO" "$@" <&3
fi
if [ "$CMD" = "setup" ]; then
  if ! command -v "$PY" >/dev/null 2>&1 || ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 12))' </dev/null; then
    log "Python 3.12 or newer is required for conversation setup."
    log "Install Python with your operating system package manager, then rerun this command."
    exit 1
  fi
  exec "$PY" "$REPO/compose/instructions_setup_cli.py" --repo "$REPO" "$@" <&3
fi
case "$CMD" in
  install|onboard|verify|status|uninstall|migrate|reset)
    if ! command -v "$PY" >/dev/null 2>&1 || ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 12))' </dev/null; then
      log "Python 3.12 or newer is required for the installer and dependency chooser."
      log "Install Python with your operating system package manager, then rerun this command."
      exit 1
    fi
    exec "$PY" "$REPO/compose/instructions_install.py" --repo "$REPO" "$CMD" "$@" <&3
    ;;
esac

# `learn` forwards its arguments and stdin straight to the collector, so it must
# bypass the flag parser below (which rejects anything it does not know). This
# subcommand is the only PATH-reachable entry to capture: the instructions guide used
# to invoke learn/collect-learning.py relative to the cwd, which works from a
# clone and silently fails for every other install.
if [ "$CMD" = "learn" ]; then
  collector="$REPO/learn/collect-learning.py"
  [ -f "$collector" ] || { log "learn: collector missing at $collector"; exit 1; }
  learning_python="$PY"
  # `-c` puts the working directory first on the import path, where a jsonschema.py can be anyone's.
  validates() {
    "$1" -c 'import sys; sys.path[:] = [p for p in sys.path if p]; from jsonschema import Draft202012Validator' \
      </dev/null >/dev/null 2>&1
  }
  if ! validates "$PY"; then
    learning_python="${AGENT_LAUNCH_VENV:-$HOME/.local/share/agent-launch/venv}/bin/python"
    if [ ! -x "$learning_python" ] || ! validates "$learning_python"; then
      log "learn: JSON Schema support is missing; select jsonschema in agent-bios install --interactive."
      exit 1
    fi
  fi
  exec "$learning_python" "$collector" "$@" <&3
fi
# `cost` is the same shape for the same reason: the guides tell an installed user to
# measure with session-cost.py, and on a packaged install that file lives inside the
# npm package where no PATH reaches it — the instruction resolved to "command not
# found" everywhere but a clone. Its arguments (--context, --budget, transcript
# paths) are the meter's, so it bypasses the flag parser below.
if [ "$CMD" = "cost" ]; then
  meter="$REPO/session-cost.py"
  [ -f "$meter" ] || { log "cost: meter missing at $meter"; exit 1; }
  exec "$PY" "$meter" "$@" <&3
fi

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --check) UPDATE_CHECK_ONLY=1 ;;
    *) log "unknown flag: $1"; exit 2 ;;
  esac
  shift
done

case "$CMD" in
  update)         cmd_update ;;
  help|-h|--help) usage ;;
  *) log "unknown command: $CMD"; usage; exit 2 ;;
esac
