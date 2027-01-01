# AGENTS.md — working rules for developing this repo

## Product purpose — read before every task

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

Before designing, implementing, reviewing, or documenting a change, identify how
it advances or preserves this purpose. Judge a proposed simplification by whether
it preserves instruction selection, package adoption, continuity, and authority
boundaries.
Record material exclusions with their reasons and revisit conditions in the
decision ledger. The purpose is the decision criterion; future capabilities must
not be described as already implemented.

This block is the canonical purpose text. `gates/check-product-purpose.py`
**ENFORCES** its presence, its README projection (regenerate with `--emit`), root
`CLAUDE.md`'s import of this file, and this file's byte ceiling. Purpose alignment
and model attention remain **CONVENTION**, evaluated in review.

**This repo's product is agent instructions. Do not confuse the product with your
instructions.** `claude/CLAUDE.md`, `codex/AGENTS.md`, `claude/guides/` and
`codex/guides/` are **payload** — content deployed to other machines (the shipped
set is `package.json` `files[]`). Editing them changes what ships, not how you work
here; `ko/` holds their Korean projections and reference documents, which stay in
the checkout. How you work here is this file.

English, matching `README.md` and `LEXICON.md`. Every rule names the code that
enforces it: **ENFORCED** = a gate fails on violation, **CONVENTION** = no gate
exists, only review catches it. Re-derive any rule from the named file before
treating it as authority.

## What goes where

| Kind | Home |
| --- | --- |
| How to work in this repo | **`AGENTS.md`** (this file), imported by root `CLAUDE.md` |
| What the system is and how it is shaped | **`README.md`** — user-facing, and gate-bound |
| Terminology, concept homes | **`ontology/instances/graph.json`** §lexicon — `LEXICON.md` is **generated** from it (§5) |
| Where knowledge and tools reach a model, and what each place admits | **`SURFACES.md`** — `gates/check-surfaces.py` holds each surface to an authority path that exists; whether the installer, compiler, and session adapters agree with it is for review |
| The network operations agent-bios speaks, and the zero-egress default | **`ENDPOINTS.md`** — held against the code by `gates/check-endpoints.py` |
| Open product-defect queue between review rounds | **`FINDINGS.md`** — closing an entry means deleting it (a resolution marker fails `gates/check-lexicon.py`) |
| External tools, host CLIs, verified versions | **`DEPENDENCIES.md`** |
| Current structure dashboard | **`IMPLEMENTATION_MAP.html`** — names the commands that derive live state; dated measurements and completion records stay outside it |
| What was decided here, and what it closed | **`decisions/decisions.jsonl`** via `decisions/record-decision.py` (§10) |
| Dated records — handoffs, round records, superseded designs | **`design/archive/`** — never edited after the day they describe, and no runtime file may point into it |
| Work in flight — a design that must stay current until it lands | **`design/<initiative>/`** (isolated) |
| Regenerable pipeline snapshots | **`session-distill/out/`** |
| Deployed instruction text | **`claude/`**, **`codex/`** — payload, not docs — and **`ko/`**, their Korean projections and reference documents, never installed. `claude/CLAUDE.md` is the canonical text and `codex/`, `ko/codex/` its projections (§4); `claude/skills/` is one tree for both hosts, not mirrored; the private catalog and store select session content |
| Instructions classification | **`compose/domains.json`**, gated by `compose/check-domains.py` |
| Launch bindings and projection | **`launch/agent-launch.toml`**, `launch/agent-launch.py` |
| Runtime-projection checks | **`gates/check_parity.py`** (`--list`, `--only`) |
| Cost accounting | **`session-cost.py`** |
| npm payload boundary | **`package.json` `files[]`** — `gates/check-package.sh`, both ways (§6) |
| Shipped machinery outside the instructions | **`learn/`**, **`wrappers/`**, **`compose/`**, **`launch/`**, `session-cost.py`, and the session-distill driver — exact members in `package.json` `files[]` |
| Author-side only, never shipped | **`gates/`**, **`ontology/`**, **`decisions/`**, **`design/`**, **`research/`**, **`benchmarks/`**, **`packages/`**, and within `session-distill/` the fixtures, the v1 curator stages and the ledger migrator — `gates/check-package.sh` holds the boundary for what its `AUTHOR_SIDE_DIRS` and `AUTHOR_SIDE_FILES` name, and the installer refuses `research/` and `packages/`; `ontology/` is held by neither, so this row alone keeps it out of `files[]` |

