#!/usr/bin/env bash
# agent-bios installation bootstrap for macOS and Linux.
#
# The install site serves this file with its placeholders filled in
# (packages/windows/build-install-site.py); the authored copy does not run as is.
#
# It needs curl, tar and a POSIX userland -- no npm, no Node.js and no preinstalled
# Python. The package is the published npm tarball: the registry's version document
# names it with a SHA-512 integrity value, which is checked before anything is
# extracted, exactly as npm checks it. "latest" is resolved here at install time,
# so no per-release promotion of this site exists to be forgotten.
#
# Python: AGENT_BIOS_PYTHON if set; otherwise a python3 on PATH that is CPython 3.12+
# and not a virtual environment; otherwise a pinned python-build-standalone CPython,
# checked by size and SHA-256, inside the program root. The installed command binds
# that interpreter for every later Python step (AGENT_BIOS_PYTHON in its environment).
#
# Options, all environment variables because `curl | bash` passes no arguments:
#   AGENT_BIOS_VERSION=x.y.z        install that version instead of the latest
#   AGENT_BIOS_PYTHON=/abs/python3   use this interpreter (CPython 3.12+)
#   AGENT_BIOS_PRIVATE_PYTHON=1      use the pinned private Python even if one exists
#   AGENT_BIOS_NO_PYTHON_DOWNLOAD=1  stop instead of downloading a Python
#   AGENT_BIOS_INSTALL_ROOT=/abs     program files (default ~/.local/share/agent-bios-standalone)
#   AGENT_BIOS_NO_LAUNCH=1           do not open first-time setup afterwards
#   AGENT_BIOS_REGISTRY=https://...  npm registry to read (default https://registry.npmjs.org)
#   AGENT_BIOS_NO_MODIFY_PATH=1      print the PATH line instead of adding it
#
# The command goes to ~/.local/bin/agent-bios, where agent-bios already puts
# agent-launch. When that directory is not on PATH, one marked block that adds it is
# appended to the shell's startup file; uninstall.sh removes that block. An existing
# command there that this bootstrap did not write is refused, never replaced.
set -eu

INSTALL_COMMAND='@INSTALL_COMMAND@'
PYTHON_VERSION='@PYTHON_VERSION@'
PYTHON_BUILD='@PYTHON_BUILD@'
PYTHON_BASE_URL='@PYTHON_BASE_URL@'
COMMAND_MARK='# agent-bios standalone command'

fail() { printf 'agent-bios: %s\n' "$1" >&2; exit 1; }
note() { printf 'agent-bios: %s\n' "$1"; }
warn() { printf 'agent-bios: warning: %s\n' "$1" >&2; }

# Single-quote a value for the generated shell files.
quote() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }

no_newline() {
  case "$2" in
    *"
"*) fail "$1 must not contain a line break" ;;
  esac
}

python_asset() {
  case "$1" in
@PYTHON_ASSETS@
    *) return 1 ;;
  esac
}

sha256_of() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  elif command -v openssl >/dev/null 2>&1; then openssl dgst -sha256 -r "$1" | cut -d' ' -f1
  else fail "no SHA-256 tool (shasum, sha256sum or openssl) was found"
  fi
}

# HTTPS only, redirects included. A loopback http registry is admitted for the
# qualification harness, which serves a packed checkout from 127.0.0.1.
fetch() {
  case "$1" in
    https://*) proto='=https' ;;
    http://127.0.0.1:*/* | http://localhost:*/*) proto='=http' ;;
    *) fail "refusing to download from a non-HTTPS address: $1" ;;
  esac
  curl --fail --location --silent --show-error --proto "$proto" --proto-redir "$proto" \
    --retry 3 --connect-timeout 20 --max-time 600 --output "$2" "$1" </dev/null \
    || fail "the download failed: $1"
}

# Prints the interpreter's own sys.executable when it is CPython 3.12+ with tomllib.
# $2=any admits a virtual environment (an explicit choice); discovery does not bind one.
probe_python() {
  "$1" -I -c 'import sys, tomllib
ok = sys.implementation.name == "cpython" and sys.version_info >= (3, 12)
ok = ok and (sys.argv[1] == "any" or sys.prefix == sys.base_prefix)
print(sys.executable if ok and sys.executable.startswith("/") else "")' "${2:-system}" </dev/null 2>/dev/null || true
}

