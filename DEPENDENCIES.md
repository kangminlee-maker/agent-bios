# Dependencies

This file owns the dependency inventory, required capabilities, and the observed local
versions below, including the declared Python floor stated under Runtime tools. Other
required minimums come from the code that enforces them. The Textual
root pin and optional learning-validator pin belong to `launch/provision-venv.sh`.
`gates/build-ui-runtime.py` derives the exact shipped wheel inventory in
`compose/ui_runtime/manifest.json` from `TEXTUAL_PIN`; setup reads that inventory and
the optional validator pin. Guide `Environment Binding` sections own
role-slot/model choices and feature-specific host observations; `Evidence Base`
sections own measured behavior and numeric defaults.

Korean: [`ko/DEPENDENCIES.md`](ko/DEPENDENCIES.md). A version report or successful
package installation does not renew a native protocol, model-turn, or UI observation.
The verification column states the scope of each check.

## Runtime tools

**Python floor: 3.12** — the single owner of this value. Every shipped and author-side
Python file must parse under a real interpreter of that version, and every other
statement of the floor in this repository restates this line.
`gates/check-python-floor.py` reads the floor here, compiles both file sets with a real
floor interpreter, and fails on any declaration that disagrees. The floor is 3.12 rather
than 3.11 because shipped `launch/agent-launch.py` has used PEP 701 f-strings since
2026-09-11, so releases from v0.19.0 already required it while every document said 3.11.
Author-side work therefore needs a 3.12 interpreter present (`uv python install 3.12`);
without one the gate blocks rather than reporting a clean judgement of nothing.

The supported operating systems are macOS and Linux (`package.json` `os`). Private
transactions, instruction capture and app registration use POSIX file locks, file
descriptors and symlinks. The JSON setup protocol, machine-mode instructions operations,
import and app context use Python standard libraries. Interactive installation,
package/current-checkout Instructions Studio and the private/current-checkout launcher's
rich entrypoint load the shipped
offline UI dependencies. Optional learning validation and retained compatibility clients
have separate runtime requirements below.

