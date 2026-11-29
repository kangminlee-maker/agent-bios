---
created_at: 2026-11-29T19:30:00+09:00
head: d36f784a
kind: design
supersedes: none (extends 2026-09-15T1042--7b9f1ed--approved-python-bootstrap-design.md)
---

# The Windows address follows npm, and both private Pythons move to 3.14

## Purpose

A worker on a new Windows machine acquires the team's work environment from one fixed
address. Until now that address moved only when a person tagged a Windows release and
merged a pointer change, so each npm release left Windows behind: 0.20.0 and 0.20.1 were
skipped for weeks. Following npm keeps every platform on the same environment the day it
is published, which is the continuity the product exists for; it changes no selection,
personal state or authority boundary on the machine.

The private Python pins decide what a machine without a usable Python runs. They never
update on the user's machine, so a security fix reaches nobody until a pin moves. The
3.13 pins had fallen behind without anything saying so.

## Decisions (owner, 2026-11-29)

1. **Python 3.14 on both platforms**, Windows included. 3.13 is security-only and
   python.org publishes no Windows binaries after 3.13.17, so the Windows pin could not
   reach 3.13.18. 3.14 takes bugfix releases until 2027-10 and security fixes until
   2030-10. Consequence named to the owner before choosing: on Windows an approved 3.13
   installation is no longer reused, because the bundled dependencies (jsonschema's
   rpds-py) are compiled for one series; such a machine downloads the 3.14 embeddable
   runtime, or, where policy forbids a private runtime, needs IT to deploy 3.14.
   Rejected: keeping Windows on 3.13 (no further fixes), accepting both series (two
   dependency sets, twice the Windows qualification).
2. **The Windows address follows npm automatically** (option B).

## Mechanism

- `install-site.json` is `{"follow": "npm-latest"}`. `build-install-site.py` resolves it
  to the newest Windows script release of npm's latest version whose release run
  succeeded (stable above preview; newest older release until one exists; never a newer
  version), takes the bootstrap digest from that release's `checksums.json`, checks
  `release.json` names the version, and re-downloads the asset against the digest. A tag
  and digest in the file is a hold. The deployment's build job resolves once and passes
  the pin to qualification and verification jobs.
- `windows-follow.yml` (every 30 minutes, and by hand with a dry run) runs
  `follow-npm-release.py`: current / serve / wait / release / attention. `release` tags
  the commit the npm tarball's `provenance.json` names, after the SHA-512 check, only for
  a clean pack that `main` contains, and dispatches `release-windows.yml` on that tag.
  `release-windows.yml` now treats a manual run whose ref is the named tag as publishing
  an existing tag, because a tag the workflow token creates starts no push run.
- Only `-preview.1` is minted automatically. A tag without a successful run and none
  running is `attention`: the run fails and names it, and nothing is retried.
- The Windows Python series has one home, `packages/windows/python-runtime.json`: the
  builder derives the dependency ABI and fills `__AGENT_BIOS_PYTHON_SERIES__` in the
  bootstrap's approved-Python checks.
- `packages/check-python-pins.py`: structure in the commit hook; currency daily from
  `python-pins.yml`, failing on a newer fix of the series or an end-of-life series.

## What changed about trust

A promotion used to pass through a reviewed commit of the tag and digest. Now the digest
comes from the release's own `checksums.json`, written by the release workflow of this
repository, and the deployment re-checks the asset against it; no person reviews it per
release. The trust anchor is unchanged in kind (whoever can push tags to this repository
can already publish a Windows release), but the human look between release and address is
gone. A hold restores it for any period.

## Not established

- The `release` path (tag creation by the workflow token, dispatch on a tag, the wait)
  first runs at the next npm publication; on this branch it was exercised only through
  its controls and a dry run against the real state, which decided `current`.
- Whether a repository ruleset would refuse a tag created by the workflow token is
  unknown until then; that run would end in `attention` with the API error.
- The Windows 3.14 build is exercised by `windows.yml` on this branch; Exosphere-managed
  behaviour of the 3.14 embeddable runtime is not.

## Revisit when

- A stable (signed) channel exists: following should then prefer it, which the ranking
  already does, and minting should consider whether signing can be unattended.
- A build fails at `attention` more than rarely: automatic retry would then be worth its
  tag noise.
- 3.15 or later becomes the series Ubuntu LTS and Homebrew both ship, or 3.14 leaves
  bugfix status (2027-10); the daily check discloses the latter.