# The macOS /usr/bin/python3 without the Command Line Tools is a stub that opens an
# installer dialog when executed, so it is recognised without being run.
command_line_tools_stub() {
  [ "$(uname -s)" = Darwin ] || return 1
  case "$1" in /usr/bin/python3) ;; *) return 1 ;; esac
  ! xcode-select -p >/dev/null 2>&1
}

platform_triple() {
  local os arch
  os="$(uname -s)"; arch="$(uname -m)"
  case "$arch" in
    arm64 | aarch64) arch=aarch64 ;;
    x86_64 | amd64) arch=x86_64 ;;
    *) printf 'unsupported-%s\n' "$arch"; return 0 ;;
  esac
  case "$os" in
    Darwin)
      # A shell translated by Rosetta reports x86_64 on Apple silicon; the native
      # runtime is the one to install there.
      if [ "$(sysctl -n sysctl.proc_translated 2>/dev/null || echo 0)" = 1 ]; then arch=aarch64; fi
      printf '%s-apple-darwin\n' "$arch" ;;
    Linux)
      if { ldd --version 2>&1 || true; } | grep -qi musl || ls /lib/ld-musl-* >/dev/null 2>&1; then
        printf '%s-unknown-linux-musl\n' "$arch"
      else
        printf '%s-unknown-linux-gnu\n' "$arch"
      fi ;;
  esac
}

private_python() {
  local triple="$1" name size sha id dir stage archive actual
  if ! python_asset "$triple"; then
    case "$triple" in
      *-musl) fail "no private Python is pinned for musl Linux ($triple). Install CPython 3.12+ with your package manager, then run this command again." ;;
      *) fail "no private Python is pinned for this machine ($triple). Install CPython 3.12+ and run this command again, or set AGENT_BIOS_PYTHON." ;;
    esac
  fi
  name="$asset_name"; size="$asset_size"; sha="$asset_sha256"
  id="cpython-$PYTHON_VERSION+$PYTHON_BUILD-$triple"
  dir="$ROOT/python/$id"
  if [ -x "$dir/bin/python3" ] && [ "$(cat "$dir/.agent-bios-runtime" 2>/dev/null || true)" = "$sha" ] \
     && [ -n "$(probe_python "$dir/bin/python3")" ]; then
    PYTHON="$dir/bin/python3"; PYTHON_KIND=private
    return 0
  fi
  [ "${AGENT_BIOS_NO_PYTHON_DOWNLOAD:-}" != 1 ] \
    || fail "no CPython 3.12+ was found and AGENT_BIOS_NO_PYTHON_DOWNLOAD=1 forbids downloading one. Set AGENT_BIOS_PYTHON to an approved interpreter."
  note "no usable Python 3.12+ found; downloading the pinned CPython $PYTHON_VERSION ($triple)"
  archive="$WORK/python.tar.gz"
  fetch "$PYTHON_BASE_URL/$name" "$archive"
  [ "$(wc -c <"$archive" | tr -d ' ')" = "$size" ] || fail "the Python archive has the wrong size; nothing was installed"
  actual="$(sha256_of "$archive")"
  [ "$actual" = "$sha" ] || fail "the Python archive's SHA-256 does not match the pinned value; nothing was installed"
  mkdir -p "$ROOT/python"
  stage="$(mktemp -d "$ROOT/python/.staging.XXXXXX")"
  tar -xzf "$archive" -C "$stage" </dev/null || { rm -rf "$stage"; fail "the Python archive could not be extracted"; }
  [ -x "$stage/python/bin/python3" ] || { rm -rf "$stage"; fail "the Python archive has no bin/python3"; }
  printf '%s\n' "$sha" >"$stage/python/.agent-bios-runtime"
  rm -rf "$dir"
  mv "$stage/python" "$dir"
  rm -rf "$stage"
  [ -n "$(probe_python "$dir/bin/python3")" ] \
    || fail "the downloaded Python does not run on this machine ($dir/bin/python3). If your organisation controls which programs run, use its approved Python through AGENT_BIOS_PYTHON."
  PYTHON="$dir/bin/python3"; PYTHON_KIND=private
}

