---
created_at: 2026-12-01T13:20:00+09:00
head: b959f93e
kind: design
supersedes: none (extends 2026-12-01T0050--589a49d9--windows-python-approved-by-publisher-identity.md)
---

# Windows commands run the bound Python directly; no PowerShell runs after installation

## Purpose

A worker who installed the team's environment from the Windows address has to be able to
open any terminal and type `agent-bios` or `agent-launch`. On 2026-12-01 the owner's PC
installed 0.21.0-preview.3 and then refused `agent-bios` in every new PowerShell window
with PSSecurityException. This changes only how the installed commands start the
application. Selection, personal state, the private installer, and every authority
boundary on the machine stay as they were.

## What was found

- `bin` held a signed `agent-bios.ps1` beside a generated `agent-bios.cmd`. PowerShell
  resolves a bare name to a `.ps1` before a `.cmd` in the same directory. A client
  Windows's default policy is Restricted, which refuses every script file. The CI runner
  is Windows Server, whose default RemoteSigned allows local scripts, so no qualification
  saw it.
- Bare `claude` in cmd is npm's plain Claude; `agent-launch claude` is the composed
  launch. That is documented behaviour, not a defect.

## Options weighed with the owner

1. **cmd files run the bound Python directly (chosen, D-20261201-6dcf77).** No script
   file and no execution policy at run time. The binding checks that lived in two
   PowerShell copies move into Python, reusing `windows_deploy`'s own validators, and
   are tested off Windows.
2. **Move the scripts off PATH; the cmd shims run them with `-ExecutionPolicy Bypass`.**
   Implemented first and then dropped. A per-run bypass is what security products flag.
   Group policy overrides it. It also keeps the binding checks in three places.
3. **Set the user's policy to RemoteSigned at installation.** This changes a user
   security setting the product would then own, and fails under group policy like 2.

## What changed

- `compose/windows_deploy.py` writes `bin/agent-bios.cmd` and `bin/agent-launch.cmd` at
  installation and records their SHA-256 in `command_inventory`. Each file is one line:

  `(goto) 2>nul & "<python>" -I -X utf8 "%~dp0..\releases\<sha>\package\compose\runtime_entry.py" --dependencies "…\dependencies" --script "…\compose\windows_command.py" --root "%~dp0.." agent-bios %*`

  `(goto) 2>nul` ends the batch before Python starts. The rest of the line, already
  expanded, runs in the caller's context, and Python's exit status is the command's.
  Uninstall deletes the file and `bin` while Python runs. The first Windows run ended the
  line with `& exit /b`, and even that read the file again: "The system cannot find the
  path specified", exit 1.

  cmd decodes a batch line in the console's code page, so only printable ASCII is
  written literally. `_cmd_path` picks how to name the interpreter, in this order:
  1. inside the deployment, `%~dp0..`;
  2. a plain path as it is;
  3. under the user's folders, `%LOCALAPPDATA%`, `%APPDATA%` or `%USERPROFILE%`;
  4. otherwise its 8.3 name.

  A path none of these can name is refused before anything is written, with
  `-PrivateRuntime` named as the way forward. `%ProgramFiles%` is never used, because a
  32-bit cmd.exe expands it to `Program Files (x86)`.
- `compose/windows_command.py` is the command. Before running the application it checks
  that:
  - the root is an owned deployment;
  - the binding still names this release and this interpreter, by path and SHA-256;
  - the saved private roots are complete and agree with the caller's environment. That
    is `Deployment`'s own relocation refusal.

  It then sets those roots and `AGENT_BIOS_WINDOWS_BINDING` for its own process. It sends
  `agent-bios uninstall` to `windows_deploy`, `agent-launch` to `native_cli launch`, and
  everything else to `native_cli`.
- `packages/windows/commands/*.ps1` are deleted. The bundle carries no command script,
  and the bootstrap no longer checks command signatures. The bootstrap itself stays
  Authenticode-signed.
- Start menu shortcuts open `bin\agent-bios.cmd`.
- An update from the 0.21.0 layout is recognised exactly: names as keys, `commands_root`
  = `bin`, and the legacy shim bytes. Its wrappers are removed from `bin` only while
  their digest is still the recorded one. A changed wrapper refuses the update and is
  kept. `verify` names any `.ps1` in `bin`, because it would shadow a command in
  PowerShell.
- `packages/windows/check-install-site.ps1` accepts both layouts by requiring only
  `bin\agent-bios.cmd`. `install-site.yml` runs main's harness against the served
  release, which is preview.3 until 0.21.1 is followed.
