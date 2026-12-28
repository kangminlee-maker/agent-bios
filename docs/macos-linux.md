# macOS and Linux installation

The one-line `curl ... | bash` command in the [README](../README.md#in-a-terminal)
installs agent-bios on macOS and Linux. It is the installation page's command and
appears there verbatim.

The command needs `curl`, `tar` and `bash`, which macOS and the usual Linux
distributions already have. It does not need npm, Node.js or a preinstalled Python.
Model host CLIs such as Claude Code and Codex remain separate programs, which setup
offers to install.

## What the command does

1. It finds a Python. An existing `python3` that is CPython 3.12 or newer, and not a
   virtual environment, is used. Otherwise a pinned CPython 3.14 build from
   python-build-standalone is downloaded into agent-bios's own folder, after its size
   and SHA-256 match the values pinned in the script. Builds are pinned for Apple
   silicon and Intel Macs and for x86_64 and ARM64 Linux with glibc; on musl Linux
   (Alpine), install CPython 3.12+ with the package manager first.
2. It reads the latest release from the npm registry and downloads that package. The
   package is extracted only if it matches the registry's SHA-512, the same check npm
   makes.
3. It writes the `agent-bios` command to `~/.local/bin`, the folder where agent-bios
   also puts `agent-launch`. The command runs every later Python step under the
   interpreter from step 1, so a different or missing `python3` on PATH does not
   matter afterwards.
4. When `~/.local/bin` is not on PATH, it appends one marked block to your shell's
   startup file: `~/.zshrc` for zsh, `~/.bash_profile` on macOS or `~/.bashrc` on
   Linux for bash, a file in `~/.config/fish/conf.d` for fish, otherwise `~/.profile`.
   New terminals then find `agent-bios`. The terminal that ran the command keeps its
   old PATH; the command prints the line that updates it.
5. It opens first-time setup. When a work environment already exists, it refreshes
   it instead, keeping saved choices and personal instructions. Either way, where
   your login shell is zsh and you have not turned the connection off, it connects
   the shell: `claude` or `codex` typed alone in a new terminal opens the launcher
   ([Shell connection](advanced-launch.md#shell-connection)). bash and fish have no
   connection; type `agent-launch claude` there. Setup's summary says what was
   done; a refresh prints no summary, and `agent-bios shell` shows the connection.

Releases up to 0.20.1 predate this route. For those, the command installs with npm
as before when npm and `python3` 3.12+ are present, and otherwise says which of them
is missing.

## Options

`curl | bash` passes no arguments, so options are environment variables placed in
front of `bash`: replace the final `bash` of the command with, for example,
`AGENT_BIOS_NO_MODIFY_PATH=1 bash`.

| Variable | Effect |
| --- | --- |
| `AGENT_BIOS_VERSION=x.y.z` | install that release instead of the latest |
| `AGENT_BIOS_PYTHON=/path/to/python3` | use this interpreter (CPython 3.12+) |
| `AGENT_BIOS_PRIVATE_PYTHON=1` | use the pinned Python even when one is installed |
| `AGENT_BIOS_NO_PYTHON_DOWNLOAD=1` | stop instead of downloading a Python |
| `AGENT_BIOS_NO_MODIFY_PATH=1` | print the PATH line instead of adding it |
| `AGENT_BIOS_NO_LAUNCH=1` | do not open setup afterwards |
| `AGENT_BIOS_INSTALL_ROOT=/path` | program folder (default `~/.local/share/agent-bios-standalone`) |
| `AGENT_BIOS_REGISTRY=<HTTPS address>` | npm registry to read (default: the public npm registry) |

## Update and removal

Running the install command again is the update. It installs the latest release beside the
current one, switches the command to it and refreshes the work environment.
`agent-bios update` prints the command.

`agent-bios uninstall` removes the deployed work environment, as on every route.
To remove the program as well:

```bash
sh ~/.local/share/agent-bios-standalone/uninstall.sh
```

It runs `agent-bios uninstall` first (`--program-only` skips that), then removes
the `agent-bios` command if it is unchanged, the PATH block it added, and the
program folder with its private Python. Personal instructions, learning records,
session records and any Python installed outside that folder are kept.

## Existing installations and limits

An `agent-bios` command in `~/.local/bin` that this command did not write, such as
an npm installation whose prefix is `~/.local`, is left untouched and the run stops.
An npm installation elsewhere stays installed, and the command says which of the two
`agent-bios` a terminal now runs: when it adds `~/.local/bin` to PATH, new terminals
run this installation, and when `~/.local/bin` is already on PATH behind npm's folder,
the npm one keeps running. Keep one of them, for example with
`npm uninstall -g agent-bios`, so updates reach the one you use.

The zsh shell connection reads `claude`'s subcommands with the `python3` your
terminal finds. On a Mac with no Python of its own it says so and starts `claude`
without the permission flag.

The install-site workflow runs this command on Linux x86_64 and ARM64 and on Apple
silicon and Intel macOS runners, from a PATH without python, node or npm, before and
after each deployment. Machines whose management software restricts which programs
run are not covered by those runners; there, `AGENT_BIOS_PYTHON` selects an approved
interpreter instead of the downloaded one.
