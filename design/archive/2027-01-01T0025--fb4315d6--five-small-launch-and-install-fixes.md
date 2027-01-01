---
created_at: 2027-01-01T00:25:00+09:00
head: fb4315d6          # the commit the content was true at
kind: review
supersedes: —
---

# Five small launch and install fixes

This round closes F-47, F-74 and F-77 of `FINDINGS.md`, and one item each of F-78 and F-79.

## A dry run of a resume starts nothing (F-74)

`--dry-run --resume-session ID` prints the command the resume would start, the last line as JSON as every
dry run has it, and the folder it would start it in. The resume and its preview read the pin and build the
command with one function. The preview starts no host, recovers no activation and writes nothing, so what
only the host can answer (the plugin check, the hook check, the version an exclusion needs) is left to the
resume, and a session whose activation a resume would first recover has no pin to preview yet. Refusing the
two options together was the other way; a person who types them asks what would be started.

## A relative private root is refused (F-77)

The store, the installer, the app connection and the launcher refuse a relative `AGENT_BIOS_STATE_DIR`, and the
first three a relative `AGENT_BIOS_INSTRUCTIONS_DIR`, and name the absolute path it stands for. The first
version made such a value absolute where it was read. Its review named what that leaves: the session's own
commands inherit the variable and run in other folders, so a `learn` inside a resumed session writes to a
store of its own; taking `..` out no longer matches the paths 0.21.8 recorded; and taking it out after a link
names another folder than the system does. A value that is refused has one meaning for every process.

An empty value is refused too, without naming a path, because it stood for the current folder. `--state-dir` and
`--user-dir` may stay relative: a command reads them once, from the folder it is run in. Only what a variable gives
is judged: with a relative `HOME` and neither variable set, the default places follow `HOME` as they did. The
distill driver asks the installer for the hosts' homes without these variables, which its own flags override.

A person who has such a value sets the path the message gives. An installation or a session recorded under the
relative name is then read from the folder it was recorded in, as before; an update records absolute paths. Where
the relative value held `..`, `verify` and `uninstall` refuse the old record until that update has run.

## An author-only guide reaches a session from a checkout alone (F-47)

`session-distill-workflow.md` declares `audience: author`. The store leaves such a packaged guide out of what a
selection delivers when the package root holds no `gates/`, which is the question the launcher asks before it
offers the author's preset. The inventory keeps the guide, so a migration recognises the copy an earlier
release wrote. It is listed as switched off, and switching it on is refused with the reason. A saved selection or
switch that names the guide itself is kept, and each launch says among its unavailable instructions why it is left out. A person's own
guide is theirs, whatever it declares.

## The app connection waits as the other folders do (F-78)

`register` publishes its folder through `rename_folder`.

## The install summary names PowerShell on Windows (F-79)

The report of the shell connection carries the shell it is in. Where that is PowerShell, the summary says that
typing the name alone works in a PowerShell window, and that Command Prompt and Git Bash have no connection. It
names the command for each of the two: Git Bash does not add `.cmd` to a name, so there it is
`agent-launch.cmd claude`. That was read from how the shells look up a name and not run.

## What was run

- A test for each, which failed on fb4315d6.
- In a temporary home, an installation 0.21.8 made under a relative root was refused under that name, then updated,
  verified and uninstalled under the path the message gave.
- The launcher with a stand-in Claude: the preview called no host and changed no file under the state directory.

## What was not run

Windows, a real Claude or Codex session, and a desktop app.
