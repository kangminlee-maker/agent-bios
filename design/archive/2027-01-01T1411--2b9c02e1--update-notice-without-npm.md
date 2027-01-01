---
created_at: 2027-01-01T14:11:00+09:00
head: 2b9c02e1          # the commit the content was true at
kind: review
supersedes: —
---

# The update notice on Windows and without npm

This closes what the round before left of F-50 of `FINDINGS.md`: Windows never asked, and the macOS and Linux
install command needs no npm, so a machine without it asked nobody.

`compose/install_page.py` reads the version the project's installation page installs on Windows. `install.sh update
--check` uses it where there is no npm, and `compose/native_cli.py`, the entry Windows runs, always. The page
changes to a release once its Windows build has passed its checks, so on Windows no version is announced that
cannot be installed yet; on macOS and Linux without npm the notice can come that much later than the release.

The owner had allowed a daily lookup at npm. Asking the page instead was put to the owner as a question of its own,
with what it shows GitHub (the machine's network address), and approved.

## What changed with it

- `agent-bios update` exists on Windows, where the launcher's notice names it. It prints the install command to an
  installation that command made. The review found that the setup program's copy and a checkout got it too, where
  it would have added a second copy; they are told to update the way they were installed.
- The launcher starts `update --check` through `host_platform.cli_argv`, the one place that knows each system's
  entry, without a console window on Windows, and from the home folder. The release's folder was the choice of the
  round before; Windows refuses to rename or remove a folder a process runs in, and the home folder holds no
  project's `.npmrc` either. `install.sh` read `package.json` with `python -c`, which imports from the folder it
  runs in, so a `~/json.py` was run and stopped the lookup; the review found it, and the call now has `-I`.
- Both commands write the record where `AGENT_BIOS_UPDATE_CHECK_STATE` names it, as the launcher reads it.
- `gates/check-endpoints.py` admits the one address, which is derived from `package.json`'s repository.
- `cli_argv` runs the bash on PATH where there is no `/bin/bash`; the review found that the launcher, which looked
  up bash itself before, would have stopped asking there without a word.
- The page is read with the system's certificates where Python holds none, as python.org's Python on a Mac does
  not until its own command has been run. A repository that is not on GitHub has no page: `<owner>.github.io` would
  be someone else's. Both are the review's findings.
- An npm that is there and gives no answer is not replaced by the page: a registry the user configured decides.

## What was run

- The tests in `compose/test_instructions_update.py` failed before the change and pass after it, the page being a
  stand-in. The module run by hand read 0.21.8 from the real page, npm's latest that day.
- `packages/windows/script-smoke.py` gained a check that the installed launcher shows its version and its
  background lookup leaves a record.