resolve_python() {
  local explicit candidate found
  explicit="${AGENT_BIOS_PYTHON:-}"
  # The variable is also what an installed command exports. When it names this root's
  # own private runtime, it is not a choice to keep: resolution runs again, so an
  # update can move to a newly pinned runtime.
  case "$explicit" in "$ROOT/python/"*) explicit="" ;; esac
  if [ -n "$explicit" ]; then
    no_newline AGENT_BIOS_PYTHON "$explicit"
    case "$explicit" in /*) ;; *) fail "AGENT_BIOS_PYTHON must be an absolute path: $explicit" ;; esac
    [ -n "$(probe_python "$explicit" any)" ] || fail "AGENT_BIOS_PYTHON=$explicit is not a CPython 3.12+ that runs here"
    PYTHON="$explicit"; PYTHON_KIND=explicit
    return 0
  fi
  if [ "${AGENT_BIOS_PRIVATE_PYTHON:-}" != 1 ]; then
    candidate="$(command -v python3 2>/dev/null || true)"
    if [ -n "$candidate" ] && ! command_line_tools_stub "$candidate"; then
      found="$(probe_python "$candidate")"
      if [ -n "$found" ]; then
        no_newline "the python3 on PATH" "$found"
        PYTHON="$found"; PYTHON_KIND=existing
        return 0
      fi
    fi
  fi
  private_python "$(platform_triple)"
}

write_helper() {
  cat >"$WORK/helper.py" <<'PY'
import base64, hashlib, json, os, re, shutil, sys, tarfile, tempfile
from pathlib import Path
from urllib.parse import urlsplit

VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?")


def fail(message, code=1):
    print("agent-bios: " + message, file=sys.stderr)
    raise SystemExit(code)


def origin(url):
    parts = urlsplit(url)
    return (parts.scheme, parts.hostname, parts.port)


def meta(path, registry, requested):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        dist = data["dist"]
        version, tarball, integrity = data["version"], dist["tarball"], dist["integrity"]
    except (OSError, ValueError, KeyError, TypeError):
        fail("the registry's version document is not one this installer can read")
    if data.get("name") != "agent-bios" or not isinstance(version, str) or not VERSION.fullmatch(version):
        fail("the registry answered for a different package or an invalid version")
    if requested != "latest" and version != requested:
        fail(f"the registry answered {version} for the requested {requested}")
    if not isinstance(tarball, str) or origin(tarball) != origin(registry) or not tarball.endswith(".tgz"):
        fail("the registry named a tarball outside itself; nothing was downloaded")
    sha512 = [item for item in str(integrity).split() if item.startswith("sha512-")]
    if len(sha512) != 1:
        fail("the registry gave no single SHA-512 integrity value for the tarball")
    print(version)
    print(tarball)
    print(sha512[0])


def release(archive, integrity, version, releases):
    digest = "sha512-" + base64.b64encode(hashlib.sha512(Path(archive).read_bytes()).digest()).decode()
    if digest != integrity:
        fail("the downloaded package does not match the registry's SHA-512; nothing was installed")
    releases = Path(releases)
    releases.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".staging-", dir=releases))
    try:
        with tarfile.open(archive, "r:gz") as bundle:
            members = bundle.getmembers()
            if not members or any(m.name.split("/", 1)[0] != "package" for m in members):
                fail("the package archive is not laid out as an npm package")
            bundle.extractall(stage, filter="data")
        package = stage / "package"
        manifest = json.loads((package / "package.json").read_text(encoding="utf-8"))
        if manifest.get("name") != "agent-bios" or manifest.get("version") != version:
            fail("the package archive names a different package or version")
        if not (package / "install.sh").is_file():
            fail("the package archive has no install.sh")
        if manifest.get("agentBiosStandalone") != 1:
            # Not an error: the caller falls back to the npm installation this release needs.
            raise SystemExit(3)
        (package / ".agent-bios-release").write_text(integrity + "\n", encoding="utf-8")
        target = releases / version
        if target.exists():
            old = releases / f".replaced-{version}-{os.getpid()}"
            os.replace(target, old)
            os.replace(package, target)
            shutil.rmtree(old, ignore_errors=True)
        else:
            os.replace(package, target)
        print(target)
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def receipt(root, version, integrity, python, kind, command, command_sha, install_command):
    root = Path(root)
    path = root / "installation.json"
    previous = None
    try:
        previous = json.loads(path.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        pass
    data = {"schema_version": 1, "owner": "agent-bios-standalone", "version": version,
            "integrity": integrity, "release": str(root / "releases" / version),
            "previous_version": previous if previous != version else None,
            "python": {"path": python, "kind": kind},
            "command": {"path": command, "sha256": command_sha},
            "install_command": install_command}
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    print(previous if previous and previous != version else "")


def collect(root, keep_release, keep_previous):
    # Only names this installer creates are considered, so nothing else in the root goes.
    # Releases beyond the current and the replaced one are unreferenced: the private
    # installer runs from its own copy. A private Python is never collected here: a
    # Claude Desktop bundle names the interpreter it was built with, and removing that
    # interpreter would break the bundle without a word. uninstall.sh removes them all.
    root = Path(root)
    releases, pythons = root / "releases", root / "python"
    for child in releases.iterdir() if releases.is_dir() else ():
        ours = VERSION.fullmatch(child.name) or child.name.startswith((".staging-", ".replaced-"))
        if ours and child.name not in (keep_release, keep_previous):
            shutil.rmtree(child, ignore_errors=True)
    for child in pythons.iterdir() if pythons.is_dir() else ():
        if child.name.startswith(".staging."):
            shutil.rmtree(child, ignore_errors=True)


commands = {"meta": meta, "release": release, "receipt": receipt, "collect": collect}
commands[sys.argv[1]](*sys.argv[2:])
PY
}

write_command() {
  local release="$1" bash_path temporary
  # /bin/bash first: the package already starts install.sh that way, and it outlives a
  # Homebrew or PATH bash that may be removed later.
  if [ -x /bin/bash ]; then bash_path=/bin/bash; else bash_path="${BASH:-}"; fi
  case "$bash_path" in /*) ;; *) bash_path="$(command -v bash 2>/dev/null || true)" ;; esac
  case "$bash_path" in /*) ;; *) fail "bash was not found; agent-bios runs its commands with bash" ;; esac
  no_newline "the bash path" "$bash_path"
  mkdir -p "$COMMAND_DIR"
  if [ -e "$COMMAND" ] || [ -L "$COMMAND" ]; then
    if [ -L "$COMMAND" ] || ! grep -qxF "$COMMAND_MARK" "$COMMAND" 2>/dev/null; then
      fail "$COMMAND already exists and was not written by this installer (an npm installation or your own file). It was left as is; move it aside and run this command again."
    fi
  fi
  temporary="$COMMAND.$$.tmp"
  {
    printf '#!/bin/sh\n%s\n' "$COMMAND_MARK"
    printf '# Written by the agent-bios install command; rerun that command to update or repair.\n'
    printf '# Program files: %s. Remove the program with: sh %s/uninstall.sh\n' "$ROOT" "$ROOT"
    printf 'AGENT_BIOS_PYTHON=%s\n' "$(quote "$PYTHON")"
    printf 'AGENT_BIOS_INSTALL_COMMAND=%s\n' "$(quote "$INSTALL_COMMAND")"
    printf 'export AGENT_BIOS_PYTHON AGENT_BIOS_INSTALL_COMMAND\n'
    printf 'exec %s %s "$@"\n' "$(quote "$bash_path")" "$(quote "$release/install.sh")"
  } >"$temporary"
  chmod 755 "$temporary"
  mv -f "$temporary" "$COMMAND"
}

write_uninstaller() {
  local temporary="$ROOT/uninstall.sh.$$.tmp"
  {
    printf '#!/bin/sh\n'
    printf '# Removes the agent-bios program the install command placed in this folder.\n'
    printf '# First `agent-bios uninstall` removes the work environment it deployed (personal\n'
    printf '# instructions, learning and session records are kept); --program-only skips that.\n'
    printf '# Then the command file, if unchanged, and this folder go. No Python outside it is touched.\n'
    printf 'set -eu\n'
    printf 'root=%s\ncommand=%s\ncommand_sha256=%s\n' "$(quote "$ROOT")" "$(quote "$COMMAND")" "$(quote "$COMMAND_SHA256")"
    printf 'profiles() {\n'
    profile_candidates | while IFS= read -r candidate; do printf '  printf "%%s\\n" %s\n' "$(quote "$candidate")"; done
    printf '}\n'
    cat <<'SH'
case "${1:-}" in "" | --program-only) ;; *) echo "usage: sh $root/uninstall.sh [--program-only]" >&2; exit 2 ;; esac
[ -f "$root/installation.json" ] || { echo "agent-bios: $root holds no installation record; nothing was removed" >&2; exit 1; }
if [ "${1:-}" != --program-only ] && [ -x "$command" ]; then
  "$command" uninstall || { echo "agent-bios: the work environment was not removed, so the program is kept to retry with" >&2; exit 1; }
fi
if [ -f "$command" ] && [ ! -L "$command" ]; then
  if command -v shasum >/dev/null 2>&1; then actual=$(shasum -a 256 "$command" | cut -d' ' -f1)
  elif command -v sha256sum >/dev/null 2>&1; then actual=$(sha256sum "$command" | cut -d' ' -f1)
  else actual=$(openssl dgst -sha256 -r "$command" | cut -d' ' -f1); fi
  if [ "$actual" = "$command_sha256" ]; then rm -f "$command"; echo "agent-bios: removed $command"
  else echo "agent-bios: $command changed since installation and was kept" >&2; fi
fi
# The PATH block the install command added, and only that block.
profiles | while IFS= read -r file; do
  [ -f "$file" ] && grep -qxF '# >>> agent-bios PATH >>>' "$file" || continue
  case "$file" in
    */conf.d/agent-bios.fish) rm -f "$file" ;;
    *) sed '/^# >>> agent-bios PATH >>>$/,/^# <<< agent-bios PATH <<<$/d' "$file" >"$file.agent-bios.$$" \
         && cat "$file.agent-bios.$$" >"$file" && rm -f "$file.agent-bios.$$" ;;
  esac
  echo "agent-bios: removed the PATH lines it added to $file"
