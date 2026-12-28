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
  forms with the arguments the dry run composed, at 431 to 617 characters in the
  installer's qualification and 483 to 695 in the script distribution's. Forwarded
  to the shim, `what & why > x | y ^ z` and `say "quoted" & done` reached the host as
  typed, and `a&b`, `see "the & part" here` and `100% sure` were refused before it
  started.
- Run 52234774781, with the plain tier names denied: the same launches, at 431
  characters for `solo` and 675 to 683 for the presets that delegate in the
  installer's qualification.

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
- A dry run names the folder and writes nothing. A launch writes it once, under a
  name of its own beside it and then by one rename, and names it to the host by its
  absolute path, since the host reads it from the folder the session runs in. Where
  something else stands under the folder's name, a folder that was changed or
  emptied or a file or link in its place, the launch stops and names the path, for
  its owner to move away: it moves, replaces and removes nothing it finds there. The
  name is the digest of the files, so nothing comes to stand there by chance; a folder
  another launch of the same files published meanwhile is the one this launch wanted
  and is used.
- A resumed session is started only while the folder holds the files its name says
  and nothing else, and the folder is read once more after Claude has validated the
  plugin; that is the last look at the folder, and the session's record is prepared
  after it. A session composed before a launch had files holds its instruction text
  inline, in `--append-system-prompt`: a prompt file it names is one the user
  forwarded, and its arguments are replayed as recorded. Any other session names one
  prompt file, the launch's, and is held to this state root's launch files, however
  the state root is spelled at the resume and wherever the name leads by then; a
  name recorded relative is read from the folder the host is started in.
- The session's prompt ends with the child agent types, `tier:frontier`,
  `tier:workhorse` and `tier:sweep`, and `--disallowedTools` denies the three plain
  names for the session.
- Child definitions the user forwards to a launch that projects none (`solo`) stay on
  the command line; a preset that delegates refuses a forwarded `--agents`, as before.
  A forwarded `--append-system-prompt-file` is refused, since Claude applies one. A
  `--disallowedTools` of the user's stays beside the launch's.
- Before a host starts, `start_refusal` holds the command line to what Windows takes
  for the host's form, in UTF-16 units: 32,766 for a program, and for a `.cmd` or
  `.bat` 8,191 less an allowance for the shim's own last line, twice the shim's folder
  and 500. For those it also refuses an argument cmd.exe would read as its own syntax:
  `& | < > ^` outside quotation marks, and a percent sign or a control character
  anywhere; in the shim's own path those characters are refused in any position. A
  refusal for length names the form, the length and the limit, and one for syntax the
  character and the argument that holds it. It holds for every start of a session's
  host: the session, a resume, and for Claude the plugin validation and the version
  question, in a dry run as in a launch, and for the launches that compose nothing
  (`exec_backend`: no preset, Vanilla, no private installation). A dry run with no
  preset and no terminal previews the default preset, so its line is that preset's.
  A launcher that stands alone, with no package beside it, has no rule and starts its
  host as it did.
- The allowance is an estimate. The shim npm writes (cmd-shim 9.0.2, in npm 12.0.2)
  ends with one line that holds, before the arguments, the values of `COMSPEC` and
  `PATHEXT`, the program and the script it forwards to, each under the shim's folder:
  about 200 characters and twice the folder with the values Windows ships. A longer
  `PATHEXT` adds its length; past the allowance, cmd.exe ends the launch with its own
  message.
- A preview of a learning session names the folder the session's prompt will be
  written in and an id of the length it will have, so it is refused where the launch
  would be.
- The folders of single activations (`runtime/activations/<id>`) are refused as links
  by the same test as the fixed state directories, a junction included.

## What a user sees

- In a session of a private installation, the child tiers are listed as
  `tier:frontier`, `tier:workhorse` and `tier:sweep`. User-level agents named
  `frontier`, `workhorse` or `sweep` are not listed in such a session and cannot be
  spawned in it. Up to 0.21.5 the launch's inline definitions stood in their place
  under the same names.
- A Codex installed by npm on Windows is a `.cmd` shim, and its launch is refused with
  the length and the limit until the backend command names the program.
- What names an agent by its plain name now means the user's agent, where it meant the
  launch's tier: `--settings '{"agent":"sweep"}'` selects a user-level `sweep` as the
  session's main agent, and a forwarded `--disallowedTools "Agent(sweep)"` no longer
  bars the tier, which `Agent(tier:sweep)` does. With the tier barred that way the
  session's prompt still names it.
- `AGENT_LAUNCH_DEBUG=1` on a launch prints the launcher's projection, with the inline
  child definitions, and not the arguments the host is started with; a dry run prints
  the arguments, and a resume prints neither.

## Not established

- No Codex launch was run on Windows.
- The exclusion's `--settings` and a review server's `--mcp-config` still hold JSON on
  the command line. The Windows rule covers them; neither was started through a shim.
- Claude Code versions other than 2.1.358.
- The stand-in shim is one line, `"%~dp0stub-host.exe" %*`. npm's shim holds more
  lines around the same forward; the allowance for its last line is read from the
  template npm writes it from, and no shim npm wrote was run on Windows.
- Codex is asked for its version and its protocol schema by lines the rule does not
  see (`wrappers/codex_protocol.py`), the second with a folder under the temporary
  directory in it; the reviewers `agent-launch --review` starts are outside the rule
  as well. `FINDINGS.md` F-52 holds both.
- A junction was not made on Windows: the tests give `Path.is_junction` its answer.
- Between a launch's last look at the folder's name and its rename, macOS and Linux
  let the rename take the place of an empty folder that came to stand there; Windows
  refuses a rename onto anything.
- A relative `AGENT_BIOS_STATE_DIR` (`FINDINGS.md` F-77): a session's pin holds the
  snapshot's path as the root was given, and whether a resume from another folder
  finds the session turns on where that path leads from there.
- A launcher beside a session module of another release. The launcher's own starts
  end where that module has no rule; a private launch or resume is started by that
  module, under the rules it has. A reviewer's simulation of Windows had a resume
  start unchecked with the session module of 0.21.5 beside this launcher. No
  installation of mixed releases was made.
- What the checks leave open, each seen by planting the opposite in a copy: the
  gate does not tell whether Claude Code or the stand-in answered for a plugin, nor
  count the presets it runs; the Windows check takes the stub's record of its
  arguments for what a host would act on, holds a prompt forwarded to a preset to
  the first and last of its arguments and not to the model between them, sees that
  a refused prompt started no session, the version question aside, and not which
  path refused it, and compares a launch with its own preview;
  the tests of the questions asked of a host hold that each is checked, not that the
  whole line is, and hold neither the refusal of a session that names two prompt
  files nor the reading of a folder once it is published; a learning preview is held
  to the path it prints, not to the order it is checked in.
- Where `sessions/launches` is a file or cannot be written, a launch ends with
  Python's own error and not with a message of the launcher's.
- Excluding the global instructions from a Claude session is refused for every
  Windows path (`FINDINGS.md` F-76).
- From the last reading of the launch folder to Claude's own reading of its files
  nothing holds them: a writer in that interval reaches the session.
- `cmd.exe` with delayed expansion turned on reads `!`; the rule does not look for it.
- A host file whose own path is longer than 260 characters, which Windows starts only
  where long paths are turned on; the rule does not look at it.
- Launch folders stay under the state root; nothing removes one.
- A plugin of the user's that is also named `tier`, beside the launch's.