- Release procedure (D-20261201-281a67): after `npm publish`, dispatch
  `windows-follow.yml` by hand. On 2026-11-30 its schedule fired twice in a day.

## A reused Python updated in place (D-20261201-edd752)

The run-time digest check stopped agent-bios whenever IT updated a reused CPython in
place. Identity approval made such Pythons reusable at all, so it became the common case.
The owner weighed three options:
- **A, chosen:** re-approve a changed file at the next command.
- **B:** stop until the installer is rerun.
- **C:** check only the series.

Inside A, the first implementation passed the bootstrap's functions to
`powershell -Command` as text. It was replaced before review. Python starting PowerShell
with code built from text is a pattern security products flag. On application-controlled
PCs, constrained-language PowerShell blocks the .NET calls, so the check would fail where
it is needed.

- The bootstrap writes the policy it applied (`series`, `publisher_thumbprints`,
  `publisher_identities`) to a file and passes it as `--python-approval`.
  `windows_deploy` validates it and records it in the binding as
  `python.approval`. A binding written before 0.21.1 has none, and its changed Python
  is refused as before.
- `Deployment.reapprove_python` runs under the transaction lock. It refuses a changed
  private runtime. It requires CPython of the series, 64-bit x64, from the running
  interpreter. It applies `windows_signer.assert_publisher` to the file and runs the
  application probe on it, then writes only the new digest.
- `compose/windows_signer.py` reads the file's own Authenticode signer with
  CryptQueryObject, CertGetCertificateChain and CertGetEnhancedKeyUsage. The status comes
  from WinVerifyTrust, which, like Get-AuthenticodeSignature, may answer from a catalog:
  on the runner `kernel32.dll` reads Valid with no signer of its own, and both readers
  refuse it. Revocation is not checked and nothing is retrieved: chain building uses
  Windows' cache, which installation's own chain build populated. `approves` restates
  Assert-Publisher's rule.
- On the runner, a file with bytes appended after its signature reads as NotSigned with
  no signer of its own in both readers, not as HashMismatch, and is refused. The readers
  agreed on 37 files, 34 approved (run 46626539188).
- Two readers of one rule is the accepted cost. The Windows smoke compares both readers
  field by field on real files and fails on any disagreement: `signer_agreement`. The
  unit tests pin the rule's comparisons on both sides.
- These checks run in the bound Python after cmd has started it. They keep the binding
  true; they are not a filter before execution. Installation is that filter.

## Costs accepted

- In PowerShell, captured output is decoded with `[Console]::OutputEncoding` and piped
  input is encoded with `$OutputEncoding`. The wrapper used to set both to UTF-8 for its
  own call; now the caller must when the text leaves the console's code page.
  `docs/windows.md` says so.
- A Python outside the deployment and the user's folders, on a non-ASCII path with no
  8.3 name, cannot be used as an external runtime.

## Verification

- Off Windows, `compose/test_instructions_windows_deploy.py` passes 50 tests. Each new
  check was then reverted alone, 24 mutations in all, and each made a named test fail.
  The mutations covered:
  - the `(goto) 2>nul` prefix, a trailing `exit /b`, a second line, and the shortcut
    target;
  - each path-naming rule, their order, `%` escaping, the ASCII rule, and the exclusion
    of `%ProgramFiles%`;
  - each refusal in `windows_command.prepare` and its usage check;
  - the bundle entry requirement, the legacy shim match, stale-wrapper removal, the
    modified-file refusal, and the shadow check.

  On the first pass the `%ProgramFiles%` exclusion and `%` escaping under a folder
  variable both survived. Each gained a test case.
- On Windows, `packages/windows/script-smoke.py` gains or changes these runs:
  - a Restricted PowerShell window runs `agent-bios --version` and gets exit status 2
    back for an unknown command;
  - cmd.exe, with only `bin` on PATH, does the same;
  - a machine with group policy `EnableScripts=0` refuses a bypassed script while
    `agent-bios` still runs;
  - the PowerShell and Python signature readers agree field by field on the pinned
    runtime's native files, an installed Python, a catalog-signed Windows file, a file
    whose signature fails, and an unsigned file;
  - a Python installed from 3.14.9 and overwritten in place with 3.14.10 is re-approved
    at the next command; the same file with bytes appended is refused and left unlinked.

  These results come from the Windows workflow run on this branch, not from this record.

## Not established

- The Python signature reader has run only on the Windows runner, against the files the
  smoke names.
- The in-place update is simulated by extracting 3.14.10 over 3.14.9. It is not an IT
  deployment tool's update.

- The owner's PC has not run this build yet.
- Group policy is simulated on the runner's registry, not delivered by a domain.