| Tool | Required by | Required capability | Verified |
| --- | --- | --- | --- |
| `python3` | `compose/instructions*.py`, app bridge helper, `session-cost.py`, `launch/agent-launch.py`, `session-distill/distill.py` and `session-distill/runlib/` | Python 3.12+ (`tomllib`) for the private store, offline installer UI loader, import evidence, app receipts, native session adapter and the session-distill driver | 3.14.7 · version report · 2026-11-11 |
| `bash` | `install.sh`, shell adapters, provisioner and app helper command dispatch | Bash arrays and argument-preserving execution; macOS system Bash is supported | 3.2.57 · version report · 2026-09-12 |
| `git` | conversation source acquisition, clone updates, version-control workflows and `session-distill/runlib/gitread.py` | clone and detached checkout for a fixed source commit; worktrees and modern revision operations for development; `git show <rev>:<path>` for the driver's comparison of a tracked file's committed bytes against the working tree, where a path absent at a revision is a measurement and not an error. No Git checkout is required to use an installed npm package, and the driver asks git only for a run that compares commits | 2.50.1 · version report · 2026-11-11 |
| `zsh` | `launch/agent-launch.zsh`, the `launch/shell_integration.py` connection | shell functions, TTY checks and argument-preserving dispatch. Used by the shell connection, which install makes where the login shell is zsh; it is not required for ordinary private storage or app context use | 5.9 · version report · 2026-09-12 |
| `zstd` | `session-distill/runlib/census.py` and `session-distill/runlib/sources.py` | reading a compressed session capture the host wrote: the driver declares the binary it used (`declare.py` requires a `zstd` entry) rather than assuming one, and a census without it refuses by name (`ZSTD_UNAVAILABLE`) instead of reporting fewer sessions | 1.5.7 · version report · 2026-11-11 |
| `mktemp`, `cp` | wrapper temporary homes and shell utilities | BSD or GNU command interfaces | local inventory checks command availability; no package-version claim |
| `ioreg`, `ps` | conversation setup machine/process identity on macOS | local OS identity probes. Linux uses machine-id and `/proc`; machine identity has a host/filesystem fallback, while missing process evidence leaves a running attempt unconfirmed | source-defined probes; no separate tool version pin |
| Node.js | npm delivery, optional npm host installation and selected slide jobs | `package.json` requires Node >=18 for npm package delivery. The optional Claude npm recipe requires Node >=22; Codex npm installation and slide runtimes retain their own requirements. The Python instructions runtime does not require Node | 26.0.0 · version report · 2026-09-12 |
| `npm` | package delivery and optional host installation recipes | normal global package installation using the user's configured prefix/registry | 12.0.2 · version report · 2026-09-12 |
| Homebrew (`brew`) | optional setup installation recipes | available formula/cask installation commands selected in the reviewed setup plan; setup does not install Homebrew itself | local `--version` probe; no installation version pin |
| Python `venv`, `ensurepip` and pip | explicitly selected managed-environment installation | create an isolated environment using `AGENT_LAUNCH_PYTHON` (default `python3`); not prerequisites for loading the bundled installation UI. Some Linux Python distributions provide these components separately | clean venv creation and `pip check` · Python 3.14.5 · 2026-09-12 |
| Bundled Textual UI runtime | interactive `install`/`onboard`, package/current-checkout Instructions Studio TTY entrypoint, private/current-checkout launcher rich entrypoint | pure-Python wheels shipped under `compose/ui_runtime/`; the loader verifies and extracts them temporarily before UI imports. No system/managed Textual, pip installation or runtime network access is needed | manifest versions/hashes/licenses; offline clean-interpreter, TTY and backend-handoff checks · 2026-09-12 |
| Managed `textual` | standalone compatibility launcher copies, retained in-process APIs and author tests | optional environment at `${AGENT_LAUNCH_VENV:-$HOME/.local/share/agent-launch/venv}`. Its installation target is `TEXTUAL_PIN`; current package CLI UI paths use the shipped bundle | 8.2.8 · clean-venv installation/import, `pip check` and UI tests · 2026-09-12 |
| `rich` | Textual clients | included with the installer UI bundle and otherwise provided transitively by Textual; not a separate setup choice. Plain editing needs no optional syntax-highlighting packages | managed Textual environment and UI tests · 2026-09-12; bundled version belongs to the manifest |
| `jsonschema` | `learn/collect-learning.py`, `learn/check-learning.py`, `session-distill/runlib/validate.py` | Draft 2020-12 validation for user learning capture, author verification and every document the session-distill driver writes or reads (`validate.py` refuses by name — `JSONSCHEMA_MISSING`, `JSONSCHEMA_VERSION_MISMATCH`, `JSONSCHEMA_PIN_UNREADABLE` — rather than validating with an unverified version). `learn` uses a usable system validator, otherwise the configured managed interpreter. Installation target is `JSONSCHEMA_PIN` in the provisioner; `--learning-only` installs it without adding Textual | 4.26.0 · clean-venv installation/import and `pip check` 2026-09-12; import of the module the driver loads, equal to `JSONSCHEMA_PIN`, 2026-11-11 |

`agent-bios install` and `onboard` are interactive unless `--non-interactive` is explicit.
Selection flags seed the UI, and a non-TTY default call fails before writes. Python
3.12+ is still required. `compose/instructions_ui_runtime.py` validates the shipped bundle
before UI imports and uses one process-owned temporary extraction, cleaned on normal
exit and released by the launcher before backend `execve`. It creates no persistent UI
package installation. Missing, damaged or conflicting bundle state produces repair
guidance on the package UI entrypoints; the installer does not fall back to numbered UI.
Standalone compatibility launcher copies retain managed/numbered behavior. Imported
in-process APIs retain their existing dependency contract; CLI bundle activation is
explicit at the real entrypoints.

The terminal installer language chooser and its English/Korean/Japanese messages are
owned by `compose/instructions_setup_i18n.py`. This is a per-run UI choice before dependency
probes, not another instructions language or persisted host setting. Locale variables suggest
a starting choice; the user still sees the chooser. The JSON setup protocol accepts an
explicit review language while retaining its stable field names and exact values.

`agent-bios setup` needs Python 3.12+ and Bash, with no TTY, Textual, model SDK or new
server. It reuses `SetupController` for inspection, reviewed plans and fixed dependency
actions. Only explicit Apply runs selected actions; its durable receipts use private
state. `status` and `resume` inspect or prepare further review without executing
installation actions. The conversation client needs the host's normal local file and
command tools. `INSTALL.md` resolves the repository-link request to an explicitly
selected local source or one downloaded commit before reading `compose/setup/START.md`.
Source acquisition uses the host's download or Git tools and creates caller-owned
files before the installation plan; it is separate from setup Apply. No preinstalled
bridge, Codex CLI, Node.js or npm is required for this source-based conversation route.

