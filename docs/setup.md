# Setup, app connection, and personal instructions

[← Overview](../README.md) · [Instructions](instructions.md) · [Sessions](session-model.md) · [Recovery](recovery.md)

Install `agent-bios@0.19.0` through the [README quick start](../README.md#quick-start)
to use the guided installer, conversation setup, app bridge and instruction import.
Commands below use the installed `agent-bios` CLI. From a source checkout, run
`bash install.sh <command>` at its root instead.

## Choose where to start

| Route | Requirements | Interface |
| --- | --- | --- |
| Codex app | A local task with command/file access on the intended machine, Bash, Python 3.12+ | Questions and effect review in the conversation; no extra Codex CLI or model login |
| Terminal | macOS or Linux and an input/output terminal; the install command needs only curl, tar and Bash, the npm package Python 3.12+ and Node.js 18+/npm | Included Textual wizard |
| Automation | Bash, Python 3.12+, explicit machine commands | JSON inspection, review and results |

Host CLIs and their authentication are needed when you choose to launch them.
Node/npm are needed to obtain the npm package and for any selected capability that
uses them; the macOS and Linux install command obtains the same package without
them and supplies a Python when none is installed. Source acquisition through the app does not require npm. The app and
storage routes do not require every host CLI. Full versions,
purposes and provisioning boundaries are in [Dependencies](../DEPENDENCIES.md).

For first installation in the app, use the one-line request in the README. The
agent follows [INSTALL.md](../INSTALL.md), asks for English, 한국어 or 日本語, and
obtains one fixed source revision. It handles the local paths. Downloads and
retained acquisition artifacts are disclosed before setup Apply. If that revision
lacks the required setup files, the agent reports this instead of invoking an
older installation mode.

## Guided terminal installation

On macOS or Linux, the README's one-line install command installs the latest
release without npm and opens setup ([macOS and Linux installation](macos-linux.md)).

With npm, install the exact package version, then start setup:

```bash
npm install -g agent-bios@0.19.0
agent-bios install
```

For the source alternative, obtain the repository through its Code menu and run
`bash install.sh install` at its root.

`install` and `onboard` open the wizard by default. After the language choice,
four stages collect the choices:

1. **Instructions:** no active instructions, all available instructions, selected packages/domains,
   or saved policy on an existing installation. **Connect to the Codex app** is
   an independent option for adding `$agent-bios` to app conversations.
2. **Personal instructions:** optionally add project folders and select detected
   global/project instruction files for capture. This is independent of instructions use.
3. **Dependencies:** inspect the full inventory. Ready dependencies are checked
   and cannot be toggled; only missing dependencies with a supported recipe can
   be selected for installation. Leaving those unselected installs none.
4. **Review:** inspect the effects and, when useful, expand exact commands and
   paths before Apply.

The fresh wizard starts with no active instructions. Reinstalling keeps saved choices
unless you change them. Selecting **No active instructions** retains the library privately but delivers
no agent-bios instruction text or management bootstrap. Explicit selected mode includes
only its targets within applicable host/project scope; it does not add unrelated
enabled items or implicit core content.

Personal instructions and host learning records already on this device appear in
a separate checked, read-only list with stored item counts. These entries describe
retained content across project scopes, not the active instructions policy or new installation
choices. Selecting **No active instructions** preserves them. Use Instructions Studio for personal content and
selection changes; merely displaying stored content does not activate it. The list
can also show retained content after private runtime removal.

The installer, launcher and Instructions Studio use a verified UI bundle without downloading or installing
Textual. Its extraction is temporary and removed on exit. Missing or damaged
bundled UI fails explicitly. Language changes presentation, not instructions text,
identifiers or host settings.

Back preserves your choices. Cancelling before Apply performs no planned setup
effects. During Apply, cancellation requests a stop at an execution boundary;
completed package installations remain and are reported. A dependency, runtime,
app-registration or capture failure can leave completed effects. Review the result
before retrying rather than assuming everything rolled back.

Selection flags seed the wizard; they do not skip it:

```bash
agent-bios install --instructions none
agent-bios install --instructions selected --select '@agent-bios/core/builder-base'
agent-bios install --dry-run
```

`--dry-run` permits review but no Apply. A non-TTY caller must explicitly use a
machine route. Direct storage-only examples are:

```bash
agent-bios install --non-interactive --instructions none
agent-bios install --non-interactive --instructions all
agent-bios install --non-interactive --instructions selected --select '@agent-bios/core/builder-base'
```

Those direct commands do not collect dependency, app or import choices. Use the
shared conversation protocol below for a complete machine setup plan. The legacy
`--domains` flag requires `--non-interactive` and retains its implicit core/infra
meaning; `--domains none` is different from `--instructions none`.

## Setup through conversation or automation

The app asks questions and displays the review using its available controls. It
does not require a custom settings panel or a terminal UI. The same controller
validates and executes terminal and conversation choices.

```bash
agent-bios setup start
agent-bios setup inspect --language ko
agent-bios setup discover --project-root /absolute/project
agent-bios setup plan --language ko --input setup-choices.json > reviewed-setup.json
agent-bios setup apply --input reviewed-setup.json --review-id REVIEW_ID --yes
agent-bios setup status --review-id REVIEW_ID
agent-bios setup resume --review-id REVIEW_ID
```

`start` returns the supported languages, execution target and guide without
dependency probes or private setup writes. Choose the language before `inspect`.
The agent produces the six choice fields from your answers and saves the entire
engine-issued review. It shows the selected commands, destinations, instructions policy,
app change and capture sources before applying authorized effects. The engine
rejects a changed source, environment, plan or state; `--yes` alone is not evidence
that the effects were reviewed.

Dependency readiness and installation intent are separate: an already available
dependency never belongs in the requested `dependencies` list or new install actions.
The separate `retained_corpus` inventory contains `{target, label, item_count}` rows,
with localized labels in `display.retained_corpus`, and no instruction bodies. These
serialized names remain for [compatibility](instructions-compatibility.md). Source
package choices and the selected activation policy remain independent of that storage
view; retained entries are not added to `targets` by being displayed.

Status and resume are read-only. An old completed receipt describes that attempt;
current runtime/helper readiness is reported separately. A running operation can
defer readiness checks and return null fields while still showing recorded progress.
Resume returns a fresh nested review only when remaining effects can be determined;
it does not replay uncertain operations. The agent follows the full procedure in
[START.md](../compose/setup/START.md), including exact review preservation and verified
entrypoint handoff. Source and reviewed artifacts remain available for recovery.

## Use instructions in Claude Desktop

Claude Desktop has no launcher to start its conversations and no skill folder an
installer can reach, so agent-bios reaches it through a local extension:

```bash
agent-bios app desktop --dry-run --json
agent-bios app desktop
```

The command writes `agent-bios.mcpb` under the private state root and prints its path.
Open that file with Claude Desktop and confirm the installation dialog; agent-bios never
writes into Desktop's own folders or configuration. The extension runs Python at the
absolute path the file names — the interpreter that ran the command, which must be 3.12
or newer. Run the command again after changing that Python; an agent-bios update alone
needs no new file, because the extension finds the current installation on every call.

In a conversation, ask for your agent-bios instructions. The assistant calls `use`, which
returns your saved installation selection, or a selection you name in the request.
Desktop sends no conversation identity, so the first preview or use returns a
`session_id` that later calls in the same conversation pass back. Desktop delivery has
no project scope: imported instructions scoped to a project folder are not included.

The returned text ends with a line beginning `agent-bios end`. When the assistant reports
that line through `status`, the receipt records that the text was read to its end. It
does not show whether Desktop kept the text in the message or saved it to a file, and a
delivery never reported back stays unconfirmed. Off stops further use in that
conversation but cannot remove text already returned; start a new conversation for clean
exclusion.

The extension adds four tools to every Desktop conversation, in chat and in the Code tab.
Remove it from Desktop's extension settings to stop that cost. The Code tab also has a
working folder, but the extension cannot see it, so project-scoped instructions stay
excluded there as well. This route was measured on Claude Desktop 2.16120.0 for macOS;
Windows is not supported yet.

The extension hands text over on request. To have the Code tab, the Codex desktop app
and a CLI run without the launcher start with the saved selection, turn on
[app defaults](advanced-launch.md#app-defaults).

## Use instructions in a Codex app task

Choose **Connect to the Codex app** during setup, or explicitly run:

```bash
agent-bios app register --dry-run
agent-bios app register
agent-bios app status --json
```

Registration creates the owned `~/.agents/skills/agent-bios` discovery link to a
private immutable helper. Implicit invocation is disabled. An unrelated or edited
entry is preserved. Registration on disk does not prove the app discovered it;
setup can return a usable helper path to continue before discovery refreshes.

Once discovered, use `$agent-bios` in the chosen task. Ask it to manage the library,
change setup, show task status, or explicitly use selected instructions in this task.
A setup or management request does not activate content. Each task starts with
managed delivery off and requires its own explicit use.

Use previews a `ContentRef` and then returns the exact snapshot's
`instruction_text` through the task's tool/context path. The receipt says
`returned-as-context`; it proves neither native startup injection nor model reading.
Session operations require the real task ID, normally `CODEX_THREAD_ID`. Setup and
management do not require that ID. App use enables no hooks, agents or permissions.

Ask `$agent-bios` to turn instructions delivery off to stop consulting it in subsequent
work. Text already returned cannot be erased; a fresh task is needed for clean
exclusion. A resumed or forked conversation can carry earlier content independently
of the new task's receipt. Native global/project instructions still follow host rules.

`agent-bios app unregister` removes only the owned discovery link. It does not erase
prior task context or personal instructions data. Instructions Studio can also run in the app's
integrated terminal; editing it changes future snapshots, not current task context.

## Import existing instructions

Setup can capture selected native global/project files for later model review.
You can also use the explicit import workflow:

```bash
agent-bios import discover --project /absolute/project --json
agent-bios import capture --project /absolute/project --path /absolute/project/AGENTS.md --json
agent-bios import prompt CAPTURE_ID
agent-bios import plan --input reviewed-import.json --json
agent-bios import apply PLAN_ID --expected-revision REV --json
```

Discovery checks known global locations and fixed filenames in chosen project
roots. It does not crawl the home directory or follow instruction references.
Capture preserves originals and stores redacted evidence with source digests
privately. It is pending review, not an automatically optimized personal instructions.

In an app task, ask `$agent-bios` to review the returned capture ID. The agent
proposes content, `always`/`relevant`/`requested` placement, rationale, and source-line
coverage or exclusions. The runtime checks the evidence and structure, and Apply
requires the reviewed revision. Changed originals or conflicting edits require
fresh review. Project-scoped imports remain limited to their recorded root and
applicable hosts, even when all instructions or an enable override is selected.

Native hosts may still read the untouched originals. Importing a procedure as
requested content does not suppress the same rule in a native file, and changing
placement is not a guarantee of optimal model behavior. Review duplication and
tradeoffs as part of the proposal. Installation, capture, import and task activation
have separate outcomes; the result tells you which actually completed.