## 1. Active files describe the present — CONVENTION, partly enforced

Code, `README.md`, `LEXICON.md`, and this file state current behavior, current
contracts, current failure handling. Change narratives, rejected alternatives,
migration rationale, and handoff logs live in `design/`. The reason is misreading:
a past-tense sentence next to current code reads as a present fact to people and models.

`gates/check-lexicon.py` exempts dated snapshots through its archive allowlist
(`ARCHIVE`). Read it before assuming coverage: it names files, two filename prefixes
and `design/archive/` whole, not `design/` wholesale, so a new file elsewhere under
`design/` is scanned like any live file, and a deprecated token in it fails.

## 2. Dated records are written once, not edited — CONVENTION (new)

A file whose name carries its timestamp has its age on the label; an overwritten
"current state" file claims to be now and is no particular time. For a new record
under `design/`, write a new file rather than editing a prior one, and carry the
point in time in the file:

```
design/<initiative>/<YYYY-MM-DD>T<HHMM>--<short-sha>--<slug>.md
```

```yaml
---
created_at: 2026-08-04T14:20:00+09:00
head: 6541703          # the commit the content was true at
kind: handoff | design | review | backlog
supersedes: <previous snapshot filename>
---
```

Existing `HANDOFF.md` / `DESIGN.md` files stay unsplit — they are themselves
history, and a number in them is a claim about a past tree.

## 3. The gates run before every commit, all of them before main — ENFORCED once per clone, CONVENTION until then

Once per clone — until it is run, nothing is enforced:

```bash
git config core.hooksPath .githooks
```

| Stage | What runs | What holds it |
| --- | --- | --- |
| Every commit | `gates/check-package.sh`, and the legs of `gates/check-parity.sh` the staged paths need (`gates/leg_areas.py`) | `.githooks/pre-commit` aborts the commit on failure |
| Before a merge to `main`, and before a publish | every leg: `bash gates/full-run.sh` | `.githooks/pre-push` refuses a push to `main`, and `gates/check-publish.sh --guard` a publish, whose tree no full run passed on |

- **Run `bash gates/full-run.sh` before merging a pull request** (CONVENTION): GitHub
  merges where no hook runs. It records the tree, so a merge that changes no content
  needs no second run. `./gates/check-parity.sh` by hand runs every leg.
- **The gates judge a snapshot of the index**: when their output disagrees with what
  you see on disk, the difference is unstaged. A commit whose index moved while they
  ran is refused, so coordinate index writes with any parallel session.
- **Legs run `AGENT_BIOS_PARITY_JOBS` at a time (default 6).** Raise it only for a
  run you attend: timing-sensitive tests fail under load. Re-measure a timing claim
  from the runner's `LEGS longest:` line and `time`, with the load average beside it.
- **Stop a gate run by its own process id**: `pkill -f check-parity` kills your own
  commit.
- `AGENT_BIOS_SELF_TEST_STOP_AT_FIRST_FAILURE=1` ends the distill, inventory, dispatch
  and projection self-tests at their first failure, for narrowing one planted fault;
  the umbrella and the hook unset it.
- There is no npm test script: the hook and `gates/full-run.sh` are the author-side
  gates, and `.github/workflows/windows.yml` exercises the native Windows installer.
- Publishing has its own gates, wired in `package.json` `scripts` (`prepack`,
  `prepublishOnly`): they refuse a superseded model binding and a dirty or
  unreachable HEAD.

**Blocking is for deterministically decidable violations only** — a generator diff, a
token's presence, a path prefix, a set or version comparison, a parse on the declared
floor — and for a gate that judged nothing. Whether a rule earns its place in the
deployed global, or a guide's number is still true, is for a person to decide or
re-measure. Gate a judgment call and people learn to route around the gate.

`gates/check-parity.sh` is the umbrella and the list of its legs; the hook, the runner
and each gate state their own workings in their headers.