done
rm -rf "$root"
echo "agent-bios: removed $root"
SH
  } >"$temporary"
  chmod 755 "$temporary"
  mv -f "$temporary" "$ROOT/uninstall.sh"
}

# The npm installation a release from before this route still needs, run as the
# earlier bootstrap ran it.
npm_fallback() {
  local version="$1" missing=""
  command -v npm >/dev/null 2>&1 || missing="npm (with Node.js 18+)"
  if ! { command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 12))' </dev/null 2>/dev/null; }; then
    missing="${missing:+$missing and }python3 3.12+ on PATH"
  fi
  [ -z "$missing" ] || fail "agent-bios $version predates installation without npm and needs $missing, which this machine lacks. Install them and run this command again, or rerun it once a newer release is published."
  note "agent-bios $version predates installation without npm; installing it with npm as before"
  npm install --global "agent-bios@$version" </dev/null
  command -v agent-bios >/dev/null 2>&1 \
    || fail "agent-bios was installed, but 'agent-bios' is not on PATH. Add npm's global bin directory ($(npm prefix --global 2>/dev/null || echo '<npm prefix>')/bin) to PATH, then run: agent-bios install"
  note "installed agent-bios $version with npm"
  note "next, deploy the work environment in a terminal:  agent-bios install"
}

