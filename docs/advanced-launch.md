# Launch configuration

[← Overview](../README.md) · [Setup](setup.md) · [Instructions](instructions.md) · [Sessions](session-model.md) · [Recovery](recovery.md) · [Launch](advanced-launch.md) · [Understand!](understand.md)

Inspect settings before launching. Some Builder and internal-wrapper defaults use permission bypass. A configured review or registered hook is not evidence that it ran.

## Preflight and settings

The preflight keeps the current setup above each choice, supports the configured model
catalog and **Other**, and offers Builder presets, Software Engineer / Vanilla,
Session distill, Custom, Language, and **Instructions Studio**. Studio is the same backend as
`agent-bios instructions`: it searches and renders the library, edits Markdown and
consumption surface, and requires Preview then revision-bound Apply. Packaged
entrypoints validate and temporarily extract their included UI bundle before loading
Rich/Textual. A missing or corrupt bundle fails explicitly; no preinstalled Textual
environment is required. Interface catalogs change only human UI text;
model-consumed instructions remain English.

Every arrow-key TUI selection screen keeps the complete current setup in a fixed top
panel, followed by the highlighted option's description and the option list. Custom
opens a persistent settings hub for the main tier, review setup, host policy, global instruction files, and tier
bindings. Every edit returns to that hub; **Start with these settings** is the final
launch confirmation, while **Exit without launching** cancels it. When the numbered
launcher flow is selected with `--no-tui`, `b` is the back command. These controls configure an explicit
agent-bios launch; they do not restore global instruction installation. The
shell connection is controlled separately from the root **Shell connection** menu.

A backend command in a profile, `[backends.<host>].command`, is a name on `PATH`, an
absolute path or one that starts with `~`. A relative path such as `./bin/claude` is refused
when the profile is read, with the path it means in the current folder: the launch and each
reviewer read the profile from folders of their own.

In a review method that starts a registered tool, `{command}` is the path of that tool found at
the launch. Where the slot is a word of its own, in quotes or not, it is written so that the shell
reads that path, whatever it holds. Inside other text, such as a JSON value or a command in
quotes, the path goes in as it is, and the template owns its quoting. In a method of the launcher's
own reviewers the slot is a whole command: leave it without quotes.

## Tiers and restricted seats

Tier defaults come from the launch profile and the guides' Environment Binding
tables. Claude Haiku 4.5 has no effort parameter: its tier entry, native agent
definition and projected call omit it. SWEEP is one-rule-per-item read-only work.
As a main seat it disables child delegation and requires review off (for example,
Solo); a requested review needs a HELM or WORKHORSE main instead. Codex SWEEP mains
use a read-only sandbox; Claude SWEEP mains use restricted Read/Glob/Grep tools
and an empty, strict MCP configuration. Other main roles retain their selected
policies, and explicit personal model/effort overrides remain available.

## Global instruction files

Activated sessions include the user's global instruction documents by default.
**Custom → My global instruction files** can exclude them, or use
`agent-launch --preset balanced --exclude-global-instructions claude`. The CLI flag
sets Custom's initial choice; the final visible choice is what gets saved and run.
The choice is retained by managed resume, which cannot change it through a new flag.