## 4. Never hand-edit `codex/` or `ko/codex/` — ENFORCED

They are generated projections of `claude/` and `ko/claude/`
(`gates/emit-mirrors.py` `TREES`), differing only in config-home variable and title,
plus one pinned Codex-only authorization bullet. `claude/skills/` is not projected —
one tree serves both hosts through `compose/instructions_catalog.py`. Edit order:

1. Edit `claude/` — and `ko/claude/` when the change is user-facing.
2. `python3 gates/emit-mirrors.py`
3. `./gates/check-parity.sh`

`check-parity.sh` compares against what the generator would emit (`emit-mirrors.py
--check`), so a hand edit to a projected file fails. `codex/agents/*.toml` and the part
of `codex/config-additions.toml` above its `[agents.*]` tables have no Claude
counterpart and are authored where they are.

## 5. Terminology comes from the ontology's lexicon block — ENFORCED

`LEXICON.md` is itself a projection: its four tables come from
`ontology/instances/graph.json` `lexicon` via `ontology/emit-lexicon.py`, and
`emit-lexicon.py --check` (in the ontology gate) fails any hand edit. Edit the
graph, re-emit, then run `gates/check-lexicon.py`: it scans every tracked text file
outside its archive allowlist for deprecated tokens (`DENY`), each documented in
`LEXICON.md`.

It also enforces **concept homes**: a machinery file whose path carries a concept's
slug lives under that concept's declared home. The trees in `NOT_A_HOME` (the
instructions trees, `design/`, `benchmarks/`, `research/`, `packages/`) are exempt —
a slug there is a mention, not a home — and a home matching no file fails as stale.
Named user-prose and UI-image exceptions live in `DOC_MENTIONS`, each with its own
reason, and exempt nothing else.

Adding a concept: find the nearest existing term in `LEXICON.md` first, then
reuse / extend / rename / split explicitly, in the same change — in the graph.

## 6. Anything the installer reads at runtime must be in `files[]` — ENFORCED

`gates/check-package.sh` holds three directions:

1. **Every runtime path ships.** The gate derives the real `$REPO/...` references
   from `install.sh` and `compose/assemble.py` and fails on any path missing from
   `package.json` `files[]`. Such a path is invisible from a clone and fatal on npm.
2. **Author-side files stay out**: everything under `gates/`, and each author-side
   file declared by name inside a shipped directory. npm expands a directory entry
   to its whole subtree, so the question is asked of the **files**, not of the
   entries. A path deliberately left unshipped is listed in the gate's `EXEMPT` with
   its reason, and its caller guards the absence.
3. **Shipped prose names only paths the user will have** — instructions markdown and
   shipped config alike, because a launch preset's mission instructs an agent as a
   guide does. A file may name author-side paths only by declaring `audience: author`
   and stating `Requires an agent-bios checkout` in its own text; the private store
   gives such a guide to a session only from a checkout. A nonexistent path fails
   regardless of the declaration.

The declaration has one reader, in `compose/assemble.py`: the gate imports
`author_only` from it and the store `declares_author`. Author-side imports shipped, never the reverse, since the
payload cannot depend on `gates/`.

The shipped UI wheels and `compose/ui_runtime/manifest.json` are generated: change
`TEXTUAL_PIN` in `launch/provision-venv.sh` and rebuild with
`python3 gates/build-ui-runtime.py --build`, whose header has the procedure.

## 7. Rule bodies use role slots and tiers, not model names — CONVENTION, with a gated exception

Concrete bindings live in each guide's `Environment Binding`. A new model updates
that row; the rules stay untouched.

`CONTRIBUTING.md` (Instruction design) names the exceptions: tool surface, dependency
capability, and the prompting guides. `claude-prompting.md` and `gpt-prompting.md`
are model-version-bound — their advice inverts between model generations — so they
list concrete ids in `targets:` frontmatter, and `launch/check-prompting-targets.sh`
**ENFORCES** that `launch/agent-launch.toml` binds no model a guide leaves unlisted.

That gate checks naming, not re-derivation: one line in `targets:` satisfies it. When
a model binding changes, and before trusting either guide, run
`python3 gates/check-prompting-sources.py --online` and read `derived_at` and
`source_pins` in each guide. Re-read the source and revise the guidance before
updating `derived_at`: recording a hash does not establish a derivation. The tool's
header says what a pin proves.

