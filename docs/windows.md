# Windows native installation

The Windows build provides a per-user installer and `agent-bios.exe` with its own
Python runtime. Node.js, npm, a system Python installation and WSL are not required
for the Instructions library and setup. Model host CLIs remain separate dependencies.

Run the Windows x64 setup executable, then open setup from the final page or the
Start menu. A newly opened PowerShell can run `agent-bios install` or
`agent-bios instructions`. Existing terminal processes need restarting to pick up
user PATH changes. The installer does not change PowerShell execution policy.
`agent-bios install` connects PowerShell, so that `claude` or `codex` typed alone
opens the launcher ([Shell connection in PowerShell](#shell-connection-in-powershell)).

Re-running the installer updates program files. `agent-bios install` refreshes the
private library while retaining saved selection and personal authoring. Removing
the application removes its owned PATH entry; private instructions and session
records remain in the user's home. Windows and WSL have separate homes and stores.

The native build is experimental until the Windows workflow's artifact and lifecycle
checks pass for the exact candidate. Fixture tests do not establish live host login,
model execution, app skill discovery or interactive Korean IME behavior. Native
hooks and the shell-based multi-model worker adapters require separate Windows
qualification. File contents are flushed; process-recovery tests are not proof of
power-loss durability on Windows.

## Starting a model host

`agent-launch` starts the host by the file `PATH` resolves its command to, and that
file's form sets what the command line may hold. A program takes 32,766 characters. Where
`PATH` gives the `codex.cmd` that npm writes, the launcher starts the Codex program inside
npm's package in its place, so a Codex installed through npm takes as much. Any other
`.cmd` shim runs under `cmd.exe`, which takes 8,191, for the
command line and again for the shim's own last line, and reads `& | < > ^` outside
quotation marks, and `%` anywhere, as its own syntax. The shim's last line holds more
than the arguments: in the longest form npm writes, its folder twice and the values
of `COMSPEC` and `PATHEXT`. The
check allows twice the folder's length and 500 characters for that, which is an
estimate with room to spare for the values Windows ships; a line that passes it and
still exceeds what `cmd.exe` takes ends with `cmd.exe`'s own message. Every start of a
session's host is checked against the form found: a configured launch, the Vanilla
preset, a launch with no preset and a resumed session, and for Claude the two
questions a launch asks first, its version and whether it accepts a plugin. A command
line the host cannot take is refused before the host is started with it: with the
form, the length and the limit, or with the character `cmd.exe` would read as syntax
and the argument that holds it; `--dry-run` refuses the same way. A refused launch may
have stored its instruction snapshot by then. The path of the shim itself may hold
none of those characters in any position, since a shim names its folder on a line
without quotation marks; such a host is refused before anything is asked of it.

Three things the check does not look at. `cmd.exe` with delayed expansion turned on
also reads `!`; it is off unless a machine's settings turn it on. A Codex behind another
`.cmd` shim is asked for its version and its protocol schema by lines of their own, the
second with a folder under the temporary directory in it (`FINDINGS.md` F-52). And the
reviewers that `agent-launch --review` starts are started outside this check.

A Claude launch of a private installation hands its instructions by file, so its
command line is a few hundred characters on both forms. A Codex launch holds its
instructions on the command line, at 25,000 to 30,000 characters with the default
selection of instructions, where a Korean letter counts as one. That fits a program and
passes what a shim takes, so such a launch is refused for a Codex that another package
manager installed behind a `.cmd` file, and for an npm package that holds its program
elsewhere (`FINDINGS.md` F-52). The length turns on the instructions installed and selected: on an installation in the default
selection mode, `--instructions-domains none` left `solo` at 5,981 characters, which
starts, and the presets that delegate at 7,958 to 9,085, which are refused. A
prompt forwarded to a shim may hold `&`, `|`, `<`, `>` or `^`
where `cmd.exe` reads them inside quotation marks: in a prompt that holds a space,
after an even number of the prompt's own quotation marks. `%` is refused in any
position.

What a session is told to type, such as the start of a review, is one line that
PowerShell and Git Bash read alike: a Codex session types into PowerShell, and a Claude
session into either. Paths in it go with `/`, and one that needs quotes has them behind the
drive (`C:/'Users/My Name/…'`), which both shells start as a program. The native review route
names a `.sh` file, which PowerShell does not run (`FINDINGS.md` F-53).

## Version and updates

The launcher shows the installed version and, once a day, asks the installation page which
release it installs on Windows now ([Version and update notice](recovery.md#version-and-update-notice)).
In an installation the PowerShell command made, `agent-bios update` prints that command, which
run again installs the release. A copy from the setup program or a checkout is told to update
the way it was installed.

## App defaults on native Windows

[App defaults](advanced-launch.md#app-defaults) give sessions started without the
launcher one preset's child tiers and the saved instruction selection. On native
Windows a Claude session the launcher starts reads their text in addition to the
launcher's own delivery, and one line on stderr says so. An update by the script
installer does not show a refused write of them; `agent-bios app defaults status`
shows their state.

## Shell connection in PowerShell

`agent-bios install` puts one marked block into the profile of Windows PowerShell 5.1
and of PowerShell 7, and `claude` or `codex` typed alone in a new PowerShell window
then opens the launcher. [Advanced launch](advanced-launch.md#shell-connection) says
when install writes the block, what it leaves alone and how `agent-bios shell remove`
and `agent-bios shell restore` turn it off and on. The Command Prompt and Git Bash
have no connection; type `agent-launch claude` in the first and `agent-launch.cmd claude`
in Git Bash, which does not add `.cmd` to a name.

The block is the one thing agent-bios installs that PowerShell reads as a script, so
it is written only where the execution policy a new session will have runs local
scripts. That policy is the first one defined among the machine's group policy, the
user's group policy, the user's own setting and the machine's setting; a policy given
to one process is not counted. Where every scope is undefined, which is how Windows
PowerShell 5.1 comes on a Windows client, PowerShell refuses scripts and nothing is
written.

The block leaves `claude` and `codex` the commands they are and binds no key. It
wraps `PSConsoleHostReadLine`, the function a PowerShell console calls for each line
you type, which PSReadLine, the line editor, defines. When the line is `claude` or
`codex` alone, `AGENT_LAUNCH_TUI` is not `0` and `agent-launch` is found through
`PATH`, PowerShell runs `agent-launch claude` or `agent-launch codex` in its place.
The screen and the line editor's history keep what you typed, and `Get-History` holds
the command that ran. Every other line runs as typed, so a call with arguments, a
pipe, a redirection or an assignment reaches the CLI exactly as it does without the
block, and so does every call from a script. An alias or a function you have named
`claude` or `codex` stays yours: the line runs it.

`codex` alone also runs as typed where `codex` is a `.cmd` or `.bat` file the launcher
would have to start through `cmd.exe`. The launcher hands Codex its instructions on the
command line, and that line is longer than `cmd.exe` takes for such a file
([Starting a model host](#starting-a-model-host)), so a launch of a preset that
carries instructions would be refused. The block reads the first file PowerShell
finds for `codex` among programs; a Codex installed as a program or through npm opens
the launcher.
`agent-launch codex` still opens the launcher with either form, and its Vanilla
preset starts a Codex that npm installed.

The block acts in a PowerShell console that has the line editor, whatever its key
bindings and its edit mode are. A window without PSReadLine has no connection: the
PowerShell ISE, a session PowerShell starts for a screen reader, and a session that
application control holds to the constrained language mode. A profile line after the
block that defines `PSConsoleHostReadLine` anew takes the connection off. In those
places type `agent-launch claude`.

## Script distribution with an approved Python

A second Windows route installs agent-bios as scripts and data without a custom
EXE launcher or an EXE installer. It targets organizations whose application
control permits PowerShell and CPython but blocks unrecognized executables. The
Windows workflow builds and exercises this route on every change; the Windows
script release workflow publishes it as a GitHub release whose page carries the
one-line PowerShell command for that exact release.

The repository's GitHub Pages installation page also provides a short command at
a fixed address: `irm <address>/install.ps1 | iex` in PowerShell, or the same
program behind `powershell -c` from the Command Prompt and the Run box. The address
serves a generated first stage, not the release bootstrap. Evaluated as text, the
first stage is not subject to the execution policy. It downloads the served
release's bootstrap from its immutable release asset, refuses it unless its SHA-256
matches the value pinned inside, relaxes the execution policy for the current
PowerShell process only, and invokes the checked file in that session, so the
installed commands work there at once; from the Command Prompt they work in a new
window. Because `irm | iex` cannot pass arguments, the installer's options are
environment variables: `AGENT_BIOS_INSTALL_ROOT` installs into another folder and
`AGENT_BIOS_NO_LAUNCH` skips opening setup. For a preview release the first stage
prints a warning and supplies `-AcceptUnsignedPreview` itself. The older form of
the command, which saves the address's script and invokes it with that flag, runs
the same first stage.

This convenience command trusts the HTTPS site for the first stage; it does not
check that script's hash before execution. The fixed address follows the npm
registry's latest version: it serves that version's Windows script release once
the release has passed its qualification and post-publication checks, and the
previous release until then. A release that has not passed is never served, and
the served tag is listed in the page's `bootstrap.json`.
Endpoint-protection products can treat evaluating downloaded text as suspicious.
On a managed machine that refuses it, use the release page's command, which saves
the bootstrap and checks it before invoking the file.

The same page carries a `curl` one-liner for macOS and Linux. That route is not
this Windows distribution: it installs the published npm package, which needs
Node.js and python3 already present, and then names the command that deploys the
work environment rather than opening its chooser over a pipe.

Releases come in two channels. A stable release is Authenticode-signed with the
project's release signing identity. Copy the version-specific command from its
release page: the command carries the SHA-256 of that final bootstrap and the
approved signer thumbprint, and checks both before invoking the saved script.
The generic latest URL is not an execution command: a moving asset cannot match
a fixed digest indefinitely. Release publication generates the command only after
all script signing is complete.

A preview release is published as a prerelease without a signing identity. Its
bootstrap refuses to run unless the caller adds `-AcceptUnsignedPreview`, and
it prints a warning when accepted; the manifest and asset hashes pinned inside
the script are still enforced. New preview release pages carry a tag-pinned command with that flag and a
bootstrap digest check before execution. Older preview pages may require the user
to compare the published bootstrap digest separately; their assets are not rewritten. Each published
command relaxes the execution policy for one PowerShell process, because a machine
nobody configured refuses scripts under the default Restricted policy. Neither
that relaxation nor anything installed edits the machine's saved policy, and a
policy imposed by a domain still refuses: the invocation's own error names it.

After caller-side verification, the bootstrap verifies the pinned release manifest
and dependent archives before running downloaded application or runtime code. It reuses an approved
CPython 3.14 x64 installation found on the machine, or provisions the pinned
official embeddable runtime into an application-private folder. An installed Python
of another series is not reused, because the bundled dependencies are built for one.
A Python file is approved by the signer of its own signature, and Windows must report
that signature valid. python.org's CPython is approved by the Python Software
Foundation's publisher identity, so any release of the series qualifies, including one
deployed by IT. The other files of the pinned runtime are approved by the certificates
the release pins. The signer is read from the file itself because Windows may report an
installed catalog's signer for the same bytes. Neither an
existing Python nor its packages are modified. The bootstrap adds the command
directory to the current PowerShell session, so `agent-bios` and `agent-launch`
work without reopening the terminal; other open terminals are unaffected.

The installed commands are `agent-bios.cmd` and `agent-launch.cmd` in `bin`, the
directory the installer adds to the user's PATH. Each is one line that runs the bound
Python on the release's `compose/windows_command.py`. That file checks the deployment
binding: the release and interpreter it names, the interpreter's SHA-256, and the saved
private roots against the caller's environment. It then runs the application. The
commands run no PowerShell script, so the execution policy applies to neither of
them. PowerShell, the Command Prompt, the Run box and any program that spawns a command
reach the same file, including a machine whose group policy turns script execution off.

Two cases shaped this:
- Up to 0.21.0 a signed PowerShell wrapper sat beside each cmd file, and PowerShell
  picks a `.ps1` over a `.cmd`, so a new window's default Restricted policy refused
  `agent-bios`.
- A per-run policy bypass is the pattern security products flag, and group policy
  overrides it.

A command file names its interpreter and release, so the installer writes it and
records its digest. A Python outside the installation is named through `%LOCALAPPDATA%`
and similar folder variables, or by its 8.3 name, because cmd reads a batch file in
the console's code page. A path none of these can name in plain ASCII is refused at
installation, with `-PrivateRuntime` as the way forward. An update from 0.21.0 removes
its PowerShell wrappers from `bin` only while they are still the files that release
wrote.

An organization may update the CPython it deployed in place, for example from 3.14.10
to 3.14.11 in the same folder. The installation records the approval rules it applied.
At the next command, a changed external Python is checked against them inside the bound
Python, without PowerShell:
- its own signature, read through the Windows signature API;
- CPython of the series, 64-bit x64;
- the application probe.

If all pass, the command prints a notice and records the new file. Otherwise it refuses
with the reason and names the installer as the repair. These checks run inside the Python
that has already started, so they keep the installation's record true; the filter before
anything runs is the installation itself. A changed private runtime is refused, because
it is the installation's own copy.

The Start menu shortcuts open `agent-bios.cmd`. `agent-bios uninstall` removes owned
commands, shortcuts and the owned PATH entry; private instructions, session records and
any preexisting Python are retained.

Inside PowerShell, output captured from these commands, as in `$x = agent-bios status`,
is decoded with `[Console]::OutputEncoding`, and text piped into them is encoded with
`$OutputEncoding`, which Windows PowerShell 5.1 sets to ASCII. Set both to UTF-8 first
when the text may hold characters outside the console's code page. Output shown in the
window is unaffected.

This route is qualified on the Windows workflow runner in PowerShell 5.1 and 7
with runner-only test signing, and the release workflow re-runs that
qualification on the exact assets before it publishes them and then verifies
the published command anonymously. Validation on a policy-managed machine is a
separate step that no workflow establishes. Executable code still runs:
PowerShell, curl and Python, plus native modules inside the dependency bundle.
Migration of an existing EXE installation into this route is refused rather
than attempted.