Exclusion currently supports Claude Code 2.1.263 and newer: a per-call
`claudeMdExcludes` setting omits the global `CLAUDE.md`, its imports, and user
`rules/`. Project instructions and project memory remain, as do native settings,
authentication, tool registrations, and permissions. No global file is rewritten.
An existing CLI `--settings` argument, ambiguous relative/empty configuration home,
symlinks, glob characters in the configuration path, or a project/global file alias
is refused rather than replaced or silently included. Current Codex exclusion is
unavailable; its native loader has no selective global-document switch. Vanilla
and ordinary CLI launches retain their native loading behavior, which includes
whatever [app defaults](#app-defaults) wrote for a host while they are on; a Claude
launch leaves their text out.
This controls automatic instruction loading, not file access or memory erasure:
tools can still open files, and project memory or prior conversation content can
contain instructions independently of the excluded documents.

## Native hooks and agents

Native instructions consumption is default-off. `agent-bios instructions snapshot --host codex
--native --json` (or `--host claude`) composes a preview; `agent-launch --instructions-native`
opts one configured session into selected instructions hooks. Both hosts use the same
installed Python carrier and typed `event`/`matcher` binding. Authoring accepts the
combined event vocabulary; compilation reports an event unsupported by the selected
host without changing its name or executing it through another event.

Claude receives a namespaced plugin per InstructionsRef through `--plugin-dir`. Codex
receives inline `hooks.<Event>` config through per-session `-c` arguments. Existing
user, project and session hooks remain present, and resume retains the pin's exact
registrations. Neither adapter installs global hooks. Codex hook enablement and native
trust still apply: new or changed definitions need review in `/hooks`. Discovery is
checked before launch, but discovery alone does not establish execution. Hooks use the
host's command permissions; opting in permits the selected carrier to run. Editing an
event binding does not rewrite the Python carrier's input/output contract.

Native instructions agents currently use Claude plugins and retain authored frontmatter and
plugin-qualified names. The launcher's child tiers are separate from them: in a private
installation they are the agents of the launch's own plugin, `tier:frontier`,
`tier:workhorse` and `tier:sweep`, and the plain names `frontier`, `workhorse` and
`sweep` are denied as agent types for that session, so an agent of the user's under one
of those names is not started in a tier's place. A Codex agent
projection still needs to translate agent-specific model and tool restrictions; this
does not limit shared hook delivery. Arbitrary prose promoted to `event` or `delegated`
cannot become executable, and hidden discovery/config members are refused.

## Shell connection

With the shell connection, `claude` or `codex` typed alone in an interactive terminal
opens the launcher, as `agent-launch claude` or `agent-launch codex` does. Every other
call runs the CLI itself, unchanged and without added permission flags: a call with
any argument, and a call whose input or output is piped or redirected. A bare call
also runs the CLI when the launcher is not found or `AGENT_LAUNCH_TUI=0` is set.

`agent-bios install` makes the connection, on a first install and on an update, when
no choice is recorded and a connection exists for your shell: zsh on macOS and Linux
(the shell `$SHELL` names) and PowerShell on Windows. `agent-bios shell remove` takes
it out and records that you turned it off; no install or update writes it again until
`agent-bios shell restore`. `agent-bios shell` shows the status, and `--dry-run`
previews restore or remove. **Shell connection** in the root TUI offers **Restore
connection** and **Remove connection**, with confirmation before writing. Reset and
uninstall remove the connection and its record.

The completion summary of an install says what it did: the startup file it wrote and
how to remove the connection; that you turned it off and how to restore it; that your
shell has no connection, with `agent-launch claude` as the command to type (bash,
fish); or why it did not connect. On Windows it names PowerShell as the shell the
connection is in, whichever shell ran the install, and the command to type in the two
that have none: `agent-launch claude` in cmd.exe, `agent-launch.cmd claude` in Git Bash. A connection install cannot make
— a startup file that is a symlink, a managed block that was edited — leaves the
install a success and is reported with its reason and `agent-bios shell restore`.

In zsh the connection is one managed block in `${ZDOTDIR:-$HOME}/.zshrc` plus a
managed `shell.zsh`. Open a new terminal or source that `.zshrc` to load it. `ZDOTDIR`
must match the connection's recorded path. Removal withdraws loaded managed wrappers
on the next shell command. In a connected zsh the names `claude` and `codex` are the
connection's: an alias of yours under either name is turned off and a function of yours
is replaced, before each command, so the options your alias added and what your
function did around the CLI no longer apply. `agent-bios shell remove` takes the
connection out, and a new terminal has your alias or function again.

In PowerShell the connection is one managed block in the profile (`$PROFILE`) of
Windows PowerShell 5.1 and of PowerShell 7 where `pwsh.exe` is on PATH; each edition
is handled on its own. The block wraps the function that reads each line you type,
defines no command, binds no key, holds no path, and is written
only where the edition's execution policy for a new session runs local scripts
(`RemoteSigned`, `Unrestricted` or `Bypass`). Install never changes an execution
policy: where it refuses scripts, install writes nothing for that edition and says
so, and `agent-bios shell restore` connects once you have allowed local scripts
yourself. A profile that carries a signature is left as it is and reported. An
existing profile keeps its bytes outside the block, its encoding and its line
endings; a profile that does not exist is created holding the block alone. After
writing, a new session of that edition is started once, and the block stays only if
that session reads its lines through the connection; otherwise the profile is put
back exactly as it was. Open a new PowerShell window to load it. `codex` alone
runs as typed where `codex` is a `.cmd` or `.bat` file without npm's package: the
launcher's Codex launch through that form is refused for its length. The
[Windows guide](windows.md#shell-connection-in-powershell) says what the block
does and where the connection is not in force.

Everything the connection writes is recorded in `runtime/shell-connection.json`,
and a file of yours is backed up privately under `runtime/shell-backups/` before it
changes. Removal preserves all other text of the startup file. An edited managed
file or block is preserved and reported for reconciliation, not overwritten. The
record of ownership is written before the shell wiring, so an interrupted connection
remains recoverable; reset and uninstall also detect a managed zsh script that has
lost its record. Install repairs a missing or non-executable owned launcher. Recovery
rechecks path ancestors before writing and refuses redirected symlink targets. The
connection never edits global `AGENTS.md`/`CLAUDE.md`, project files, or instructions
content. Ordinary private installation also leaves those globals alone; explicit
`migrate` can remove the old agent-bios-managed regions and imports while preserving
user-authored text.

## App defaults

A session the launcher does not start — the Code tab of the Claude desktop app, the
Codex desktop app, a `claude` or `codex` that runs the CLI itself — takes no preset
and no instruction selection from the launcher. App defaults give such a session one
preset's child tiers and the saved instruction selection. The launcher's interactive
choice is not involved.

```sh
agent-bios app defaults use [PRESET] [--host claude|codex] [--dry-run]
agent-bios app defaults status
agent-bios app defaults off [--host claude|codex] [--dry-run]
```

They are off until you run `use`; install and update leave them off. Without
`--host`, `use` and `off` act on both hosts, each on its own, and the command exits 2
when a chosen host is refused. A Codex home that does not exist is reported as absent
and is never made; named with `--host codex`, it is refused.

`PRESET` is a launcher preset from your launch profile and defaults to Builder mode's
default preset, `balanced` as shipped. A preset with delegation off (`solo`,
`vanilla`) is refused, and so is an empty selection. Each host keeps the preset it was
turned on with. The selection is your saved one as an app that names no project
receives it, so items scoped to one project are left out. The main model, the effort
level and the permission mode are not delivered: the app's own settings decide them.

### What is written

For Claude, four files of the product's in the Claude configuration folder
(`CLAUDE_CONFIG_DIR`, else `.claude` in your home):

| File | Holds |
| --- | --- |
| `rules/agent-bios.md` | the selection text and one sentence naming the agent types |
| `agents/frontier.md`, `agents/workhorse.md`, `agents/sweep.md` | one child tier each, with the preset's model, effort and tools |

`use` is refused, naming the file, where a file of one of those names is there that
app defaults did not write, where one of its own files was edited, and for a symlink.

For Codex, the role files are the product's, under `runtime/app-defaults/codex/` in
the state folder, and two files of yours in the Codex home (`CODEX_HOME`, else
`.codex` in your home) get lines at their end. A file that is missing is created,
readable by you alone.

| File | Added |
| --- | --- |
| `config.toml` | for each tier a comment line, `[agents.<tier>]`, `description` and `config_file`, which names the tier's role file |
| `AGENTS.md` | one block between an opening and a closing comment line: the selection text and one sentence naming the roles |

App defaults own exactly the lines they recorded; everything else in the two files
stays as it is, and your own text in `AGENTS.md` goes outside the block. A capture of
your instruction files for import reads `AGENTS.md` without the block.
`config.toml` can hold credentials: no copy of it is kept and no value from it is
printed or stored.

The Codex host is on as a whole. A refusal of either file leaves both untouched:

- a role of one of those names, or a line of a block, that app defaults did not record;
  a recorded role or block that was edited;
- `config.toml` that is a symlink or does not parse as TOML, or one whose `agents`
  setting is written so that adding the roles would change other settings;
- `AGENTS.md` that is a symlink or is not UTF-8 text;
- `AGENTS.override.md` in the Codex home, which Codex reads while it leaves
  `AGENTS.md` unread;
- a file another program keeps changing. Each file is read once more as the last step
  before it is replaced, and a save found then stops the write.

### Status, off and keeping them current

`status` reports each host as `off`, `on`, `changed`, with what differs, or `behind`,
where writing them again would change something. For Codex, what is behind is listed
under `changed`, each line with the `use` command that brings it up. A change to the
preset in your launch profile shows this way until you run `use` again.

`off` removes what `use` wrote and gives each file back byte for byte when nothing
else changed it. What you changed stays where it is, the command names it and exits 2.
Every Codex role file is removed; a role entry you changed then names a file that is
gone, and Codex leaves such a role out. A role you gave another name that still names
a role file, and a second block in `AGENTS.md`, stay and are named the same way.
`off` first checks that each folder it takes a file from, the record's among them,
takes a change, and refuses before it removes anything where one does not. A removal
that fails midway puts back the files it took. A folder that gives no access at all, a
role file that cannot be read, or a second failure while the first is put back can
leave part of a host in place; `status` and `use` then name what is left.

After an install, an update, a change of the saved selection and a captured learning,
app defaults are written again with the recorded preset, in the folder the record
names; after moving `CLAUDE_CONFIG_DIR` or `CODEX_HOME`, run `use` again. Lines or
files of theirs that you delete by hand come back at the next such write, so use `off`
to remove them. A refused write leaves the operation that asked for it a success. The
setup summary, the learning collector and the Studio say so in one line, with the
`use` command for that host alone. An update by a one-line install command shows no
summary; `status` shows the state after it. A host you turn `off` while such a write
is on its way stays off. `agent-bios uninstall` and `reset` remove app defaults as `off`
does; a refused removal stops the step before anything is removed.

### Who reads them

Every session of that host on the computer, launcher or not, and any other tool that
reads the host's user configuration. A chat conversation of Claude Desktop takes the
selection through the [Desktop extension](setup.md#use-instructions-in-claude-desktop).

**A Claude session the launcher starts** gets the launcher's own delivery once, in
every launch including Vanilla and a resumed session: the launcher leaves the app
default text out with a per-call `claudeMdExcludes` and denies the agent types
`frontier`, `workhorse` and `sweep`. A reviewer the review entry starts leaves the
text out too. Where the launcher cannot leave the text out, the launch goes on, the
session reads that text too and one line on stderr says so: native Windows, a
forwarded `--settings` that names a file, more than one `--settings`, a configuration
path Claude would read as a pattern, or a record that cannot be read.

**A Codex session the launcher starts** is unchanged: it keeps the launcher's delivery
and reads the Codex home's `AGENTS.md` as well, so the selection reaches it twice. Each
child it starts holds the selection twice too, in its role file and from `AGENTS.md`,
and a reviewer the review entry starts on Codex reads the block where it read none:
Codex has no setting that leaves the home file out for one process. One reading of the
selection as shipped is about 6,300 input tokens. The
launcher's own roles take the place of the same-named roles in `config.toml`. A Solo
or Vanilla Codex launch lists the three roles and reads the block while the host is on.

Codex shows one warning line at the start of a session when the home and project
instruction files together pass 32,768 bytes; everything is still delivered.
The measurements behind this route and what it does not cover are in `FINDINGS.md`
F-80.

## Scripted launches and forwarded arguments

Both the legacy shell adapter and the shell connection preserve argument-bearing
and non-TTY calls as direct backend invocations. The connection adds no permission
flags on that path. In a shell without the connection `claude` and `codex` are the
CLI alone; an explicit `agent-launch` call projects a launch profile or instructions
snapshot.

Direct `agent-launch` calls still require a valid profile to resolve the backend command and its default arguments. `--preset`, `--custom`, or `--dry-run` select the configured-launch path even when non-TTY or combined with `--no-tui`; a non-TTY bare `--dry-run` deterministically uses Balanced, and a custom profile without that preset must pass `--preset NAME`. Forwarded backend arguments are appended verbatim after the projected defaults; one that would override a projected option (the seat, the contract, delegation, policy) is refused at launch so the contract keeps describing the run, and the summary discloses forwarded arguments when present. For scripted configured launches, call `$HOME/.local/bin/agent-launch --preset NAME --yes HOST -- ...` or add `$HOME/.local/bin` to `PATH`. The summary goes to stderr so backend stdout stays machine-consumable.

## Review routing

Review runs cross-family by default (`review_family`, default `cross`; `same` selects same-family projection): because the main's tiers are one model family, every dispatchable review route — native and the deep route — runs on the opposite family. The exception is `slash-review`, the host's own built-in code review (`/code-review` on Claude; the `codex review` command on Codex, which the contract names with its resolved path): it needs no dependency and always resolves, but being the main's own command it cannot be dispatched cross-family, so under `cross` it runs as the same-family floor and its verdicts are labeled PROPOSED. The shipped `fast-batch` preset selects it with `review_family = "same"`; `deep-review` and `session-distill` select the deep route cross-family; `balanced` selects `by-target`, which names both and has the session ask, change by change, which of the two it runs (see [Which review a change gets](#which-review-a-change-gets)). A Claude main dispatches gpt/codex review (native via the `codex-run` reviewer wrapper resolved under `$CODEX_HOME/bin`, deep through the launcher's review entry, which starts `codex exec`); a Codex main dispatches Anthropic/Claude review (native via `claude -p --permission-mode plan`, deep through the same entry, which starts `claude -p`). Deep review is one procedure on either host, the review-request guide's: one reviewer covers what the material states, each further frontier-tier reviewer derives one side the material leaves unstated, and the session re-checks both sides of every finding. Every deep review starts the same way on either host and in either family: the session writes one self-contained packet per reviewer as `NAME.md` into a new folder and runs `agent-launch --review FOLDER` once. The entry starts every reviewer together at the frontier model of its seat and xhigh effort, writes each report beside its packet as `NAME.report.md`, and prints which settings it used, where the reviewers ran, how each one ended and the step that follows. The entry starts each reviewer through the launcher's runner, `agent-launch --run-reviewer <host> <frontier model> xhigh`, with the packet on stdin and the report on stdout; the runner makes an empty folder for the reviewer, starts the host's CLI inside it and removes the folder when the CLI exits, so a packet names its material by absolute path. A review row of a preset a user composes names that runner for one reviewer. A reviewer reads files anywhere, writes inside its folder and the CLI's temp area, runs commands in the CLI's sandbox, and reads the public web; it has no connected tool servers or apps, runs no session hooks and has no tool that starts another agent. Under `review_family = "same"` the reviewers run on the main's own family, with delegation on or off. The concrete reviewer command of the native route, its resolved absolute path, and the opposite-family tier bindings are named in the injected session-start contract, and the deep route's contract names the entry, which reads the settings the launch settled; cross-family reviewers are dispatched as read-only subprocesses, not CLI-native subagents, since neither CLI hosts the other family as a native subagent. When the native cross-family route is unavailable at launch or unauthenticated at use time it degrades to same-family native subagent review labeled PROPOSED (family collapse) rather than blocking; a requested native review with no cross-family route and no same-family fallback (delegation off) stays fail-closed. The deep route carries its own handling. Where the other family's CLI does not resolve, the contract says so and the entry starts the reviewers on the session's own family, naming the cause. For a reviewer that ends without a report the entry prints the step by the cause in its `NAME.stderr` file: a cause the user can clear, such as a missing sign-in, goes to the user as a request and the same command runs again; a cause that stays, such as a usage limit, is run again with `--backup NAME`, which moves that reviewer to the session's own family; an unclear failure is run once more. A rerun starts only the reviewers that are without a report. The same procedure is available on request, in a session that carries the `deep-review` skill, through that skill, which reads it from `agent-launch --review-choice TARGET --asked deep`; a session carries the skill where the launcher activated it with the `builder-base` domain selected, and its instructions then list the skill among the requested procedures with the path of its file. A reviewer this launcher has never seen is yours to add: **Register another reviewer…** in the review editor asks for the descriptor a method needs, proves the candidate by running it through the real config reader before a byte is written, and appends it to `review-methods.local.toml` beside your config — a file the installer never deploys, verifies, or overwrites, whose entries face exactly the validation a shipped one does and whose name may not shadow a shipped method. A refusal shows the reader's own message and leaves that file byte-identical. Review setup means configured/requested; this launcher does not claim that review completed, and unavailable runtimes such as Ultrawork are not offered until integrated.

### Which review a change gets

`agent-launch --review-choice TARGET` says whether a change gets the deep review or the host's built-in one. A session of the `by-target` review setup — the shipped `balanced` preset, and **By target** in the Custom menu — runs it when review gates fire and when the user asks for a review: its contract carries the command with the path of this installation, how this host runs its built-in review (`/code-review` on Claude; `codex review` on Codex, which takes a change in a git repository, so a Codex session reads a change named with `files` itself), and takes the deep steps from the command's output. Under `review_family = "cross"`, the default, the deep reviewers of such a session run on the other model family where that CLI resolves and on the session's own family otherwise, with the cause on the launch summary and the setup menu; the built-in review runs on the session's own CLI either way. Where the launch bound a frontier model on the other family, the review entry resolves that CLI again when a review runs; a session launched with that host not configured keeps its reviewers on its own family. The Reviewers line of the entry states where the reviewers of each review start. A `by-target` launch starts whatever effort its frontier model takes, since most changes need no deep reviewer; the review entry refuses such a model when a deep review runs. TARGET is `uncommitted`, `base REF`, `commit SHA` or `files PATH...`. Four questions are answered from the change itself and four by the session; one yes means the deep review, and the user's own word (`--asked deep`, `--asked built-in`) decides over every answer.

| | Question | Answered by |
|---|---|---|
| K1 | A changed line of code holds a call that deletes or overwrites | the command |
| K2 | A stored reference output changed: a golden or snapshot file | the command |
| K3 | A public name was removed or renamed: a quoted option, an environment name the code reads, a declared path or key | the command |
| K4 | An always-read instruction file changed: `CLAUDE.md`, `AGENTS.md`, `.claude/rules/` | the command |
| L1 | Reverting the change leaves someone affected in the changed state | the session |
| L2 | Whether the change is right depends on something the checks that ran leave uncovered | the session |
| L3 | A value that decides who may do what changes: permission, signing, authentication | the session |
| L4 | A fix for the same symptom already failed in this work | the session |

The first run prints the K answers with their evidence and the L questions. The session runs the command again with its answers (`--yes-to L2,L4`, or `--yes-to none`), and the output ends with the decision (`Review: deep — K1, L2`) and the steps of that review; for the deep review those are the procedure of this installation.

The K questions are text matchers that choose how deep the review of cooperative work goes. A change spelled to pass them answers no, so they stand beside the session's own answers and the user's word, and guard nothing by themselves. What each one matches:

- **K1** reads the changed lines of code files, added and removed, comments included, for these calls: `shutil.rmtree`, `.unlink(`, `os.remove(`, `os.removedirs(`, `os.rmdir(`, `os.replace(`, `os.rename(`, `shutil.move(`, `.truncate(`, `rm` with an argument, `git push --force` or `-f`, `reset --hard`, `git clean -f`, `Remove-Item`, Node's `fs.rm`, `fs.unlink`, `fs.rmdir` and `fs.rename` with their `Sync` forms, Go's `os.Remove`, `os.RemoveAll` and `os.Rename`, and Rust's `fs::remove_file`, `fs::remove_dir`, `fs::remove_dir_all` and `fs::rename`. A call that writes a file, such as `write_text` or `open(..., "w")`, is outside the list; a repository that wants one adds a pattern.
- **K2** is a changed path under a folder named `golden`, `goldens`, `snapshot`, `snapshots` or `__snapshots__`, or one that ends in `.snap`, `.snapshot` or `.golden`.
- **K3** is a quoted option (`"--name"`) or an environment name read through `os.environ`, `os.getenv` or `process.env` that a removed line of code held and no added line of code holds; a comment that still mentions the name does not keep it. In a file a repository declares, it is also the file's deletion or rename and every key or table name the change removes.
- **K4** is a changed file named `AGENTS.md`, `CLAUDE.md` or `CLAUDE.local.md` in any folder, or any file under `.claude/rules/`.

K1 and K3 leave out test files and documents, by the file's name in its repository: a path under `test/`, `tests/`, `__tests__/` or `spec/`, a file named `test_*`, `*_test.*`, `*.test.*`, `*_spec.*` or `*.spec.*`, and the suffixes `.md`, `.markdown`, `.rst`, `.txt`, `.adoc`, `.html`, `.htm`, `.svg`, `.jsonl`, `.csv`, `.tsv` and `.lock`. A path a repository declares is read whatever its name.

A repository adds to what the K questions look for in `.agent-launch.toml` at its top level:

```toml
[review_answers]
K1 = ['\bdrop_table\(']       # regular expressions: further calls that delete or overwrite
K2 = ["fixtures/expected/*"]   # globs: further stored reference outputs
K3 = ["config/defaults.toml"]  # globs: files whose path and keys are public names
K4 = ["prompts/*"]             # globs: further always-read instruction files
```

The file is part of what a change can alter, so its rules add up over the places a target spans: a change adds rules for itself and removes none. For `uncommitted` those places are the working tree, the staged files and `HEAD`; for `base REF`, the same and the commit the branch left; for `commit SHA`, that commit and its parent; for `files PATH...`, the working tree and `HEAD` of the repository the files are in. The `Declaration:` line names the first place and says which other place added a rule. The declaration is a file of its own, and a link in its place is refused. Two commits in a row can still drop a rule, the first removing it and the second changing what it named.

What the command reads of each target:

- `uncommitted` and `base REF` read the files as the working tree holds them, and the staged files as well: a staged line the working tree has put back still answers, marked `staged:`.
- `commit SHA` reads the commit against its parent, which has to be in the clone.
- `files PATH...` reads each named file whole, in the repository the file is in; files of two repositories take two runs, and a repository git cannot read is a refusal. A file whose name starts with a hyphen is written as `./NAME`.
- A submodule is a changed path, whatever its repository tells git to pass over.

Every changed line of a text file is read, whether git calls the file binary or a `.gitattributes` entry sets `-diff` on it, and text stored two or four bytes to a character is read with its padding bytes dropped, so the calls and names the questions look for still match. A code file that git stores through `working-tree-encoding`, a `filter` or `ident` answers K1 yes, because the lines git holds for it are not the lines that run. Where the platform has an alarm signal, the command ends with a refusal after 120 seconds without an answer.

### Running the deep review

`agent-launch --review FOLDER [--backup NAME]... [HOST]` runs one reviewer per `NAME.md` in FOLDER and exits 0 when every packet has its report, 1 when one is without, and 2 when it starts nothing. Beside each packet it leaves `NAME.report.md` and `NAME.stderr`; `status.json` records every attempt, and `status.json.lock` is what a run holds while it works on the folder. HOST names the session's host where its shell carries no host sign.

A reviewer is done when its last attempt ended with status 0 and the report beside its packet is the one that attempt wrote and says something, for the packet as it reads now. A report that was removed or replaced, a packet that was edited (edited during the run, its row reads `NAME: changed`) and a run that was cut off each leave their reviewer to start again on the next run. A rerun starts such a reviewer on the seat of its last attempt, `--backup NAME` starts it on the session's own family, and a reviewer that is done stays as it is, whatever names it. One run works on a folder at a time: a second one is refused while the first is at work.

The entry takes the family and the frontier models from the first of three places that holds them for the session, and its first line says which: `AGENT_LAUNCH_REVIEW` in the session's environment, which every planned launch sets (`Settings: launch environment`); the launch record of the session its host sign names, which a launch that activates instructions writes (`Settings: launch record of ...`); the installed profile with the other family asked for (`Settings: installed profile ...`). A shell that carries both host signs settles nothing, and the command asks for HOST. The reviewers start through the profile the launch read, whatever `--config` names.

The second line says where the reviewers ran. With every reviewer on one seat it names that seat alone; after a backup it names each seat with the reviewers whose last attempt ran there, as in `Reviewers: codex MODEL xhigh, the other family: a, b; claude MODEL xhigh, the family of this session, moved there with --backup: c`.

The entry sets no time limit of its own. A reviewer often takes ten minutes or more, so the procedure has the session run the entry in the background or with a time limit of an hour. Stopped by a termination signal or an interrupt, the entry ends every reviewer it started, together with what that reviewer's CLI left running in its process group, and records each stopped reviewer as without a report; a process that started a group of its own stays. On native Windows the stop ends each reviewer's runner, and the reviewer's CLI and its folder stay as they were.

A review folder that is moved or replaced while the reviewers run keeps its reports: the entry says so, exits 1, and finds the review complete once the folder is back at its path.

A reviewer writes inside its own folder and its CLI's temp area. The entry holds the review folder open, follows no link in it and writes only files it made new, so a reviewer that reaches the folder cannot direct the entry's writes elsewhere. It can still change another reviewer's report or the status file there, so a review folder outside the temporary folders keeps the reports out of every reviewer's reach. The entry counts a report by its exit status and its bytes; whether it reads as a review is for the session, which reads each one.

## Internal adapters and permission boundaries

When the internal Codex wrappers are available to a configured route, `codex-helm` follows the local CLI default and launches the HELM main with `--dangerously-bypass-approvals-and-sandbox`; an explicit `--sandbox MODE` disables bypass for that run regardless of flag order. `AGENTS.md` gives root/main local Codex sessions standing ordinary-subagent authorization when the delegation gates fire. A non-Ultra HELM main sets native multi-agent off by default and instructs HELM to send tiered dispatch through the internal `codex-run` adapter, where the selected model, effort, and sandbox are pinned; native multi-agent defaults on only when the HELM main itself is explicitly Ultra. FRONTIER is instructed to run as a separate `gpt-6.3-astra` root that is always read-only, at max by default, Ultra for genuinely divisible complex work, or a lower supported effort when cost or latency dominates. Because the HELM main has bypass authority and arbitrary expert `-c` by design, this dispatch route is an instruction-backed, live-E2E-verified default rather than a security boundary. Keep `codex-run` as the low-level internal adapter, not as a user-facing policy boundary. Both wrappers accept `-c key=value` as an expert override, and that override may intentionally change wrapper defaults for a single run. The private installer keeps wrapper files in its immutable release rather than populating `$CODEX_HOME/bin`; a route that still names a native-home wrapper is unavailable until its adapter path is resolved.

`claude-run` is the Claude-side review adapter carried by the release, and it takes `--model` and `--effort` to pin the seat. Omitting either warns and dispatches anyway, matching `codex-run`: refusing outright turned "the review ran unpinned" into "the review did not run", which is the worse of the two. The honest signal is downstream instead — an unpinned dispatch can name no seat, so it emits no receipt and the method adjudicates to UNKNOWN rather than to a clean pass. Its default denies the mutating tools, which is not the OS-level sandbox its Codex twin gets — do not read the two defaults as equivalent guarantees.

`claude-run --profile hermetic` is the isolated route, for a call whose judgment must not carry your own instructions. Each call runs in a cell — a fresh `HOME`, `CLAUDE_CONFIG_DIR` and working directory under `--cell-root`, a directory of your own with mode 700, outside your home, with no `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, `.claude/`, `.codex/`, `.mcp.json` or settings file in it or above it — with an environment built from scratch, so your `CLAUDE.md` files, skills, memory, MCP servers, hooks and settings are denied to it, and so are those in the working directory and its ancestors. The flags that deny them are `--safe-mode --setting-sources "" --strict-mcp-config --disable-slash-commands --tools ""`. Login is the subscription token (`claude setup-token`), given as `CLAUDE_CODE_OAUTH_TOKEN` or in a file named by `CLAUDE_RUN_TOKEN_FILE`; it reaches the child's environment only, never an argument or a file the adapter writes. Instructions you mean the call to have go through `--append-system-prompt-file F --declared-sha256 H`. The session is kept until the call ends, because its transcript is the only record of what the host loaded: with `REVIEW_CAPTURE_DIR` set, `claude_hermetic_evidence.py` — installed beside the adapter and found nowhere else — writes that record to `host.json` (instruction files, appended prompts by sha256, skills, agents, hooks by event, MCP servers, the requests as sent) for a gate to compare with what was declared, and the stream to `stream.jsonl`. `--use producing --tools Read --manifest DIR` grants the one tool Claude can confine to a directory, and `DIR` must be the call's working directory; nothing else is granted. Each call names the versioned `claude` executable and the version it must report (`--claude-bin`, `--host-version`); a symlink or another version is refused before the call. The isolated judge profile ran on Claude Code 2.1.346. Each call records the profile and a hash of its flags. The producing profile passed argument parsing on that version.

`codex-run --capture DIR` (or `REVIEW_CAPTURE_DIR`, with `REVIEW_CALL_ID` naming the call) records what one call showed about itself: the effective context rendered beforehand with the call's own homes and overrides (`prompt-input.txt`, `instruction-sources.json`), codex's thread and turn events, the server frames and usage rows reduced to an allow-list that keeps no prompt or output text, and `host.json` and `usage.json`; the receipt then carries the call id, the capture's digest and the other evidence keys. The model that answered is visible only on codex's trace frames, which appear only when the caller sets `RUST_LOG` to open `tungstenite::protocol=trace`, `codex_otel.log_only=info` and `codex_core::responses_retry=warn`. That channel is unsupported and changes with codex-cli releases, so a capture without it, or after an upgrade that removed it, attests no model. A capture runs one codex executable (`CODEX_RUN_BIN`, else `codex` on `PATH` resolved to its versioned file) and refuses to start when its version is not `CODEX_RUN_VERSION` or when the context cannot be rendered, and it refuses a named Codex configuration profile (`-p`, or `-c profile=`), whose layered settings the rendering cannot reproduce. An inline instruction override (`-c developer_instructions=…` or `-c instructions=…`) is recorded with the hash of its text among the call's appended prompts; an override naming an instruction file is refused. Capture adds `--json` and an output file to the exec arguments and changes nothing else: stdout is still the final message and stderr still carries codex's whole stream.

For Codex CLI 0.177.3, the launcher and runner disable native delegation with
`agents.enabled=false` and `features.multi_agent_v2=false` alongside the legacy
switch. The model can select V2 independently, and an explicit V2 override takes
precedence over the agent setting. Session configuration stays on the command
line because the app server cannot read a named profile.

In the compact WebSocket trace format, a capture can verify one root turn and an
optional warmup. The capture reader checks the write headers, thread identity,
response IDs and token counts against the CLI events. Additional generations
leave the request roles unverified.

## Review receipts

**Review receipts.** A launch reports what it *projected*, because at launch no review has run — so a clean verdict without a receipt is PROPOSED, never ACHIEVED. Given `REVIEW_RECEIPT_DIR`, both adapters record what they observed of the dispatch they just performed: exit status, a hash of the packet fed in, a hash of the bytes returned, and the seat actually sent. Unset, they behave exactly as they would otherwise and write nothing. `agent-launch --fold-receipts DIR PACKET MAIN_DISPATCH_ID` folds a run into a `ReviewReceipts/v1` bundle — several passes of one method become the one record it is judged on — and `agent-launch --verify-receipts PLAN BUNDLE` adjudicates it, exiting non-zero unless every selected method verified. The plan comes from a preset that carries a `[review]` block; the shipped presets name a review setup and project none, so their verdicts stay PROPOSED. Adapting another tool needs no change here: call `agent-launch --emit-receipt` from your adapter and prove it conforms with `agent-launch --check-adapter SEAT -- CMD`, which is adjudicated by the same code that credits a real review. A receipt is still written by whoever ran the review, so this buys drift rather than honesty: what it stops is a reviewer that quietly never ran, returned nothing, or exited non-zero reading as a clean pass.

See [verification and limits](session-model.md#verification-and-limits) for the evidence boundary, authenticated resume, and unsupported native named profiles.