## 8. The canonical always surface is a per-activated-session token budget — CONVENTION, with its 20 KiB cap ENFORCED

Selected rules from `claude/CLAUDE.md` reach explicitly activated sessions through
`compose/instructions_catalog.py`, `compose/instructions_store.py`, and
`compose/instructions_session.py`. Child reach requires its own projection evidence.
The source file is not the user's global instruction file; private installation
preserves native `AGENTS.md` and `CLAUDE.md`. Procedures, tables, numbers, and
worked examples belong in a guide.

A recognition trigger belongs on the selected always surface when the agent needs
it before recognizing the situation. The procedure it routes to belongs behind a
guide pointer; moving the procedure must preserve that reachable trigger.

Numbers live in the owning guide's `Evidence Base`; measure with `session-cost.py`.

**The canonical always surface is capped.** `claude/CLAUDE.md` stays within
`CEILING_BYTES` in `gates/check-global-file.py`, counted on the staged file; the gate's
header names the decision record. Within the cap an edit is open, and room freed by
deleting or merging a rule can be reused. A rule that does not fit goes to a guide, a
skill, or session-level injection; if none can hold it, that is the case to bring —
not a bullet. The gate **ENFORCES** the cap and only discloses the lines `HEAD` lacks:
whether a new line earns its place is a judgement.

## 9. Deploying the working tree is not `agent-bios install`

`install.sh` resolves `REPO` to its own resolved location,
so the globally installed `agent-bios install` deploys **the published npm
package**, not this tree. To deploy what you are editing:

```bash
bash install.sh install --non-interactive
```

`install` and `onboard` otherwise open the interactive UI, including when selection
flags are present. Non-TTY callers must opt out explicitly; `--instructions`/`--select`
initialize UI choices, while private `--domains` calls require `--non-interactive`.
The bundled UI requires Python 3.12+, not a preinstalled Textual environment.

Three more, each of which cost a real failed attempt:

- `npm i -g agent-bios@latest` right after publish installs the **previous** version (stale
  packument, exit 0). Pin exact — `npm i -g agent-bios@X.Y.Z` — then verify the *deployed*
  release, never the registry: the `package.json` under the `package_root` that the state
  folder's `runtime/private-install.json` records. The exact pin itself fails with `ETARGET` until npm's
  metadata cache catches up, minutes later; add `--prefer-online` rather than waiting.
- `install.sh` parks caller input on fd 3 and restores it for interactive installation
  and payload-bearing commands; machine installation must use `--non-interactive`.
- Publish instructions that call a new CLI subcommand only after the CLI carrying it ships.

## 10. Record a decision when it closes an alternative — CONVENTION

```bash
python3 decisions/record-decision.py --kind design|direction|stop|steering \
  --summary "..." --closed "the alternative this ruled out" --why "..."
```

`--render`, `--timeline` and `--graph` read the ledger back; `--check` validates it,
in the parity umbrella too. Add `--backfill` when the decision was made earlier than
it is recorded: its instant is when it was typed, and intervals touching it read as
unreliable.

The bar is structural, not a matter of taste: the tool refuses a record that closes
nothing. Routine implementation choices are not decisions; a rejection, a deferral, a
stop, or a redirect is. Abandoned directions matter most — they have no other trace,
and are the first thing you want when asking where something went wrong.

You supply meaning only: the tool owns id, timestamp, branch, HEAD, dirty state, and
the session. An id derives from the record's content, so ledgers written on two
branches merge by concatenation and a hand-edited row fails `--check`. Work volume is
time, derived by `--timeline` and never stored. The ledger stays in the checkout:
`gates/check-package.sh` fails `decisions/` in `files[]`. The tool's header holds the
reasoning.

## 11. Ontology claims come from the implementation, never from authoring — ENFORCED

`ontology/extract.py` derives them and `ontology/check-ontology.py` fails on disagreement —
including the counts stated in `ontology/` prose. A dependency map that is confidently wrong
is worse than no map, so it is gated like code, not maintained like docs.

