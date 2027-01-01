# Sessions, storage, and verification

[← Overview](../README.md) · [Setup](setup.md) · [Instructions](instructions.md) · [Sessions](session-model.md) · [Recovery](recovery.md) · [Launch](advanced-launch.md) · [Understand!](understand.md)

**Library → selection and edits → immutable snapshot → configured session**

## Instructions ownership

Single source of truth for the instructions and scoped guides supplied to activated
Claude Code or Codex CLI sessions, or explicitly chosen Codex app tasks. Edit once;
the private instructions compiler projects the selected content through the chosen delivery route.

The product supplies deployable instructions for coding agents and the CLI that
installs, verifies, and evolves them. The npm package ships the instructions; `install.sh` is both the
`agent-bios` CLI entry and the deployer.

## Authored layers

Two authored layers:

- **Always-in-an-activated-session instructions** — `claude/CLAUDE.md` is the English canonical and `codex/AGENTS.md` its generated host projection. They hold compact invariants, decision principles, and guide pointers. A clean private install does not copy either file into a host's global discovery path; `compose/instructions_catalog.py` inventories their registered items and compiles the selected rules into an immutable session snapshot.
- **Scoped guides** — `claude/guides/`, with generated Codex mirrors. The snapshot compiler copies selected guides to private generation-qualified paths and emits their router. Procedures, tables, numbers, and environment-specific content live here.

## Activation and Vanilla

The private install does not replace the `codex` or `claude` shell commands by default. Run
`agent-launch claude` or `agent-launch codex` explicitly to open the preflight, or pass `--preset NAME HOST` for a
configured non-interactive launch. Software Engineer / Vanilla structurally projects
no agent-bios snapshot, launch contract, tier binding, or permission flag. After a
fresh private install—or after an explicit legacy migration—the native CLI therefore
receives no automatic agent-bios content; the user's own native global and project
instructions still follow the host's normal loading rules. `--resume-session ID`
loads the recorded host/session pin rather than resolving current defaults; with
`--dry-run` it prints the command that resume would start and the folder it would
start it in, and starts nothing. A Claude session started with `--bg` runs with the
launch's instructions under an id of Claude's own and has no pin: open it with
`claude attach`.

