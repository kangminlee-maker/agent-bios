# Fixed Windows installation address

The installation site makes the same work environment easier to acquire on a
new Windows machine. It preserves the existing environment selection, personal
state and installation authority boundaries.

The public entry point is `https://kangminlee-maker.github.io/agent-bios/`.
Its `install.ps1` path serves a first stage generated for one published release:
it downloads that release's bootstrap asset and invokes it only after its SHA256
matched the pinned value. `bootstrap.json` records the promoted release, the
bootstrap SHA256 and the first stage's own SHA256. The index provides the short
commands, `irm <address>/install.ps1 | iex` for PowerShell and the same program
behind `powershell -c` for the Command Prompt and the Run box.

## Which release it serves

`install-site.json` is `{"follow": "npm-latest"}`: the site serves the newest Windows
script release of the npm registry's latest version whose release run succeeded, a
stable release above every preview. Until that version has one, it keeps serving the
newest older one; it never serves a version newer than npm's. A run counts for a tag only
when its ref name is the tag, it was a tag push or a manual run, and it ran the commit the
tag names now, because a branch can carry a tag's name. Following never moves the site
back to an older release than the public `bootstrap.json` names: npm's latest moving
backwards, or a newer release losing its qualification, fails the deployment instead,
and rolling back is a hold set on purpose. The bootstrap digest is
that release's `checksums.json` value, and the builder downloads the asset again and
refuses a mismatch. The deployment's `build` job resolves this once and hands the
resulting tag and digest to every later job, so the jobs that qualify, serve and verify
judge the same release. `bootstrap.json` records it under `windows_resolution`.

**An npm release reaches Windows through `.github/workflows/windows-follow.yml`.** It is
scheduled every 30 minutes, but GitHub runs scheduled workflows best-effort: on
2026-11-30 it fired twice in a day. So after `npm publish`, run it once by hand, and
rely on the schedule only as the fallback for a missed run:

```bash
gh workflow run windows-follow.yml -R kangminlee-maker/agent-bios --ref main -f dry_run=true   # the decision only
gh workflow run windows-follow.yml -R kangminlee-maker/agent-bios --ref main
```

It runs `packages/windows/follow-npm-release.py`:

1. When npm's latest version has no `windows-script-v<version>-preview.<n>` tag, it reads
   the commit the published tarball names in `provenance.json` (after npm's SHA-512
   check, and only from a clean pack that `main` contains), tags it
   `windows-script-v<version>-preview.1`, and runs the release workflow on that tag. A
   tag the workflow token creates starts no push run, so the release workflow accepts a
   manual run whose ref is the named tag as publishing that existing tag.
2. When a qualified release of npm latest exists and the public `bootstrap.json` names
   another, it starts the installation address workflow on `main`.
3. When a tag of npm latest exists without a successful run and none is running, it
   fails and names the tag. It never mints a second tag: a build that fails the same way
   every time would otherwise leave a tag behind every half hour. It fails the same way
   when serving npm latest would move the site back to an older release.
4. When `install-site.json` is a hold, it does nothing.

A later preview of the same version (a Python pin move, a builder fix) is still pushed by
a person, as `windows-script-v<version>-preview.<n+1>` on a commit with the npm release's
application files; the next tick serves it once its release run succeeds.

To hold the site on one release instead, whatever npm serves, set `install-site.json` to
exactly a tag and its final bootstrap digest (taken from the release's `checksums.json`,
never a mutable latest URL) and push to `main`. Restoring `{"follow": "npm-latest"}`
resumes following.

Before deploying, the installation address workflow runs every published Windows command
against the built site served locally (`packages/windows/check-install-site.ps1`), from a
Restricted execution policy in Windows PowerShell 5.1, PowerShell 7 and the Command
Prompt. It then deploys only the generated distribution files, downloads the public
script anonymously, verifies the first stage's digest, parses it with Windows PowerShell
5.1 and runs the same commands against the public address. A run dispatched from another
branch qualifies the site and does not deploy.

Pages uses the GitHub Actions build type and the `github-pages` environment.
Only the designated publishing branches should be admitted by that environment.
The workflow needs `pages: write` and `id-token: write` for its deployment job;
it has no release-publication permission. No custom domain is configured.

A failed public check requires inspecting the deployment; it does not roll back
automatically. To roll back deliberately, set a hold on the previous release and
redeploy. CDN caches can briefly retain the previous complete, pinned script.

## Initial trust

