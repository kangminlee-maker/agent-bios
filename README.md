# agent-bios

**A personal instruction layer for Claude Code and Codex.**

Build an instruction library you can inspect, edit, and reuse. Choose what each
CLI session or Codex app task uses, while preserving your existing global instruction files.

[0.21.9 release notes](docs/releases/0.21.9.md)

## Purpose

<!-- product-purpose:start -->
agent-bios exists to let a worker keep one library of Instructions — rules,
guides, and procedures for LLM agents — and choose what each Claude Code or
Codex session uses, so the work follows the standards and context the worker
has chosen.

The goal is efficient work and continuity. Instructions are reusable defaults
that the worker adapts to each repository and personal working need; they are
not a mechanism for enforcing uniform working methods.

The worker should be able to read and edit what each instruction says, adopt
instructions others publish as packages, and continue the work when the model,
session, or host changes. Adopted instructions do not require identical outputs
or erase personal and organizational boundaries.
<!-- product-purpose:end -->

[Quick start](#quick-start) · [Instructions Studio](#your-instruction-library) · [How it works](#how-sessions-work) · [Understand!](#understand-the-reasoning) · [Documentation](#documentation) · [한국어](ko/README.md)

![Studio showing a guide-linked rule and an unapplied on/off choice](docs/assets/instructions-studio.svg)

*Actual 0.18.0 UI, captured with Textual enabled and the bundled instructions
in an isolated test environment. This earlier capture retains its Corpus Studio title;
the current UI is named Instructions Studio.*

## Make your instructions your own

agent-bios ships **Instructions**: rules, guides, and procedures for how you work.
You decide which parts belong in your working environment. The CLI command is
`instructions`, and the library UI is named **Instructions Studio**.

These names apply to this source revision. If your installed version does not
recognize `agent-bios instructions`, use `agent-bios corpus`; this revision also
accepts that older command name. See [compatibility](docs/instructions-compatibility.md).

| What you want to do | What agent-bios provides |
| --- | --- |
| See what your instructions say | Browse and search documents in Instructions Studio; follow a rule's links to its guides. |
| Adapt them to your work | Edit supplied items, create personal ones, and choose their delivery method. |
| Choose what a session uses | Switch individual items on or off without deleting their content or edits. |
| Recover the starting point | Restore supplied content, recover personal items, or preview a full reset. |

This is an instruction and launch layer, not a replacement for either host CLI.
It does not train the model or guarantee that the model follows every instruction.

## Windows native preview

A Windows x64 installer with a bundled Python runtime is built by the Windows
workflow. It provides `agent-bios.exe` and `agent-launch.exe` without npm or WSL.
The same workflow also qualifies a script distribution that uses an approved or
provisioned CPython 3.14 with no custom EXE: a signed PowerShell bootstrap installs it, and
the installed commands are cmd files that run that Python, so no execution policy applies
to them.
Each Windows script release page carries the one-line PowerShell command for
that release. The fixed address below follows the npm registry's latest version:
once a new release's Windows build has passed its checks, the address installs it,
and until then the previous one. An approved CPython of another series is not
reused, because the bundled dependencies are built for one.
See [Windows installation and validation limits](docs/windows.md).

## Quick start

Use the terminal installer or set up through a Codex app conversation. Both offer
language, dependency, instructions and optional app/import choices.
See [setup and prerequisites](docs/setup.md).

### In a terminal

One line per platform, each from the project's installation page.

On **Windows**, in PowerShell. The current release is an unsigned preview, and
the script says so before it installs:

```text
irm https://kangminlee-maker.github.io/agent-bios/install.ps1 | iex
```

From the Command Prompt or the Run box:

```text
powershell -c "irm https://kangminlee-maker.github.io/agent-bios/install.ps1 | iex"
```

It installs the Windows build of the npm registry's latest release and reuses an
approved CPython 3.14 x64 or downloads the pinned one into its own folder. If a
managed machine's security software refuses a downloaded script run this way, use
the version-specific command on the release page, which saves the script and checks
its SHA-256 first ([Windows installation](docs/windows.md)).

On **macOS or Linux**:

```text
curl -fsSL https://kangminlee-maker.github.io/agent-bios/install.sh | bash
```

It needs no npm, Node.js or preinstalled Python. It installs the npm registry's
latest release after checking it against the registry's SHA-512, uses an existing
Python 3.12+ or downloads a pinned CPython 3.14 into its own folder, adds
`~/.local/bin` to your shell's PATH for new terminals when it is missing
(`AGENT_BIOS_NO_MODIFY_PATH=1` prints the line instead), and opens setup. Run the
same command again to update; `agent-bios update` prints it. If an npm-installed
agent-bios is also present, the command says which one a terminal runs; keep one,
for example with `npm uninstall -g agent-bios`. Options, older releases and removal:
[macOS and Linux installation](docs/macos-linux.md).

When setup did not open (an npm-installed release, or a run without a terminal),
deploy the work environment with:

```bash
agent-bios install
```

The installer opens a guided terminal UI with English, Korean and Japanese. Its
verified Textual bundle is included; a separate UI installation is unnecessary.
Choose only the dependencies and instructions you want. [Full setup options →](docs/setup.md)

To launch a CLI session, install and authenticate that host CLI, then run this from
your project:

```bash
"$HOME/.local/bin/agent-launch" claude
```

Use `codex` instead of `claude` for a Codex CLI session.

The full path works in every terminal. `agent-bios install` deploys the launcher
to `~/.local/bin`; the macOS and Linux command adds that directory to `PATH` for
terminals opened afterwards, but the terminal you installed from, and npm or
source installations, may not search it. With it on `PATH` you can type
`agent-launch` directly. In zsh and in PowerShell, installation also connects your
shell: `claude` or `codex` typed alone then opens the launcher
(`agent-bios shell remove` turns that off, `agent-bios shell restore` turns it back
on). Installation reports whether the directory is on `PATH` and what it did about
the connection.

1. Choose a Builder preset or **Custom**.
2. Review the model, review setup, and permissions. **Some presets request
   permission bypass**; select settings appropriate for your project.
3. Start the session. Choose **Software Engineer / Vanilla** to use the host's
   native setup without an agent-bios instructions snapshot.

Open **Instructions Studio** from the launcher or run `agent-bios instructions` to inspect the
library. `agent-bios status` shows the installed private release and its location.

<details>
<summary>Install from source instead</summary>

Use this repository's **Code** menu to copy its clone command or download its
source. From the obtained repository folder, run:

```bash
bash install.sh install
```

This route needs Bash and Python 3.12+; Node/npm are not acquisition prerequisites.
Keep using `bash install.sh <command>` from that source for management. A global
`agent-bios` command can belong to a different npm version.

</details>

`claude` and `codex` called with arguments, from a script, or in a shell without the
[shell connection](docs/advanced-launch.md#shell-connection) run the CLI itself and
receive no agent-bios content unless you turned on
[app defaults](docs/advanced-launch.md#app-defaults). Where installation connected your shell (zsh,
PowerShell), `claude` or `codex` typed alone opens the launcher. If you have an older
global installation, read [migration](docs/recovery.md#ownership-and-legacy-migration)
before changing it.

### In the Codex app

Open a local task on the machine you want to configure and send:

```text
Install https://github.com/kangminlee-maker/agent-bios
```

The agent follows [INSTALL.md](INSTALL.md), obtains a fixed source revision, and
asks for English, 한국어 or 日本語. Choose dependencies, no active instructions or specific
instructions, and optional app connection or instruction-file capture. Review the effects
before Apply. You do not need to supply a local path or install Codex CLI.

Once the registered command appears in the app, use `$agent-bios` for setup or management.
To add instructions to a task, explicitly ask it to use your chosen instructions there.
Installation and opening Instructions Studio do not activate task context.
[App use, off, and personal instruction import →](docs/setup.md#use-instructions-in-a-codex-app-task)

### In Claude Desktop

Claude Desktop opens conversations without a launcher, so agent-bios reaches it as a
local extension you install once. After installing agent-bios on the same Mac, run:

```bash
agent-bios app desktop
```

Open the `.mcpb` file it reports with Claude Desktop and confirm the installation.
In a conversation, ask for your agent-bios instructions: the extension returns your
saved selection as context for that conversation only. Nothing is added until you ask,
and a conversation already in progress receives nothing on its own.
[Desktop use, confirmation and limits →](docs/setup.md#use-instructions-in-claude-desktop)

### Sessions without the launcher

The Code tab of the Claude desktop app, the Codex desktop app and a `claude` or
`codex` that runs the CLI itself can start with your saved instruction selection and
one preset's child tiers. It is off until you turn it on:

```bash
agent-bios app defaults use
agent-bios app defaults status
agent-bios app defaults off
```

`use` writes into your Claude and Codex user configuration, so every session of that
host on the computer reads it; `off` removes what it wrote.
[What app defaults write, refuse and keep →](docs/advanced-launch.md#app-defaults)

## Your instruction library

Open **Instructions Studio** in the launcher, or run `agent-bios instructions`.
In the app, `$agent-bios` can manage the same library through conversation.

- **Read as you navigate.** Arrow keys move between reading controls and update
  the document as the library cursor moves; Enter is not required to read an item.
- **Recognize guide pointers.** Rules with explicit guide references show
  **→ GUIDE** and link to the guide, its delivery method, and its current state.
- **Switch items on or off.** Press **Space** in the library. `[x]` is on,
  `[ ]` is off, and `*` means the choice is not yet applied.
- **Apply deliberately.** Stage several choices, then use
  **Preview on/off → Apply**. Ordinary edits also use a revision-checked preview.

An item's **use** and its **delivery method** are separate. A selected rule may
be `always`, a guide `relevant`, or a procedure `requested`. Native hooks and
agents use separate opt-in adapters. Putting a guide next to its trigger does
not change either one's delivery.

Individual on/off choices take precedence over default domain/core selections.
Off is not deletion: content and edits remain available, including for learning.
Updates retain those choices; a full reset returns to installed defaults.

[Instructions controls, keyboard navigation, delivery methods, and included guides →](docs/instructions.md)

## How sessions work

**Library → your selection and edits → fixed snapshot → configured session**

Installation stores a release and its baseline in agent-bios-owned locations.
A configured launch compiles the selected content for its host. Later edits
affect future snapshots; managed CLI resume resolves the session's recorded snapshot.
App tasks use a separately selected snapshot returned through their tool/context path.
Turning app delivery off cannot erase text already present in the conversation.

Your own global instructions are **also loaded by default** in activated
sessions. Not overwriting them is different from excluding them. Supported Claude
versions offer selective global-document exclusion; the current Codex adapter
does not. Project instructions and prior conversation content are separate.

[Storage, session pins, and verification limits →](docs/session-model.md)

## Understand the reasoning

Choose **Understand!** in the launcher to explore why the instructions are written the
way they are. Select a coherent learning bundle rather than memorizing separate files.

The tutor chooses a small set of core learning points and tracks questions by their
source bullet. No bullet receives more than ten questions, including follow-ups.
It explains purposes, background, tradeoffs and limits, then summarizes and finishes
when the core points are covered. An explanation or closing summary needs no further
question. The tutor distinguishes documented reasons from inference and respects
pause or stop requests.

For example, a discussion of clarification might ask:
*“What would change in your next action if this ambiguity were resolved?”*

The aim is understanding when a rule helps—and where it stops helping.
This is learning for the person, not model training. Saving a personal discovery
requires your confirmation.

[Learning sessions and personal discoveries →](docs/understand.md)

## Stay in control

- **No default global rewrite.** Private installation leaves native instruction
  files, discovery directories, and hook settings alone. Explicit legacy
  migration is a separate operation, and
  [app defaults](docs/advanced-launch.md#app-defaults) write into a host's user
  configuration only after you turn them on.
- **Separate selection from permission.** Turning an item on does not bypass
  native hook/agent opt-in, host trust, or execution permissions.
- **Know what is verified.** `agent-bios verify` checks stored content and owned
  projections. `activation: unverified` is deliberate; it does not certify model
  consumption. Authenticated resume and some native integrations remain
  [incompletely verified](docs/session-model.md#verification-and-limits).
- **One lookup a day.** When you open the launcher, it asks for the latest
  agent-bios version, at most once a day, and shows a newer one beside yours. It asks
  npm, or the project's installation page on Windows and where there is no npm, and
  sends nothing about you; `AGENT_BIOS_UPDATE_CHECK=0` turns it off.
- **Inspect recovery before applying it.** Migration and reset have previews.
  Conflicting user-owned paths are reported, not permission to delete them.

## Documentation

| When you need more detail | Read |
| --- | --- |
| Install, connect the app, or import existing instructions | [Setup](docs/setup.md) |
| Install on macOS or Linux without npm: options, updates, removal | [macOS and Linux](docs/macos-linux.md) |
| Install on Windows and what the fixed address serves | [Windows](docs/windows.md) |
| Author, enable, restore, or inspect instructions items | [Instructions](docs/instructions.md) |
| Understand snapshots, storage, and session evidence | [Session model](docs/session-model.md) |
| Migrate, reset, or resolve installation conflicts | [Recovery](docs/recovery.md) |
| Configure presets, globals, shell connection, app defaults, native hooks, or review | [Advanced launch](docs/advanced-launch.md) |
| Learn the instructions and preserve a discovery | [Understand!](docs/understand.md) |
| Check prerequisites and optional tools | [Dependencies](DEPENDENCIES.md) |
| Develop this repository | [Contributing](CONTRIBUTING.md) — requires a checkout |

Use `agent-bios help` and `agent-bios instructions --help` for command discovery.
Source references: [delivery surfaces](SURFACES.md), [network contract](ENDPOINTS.md),
and [terminology](LEXICON.md).

## Adopting elsewhere

Review the `(private)` bindings and environment-specific dependencies before
adopting the defaults. Keep personal adjustments in Instructions Studio, or follow
[the source-authoring workflow](CONTRIBUTING.md#adopting-elsewhere) when changing
what the package ships.

## Scope

The package contains instruction sources and runtime machinery, not your
personal instructions state, learning events, session pins, credentials, or native settings.

## License

[MIT](LICENSE).