Setup probes installed commands without installing or signing in. Available dependency
actions have fixed argv and run only after explicit selection and Apply. The app bridge
retains the configured managed-environment path for later learning calls. Host sign-in,
user MCP credentials, browser/job bindings and personal skills remain separate setup
steps; absence of an optional route does not make the local instructions store unavailable.
Manager recipes are offered only after their version probe succeeds. Creating a new
managed environment requires the selected Python venv/ensurepip bootstrap; an existing
managed interpreter does not need to bootstrap again. The provisioner checks Python
3.12+ before modifying the environment.

## Host agent CLIs

| CLI | Required by | Required capability | Verification |
| --- | --- | --- | --- |
| Claude Code | native Claude sessions, Claude worker/review routes and the session-distill driver's own calls (`session-distill/runlib/dispatch.py`) | `--model`, `--effort`, `--agents`, per-call `--append-system-prompt`, `--session-id`, `--resume`, `--mcp-config`, `--plugin-dir`, and the selected permission mode; native global/project loading remains native. A private installation's session takes its text by file: `--append-system-prompt-file` in an interactive session, whose text a resumed session has again, and child tiers as the agents of a `--plugin-dir` plugin, named `<plugin>:<agent>`, each with the `model`, `effort` and `tools` of its file; `--disallowedTools "Agent(<name>)"` keeps a tier's plain name from reaching another agent, and adds to a `--disallowedTools` the user forwards | 2.1.346 · launcher option parsing and native plugin validation · 2026-12-14. 2.1.358 · the prompt file in a print and an interactive session, new and resumed; a plugin agent's type name, system prompt, model, effort and tools; a denied plain agent name beside user-level agents of that name · 2026-12-28 |
| Claude Code, hermetic profile | `wrappers/claude-run.sh --profile hermetic` and `wrappers/claude_hermetic_evidence.py` | `--safe-mode`, `--setting-sources ""`, `--strict-mcp-config`, `--disable-slash-commands`, `--tools`, `--allowedTools`, `--permission-mode dontAsk`, `--json-schema`, `--session-id`, `--append-system-prompt-file`, `--output-format stream-json --verbose --include-partial-messages`; login through `CLAUDE_CODE_OAUTH_TOKEN` (`--bare` reads no token); `CLAUDE_CODE_MAX_OUTPUT_TOKENS`; session transcripts under `CLAUDE_CONFIG_DIR/projects` in the record shapes the helper reads | 2.1.346 · 2026-12-14 · real structured Sonnet and Opus dispatch, usage, transcript kinds and S3 view-window bounds verified. The producing profile was checked at the argument parser only. |
| Codex CLI | `compose/instructions_session.py`, launcher, Codex worker/review adapters and the session-distill driver's own calls (`session-distill/runlib/dispatch.py`) | per-call `-c`; cwd-aware `app-server --stdio` `config/read`; durable `thread/start`, `thread/inject_items`, `thread/read`; `codex resume`; `codex exec` and agent-config projection | 0.177.3 · local protocol, isolated thread lifecycle, tools and live structured dispatch · 2026-12-14 |

The checks below describe what each installed CLI demonstrated.

- Optional global-instruction exclusion requires Claude Code **2.1.263+**, enforced by
  `compose/instructions_session.py`. The adapter supplies `claudeMdExcludes` through one
  `--settings` argument and refuses a conflicting existing argument. Include/exclude/
  resume startup preserving project sources was observed on 2026-09-08. The current
  Codex adapter has no supported global-only exclusion in the verified 0.154.0 protocol;
  it refuses that choice instead of changing its sandbox or config home.
- The isolated Codex compatibility check covers cwd-aware configuration and prompt
  preservation, durable thread creation/injection/read and pin recovery, bridge skill
  discovery/removal, and user/project/session hook discovery. It does not claim hook
  execution or a model turn on that runtime.
- The Claude SWEEP projection requires `--restricted`, `--tools`, `--strict-mcp-config`
  and `--mcp-config`; parser/projection verification used 2.1.346. Its allowed tools and
  effort choices come from the launch bindings. A parser check is not a model-generation
  receipt.