[App defaults](advanced-launch.md#app-defaults) are the opt-in exception: while they
are on for a host, its sessions read the saved selection and are offered one preset's
child tiers from the host's user configuration, a native or Vanilla session included.
A Claude session the launcher starts leaves them out; a Codex session the launcher
starts reads them as well as the launcher's delivery. They record no session pin.

Per-item on/off overrides take precedence over default-mode launch-domain selection.
No-instructions mode emits no instructions. Explicit selected mode keeps inclusion within its
targets; disabled items stay excluded and unrelated enabled overrides do not leak in.
Imported items also respect their host/project scope. See [instructions selection](instructions.md#manage-the-library). Existing host globals are loaded by default; [selective exclusion](advanced-launch.md#global-instruction-files) is a separate host-specific option.

## Codex app tasks

App tasks have an explicit [use/off workflow](setup.md#use-instructions-in-a-codex-app-task).
Use returns a selected snapshot through the tool/context path and records a
`returned-as-context` receipt separately from native CLI pins. Stored registration
and returned text do not prove native app discovery or model reading. Off stops
further managed use, but cannot retract earlier context; a new task is needed for
clean exclusion. Management and instruction capture do not activate task context.

## Claude Desktop conversations

Desktop conversations pull through the [Desktop extension](setup.md#use-instructions-in-claude-desktop).
Use returns the selected snapshot as a tool result and records a `returned-as-context`
receipt under an identity agent-bios mints, because Desktop sends none. An end-marker line
reported back confirms the text was read to its end, not that it stayed inline. Nothing
reaches a conversation that did not ask, including one already in progress.

## Storage layout

From a clone, `bash install.sh install` is the same default path. The release lives
under `~/.local/share/agent-bios/runtime/releases/`; baseline tuples and transaction
journals live under that runtime root, immutable snapshots, pins and the files of
each Claude launch (`launches/<digest>/`: the session's prompt file and, for a preset
that delegates, its child tiers) under
`~/.local/share/agent-bios/sessions/`, and user packages, overlays, tombstones,
learnings, history, and trash under `~/.config/agent-bios/corpus/`. The corresponding
`AGENT_BIOS_STATE_DIR` and `AGENT_BIOS_INSTRUCTIONS_DIR` environment variables relocate
those private roots, each as an absolute path; `AGENT_LAUNCH_VENV` relocates the managed dependency environment.
The `corpus/` directory name is retained for storage compatibility; the naming
change does not move user data. Older environment names remain
[compatibility aliases](instructions.md#compatibility).
The UI entrypoints use their verified process-temporary bundle without
requiring a preinstalled Textual runtime.
The owned `agent-launch` entrypoint exports `AGENT_BIOS_PRIVATE_INSTRUCTIONS=1` and the
immutable `AGENT_BIOS_PACKAGE_ROOT`; the launcher also recognizes the private install
record when the explicit marker is absent. These select the private runtime and do not
claim that any host session has loaded a snapshot.
[App defaults](advanced-launch.md#app-defaults) keep their record at
`runtime/app-defaults.json` and their Codex role files under `runtime/app-defaults/codex/`
in the state root; what else they write is in the host's own configuration folder.

## Verification and limits

`agent-bios verify` checks the recorded immutable release file-by-file, reloads a
non-empty catalog from that release, matches the store's last successful baseline to
the install record, and verifies the owned launcher/profile/status projections. Its
result says `activation: unverified`: neither stored bytes nor a dry-run argv proves a
host loaded the snapshot.

Instructions selection seeds future activated sessions, not plain CLI/Vanilla. A one-off
`--instructions-domains` selection applies only to that launch. The store composes an
immutable `ContentRef`; Codex startup preserves the effective native developer
instructions, injects the private instructions and dynamic launch contract, creates and
reads back a durable host thread, then records its pin. Claude uses the per-call
append and requested session id and records a pin only after observing that id in the
native session log. Startup and resume check pending activations only for the
host being launched. A Claude profile can point its `projects` directory directly at
`~/.claude/projects`. In that case the launcher reads the default directory and
requires the requested session ID and working directory in the same record. Other
directory targets, linked project folders and linked logs supply no evidence. An
unverified activation stays pending and the next session can start. When Claude exits
and no transcript entry exists for the requested session, the launcher closes that
activation, so a session opened and closed untouched leaves no activation behind. Where
the launcher was killed before that, the first launch of Claude a day or more after the
session started closes it by the same check, where the folder of the transcripts can be
seen; a session still open then is recorded again
at its first turn, as long as its launcher runs. Its
launch files stay: they are named by what they hold, a later launch with the same
instructions and preset uses them again, and nothing removes them. A launch or a
resume that finds something else under that name stops and names the path; once its
owner has moved it away, the next launch writes the folder again. The activation
stays pending where the configuration folder is reached through a link that led elsewhere
when the session started, and where the activation cannot be removed. An activation kept
for the link stays pending on each later launch of Claude while the link leads elsewhere;
once it leads back, the session is pinned if it wrote a transcript and its activation is
closed after that day if it wrote none. The check sees the folders as they are when it
runs: a transcript written where a link or a rename has since taken it out of sight does
not keep its activation. A removal that deletes the record and fails on its
folder closes the activation and leaves the empty folder.

The record is the launcher's and the session is the person's. Where the launcher cannot
keep the record while Claude runs, as when the pin cannot be written or the working
directory the session started in has become a link, it stops looking and Claude runs to
its own end. The check after the exit tries once more; where that fails too, the launcher
says what failed and the activation stays pending for a later launch. Either way the
launch returns the host's exit status, and for a host a signal ended that is 128 plus the
signal's number, as a shell reports it. The pending check passes over an activation it
cannot process: a journal it cannot read or parse, a pin it cannot write or that belongs
to another activation, a snapshot that is missing or was edited, or a Codex working
directory that is gone leaves that activation pending with the reason on stderr, and the
session starts.

Real-host probes cover Codex and Claude first-turn delivery,
including instructions propagation to a launcher-generated Claude workhorse. Claude
resume restores the pin's exact environment provenance rather than changing an unset
config-home variable into an explicit default. Post-fix authenticated resume remains
unverified. Snapshot pin integrity alone does
not establish that a resumed model request succeeded.

The native Claude plugin bootstrap has advertised selected plugin roots and
qualified instructions agents. An edited instructions `SessionStart` hook ran automatically
through its generated plugin. Codex 0.153.4 discovery retains user, project and session
hooks alongside the selected instructions. A real-host test with a local transport verifies
that a generated `SessionStart` hook runs and injects context after its exact definition
is trusted; the untrusted control does neither. This test uses no external model.
Authenticated instructions-agent execution and native skill-menu registration remain
unverified; they are separate from hook delivery and launcher-tier child evidence.

Pins preserve environment provenance rather than reconstructing it: the host's
config-home variable, and `HOME` when needed for default lookup, retain their
recorded unset, set, or explicitly empty state. A relative native home is resolved
from the recorded canonical cwd. Pins lacking that context fail explicitly at resume;
it is never inferred from the caller's environment.

A pin also records the environment values its launch asked to have again at resume
(`launch_environment`). The launcher records one: `AGENT_LAUNCH_REVIEW`, the review
settings of the launch — its host, the profile it read, the family its deep reviewers
run on and the frontier model of each host. A resume through the launcher sets what
the pin recorded, and `agent-launch --review` reads the same entry from the pin of the
session its shell names when the value is absent from that shell. A pin without the
entry sets nothing, and its session reviews with the installed profile.

Named native Codex profiles (`--profile` / `-p`) are not supported for private
activation by the verified 0.153.4 adapter: that host exposes profiles on runtime
commands but not its effective-config app-server surface. The launcher refuses
this combination before creating a session rather than substituting base settings.
Plain CLI/Vanilla profile use is unchanged. Activated private Codex sessions also
refuse native `--cd`/`-C` cwd overrides before delivery; change to the target project
first so snapshot scope and native execution agree. Ordinary CLI/Vanilla forwarding
keeps its native behavior.

Snapshots outside no-instructions mode retain the immutable private management bootstrap
and put its exact path in the injected startup text, so `$agent-bios` has private
procedure access even without native skill discovery. Selected requested procedures are exposed the same
way. This is not a claim that either host registered them in its native skill menu;
native skill registration remains unverified.

## Scope

The repository and npm package contain instructions sources and private runtime machinery,
not a user's authoring state, learning events, snapshots, pins, activation journals,
credentials, native settings, or generated temporary files.