```bash
python3 ontology/impact.py <entity|path>   # what must change with it, and what enforces that
python3 ontology/impact.py --diff          # obligations where one side moved and the other did not
python3 ontology/extract.py                # re-derive the ontology's facts from source
python3 ontology/check-ontology.py         # hold ontology/ against the code (+ --self-test)
```

`!!` in `impact.py` output marks an obligation nothing enforces — the list worth reading.
`--diff` discloses rather than blocks; only `check-ontology.py` is wired into the gate suite.
After editing `install.sh`, expect `check-ontology.py` to fail on drifted evidence literals
before any test does: fix those by re-measuring, never by editing the number to match.

## Ontology rounds

A round deepens the ontology deliberately, bears judgement, and is expensive; the loop that
runs on every change (`impact.py --diff` plus the gate suite) only discloses. A commit never
waits on a round of semantic judgement.

**Before running or reviewing a round, read `ontology/rounds.md`** — purpose, stage order, the
five claim states, question admission, the ratchet, the output unit, the judge. Two of its
rules bind work outside a round:

- Every entry of a gate scope, an exemption list or a licence names its site and carries its
  own reason. A declaration naming no site excuses every site.
- A negative control builds its own rows. One that indexes a live list stops testing, silently,
  when that list empties; after resolving an item, re-read the controls for ones gone quiet.

## 12. A failure is ours when our code relied on what no contract promises — CONVENTION

Before fixing or dismissing a failure, name the contract the failing code relied on. The
contract sources are fixed in advance, so the answer is a lookup rather than a judgement made
after the fact: for the operating system, POSIX and the macOS headers and man pages; for
Python's wrappers, the standard library documentation; for a host CLI, its official
documentation and its `--help`; for this repo's own code, its design record.

- **Ours** — the code relied on behaviour no contract states, or broke one. Fix the code.
- **The environment's** — the code stayed inside its contracts and the environment did not
  deliver what they promise, or ran out of a resource (disk, pipe memory, network). Do not route
  around it in code. What remains ours is that the code neither hangs nor corrupts state on it,
  and that the failure names its cause.
- **Both** — an environment fault exposed a defect of ours. Fix ours; record the environment's.
- **No contract exists** — a host's transcript format, an undocumented cache. Relying on it is
  itself outside contract, so validating that input and refusing a drift by name is ours.

"It reproduces on a clean branch" shows only that the change under review did not cause the
failure; it does not make the failure the environment's. Working at the OS level is not the
risk this rule names; leaning on what its interfaces do not promise is.

## Before you believe a green gate

A green gate means "it ran", not "it checked your change".

- **A gate that never scanned your file is green about nothing.**
  `gates/check-lexicon.py` builds its file set from `git ls-files`, so a new
  untracked file is not scanned. Run `git add -N <file>` before trusting a lexicon
  or concept-home result, then stage it fully before committing (see the traps).
- **Assert the subject set is non-empty before any "no bad X" claim.** An empty
  set satisfies everything.
- **A check that cannot fire is not a check.** `check-package.sh` registers every
  leg's subject set, refuses to report clean when a registered leg judged nothing, and
  reports per leg — an aggregate count is how a zero hides. A leg the environment cannot
  run (no `npm`, no pinned `jsonschema`) is named `SKIPPED` on stderr and the run still
  ends OK: read for it.
- **Know which legs run.** `bash install.sh verify` checks stored runtime state —
  the private release, baseline, catalog, and owned launcher paths — and reports
  activation as unverified. Run `gates/check-package.sh` and the umbrella from the
  checkout for the package, mirror and instructions checks.
- **A gate you have not seen fail is not a gate.** `gates/check_parity.py` and
  `launch/check-prompting-targets.sh` ship no `--self-test`, so the umbrella's green
  is not every leg having a negative control. When you add a check, add its negative
  control: plant a violation and watch it fail by name, then revert the fix and watch
  the control fail — a control written against a bug it does not actually test
  survives a faithful revert. `gates/control-audit.py` runs that revert test across
  the Python gates and discloses, exit 0; re-run it for the current figure.