- Native instructions hooks use the common installed Python carrier and typed event/matcher.
  Claude plugin validation ran on 2.1.346. Codex inline hook discovery and
  local-transport execution controls used 0.177.3. Existing host hooks, enablement and
  native trust remain in force. Discovery alone does not prove execution.
- The deep-review runner's command lines were run on Codex 0.180.0 (`codex exec` with
  `-s workspace-write`, `--no-subagents`, `--ignore-user-config`, `--disable apps`,
  `--ephemeral`, `--approvals-reviewer user`, `--effort`) and Claude 2.1.358 (`claude -p` with `--permission-mode`,
  `--tools`, `--allowed-tools`, `--strict-mcp-config`, `--no-session-persistence` and
  `--settings` carrying `disableAllHooks` and the sandbox). `codex review --uncommitted` was run on
  Codex 0.180.0, and the `code-review` skill on Claude 2.1.358. These feature observations are not refreshed
  by the current `--version` reports. Authenticated instructions-agent execution and post-fix
  authenticated resume remain unverified.

## Codex app

The Codex desktop app is a separate host from the Codex CLI. Its optional bridge needs
native skill discovery for `~/.agents/skills/agent-bios`, the explicit-invocation policy in
`compose/app_bridge/agents/openai.yaml`, and Python plus `/bin/bash` for its helper.
`CODEX_THREAD_ID` supplies the current task identity; an explicit real `--session` id
can substitute when absent. The bridge resolves the confirmed private installation
and saved roots on each call. Local app registration and receipt tests do not establish
a minimum desktop-app version or prove native discovery/model reading.

An explicit installation request can use the bridge's `setup` forwarding, including
`setup start` to locate the installation guide. This route does not need a task identity
or run `session use`; native task identity is required for task-context receipts only.
Review/apply context instead binds the machine, user, paths, package, working directory
and effect-relevant environment. Status receipts describe recorded attempts; `handoff`
separates package/runtime verification from helper registration, integrity and usability.
Read-only `try_transaction_lock` in `compose/instructions_transaction.py` permits current
checks without waiting for another writer or creating synchronization state. If it
cannot acquire safe synchronization, handoff reports `verification: "deferred"` and
unobserved readiness fields as `null`, while status still returns recorded progress.
`verification: "checked"` reports that the checks ran; their individual results remain
separate.
A caller uses `helper_argv` only with `helper_usable`, or `setup_argv` with
`package_verified`, and supplies the returned environment. Neither flag proves native
skill discovery. The engine does not install or configure the host's file/command tools.

`app session preview/use/off/status` manages **returned task context**, not a new Codex
CLI session. This route uses no separate Codex CLI subprocess, no Textual runtime and
no direct model SDK. Instructions Studio needs a terminal; rich UI remains optional. App use
requires explicit selection, enables no native hooks or agents, and Off cannot retract
previously returned text. Registration is off by default and owns only its discovery
link, preserving global instruction files and foreign entries.

## Claude Desktop

Claude Desktop has no launch to project into and no skill root an installer can reach,
so it pulls through a local MCP server. `agent-bios app desktop` writes a `.mcpb` bundle
under the private state root; the user installs it through Desktop's own dialog, and
agent-bios writes nothing into Desktop's directories or `claude_desktop_config.json`.
The bundle's server (`compose/app_desktop/server.py`) is standard-library Python speaking
MCP 2025-11-25 over stdio, with no network service. Desktop resolves a bare `python3`
through the user's login-shell `PATH` and ships no Python of its own, so the manifest names
the absolute interpreter that generated it; that interpreter must stay installed, and the
bundle is regenerated after it changes. The server resolves the confirmed private release
on every call.

Desktop sends no conversation identity with a tool call, so `app session --host
claude-desktop` mints one on preview or use. Measured on Desktop 2.16120.0 (macOS,
2026-09-30): the bundle route, protocol 2025-11-25, a 140,666-byte result delivered
inline, and delivery with end-marker confirmation in both chat and the Code tab. The Code
tab runs Claude Code on the user's own `~/.claude`, but its extension server still starts
outside the session's working directory, so project scope stays excluded there too.
Windows and `roots/list` are unverified. Local tests do not establish that a given Desktop
version loads the bundle.

## App defaults

