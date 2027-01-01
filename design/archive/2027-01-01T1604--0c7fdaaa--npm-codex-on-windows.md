---
created_at: 2027-01-01T16:04:00+09:00
head: 0c7fdaaa          # the commit the content was true at
kind: review
supersedes: —
---

# A Codex that npm installed starts with its instructions on Windows

This takes the npm case out of F-52 of `FINDINGS.md`, with the rule of F-79 that followed from it, and closes F-82.

npm writes `codex.cmd`, which runs node on `bin/codex.js`, which starts `codex.exe` inside the package of the
machine's processor. The limit that refused a launch is the one of `cmd.exe`, 8,191 characters; the program takes
32,766. The entry's own alternatives were a file under the Codex home, a session driven through `app-server`, and a
line in the docs that tells a person to name the program by hand. Finding that program is what the last one asks of a
person, and the launcher can do it: `resolve_command` is the one place a host command is resolved, so the session, the
questions asked before it and the reviewers all start the program.

- Where the program is not at the place npm's packages of 0.150.0 and 0.180.0 have it, the `.cmd` file stays the
  command and a launch too long for it is refused as before.
- `codex.js` tells Codex that npm manages it, by `CODEX_MANAGED_BY_NPM`, and Codex's update notice names npm by that.
  The start of that program sets the same variable, and with it `CODEX_MANAGED_PACKAGE_ROOT`, without which
  `codex doctor` reports the installation as broken; the review found the second. Only that start sets them: a
  Claude session beside it, and any other Codex started from there, is told nothing.
- The start script changes no `PATH` in 0.150.0, 0.163.0 and 0.180.0. Codex finds its own `rg.exe` from the place of
  its program.
- The launcher and the shell connection read `host_platform.py` of their own package by its path. In a session of an
  earlier release that release's module is the one loaded under the name, and it has no such place; also the review's.
- `codex` typed alone in PowerShell goes to the launcher where the program is there. The block holds the four relative
  places of it and no path of the machine.
- An argument on Windows is UTF-16, so a `-c` value is written there as it reads. The ASCII form, made for systems that
  hand an argument over in a locale's encoding, takes six characters for a Korean letter.
- `agent-bios learn` asked for jsonschema with `python -c`, which imports from the folder it is called in. The folder
  is now off the import path; a library in the person's own site folder still counts, which `-I` would leave out. The
  same holds for the dependency questions of `agent-bios setup` and for `launch/provision-venv.sh`, which the review
  named: the second starts Python with `-I`, its library being the environment's own. A `PYTHONPATH` with an empty
  entry still names the folder: the person's setting asks that of every Python they start.

The duplicate Codex delivery of F-80 is not part of this: every way out of it that Codex 0.180.0 offers costs something
the person has to weigh, and its configuration schema has no setting that leaves the home `AGENTS.md` out.

## What was run

- New tests failed before the change and pass after it.
- `packages/windows/npm-codex-check.py`, new and a job of its own in the Windows workflow: the real package installed by
  npm, each shipped preset that starts a session composed against it, and the text read back from that Codex by
  `config/read`. No account and no model call.
