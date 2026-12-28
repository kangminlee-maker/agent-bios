---
created_at: 2026-12-28T14:18:00+09:00
head: 92566056
kind: design
supersedes: none
---

# A Claude launch hands its text by file, and Windows refuses a command line it cannot start

## Purpose

A worker on native Windows who starts a configured launch has to get a session. Two
reports said they did not: a launch ended before its host started (#40), and the
command line a launch composed was longer than Windows takes (#41). This record holds
what was measured, what was weighed, and what the launch does now. The Codex host
keeps its command line; `FINDINGS.md` F-52 holds what is open there.

## What was measured

The Windows qualifications start each shipped preset on a stand-in host in the two
forms a host CLI is installed in: a program, and an npm `.cmd` shim
(`packages/windows/launch_check.py`). On the Windows workflow runner:

- Run 52225790407: every launch with an instruction snapshot, a dry run included,
  ended with `AttributeError: module 'signal' has no attribute 'SIGHUP'`
  (`wrappers/codex_protocol.py` `raise_on_termination`). The handler is now installed
  for the signals the platform has.
- Run 52227395674, with that fixed: every dry run passed. `solo` on a program started
  with the arguments the dry run composed, at 25,694 and 26,214 characters. The other
  presets on a program failed in `CreateProcess` with WinError 206 at 105,432 to
  110,892. No preset started on the shim, whose line is held to 8,191.
- Run 52232934107, with the text handed by file: the four presets started on both
  forms with the arguments the dry run composed, at 431 to 617 characters. Forwarded
  to the shim, `what & why > x | y ^ z` and `say "quoted" & done` reached the host as
  typed, and `a&b`, `see "the & part" here` and `100% sure` were refused before it
  started.

On Claude the length sat in two arguments: `--agents`, which held the instruction
snapshot once per child tier, and `--append-system-prompt`, which held it once more.

Claude Code 2.1.358, real sessions:

- `--append-system-prompt-file` applies in a print and in an interactive session.
  Given twice, the last file applies; a file and an inline value both apply. A session
  started with it has the text again when it is resumed.
- An agent of a `--plugin-dir` plugin is named `<plugin>:<agent>`; the plain name does
  not reach it. The file's body is the child's system prompt, and its `model`,
  `effort` and `tools` hold: a `workhorse` child of a Haiku session ran on the Sonnet
  its file names, and a `sweep` child listed Read, Glob and Grep as its tools.
- A user-level agent of the same plain name stays listed beside the plugin's, and the
  plain name reaches it. `--disallowedTools "Agent(<name>)"` takes the plain name off
  the list and refuses a spawn of it, and leaves `<plugin>:<name>`. Given beside a
  `--disallowedTools` of the user's, both hold.
- A skill named in an inline definition's `skills` reaches the child as a user message
  at the start of its conversation, not as its system prompt.
- `--agents` reads a file in print mode only, and an `--add-dir` folder's agents need
  that folder trusted and give the session access to it (documentation).

## Options weighed

- **Child tiers as agents of a session plugin.** The instruction text stays the
  child's system prompt, as it was. The child's agent type gains the plugin's name.
- **Child tiers in a folder added with `--add-dir`.** The plain names stay. The folder
  needs its own trust entry, gives the session file access and loads its skills and
  commands.
- **Short inline definitions that preload a plugin skill.** The plain names stay. The
  text moves from the child's system prompt to a user message.
- **Inline definitions and a `SubagentStart` hook that adds the text.** The text
  arrives as added context, and a hook becomes part of every launch.

Two frontier reviewers of different model families judged the options from one
packet that held the measurements and no preference. Both chose the session plugin:
it is the one option that keeps where the text sits in the child, and it leans on
documented behaviour alone. Both named the same strongest failure: on a machine with
user-level agents named `frontier`, `workhorse` or `sweep`, a session that spawns the
plain name gets that agent, with its own model and tools and without the launch's
text, and nothing reports it. The launch denies the plain names for the session, so
that spawn is refused. Both said to leave the Codex host for a change of its own and
to refuse, before a host starts, what its installed form cannot take.

One reviewer would refuse every quotation mark and every `& | < > ^` in an argument
for a `.cmd` host until a shim showed them arriving whole. The rule built reads
quotation marks the way cmd.exe does, and the Windows qualification forwards prompts
of both kinds to the shim to hold it.

## What a launch does now

- `compose_argv` writes the files of one Claude launch into a folder under the state
  root, `sessions/launches/<digest>`, named by the digest of the files' names and
  text: `system-prompt.md`, and for a preset that delegates, a plugin `tier` with one
  `agents/<tier>.md` per child definition the launcher projected. The session gets
  `--append-system-prompt-file` and `--plugin-dir`. The launcher's projection
  (`project_args`) is as it was; a launch without private instructions still hands
  the inline definitions.
- A dry run names the folder and writes nothing. A launch writes it once, and writes
  it again where it finds it changed. A resumed session is started only while the
  folder holds what its name says; a session pinned before this replays the arguments
  it recorded.
- The session's prompt ends with the child agent types, `tier:frontier`,
  `tier:workhorse` and `tier:sweep`, and `--disallowedTools` denies the three plain
  names for the session.
- Child definitions the user forwards stay on the command line. A forwarded
  `--append-system-prompt-file` is refused, since Claude applies one.
- Before a host starts, `start_refusal` holds the command line to what Windows takes
  for the host's form: 32,766 characters for a program, 8,191 less an allowance for a
  `.cmd` or `.bat`. For those it also refuses an argument cmd.exe would read as its
  own syntax: `& | < > ^` outside quotation marks, and a percent sign or a control
  character anywhere. The refusal names the form, the length and the limit, for a dry
  run as for a launch.

## What a user sees

- In a session of a private installation, the child tiers are listed as
  `tier:frontier`, `tier:workhorse` and `tier:sweep`. User-level agents named
  `frontier`, `workhorse` or `sweep` are not listed in such a session and cannot be
  spawned in it. Up to 0.21.5 the launch's inline definitions stood in their place
  under the same names.
- A Codex installed by npm on Windows is a `.cmd` shim, and its launch is refused with
  the length and the limit until the backend command names the program.

## Not established

- No Codex launch was run on Windows.
- The exclusion's `--settings` and a review server's `--mcp-config` still hold JSON on
  the command line. The Windows rule covers them; neither was started through a shim.
- Claude Code versions other than 2.1.358.
- The stand-in shim is one line, `"%~dp0stub-host.exe" %*`. npm's shim holds more
  lines around the same forward.