The short command trusts the HTTPS Pages origin for its initial downloaded
script. A deployment-time digest check proves that the promoted asset matched
the recorded release, not that each caller independently verified it. Keep the
version-specific, caller-verified command available on the release page for
people who need that contract. Older release pages may require a separate hash
comparison; the site does not rewrite their immutable assets or release notes.

For a preview release the first stage prints a warning and supplies
`-AcceptUnsignedPreview` itself: promoting a preview to this address is the
deliberate acceptance, and the version-specific release command keeps the explicit
flag. The first stage is evaluated as text, so the execution policy does not apply
to it; it relaxes the policy for the current PowerShell process before it invokes
the saved bootstrap, the machine's saved policy is not edited, and a domain-imposed
policy still refuses. The bootstrap is invoked as a file, so a stable release's own
signature check runs as it does from the release command. Moving this address from
preview to stable changes only the first stage: it then supplies no flag.
Endpoint-protection products can treat evaluating downloaded text as suspicious;
the version-specific release command, which saves and checks the file before
invoking it, is the alternative on a machine that refuses it.

## macOS and Linux

The same address serves `install.sh`, generated from `packages/posix/install.sh` with
the public command and the private Python pin (`packages/posix/python-runtime.json`)
filled in, ASCII only. It needs no npm, Node.js or preinstalled Python: it reads the
registry's version document, extracts the npm tarball only after it matches the
document's SHA-512, binds an existing CPython 3.12+ or downloads the pinned
python-build-standalone build (size and SHA-256 checked), writes `~/.local/bin/agent-bios`,
adds that folder to the shell's PATH when it is missing, and opens setup. A release
whose `package.json` lacks `"agentBiosStandalone": 1` is installed with npm as before,
or refused with the missing prerequisite named. User-facing detail is in
`docs/macos-linux.md`; the design is under `design/posix-install/`.

**No agent-bios version is pinned here, and that is the difference between the two
routes.** The Windows bootstrap carries the release assets' own digests, so which
release it installs is part of what it verifies, and a Windows release has to exist
before the address can follow npm to it. This one resolves the registry's latest at install time and checks the tarball the
way npm does, so publishing to npm needs no action on this site. What it pins is the
private Python, because nothing else vouches for that download; changing the pin is
an edit to `python-runtime.json`, which the builder holds to one build per supported
machine.

## The private Python pins

Both routes download a pinned CPython where no usable one exists:
`packages/posix/python-runtime.json` (python-build-standalone) and
`packages/windows/python-runtime.json` (python.org's embeddable zip), on one series. The
Windows series also fixes which approved Python a machine may reuse, because the bundled
dependencies are built for it. The Windows pin also names `publisher_identities`, which the
bootstrap approves Python files by. Each identity pairs a root thumbprint with the
publisher's own identity-validation usage: four numbers under `1.3.6.1.4.1.311.97` that
Microsoft's identity-verified signing service writes into every certificate it issues to
that publisher. The Python Software Foundation's certificates last three days, so pinning a
certificate would approve one release only. The builder fails when an identity signs no
file of the pinned runtime, or when it does not sign `python.exe`. Files outside an identity
are approved by the certificates the builder reads from them.
`packages/check-python-pins.py` holds the pins' structure
in the commit hook, and `.github/workflows/python-pins.yml` runs it daily with `--online`:
it fails when upstream has a newer fix of the series or the series has reached end of
life, and discloses a security-only series and a fix without a Windows binary. To move a
pin, take each size and SHA-256 from two upstream sources (the release's `SHA256SUMS` and
GitHub's asset digest; python.org's release-file API and a download), push, and let the
installation address workflow qualify it. A POSIX pin reaches users at that deployment.
A Windows pin is inside the Windows release, so it reaches users with the next one: the
next npm release, or a preview pushed for the current version.

Before deployment, `qualify-posix` runs `packages/posix/check-install-site.py` on
Linux x86_64 and ARM64 and on Apple silicon and Intel macOS: the checkout is packed
into a loopback registry, the built site is served locally, and the published command
is pasted from a PATH without python, node or npm. The cases cover a downloaded and
a reused Python, deployment and `verify` through the bound interpreter, a rerun, the
PATH block, removal, a tampered tarball, a release without the marker and a foreign
command file. After deployment, `verify-posix` waits for the public script to match
the checkout's bytes and runs the same cases through it, plus one `--live` case
against the real registry's latest. The loopback cases install this checkout, so
only that case says whether the published release already takes this route; until a
release declares `agentBiosStandalone: 1` it reports that the command still needs npm.
After publishing such a release, dispatch this workflow (or run the script with
`--live`) to see the route on.
