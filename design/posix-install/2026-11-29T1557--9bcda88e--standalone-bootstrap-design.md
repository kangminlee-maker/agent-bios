---
created_at: 2026-11-29T15:57:00+09:00
head: 9bcda88e
kind: design
---

# macOS and Linux installation without npm, Node.js or a preinstalled Python

The public macOS/Linux command `curl -fsSL <site>/install.sh | bash` installs the
published npm release with `npm install --global`, so it needs Node.js 18+, npm and
a `python3` 3.12+ on PATH. The owner asked for the C step of the installation work:
the same one-line command with those prerequisites removed. Windows already reaches
this through a script route with a pinned application-private Python
(`design/windows-install/`). This record states the POSIX design and what it
deliberately leaves out. It serves the product purpose by making the same selected
work environment reachable for workers who have neither Node.js nor a recent Python,
without touching their native configuration.

## What stays

- The command and its address do not change. Only the script behind the address does.
- The package is the published npm tarball, not a second build. Node.js is not used at
  run time (`package.json` `bin` is `install.sh`), so npm was only the transport.
- "Latest" is resolved at install time, as before. The registry's version document
  names the tarball and its `dist.integrity` (SHA-512); the bootstrap checks the
  downloaded bytes against it, which is what npm itself does. Nothing is promoted per
  release, so the forgotten-promotion failure the npm bootstrap avoided stays avoided.
  `AGENT_BIOS_VERSION` installs an exact version instead.
- The private installer keeps owning everything after the package is on disk. It
  already copies the declared payload into its content-addressed release store and
  binds hooks, the Desktop bridge and the launcher to that copy.

## Interpreter binding

One rule, the same one the Windows route states: every child that runs Python uses
the interpreter the installation was bound to, never a later PATH lookup.

- `install.sh` runs Python as `$AGENT_BIOS_PYTHON` when that is set (it must be an
  absolute executable path), otherwise as `python3`. Unset keeps today's behaviour.
- The POSIX `agent-launch` launcher records the bound interpreter in the private
  install record (`launcher_runtime`, the field Windows already uses) and exports it,
  so the launcher and the shell adapters it starts use it. A record without the field
  regenerates today's launcher bytes, so existing receipts stay valid.
- The app bridge is the one caller of `install.sh` whose environment does not carry the
  variable: the app starts it. A registration made by a bound command records the
  interpreter in `bridge.json` (`python`), and the bridge exports it to its children and
  into the session runtime environment. An unbound registration records nothing, so npm
  installations keep resolving `python3` exactly as before.
- Hook commands and the Desktop bundle already name `sys.executable` absolutely.
- The dependency chooser reports the bound interpreter as the Python row, and the
  managed environment provisioner falls back to it before `python3`.

Known limit: the zsh connection reads `claude`'s subcommands with whatever `python3`
the interactive shell finds. Without one it already says so and starts `claude`
without the permission flag. It is left as that disclosed degradation.

## Bootstrap

The served script is generated from `packages/posix/install.sh` with the pinned runtime
table and the public command filled in, ASCII only. Its whole body runs from one
function, so `curl | bash` has parsed all of it before anything executes, and no child
reads the pipe. Downloads use `curl --fail --location` restricted to HTTPS; Python is
not used for network access because a downloaded runtime's certificate store is not
guaranteed to match the system's. Python does the local work: parsing the version
document, the SHA-512 check and a `filter="data"` extraction.

Interpreter resolution, mirroring the Windows options:

1. `AGENT_BIOS_PYTHON` names one; it must be CPython 3.12+ or the run stops.
2. Otherwise a `python3` on PATH is reused when it is CPython 3.12+ and not a virtual
   environment; its own `sys.executable` is recorded. The macOS Command Line Tools stub
   is not executed when the tools are absent, since executing it opens an installer.
3. Otherwise the pinned python-build-standalone CPython 3.13.18 (build 20261124,
   `install_only_stripped`) for the machine's triple is downloaded, checked against the
   pinned size and SHA-256, and extracted into the program root. Supported: arm64 and
   x86_64 macOS, x86_64 and aarch64 glibc Linux. musl Linux is refused with its reason.
   `AGENT_BIOS_PRIVATE_PYTHON=1` forces this, `AGENT_BIOS_NO_PYTHON_DOWNLOAD=1` forbids it.

Layout: program root `~/.local/share/agent-bios-standalone` (`AGENT_BIOS_INSTALL_ROOT`
moves it) with `releases/<version>/`, `python/<runtime id>/` and `installation.json`;
the command is `~/.local/bin/agent-bios`, the directory the private installer already
writes `agent-launch` into. The command is a generated `sh` script that exports the
bound interpreter and the install command, then runs the release's `install.sh` with
an absolute bash. An existing command file not written by this bootstrap is refused,
never replaced, and a different `agent-bios` earlier on PATH is named.

macOS and many Linux desktops start terminals without `~/.local/bin` on PATH, so the
command would be "not found" in every new terminal. The owner chose (2026-11-29) that
the bootstrap then appends one marked block adding it to the startup file of the
user's shell (`.zshrc`; `.bash_profile` on macOS and `.bashrc` on Linux for bash; a
fish `conf.d` file; otherwise `.profile`), at most once, and `uninstall.sh` removes
exactly that block. `AGENT_BIOS_NO_MODIFY_PATH=1` prints the line instead.

After deployment: an existing private installation is refreshed with
`agent-bios install --non-interactive` (saved selection retained); a first
installation opens `agent-bios install` on `/dev/tty`, unless `AGENT_BIOS_NO_LAUNCH`
is set or no terminal exists, in which case the next command is printed.

`agent-bios update` on this route prints the install command, since rerunning it is the
update. `agent-bios uninstall` keeps its meaning (the private deployment); the program
itself is removed by `<root>/uninstall.sh`, which removes only the command file whose
bytes it recorded and the program root, never an external Python.

## Transition

A published release honours the binding only if its `package.json` declares
`"agentBiosStandalone": 1`. 0.20.1 does not. For such a release the bootstrap performs
the previous npm installation when npm and a `python3` 3.12+ are present, and otherwise
stops and says which prerequisite the release still needs. The route therefore changes
nothing for anyone until a release carrying this change is published.

## Qualification

`install-site.yml` gains a pre-deployment POSIX job (Linux and macOS runners) that packs
the checkout, serves it from a loopback registry stub, and runs the built bootstrap from
a PATH holding no `python3`, `node` or `npm`: private runtime, reused interpreter, a
same-version rerun, a refused tampered tarball and the transition refusal. Each case
ends in the installed command doing `install --non-interactive` and `verify` through the
bound interpreter. The post-deployment job repeats the cases against the public script.
Policy-managed Macs (binary authorization) are not established by any runner.

## Closed alternatives

- Per-version GitHub release assets for POSIX: needs a promotion per release, the
  failure the current bootstrap exists to avoid, and a second build of the same bytes.
- Always downloading a private Python: a fixed interpreter, but a 25-35 MB download where
  a usable one exists, and it sidesteps an organisation's approved Python.
- Printing the PATH line without adding it, or asking first: the owner chose the
  automatic edit, since a newcomer who misses the printed line meets "command not
  found" in the next terminal; the marked block and its removal keep it reversible.
- Downloading with Python's urllib: depends on the downloaded runtime's CA paths.
- A bash-free POSIX entry like `compose/native_cli.py`: `install.sh` is the complete POSIX
  CLI, and bash is present on every supported system.