`agent-bios app defaults` writes into the host configuration that sessions started
without the launcher read; `compose/instructions_app.py` is the writer. It relies on
these host behaviours:

- Claude Code reads a rule in the user `rules/` folder and agents in the user `agents/`
  folder, in a CLI session and in the desktop app's Code tab, and a child agent reads
  the rule too. A launcher session needs the per-call `claudeMdExcludes` to leave one
  rule file out and `--disallowedTools "Agent(<name>)"` to refuse an agent type.
- Codex reads the home `AGENTS.md`, and a role under `[agents.<name>]` with
  `description` and `config_file` in the home `config.toml`, in the CLI and in the
  desktop app. The desktop app's threads do not receive `developer_instructions` from
  that file, which is why the selection text is carried by `AGENTS.md`. Where
  `AGENTS.override.md` is in the home, Codex leaves `AGENTS.md` unread.
- Codex's `project_doc_max_bytes`, 32,768 by default, cuts project instruction files
  only; above it a session shows one warning line that counts the home file too.

Measured on Claude Code 2.1.358, Codex CLI 0.180.0 and both desktop apps, 2026-12-29
(`FINDINGS.md` F-80). The desktop apps' versions were not recorded, and no test here
starts an app.

## Instruction import

Local instruction import also needs no model SDK or parser framework. Standard-library
code discovers fixed instruction filenames at known global and explicit project roots,
captures redacted evidence through `learn/redact.py`, and validates source digests,
coverage, project/host scope and the store transaction. The host agent authors content,
consumption placement and trigger descriptions; it is not a deterministic classifier.
Planning/applying requires an installed baseline. Original native files remain intact
and may still be loaded independently by the host.

## Private instructions assets

- **Native instructions hooks and agents** require explicit `--instructions-native` and a supported
  installed carrier. Claude agents retain their authored frontmatter in per-item
  plugins; names are plugin-qualified. Codex agent-semantic translation remains separate
  work. Neither route registers global hooks by default.
- **Codex role templates** (`codex/agents/*.toml`) are carried in the immutable private
  release. Private installation does not require copies under the native host home.
- **Management bootstrap** (`compose/bootstrap/SKILL.md`) and selected requested
  procedures are private snapshot resources. **No-instructions mode omits the bootstrap and
  agent-bios instruction text.** The optional app discovery bridge is a separate entry;
  registration alone does not select task context.

## Models and optional integrations

Concrete role-slot/model bindings belong to each guide's `Environment Binding` and the
launch profile. Providers are Anthropic and OpenAI; host login supplies authentication.
Agent-bios does not install credentials or infer a model account from dependency probes.

- **Slide-writing static HTML/PDF companion** — its primary guide requires no renderer.
  The selected static path needs Python standard libraries for preparation and acceptance;
  rendering additionally needs a job-bound Node executable, Playwright module, `pdf-lib`
  beside that module, and a Chromium-family browser executable. These are not installed
  by instructions delivery. The 2026-09-09 job verification used Node 24.19.0, Playwright 1.62.1,
  pdf-lib 1.17.1 and browser 152.0.7977.83; it is separate from the current host Node report.
