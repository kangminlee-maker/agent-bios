---
created_at: 2026-12-01T00:50:00+09:00
head: 589a49d9
kind: design
supersedes: none (extends 2026-11-29T1930--d36f784a--windows-follows-npm-and-python-3.14.md)
---

# Windows approves Python files by their own signer, and python.org's CPython by its publisher identity

## Purpose

A worker on a new Windows machine takes the team's environment from one address. Where
no approved CPython of the series exists, the bootstrap downloads the pinned one, and
where IT has deployed one, it should be reused. On 2026-11-30 the owner's PC did neither:
the 0.21.0-preview.2 install stopped in "approved Python acquisition" with
"Signature approval failed for ...\python\vcruntime140.dll (Valid)". This changes how
Python files are approved and nothing else: no selection, personal state or authority
boundary on the machine moves.

## What was found

Read from the official 3.14.10 embeddable zip (SHA-256 `90905e64…`), outside Windows:

- `vcruntime140.dll` and `vcruntime140_1.dll` (14.51.36247.0) carry Microsoft's
  "Windows Software Compatibility Publisher" signature, certificate `2650247A…`, which
  preview.2's `release.json` approves. The PC read another signer for the same bytes.
- Windows PowerShell's `Get-AuthenticodeSignature` asks installed catalogs before the
  file's own signature, so a machine whose catalog lists those bytes is told the
  catalog's signer. The status stays `Valid`, which is the reported message. The runner
  that built the approved list and qualified it had no such catalog. On the PC itself
  this is not yet confirmed: a read-only check was given to the owner.
- The Python Software Foundation signs through Microsoft's identity-verified signing
  service. Its certificates last three days (`python.exe`: 2026-10-24 to 10-27;
  `libcrypto-3.dll`: 09-28 to 10-01) and come from different intermediates
  (`Microsoft ID Verified CS EOC CA 04`, `AOC CA 04`), so a pinned certificate approves
  one release. An installed 3.14 of another release, or one IT deploys, was never
  reusable, and the README's sentence about reuse held for 3.14.10 only.
- Every one of those certificates carries the same identity-validation usage,
  `1.3.6.1.4.1.311.97.608394634.79987812.305991749.578777327`, and descends from
  `Microsoft Identity Verification Root Certificate Authority 2020` (`F40042E2…`).
  `libffi-8.dll` is still signed by an earlier DigiCert-issued PSF certificate.

## Decision (owner, 2026-12-01)

Recorded as D-20261201-74e55e.

Approve the Python Software Foundation by its publisher identity: the root and its own
identity-validation usage. Chosen over keeping certificate approval and fixing only the
catalog reading, which would leave installed and IT-deployed CPython unreusable.

## Mechanism

- `packages/windows/python-runtime.json` names `publisher_identities`
  (publisher, root, eku). `packages/check-python-pins.py` refuses a pin without one, a root
  that is not an uppercase thumbprint, and an eku that is not four numbers under
  `1.3.6.1.4.1.311.97`. The arc's shorter values, such as `.1.0`, are in every
  certificate the service issues and would approve all of its customers.
- The bootstrap's `Get-FileSigner` reads the signer from the file's own signature
  (`X509Certificate.CreateFromSignedFile`), the root by building the chain from the
  certificates embedded in it, and the leaf's usages. `Assert-Publisher` approves a file
  when `Get-AuthenticodeSignature` reports it valid on this machine (by either route) and
  its own signer is a pinned certificate or carries a pinned identity under the pinned
  root. The refusal names the signer it read. Script signers keep `Assert-Signature`.
- The builder reads each runtime file with the same function, extracted from the
  bootstrap template. Files under an identity pin no certificate; others pin theirs,
  restricted as before to the PSF and Microsoft. The build fails when an identity signs
  no file, or does not sign `python.exe`. The build machine's own Python is no longer
  approved by name.

## What changed about trust

Approval widens from "the certificates seen at build" to "anything the PSF signs through
that identity", checked for CPython 3.14 x64 by the existing probe. That is the
"approved publisher" the 2026-09-15 design named. The pinned runtime's bytes are still
fixed by its SHA-256. A catalog no longer decides who signed a file. It can still make the
status valid for bytes whose own signature is not verified, but adding a catalog to a
machine takes administrator rights.

## Controls

- Windows CI (`script-smoke.py`):
  - A shadowed `Get-AuthenticodeSignature` answers for `vcruntime140*.dll` as that PC did.
    Against preview.2's bootstrap the control is expected to fail with the reported
    message, and with the fix to install.
  - The runner's own CPython, which no release pins, is reused.
  - A runtime whose identity names another usage or another root is refused, naming the
    Python Software Foundation.
- Offline (`compose/test_instructions_windows_release.py`):
  - The reader is one function and does not use the cmdlet.
  - Every runtime approval goes through `Assert-Publisher`.
  - The builder refuses an identity that signs nothing, and a `python.exe` outside every
    identity.
- `check-python-pins.py`: three structure controls.

## Not established

- That a catalog caused the owner's failure; the owner's check settles it.
- A run on a machine whose catalog really lists the runtime's DLLs; the CI control imitates
  the cmdlet's answer.
- Exosphere-managed behaviour, as before.

## Revisit when

- The PSF's identity changes (a new identity validation). The builder then fails on
  `python.exe`, and the pin moves after the new value is read from a release.
- Microsoft documents a different durable identity for its identity-verified signing
  service.