PATH_BEGIN='# >>> agent-bios PATH >>>'
PATH_END='# <<< agent-bios PATH <<<'

# The startup file a new terminal of the user's shell reads.
profile_file() {
  case "${SHELL##*/}" in
    zsh) printf '%s\n' "${ZDOTDIR:-$HOME}/.zshrc" ;;
    bash) if [ "$(uname -s)" = Darwin ]; then printf '%s\n' "$HOME/.bash_profile"; else printf '%s\n' "$HOME/.bashrc"; fi ;;
    fish) printf '%s\n' "${XDG_CONFIG_HOME:-$HOME/.config}/fish/conf.d/agent-bios.fish" ;;
    *) printf '%s\n' "$HOME/.profile" ;;
  esac
}

# Every file a block may have been added to, for uninstall.sh to look in.
profile_candidates() {
  printf '%s\n' "${ZDOTDIR:-$HOME}/.zshrc" "$HOME/.bash_profile" "$HOME/.bashrc" "$HOME/.profile" \
    "${XDG_CONFIG_HOME:-$HOME/.config}/fish/conf.d/agent-bios.fish"
}

# macOS and many Linux desktops start terminals without ~/.local/bin on PATH, so the
# command would be "not found" in every new terminal. One marked block is appended to
# the shell's startup file -- once, and uninstall.sh removes exactly that block.
# AGENT_BIOS_NO_MODIFY_PATH=1 prints the line instead of adding it.
# An agent-bios this bootstrap did not write, found on PATH: usually the npm package.
# It is never removed here; the user is told which one runs and how to keep one.
other_command() {
  local found target
  found="$(command -v agent-bios 2>/dev/null || true)"
  case "$found" in "" | "$COMMAND") return 1 ;; esac
  target="$found"
  if [ -L "$found" ]; then target="$(readlink "$found" 2>/dev/null || printf '%s' "$found")"; fi
  case "$target" in
    */node_modules/agent-bios/*) OTHER_REMOVAL="npm uninstall -g agent-bios" ;;
    *) OTHER_REMOVAL="remove or rename $found" ;;
  esac
  OTHER="$found"
}

add_to_path() {
  local file line
  OTHER=""; OTHER_REMOVAL=""
  other_command || true
  case ":${PATH:-}:" in
    *":$COMMAND_DIR:"*)
      if [ -n "$OTHER" ]; then
        warn "another agent-bios comes first on PATH ($OTHER) and was left as is, so it is what 'agent-bios' runs; this installation is $COMMAND. To keep one: $OTHER_REMOVAL"
      fi
      return 0 ;;
  esac
  file="$(profile_file)"
  case "$file" in
    *.fish) line='fish_add_path -g "$HOME/.local/bin"' ;;
    *) line='case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) export PATH="$HOME/.local/bin:$PATH" ;; esac' ;;
  esac
  if [ "${AGENT_BIOS_NO_MODIFY_PATH:-}" = 1 ]; then
    note "$COMMAND_DIR is not on PATH, and AGENT_BIOS_NO_MODIFY_PATH=1 leaves $file alone. Add this line to it:"
    printf '  %s\n' "$line"
  elif [ -f "$file" ] && grep -qxF "$PATH_BEGIN" "$file"; then
    note "$file already adds $COMMAND_DIR to PATH"
  elif {
    mkdir -p "$(dirname "$file")" &&
    { [ ! -s "$file" ] || [ -z "$(tail -c 1 "$file")" ] || printf '\n'; } >>"$file" &&
    printf '%s\n# Added by the agent-bios install command; %s/uninstall.sh removes it.\n%s\n%s\n' \
      "$PATH_BEGIN" "$ROOT" "$line" "$PATH_END" >>"$file"
  } 2>/dev/null; then
    note "added $COMMAND_DIR to PATH in $file (AGENT_BIOS_NO_MODIFY_PATH=1 skips this)"
  else
    warn "$file could not be changed; add this line to your shell's startup file:"
    printf '  %s\n' "$line"
  fi
  note "new terminals find agent-bios; in this one, run:  export PATH=\"$COMMAND_DIR:\$PATH\""
  if [ -n "$OTHER" ] && [ "${AGENT_BIOS_NO_MODIFY_PATH:-}" != 1 ]; then
    warn "another agent-bios is installed at $OTHER and was left as is. New terminals run this installation instead, because $COMMAND_DIR now comes first on PATH. To keep one: $OTHER_REMOVAL"
  fi
}

main() {
  exec </dev/null
  umask 022
  case "$(uname -s)" in
    Darwin | Linux) ;;
    *) fail "this bootstrap installs on macOS and Linux. Windows has its own PowerShell command." ;;
  esac
  case "${HOME:-}" in /*) ;; *) fail "HOME must be an absolute path" ;; esac
  no_newline HOME "$HOME"
  for tool in curl tar mkdir mktemp mv rm sed grep cut tr wc chmod; do
    command -v "$tool" >/dev/null 2>&1 || fail "$tool is required and was not found"
  done

  ROOT="${AGENT_BIOS_INSTALL_ROOT:-$HOME/.local/share/agent-bios-standalone}"
  case "$ROOT" in /?*) ;; *) fail "AGENT_BIOS_INSTALL_ROOT must be an absolute path" ;; esac
  no_newline AGENT_BIOS_INSTALL_ROOT "$ROOT"
  ROOT="${ROOT%/}"
  COMMAND_DIR="$HOME/.local/bin"
  COMMAND="$COMMAND_DIR/agent-bios"
  REGISTRY="${AGENT_BIOS_REGISTRY:-https://registry.npmjs.org}"
  REGISTRY="${REGISTRY%/}"
  case "$REGISTRY" in
    https://?* | http://127.0.0.1:* | http://localhost:*) ;;
    *) fail "AGENT_BIOS_REGISTRY must be an HTTPS address" ;;
  esac
  REQUESTED="${AGENT_BIOS_VERSION:-latest}"
  case "$REQUESTED" in
    latest) ;;
    "" | *[!0-9A-Za-z.-]*) fail "AGENT_BIOS_VERSION must look like 1.2.3" ;;
  esac

  WORK="$(mktemp -d "${TMPDIR:-/tmp}/agent-bios-install.XXXXXX")"
  trap 'rm -rf "$WORK"' EXIT
  mkdir -p "$ROOT"
  if ! mkdir "$ROOT/.lock" 2>/dev/null; then
    holder="$(cat "$ROOT/.lock/pid" 2>/dev/null || true)"
    if [ -n "$holder" ] && kill -0 "$holder" 2>/dev/null; then
      fail "another agent-bios installation (process $holder) is running in $ROOT"
    fi
    rm -rf "$ROOT/.lock"; mkdir "$ROOT/.lock"
  fi
  printf '%s\n' "$$" >"$ROOT/.lock/pid"
  trap 'rm -rf "$WORK" "$ROOT/.lock"' EXIT

  resolve_python
  note "using Python $PYTHON"
  write_helper

  fetch "$REGISTRY/agent-bios/$REQUESTED" "$WORK/version.json"
  "$PYTHON" -I "$WORK/helper.py" meta "$WORK/version.json" "$REGISTRY" "$REQUESTED" >"$WORK/version.txt"
  { read -r VERSION; read -r TARBALL; read -r INTEGRITY; } <"$WORK/version.txt"

  RELEASE="$ROOT/releases/$VERSION"
  if [ -f "$RELEASE/install.sh" ] && [ "$(cat "$RELEASE/.agent-bios-release" 2>/dev/null || true)" = "$INTEGRITY" ]; then
    note "agent-bios $VERSION is already here; checking the command and the work environment"
  else
    note "downloading agent-bios $VERSION"
    fetch "$TARBALL" "$WORK/package.tgz"
    status=0
    "$PYTHON" -I "$WORK/helper.py" release "$WORK/package.tgz" "$INTEGRITY" "$VERSION" "$ROOT/releases" \
      >"$WORK/release.txt" || status=$?
    if [ "$status" = 3 ]; then
      npm_fallback "$VERSION"
      # Nothing of this route was installed; leave no empty program root behind.
      rm -rf "$ROOT/.lock"
      rmdir "$ROOT/releases" "$ROOT" 2>/dev/null || true
      return 0
    fi
    [ "$status" = 0 ] || exit "$status"
    read -r RELEASE <"$WORK/release.txt"
  fi

  write_command "$RELEASE"
  COMMAND_SHA256="$(sha256_of "$COMMAND")"
  "$PYTHON" -I "$WORK/helper.py" receipt "$ROOT" "$VERSION" "$INTEGRITY" "$PYTHON" "$PYTHON_KIND" \
    "$COMMAND" "$COMMAND_SHA256" "$INSTALL_COMMAND" >"$WORK/previous.txt"
  PREVIOUS="$(cat "$WORK/previous.txt")"
  write_uninstaller
  "$PYTHON" -I "$WORK/helper.py" collect "$ROOT" "$VERSION" "$PREVIOUS"
  note "installed agent-bios $VERSION as $COMMAND"

  add_to_path

  state="${AGENT_BIOS_STATE_DIR:-$HOME/.local/share/agent-bios}"
  if [ -f "$state/runtime/private-install.json" ]; then
    note "refreshing your work environment; saved choices and personal instructions are kept"
    "$COMMAND" install --non-interactive >"$WORK/refresh.log" 2>&1 \
      || { cat "$WORK/refresh.log" >&2; fail "the program is installed, but refreshing the work environment failed; run: agent-bios install"; }
    note "work environment refreshed"
  elif [ "${AGENT_BIOS_NO_LAUNCH:-}" = 1 ] || ! { [ -t 1 ] && { : </dev/tty; } 2>/dev/null; }; then
    note "next, deploy the work environment in a terminal:  agent-bios install"
  else
    note "opening first-time setup"
    "$COMMAND" install </dev/tty || warn "setup did not finish; run agent-bios install to resume"
  fi
}

main "$@"