- **Deep review** — uses the configured host CLI rather than another core tool, and
  follows one procedure on either host: one reviewer covers what the material states and
  each further reviewer derives one side it leaves unstated. The session writes one
  self-contained packet per reviewer into a folder and runs the launcher's review entry on
  it once (`agent-launch --review FOLDER`). The entry starts every reviewer together, each
  from its packet alone as a fresh process of the launcher's runner
  (`agent-launch --run-reviewer`): `codex exec` on a Codex seat, `claude -p` on a Claude
  seat, each in an empty folder of its own that the runner removes afterwards. A review
  row of a preset a user composes names the same runner for one reviewer. The entry writes
  each report beside its packet and prints which settings it used, where the reviewers
  ran, how each one ended and the step that follows. A reviewer
  reads files anywhere, writes inside that folder and the CLI's temp area, and reads the
  public web; it has no connected tool servers or apps, runs no session hooks and starts
  no further agents. The confinement is the CLI's own sandbox: Codex `workspace-write`,
  where a request to run outside it is refused because a person is named as approvals
  reviewer and `codex exec` has nobody to ask; the Claude Code shell sandbox (absent on
  native Windows, where the tool list stands alone). The family, the frontier model
  and the effort come from the settings the session's launch settled, which the entry
  reads from the session's environment (`AGENT_LAUNCH_REVIEW`), from the launch record of
  the session, or from the installed profile for a session no launch started. The
  user-level instructions and sign-in stay inherited. When a reviewer ends without a
  report, the entry prints the step by the cause its CLI states: a cause the user can
  clear, such as a missing sign-in, is put to the user and the same command runs again
  afterwards; a cause that stays, such as a usage limit or a sign-in the user is unable to
  complete, is run again with `--backup NAME`, which moves that reviewer to the session's
  own family (where the cause stays on that family as well, the session reports the
  reviewer as uncovered); a failure with an unclear cause is run once more. A rerun starts
  only the reviewers that are without a report, one run works on a folder at a time, and
  one reviewer often takes ten minutes or more, so the session runs the entry in the
  background or with a time limit of an hour. Where the other family's CLI is not
  installed, the contract says so and the
  entry starts the reviewers on the session's own family. The `deep-review` and
  `session-distill` presets carry the procedure in their contract;
  `agent-launch --review-choice TARGET` prints it for a change that gets the deep review,
  where a `balanced` session reads it at its review gates and the `deep-review` skill on
  request, in any session that carries the skill. A session carries the skill where the launcher
  activated it with the `builder-base` domain selected; its instructions then list the
  skill among the requested procedures with the path of its file. Personal reviewers
  register in
  `review-methods.local.toml`.
- **Built-in code review** — the `fast-batch` preset reviews every change with the
  host's own code review rather than another tool, and the `balanced` preset every change
  that `agent-launch --review-choice` leaves there: `/code-review` in Claude Code, and the
  `codex review` command in Codex, named in the contract with its resolved path and the
  options that select the change (`--uncommitted`, `--base`, `--commit`). It runs on the
  host's own settings: the model and effort are the ones that host is configured with.
- **Cross-family review adapters** — private routes resolve `wrappers/codex-run.sh`,
  `codex-helm.sh` and `claude-run.sh` from the selected package. Their command paths,
  binding, reach and fallback are declared in the launch contract. An unavailable or
  unauthenticated opposite-family route is reported, not credited as a completed review.
- **Codex delegation** — codex-cli 0.177.3 marks `-c` and `features.multi_agent` deprecated.
  The launcher still needs per-session overrides for reasoning effort, instructions,
  and agent definitions. The app server rejects named profiles. To disable delegation
  the launcher and runner set `agents.enabled=false` and `features.multi_agent_v2=false`
  alongside the legacy switch. Local request inspection on 2026-12-14 confirmed
  that the agent creation tool disappears even with V2 enabled in the user configuration.
- **Codex capture** — `codex-run --capture DIR` records one call's evidence through
  `wrappers/codex_frame_filter.py` (standard-library Python 3), resolved beside the adapter.
  It reads codex-cli's trace frames, which appear only under the caller's
  `RUST_LOG=tungstenite::protocol=trace,codex_otel.log_only=info,codex_core::responses_retry=warn`;
  the channel is unsupported and version-bound, so a capture without it attests no model.
  Distill pins codex-cli 0.177.3. Three live structured S6 calls on 2026-12-14 verified
  the compact write format. It covers one root turn and an optional warmup. The CLI
  events, write headers, request thread, server frames and token counts must agree.
  Multiple generations in that format leave the roles unverified. A capture refuses a codex whose
  version is not `CODEX_RUN_VERSION` (`HOST_VERSION_MISMATCH`), and every exit the adapter takes
  before it starts codex names its code (`codex-run: CODE ...`), which the distill driver records
  as the call's `runner_refused`.
<!-- mcp-inventory:start -->
<!-- facts: {"bundlers": {"compose/app_desktop/server.py": ["compose/instructions_app.py"]}, "capabilities": [], "servers": ["compose/app_desktop/server.py"]} -->
- **MCP servers** — derived from source by `gates/check-mcp-inventory.py`.
  Shipped servers: `compose/app_desktop/server.py` (bundled by `compose/instructions_app.py`).
  Launch capabilities offering `mcp-stdio-v1`: none, so no shipped review method requires MCP; the launcher registers a user-specific server only through a selected capability that declares it.
<!-- mcp-inventory:end -->
- **spreadsheet-processing** — an optional skill referenced by the spreadsheet rule
  when those instructions are selected. If unavailable, its inline plain-tools/code and real
  spreadsheet-engine validation fallback applies.