- **Ask what it operated on, and who reads the result.** A positive control proves
  the mechanism can fire on the input you chose: enumerate the real subjects and look
  at them. `grep` for the consumers of any new field or label — if the only reader is
  the thing that produced it, it does nothing yet, and a label that changes only what
  a gate tolerates changes nothing a user receives.
- **Verify against the artifact, not a document about it.** Design records,
  handoffs, and dashboards are dated claims — count the ledger, read the code.

## Where authority lives

One value has one owner, and every other surface is generated from it. Generating makes a
one-sided edit impossible instead of merely detectable. A restatement survives only where the
second surface is a semantic transformation of the first — a translation, or a compression to a
different altitude — and then it is anchored and the reason is declared. A gate holding its own
copy of the value is a third restatement, not a guard. The rules above are this one's cases;
where a case still gates a restatement that could be generated, that is a debt, not a design.

The owners are the rows of "What goes where". Re-derive a relationship from its owner; use
`ontology/impact.py` for the obligations currently represented in the graph.

Documents are gate-bound too — the README entrypoints to their documentation links, the
layout in `CONTRIBUTING.md` and the launch contracts in `docs/advanced-launch.md` with their
Korean references, the `severity contract` anchor in `docs/instructions.md` — so relocating a contract
includes its check.

## What this file deliberately leaves out

General engineering discipline — tool traps, verification menus, spawn policy,
review contracts — is not repeated here. It is available through the instructions
selected for an activated session; plain CLI and Vanilla do not receive it
automatically. Only repo-specific working rules belong in this file.

This file stays within `AGENTS_CEILING_BYTES` in `gates/check-product-purpose.py`
(**ENFORCED**): a Codex session holds only the first 32 KiB of a project's instruction
files and says nothing about the rest. The procedure for one task lives beside that
task, with one line here saying when to read it; how a gate works lives in its header.

## Traps that cost a real attempt here

- **A gate that runs `git init` under the hook's exported `GIT_DIR` rewrites the real
  `.git/config`** (`core.worktree`) and breaks `git status`. Scrub `GIT_DIR`/`GIT_WORK_TREE`
  before creating a scratch repo inside a gate (`gates/check-global-file.py` `scratch_env`); the
  hook detects and restores the value, but only after the damage.
- **`git add -A` sweeps files that other sessions left untracked in the tree.** Add by name.
- **A launcher run without `--config launch/agent-launch.toml` reads `AGENT_LAUNCH_CONFIG`
  where it is set, else the DEPLOYED profile where one is installed**, so a probe that
  "passes" may be probing the last release. Options go before the host.
- **The Bash tool is zsh**: `$var` does not word-split, `$ref:path` is a history modifier — a
  probe loop that reports uniform results is a reason to check the instrument first.
- **`cost` follows `learn`'s fd-3 rule** (§9): `install.sh` parks standard input on fd 3 and
  hands it only to a subcommand whose dispatch line restores it (`<&3`); a new
  payload-bearing subcommand needs that line.
- **An intent-to-add entry (`git add -N`) breaks the commit hook** where the staged paths
  call for the package gate's self-test: the index snapshot has no content for it, and
  `check-package.sh --self-test` reports "self-test missed a planted violation". `-N` is for running the lexicon gate by hand; `git add` fully (or `git reset`
  the path) before committing.
- **A restored module can still run as its mutant**: Python's bytecode cache records the source
  mtime to the second, so a file copied back and re-imported within that second runs the cached
  mutant, and `python3 -B` stops writes, not reads. Delete `__pycache__` before and after every
  revert experiment; a file run as `__main__` is not cached.
- **Machine-wide pipe memory runs out, and the failure names a test line**: XNU caps all pipe
  buffers together at 16 MiB (`PIPE_KVAMAX`), and a new pipe grows past 512 bytes only below
  the cap. When a hook fails with a broken pipe or a wait on a child's output hangs, measure
  the headroom first — open up to 20 pipes non-blocking, write 64 KiB into each and count how
  many grow past 512 bytes — and never stress the cap: every session on the machine shares it.
  A gate's stand-in program reads its whole input before it exits (§12).

## Commits

Declarative-sentence titles stating the insight, not the mechanics — "Review independence is
the axis; the enum was the blocker". Releases: `Release vX.Y.Z`.
