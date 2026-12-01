# Windows native installation

The Windows build provides a per-user installer and `agent-bios.exe` with its own
Python runtime. Node.js, npm, a system Python installation and WSL are not required
for the Instructions library and setup. Model host CLIs remain separate dependencies.

Run the Windows x64 setup executable, then open setup from the final page or the
Start menu. A newly opened PowerShell can run `agent-bios install` or
`agent-bios instructions`. Existing terminal processes need restarting to pick up
user PATH changes. The installer does not change PowerShell execution policy or
intercept bare model commands.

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

The installed commands are static signed wrappers, `agent-bios.ps1` and
`agent-launch.ps1`, that read a local deployment binding and run the bundled
application through the bound interpreter. Beside each one the installer writes a
generated `.cmd` shim, because Windows does not treat `.ps1` as executable: without
the shim the PATH entry serves PowerShell alone and `agent-bios` is unavailable in
the Command Prompt, the Run box, and to any program that spawns a command. The
shim is generated rather than shipped since Authenticode cannot sign a `.cmd`; its
bytes are fixed and recorded in the deployment's ownership inventory, so a modified
shim is refused exactly like a modified command. `agent-bios uninstall` removes owned
commands, shims, shortcuts and the owned PATH entry; private instructions, session
records and any preexisting Python are retained.

This route is qualified on the Windows workflow runner in PowerShell 5.1 and 7
with runner-only test signing, and the release workflow re-runs that
qualification on the exact assets before it publishes them and then verifies
the published command anonymously. Validation on a policy-managed machine is a
separate step that no workflow establishes. Executable code still runs:
PowerShell, curl and Python, plus native modules inside the dependency bundle.
Migration of an existing EXE installation into this route is refused rather
than attempted.