Host `config.toml`, `settings.json`, `hooks.json` and credentials are untracked,
user-owned state. `launch/agent-launch.toml` carries launch bindings without secrets.

## Re-verify

Read the current local inventory without installing packages or starting model turns:

```bash
python3 -B - <<'PY'
import json, os, pathlib, sys
repo = pathlib.Path.cwd()
sys.path.insert(0, str(repo / 'compose'))
from instructions_setup import dependency_inventory
for row in dependency_inventory(repo, {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}):
    print(json.dumps({key: row[key] for key in ('id', 'status', 'version', 'path', 'manual_reason')}, ensure_ascii=False))
PY
```

Inspect the installed private state using this checkout's runtime:

```bash
bash install.sh verify
bash install.sh instructions status --json
bash install.sh app status --json
bash install.sh app desktop --dry-run --json
```

Provision packages only when explicitly requested for learning validation, compatibility
clients or author tests. These commands are not needed by the package CLI UI; they may access
the configured package index and modify the managed environment:

```bash
bash launch/provision-venv.sh
bash launch/provision-venv.sh --learning-only
```

The author-side bundle checks are offline. They verify the root pin, exact wheel
metadata and licenses, isolated imports/rendering, cleanup and negative controls:

```bash
python3 gates/build-ui-runtime.py --check
python3 gates/build-ui-runtime.py --self-test
```

Only the builder's explicit `--build` path fetches packages; do not hand-edit wheel
archives or their manifest.

Author-side work needs an interpreter of the declared floor on the machine, which is a
prerequisite of the gates rather than of the package: `gates/check-python-floor.py`
compiles every shipped and author-side Python with it, and blocks when it is absent,
because a run with no floor interpreter has judged nothing about parsing. Install one
with `uv python install 3.12`, or name an existing one in `AGENT_BIOS_FLOOR_PYTHON`; the
gate verifies that interpreter's own version against the floor before using it. A
compile under whatever `python3` resolves to is not a substitute — on a machine whose
`python3` is newer than the floor it accepts syntax the floor rejects, which is how
v0.19.0-v0.19.3 shipped code needing 3.12 under a documented 3.11.

Discovery follows `$HOME`: it looks on `PATH`, at the running interpreter, and under
`$HOME/.local/share/uv/python`. Under a substituted HOME — a sandbox, a fixture tree, an
audit harness — none of those resolve, so the gate finds no floor interpreter and blocks
instead of passing. That is the declared behavior rather than a defect, so a caller that
runs the gate with its own HOME must name the interpreter in `AGENT_BIOS_FLOOR_PYTHON`.
No umbrella path reaches that state: `gates/check-parity.sh` never sets HOME.

The full author umbrella also exercises compatibility clients and can provision its
managed test environment, so it is not a read-only machine inventory:

```bash
python3 gates/check-python-floor.py
bash -n install.sh launch/provision-venv.sh wrappers/codex-run.sh wrappers/codex-helm.sh wrappers/claude-run.sh
python3 wrappers/claude_hermetic_evidence.py --self-test
python3 wrappers/codex_frame_filter.py --self-test
zsh -n launch/agent-launch.zsh
./gates/check-parity.sh
```

## Ownership

| Owner | Owns |
| --- | --- |
| `DEPENDENCIES.md` | required capability inventory, scoped local version observations, and the declared Python floor every other statement of it restates |
| `gates/check-python-floor.py` | reading that floor, compiling both Python sets with a real interpreter of it, and the licensed asymmetries that may differ |
| `launch/provision-venv.sh` | Textual root pin, `JSONSCHEMA_PIN` and explicit managed package installation |
| `gates/build-ui-runtime.py` | author-side bundle generation and offline check/self-test |
| `compose/ui_runtime/manifest.json` | generated exact UI wheel inventory, versions, hashes and licenses |
| `compose/instructions_ui_runtime.py` | offline verification, process-lifetime extraction and release |
| `compose/instructions_setup.py` | shared SetupController, local inventory and reviewed dependency recipes |
| `package.json` and runtime validators | supported platforms, the Node minimum, and the runtime validators that enforce the Python floor stated above rather than restating it |
| guide `Environment Binding` and launch profile | role/model bindings and feature-specific host evidence |
| guide `Evidence Base` | measured behavior and numeric defaults |
