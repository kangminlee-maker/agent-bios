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
**ENFORCES** its non-empty presence, its README projection, and root `CLAUDE.md`'s
import of this file; its self-test plants missing, empty, and divergent subjects.
Purpose alignment and model attention remain **CONVENTION**, evaluated in review.
Regenerate the README block with `python3 gates/check-product-purpose.py --emit`.

**This repo's product is agent instructions. Do not confuse the product with your
instructions.** `claude/CLAUDE.md`, `codex/AGENTS.md`, `claude/guides/`,
`codex/guides/`, and all of `ko/` are **payload** — content deployed to other
machines (private release inventory in `compose/instructions_catalog.py` and
`compose/instructions_install.py`; the shipped set is `package.json` `files[]`).
Editing them changes what ships, not how you work here.
How you work here is this file.

English, matching `README.md` and `LEXICON.md`. Every rule names the code that
enforces it: **ENFORCED** = a gate fails on violation, **CONVENTION** = no gate
exists, only review catches it. Re-derive any rule from the named file before
treating it as authority.

## What goes where

| Kind | Home |
| --- | --- |
| How to work in this repo | **`AGENTS.md`** (this file), imported by root `CLAUDE.md` |
| What the system is and how it is shaped | **`README.md`** — user-facing, and gate-bound |
| Terminology, concept homes | **`ontology/instances/graph.json`** §lexicon — `LEXICON.md` is **generated** from it by `ontology/emit-lexicon.py` (`--check` fails a hand edit) and read by `gates/check-lexicon.py` |
| Where knowledge and tools reach a model, and what each place admits | **`SURFACES.md`** — held against the code by `gates/check-surfaces.py` |
| The network operations agent-bios speaks, and the zero-egress default | **`ENDPOINTS.md`** — held against the code by `gates/check-endpoints.py` |
| Open product-defect queue between review rounds | **`FINDINGS.md`** — closing an entry means deleting it (a resolution marker fails `gates/check-lexicon.py`) |
| External tools, host CLIs, verified versions | **`DEPENDENCIES.md`** |
| Current structure dashboard | **`IMPLEMENTATION_MAP.html`** |
| What was decided here, and what it closed | **`decisions/decisions.jsonl`** via `decisions/record-decision.py` |
| Dated records — handoffs, round records, superseded designs | **`design/archive/`** — never edited after the day they describe, and no runtime file may point into it |
| Work in flight — a design that must stay current until it lands | **`design/<initiative>/`** (isolated) |
| Regenerable pipeline snapshots | **`session-distill/out/`** |
| Deployed instruction text | **`claude/`**, **`codex/`**, **`ko/`** — payload, not docs; `claude/skills/` is one tree for both hosts, not mirrored |
| Shipped machinery outside the instructions | **`learn/`**, **`wrappers/`**, **`compose/`**, **`launch/`**, `session-cost.py`, and the session-distill driver (`session-distill/distill.py`, `runlib/`, `schemas/`, `tables/`, `packets/` and its three json tables) — exact members in `package.json` `files[]` |
| Author-side only, never shipped | **`gates/`**, **`ontology/`**, **`decisions/`**, **`design/`**, **`research/`**, **`benchmarks/`**, **`packages/`**, and within `session-distill/` the fixtures, the v1 curator stages and the ledger migrator — `gates/check-package.sh` holds the boundary, file by file where a directory rule cannot |

## 1. Active files describe the present — CONVENTION, partly enforced

Code, `README.md`, `LEXICON.md`, and this file state current behavior, current
contracts, current failure handling. Change narratives, rejected alternatives,
migration rationale, and handoff logs live in `design/`.

This is already half-mechanical: `gates/check-lexicon.py` carries an archive
allowlist (`ARCHIVE`) precisely because a dated snapshot keeps the words
as written at the time. Read it before assuming coverage — it names **individual
paths**, not `design/` wholesale, so a new file under `design/` is scanned like
any live file and a deprecated token in it fails. Live files get no exemption at
all.

The reason is misreading, not tidiness — a past-tense sentence sitting next to
current code reads as a present fact to both people and models.

## 2. Dated records are written once, not edited — CONVENTION (new)

`design/session-distill/HANDOFF.md` announced itself as the single source of
truth while reporting the ledger as 74 entries in one place and 78 in another;
the artifact held 83. It was stale, self-inconsistent, and still told you to read
it first. That is fixed — the figures now carry their dates and the header gives
the command that re-derives current state — so treat this as the reason for the
rule, not as a live defect.

That is what a continuously overwritten "current state" file decays into: it
claims to be now, and is no particular time. A file whose name carries its
timestamp cannot rot, because its age is on the label.

For new records under `design/`, write a new file rather than editing a prior
one, and carry the point in time in the file:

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

Existing `HANDOFF.md` / `DESIGN.md` files are not retroactively split — they are
themselves history. Numbers in them are claims about a past tree; re-derive from
the artifact (`ledger.json`, the code) before acting on any of them.

## 3. The gates run before every commit, all of them before main — ENFORCED once per clone, CONVENTION until then

Once per clone:

```bash
git config core.hooksPath .githooks
```

**The gates run in two stages.**

| Stage | What runs | What holds it |
| --- | --- | --- |
| Every commit | `gates/check-package.sh`, and the legs of `gates/check-parity.sh` the staged paths need | `.githooks/pre-commit` aborts the commit on failure |
| Before a merge to `main`, and before a publish | every leg: `bash gates/full-run.sh` | `.githooks/pre-push` refuses a push to `main`, and `gates/check-publish.sh --guard` a publish, whose tree no full run passed on |

`gates/leg_areas.py` owns which long legs which paths need. The rest, every check of the repo's own
content among them, run for every commit. A leg its tables do not name runs for every commit, and a
changed path they do not name runs every leg, so a gap in them costs time and hides nothing. What was
left out is counted on the runner's `LEGS left out:` line. A gate's own `--self-test` comes in when that
gate changes, not when its subject does; a planted mutation that went stale because its target moved
shows in the full run.

`gates/full-run.sh` judges a commit in a throwaway clone and records its TREE under the shared git
directory (`agent-bios-full-run/`), so a merge that changes no content needs no second run. A pull
request is merged on GitHub, where no hook runs: **run it before merging one** (CONVENTION; the push of
the branch reminds you). `./gates/check-parity.sh` run by hand runs every leg.

The umbrella records its external legs and `gates/run-legs.py` runs them `AGENT_BIOS_PARITY_JOBS` at a
time (default 6). Twelve at a time made a signal-timing test fail under load (2026-12-26), so raise it
only for a run you attend. No leg changes the tracked source tree, so none runs alone (`-a`); Python's
bytecode caches (`__pycache__/`, which git ignores) are the one write a leg still makes there. Each leg
runs with a TMPDIR of its own and fails for anything it leaves there. The runner's closing
`LEGS longest:` line names each run's longest legs; a timing claim is re-measured from it and `time`,
with the load average beside it, because sessions on this machine share its cores: the same tree took
559s on a quiet machine and 921s beside two other umbrellas (`9e13f0d5`, 2026-12-26). Never
`pkill -f check-parity` while a commit runs, because that kills your own commit.

The distill, inventory, dispatch and projection self-tests, run with
`AGENT_BIOS_SELF_TEST_STOP_AT_FIRST_FAILURE=1`, leave right after their first failure, which is all a
revert row or an audit asking whether one planted fault is caught needs. The umbrella and the hook
unset the variable, so an inherited shell never shortens a gate.

The umbrella took **50m26s** until 2026-08-31, and the cause was not the scenarios.
Each of the suite's twelve `install`/`verify` runs ends in `install.sh`'s `cmd_verify`,
which re-ran this umbrella on the tree the umbrella was already judging — the suite sets
`REPO="$PWD"` and writes only into a sandbox HOME, so all twelve re-derived one unchanged
answer, 3m37s each, 86% of a commit, and no assertion in the suite read the result.
`cmd_verify` now skips the parity gate under `AGENT_BIOS_IN_INSTALL_TEST`, announcing the
skip; the payload and prompting-target gates keep running there because at 0.16s together
they buy back nothing and their running is what proves verify still wires its gates up.
Re-measure before quoting either number — this one has been wrong by 4× before.

`gates/test-install-guides.sh` exercises compatibility installation; the instructions
test suite exercises private installation and session delivery. The hook lives in
the repo rather than
`.git/hooks` so the rule travels with the code instead of with one laptop — the
`git config` line above is the only part each clone must do by hand, and until it
is run, nothing is enforced.

**The gates run against a snapshot of the index, not your working tree and not the
live index.** Git commits the index, so a gate that reads the checkout judges
something else entirely: staging a bad file and restoring it on disk used to commit
clean. The hook copies the index once, up front, and derives everything from that
copy — the tree it materialises into a temp directory, the staged-file count, and the
`GIT_INDEX_FILE` the git-reading legs inherit — with `GIT_DIR`/`GIT_WORK_TREE`
pointing them at the same state. The copy is what makes a second session in the same
checkout survivable: the live index is shared, and a `git add` landing mid-run used to
give the legs a path list with no bytes behind it. Nothing is stashed, so an
interrupted hook cannot leave the repo mid-surgery. If gate output disagrees with what
you see on disk, the difference is unstaged.

**A commit whose index moved while the gates ran is refused.** The snapshot keeps each
gate self-consistent but cannot change what git commits — git re-reads the live index
to build the commit — so the hook compares the tree afterwards and fails by name when
it differs. A tree hash is decidable, which is why this one blocks. Coordinate index
writes with any parallel session rather than racing them.

The Windows workflow in `.github/workflows/windows.yml` builds and exercises the
native Windows installer. There is no npm test script; the commit hook and
`gates/full-run.sh` are the author-side gates.

It is an umbrella — the mirror generator's `--check`, the domain manifest gate,
the assembler scenario suite, the payload gate's self-test, the learning-record
and redaction gates, the promotion-manifest staleness check, the decision-record
self-test, the lexicon gate, the content-hygiene gate (the shipped distribution
carries no org or personal binding outside `(private)`-marked lines or per-reason
exemptions), the endpoint-contract gate (`ENDPOINTS.md`'s wire literals against the
code, and the zero-egress default against the real transport resolver), the MCP
inventory projection (the servers the package ships, derived from code into
`DEPENDENCIES.md` and its Korean reference), the Python-floor gate (every shipped and
author-side Python compiled by a real interpreter of the floor `DEPENDENCIES.md`
declares, and every restatement of that floor held against it), and the
review-routing golden (which pins the
rendered review contract byte-for-byte across every setup/host/family
combination), each with its own `--self-test` negative control. Line numbers are
omitted deliberately: they were wrong within a day of being written.

| Check | Character |
| --- | --- |
| Codex/ko-codex trees diverge from their projection | blocking — a generator diff is decidable |
| Deprecated terminology token as a live identifier | blocking — token presence is decidable |
| Machinery file outside its declared concept home | blocking — a path prefix is decidable |
| Runtime path missing from the npm payload | blocking — derived from real references |
| Launch config binds a model no prompting guide covers | blocking — a set comparison |
| A decision record that closes no alternative | blocking — an empty list is decidable |
| Python that does not parse on the declared floor | blocking — a real interpreter of the floor decides |
| A floor declaration disagreeing with `DEPENDENCIES.md` | blocking — a version comparison is decidable |
| No interpreter of the floor on the machine | blocking — the parse half judged nothing, and clean-about-nothing is the failure this table exists to prevent |
| Whether a rule earns its place in the deployed global | not gated — a person decides |
| Whether a number in a guide is still true | not gated — re-measure |

Blocking is for deterministically decidable violations only. Gate a judgment
call and people learn to route around the gate.

`bash install.sh verify` checks the private release, baseline, catalog, and owned
launcher paths through `compose/instructions_install.py`; it reports activation as
unverified. Run the author-side package and parity gates explicitly from the
checkout. The compatibility `cmd_verify` in `install.sh` runs those gates only
when its required author-side paths are present.
Publishing is gated separately: `npm prepack` runs `gates/check-publish.sh --stamp`
and `prepublishOnly` runs `--guard` (`package.json` `scripts`), refusing a dirty or
unreachable HEAD and stamping `provenance.json` with the commit the tarball carries.

## 4. Never hand-edit `codex/` or `ko/codex/` — ENFORCED

They are generated projections of `claude/` and `ko/claude/`
(`gates/emit-mirrors.py` `TREES`), differing only in config-home variable and title,
plus one pinned Codex-only authorization bullet. `claude/skills/` is not projected —
one tree serves both hosts through `compose/instructions_catalog.py`. Edit order:

1. Edit `claude/` — and `ko/claude/` when the change is user-facing.
2. `python3 gates/emit-mirrors.py`
3. `./gates/check-parity.sh`

`check-parity.sh` compares against what the generator would emit (`emit-mirrors.py
--check`), so any hand edit to the Codex side fails.

## 5. Terminology comes from the ontology's lexicon block — ENFORCED

`LEXICON.md` is itself a projection: its four tables come from
`ontology/instances/graph.json` `lexicon` via `ontology/emit-lexicon.py`, and
`emit-lexicon.py --check` (in the ontology gate) fails any hand edit — so editing
`LEXICON.md` directly is the same class of error as editing `codex/`. Edit the
graph, re-emit, then run `gates/check-lexicon.py`, which reads the emitted file:
it scans every tracked text file outside its archive allowlist for deprecated
tokens (`DENY`). Every enforced token must be documented in LEXICON.md, and both
the file set and the denylist are asserted non-empty, so a green run cannot pass
over nothing.

It also enforces **concept homes**: a machinery file whose path carries a
concept's slug must live under that concept's declared home. The trees named in
`NOT_A_HOME` (the instructions trees, `design/`, `benchmarks/`, `research/`, `packages/`)
are exempt — a slug there is a mention, not a home. A home matching no file fails
as a stale declaration.

Named user prose and UI-image exceptions live in `check-lexicon.py`'s
`DOC_MENTIONS`, each with its own reason. They do not exempt the `docs/` tree's
machinery, satisfy an otherwise empty implementation home, or bypass terminology
and archive-reference checks.

Adding a concept: find the nearest existing term in LEXICON.md first, then
reuse / extend / rename / split explicitly, in the same change — in the graph.

## 6. Anything the installer reads at runtime must be in `files[]` — ENFORCED

`gates/check-package.sh` greps the real `$REPO/...` references out of
`install.sh` and `compose/assemble.py` and fails on any path missing from
`package.json` `files[]`. Derived, not a hardcoded list, so a path added later is
covered automatically.

Three directions in all. The second: everything under `gates/` is author-side and
must **not** appear in `files[]`, as must the author-side files declared by name
inside shipped directories. The question is asked of the author-side **files**,
not of the `files[]` entries — npm expands a directory entry to its whole
subtree, so an entry can pack a file no entry names. Exemptions are individually
justified in the gate (`EXEMPT`), and an author-side path the installer really
does reach at runtime must be declared in `RUNTIME_GUARDED` with the literal
guard that protects it, which the gate then requires to still be present in the
referring file.

The third: **shipped prose may not name a path the user will not have.** It covers
the instructions markdown and shipped config alike, because a launch preset's mission
instructs an agent exactly as a guide does. A file may name author-side paths only
by declaring `audience: author` and stating `Requires an agent-bios checkout` in
its own text — and `compose/assemble.py` withholds such a file from delivery, so
the declaration now decides what a packaged user receives instead of only
excusing a reference. A nonexistent path fails regardless of the declaration:
`audience: author` excuses naming a path the reader will not have, never one
nobody has.

The declaration has one reader: `check-package.sh` imports `author_only` from
`compose/assemble.py` rather than parsing the frontmatter again, because the gate
only tolerates what that withholding makes safe. The direction is fixed —
author-side imports shipped, never the reverse, since the payload cannot depend
on `gates/`. A self-test case breaks the assembler's reader and requires the
gate's exemption to vanish with it, so the single-sourcing is proven, not stated.

This gate exists because an unshipped runtime path is invisible from a clone and
fatal on npm — every check you run from the clone passes.

`--self-test` plants each of these violations into a throwaway copy of the tracked
tree and requires the gate to fail **by name** on it, positive control first so a
failure is attributable to the mutation. It runs in the parity umbrella.

The shipped UI wheels and `compose/ui_runtime/manifest.json` are generated runtime
content. `launch/provision-venv.sh` owns `TEXTUAL_PIN`; regenerate the bundle with the
author-side `gates/build-ui-runtime.py --build`, which can access the network. Its
`--check` and `--self-test` run offline in the umbrella and validate the exact wheel
inventory, metadata, hashes, licenses and isolated loading. Do not hand-edit wheels or
their manifest. `compose/instructions_ui_runtime.py` owns temporary extraction and release;
the actual CLI entrypoints activate it before Rich/Textual imports.

## 7. Rule bodies use role slots and tiers, not model names — CONVENTION, with a gated exception

Concrete bindings live in each guide's `Environment Binding`. A new model updates
that row; the rules stay untouched.

The real exception is the prompting guides: `claude-prompting.md` and
`gpt-prompting.md` are model-version-bound — their advice inverts between model
generations — so they list concrete ids in `targets:` frontmatter.
`launch/check-prompting-targets.sh` ENFORCES this, failing when
`launch/agent-launch.toml` binds a model no prompting guide covers, which is
exactly when the guidance needs re-deriving.

`CONTRIBUTING.md` (Instruction design) names the tool-surface, dependency-capability,
and model-version-bound prompting-guide exceptions. The prompting-target gate
enforces the configured-model coverage requirement.

**But the gate checks NAMING, not re-derivation.** `check-prompting-targets.sh` computes
`configured - declared`: it fails when the launch config binds a model no guide lists, and
one line added to `targets:` satisfies it forever. That is correct as far as it goes —
"was this guide re-derived for this model" is not decidable, and this repo blocks only on
what is. What IS decidable is whether the source moved:

```bash
python3 gates/check-prompting-sources.py             # offline, BLOCKS — runs in the umbrella
python3 gates/check-prompting-sources.py --online    # + fetch and compare, discloses only
python3 gates/check-prompting-sources.py --self-test  # offline, 8 controls
```

Each prompting guide's frontmatter carries `derived_at` and `source_pins` (document name +
sha256 + `pinned_at`); `gates/prompting-sources.json` maps the document names to URLs. The
URL lives author-side on purpose — `gates/check-endpoints.py` forbids a shipped file from
carrying an endpoint URL, and buying an exemption for documentation metadata would weaken a
real product property for nothing.

**A pin is a baseline, not provenance.** Read the current `derived_at` and
`source_pins` from each guide. When `pinned_at` is later than `derived_at`, the guide
has not been re-derived against that pin; the check discloses it. Recording a hash
does not establish a derivation. Re-read the source and revise the guidance before
updating its derivation date.

The two halves have different exit codes on purpose. **Structure blocks**: every pin must
name a document `prompting-sources.json` maps, every mapped document must be pinned by some
guide, and a run judging zero pins fails — all offline, all decidable, so it sits in the
umbrella like any other gate. **Drift only discloses, and only under `--online`**, because
fetching in the umbrella would fail in a tunnel and teach people to route around the suite.

Run `--online` when a model binding changes and before trusting either guide.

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

Numbers live in the owning guide's `Evidence Base`; measure with
`session-cost.py`. Do not scatter measured values into rule bodies.

**The canonical always surface is capped.** `claude/CLAUDE.md` may not exceed `CEILING_BYTES` in
`gates/check-global-file.py` — 20,480 bytes of UTF-8, counted on the staged file; the decision
and its evidence are in
`design/session-distill/2026-10-21T0634--9b42df2--global-file-ceiling.md`. Within the cap an
edit is open, and room freed by deleting or merging a rule can be reused. A rule that does not
fit goes to a guide, a skill, or session-level injection instead, and if none of those can hold
it, that is the case to bring — not a bullet. The gate **ENFORCES** the cap, and only discloses
the lines `HEAD` lacks, because whether a new line earns its place is a judgement.

`SURFACES.md` owns the current delivery choices and their admission bars.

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
  `version.json`, never the registry. The exact pin itself fails with `ETARGET` until npm's
  metadata cache catches up (about five minutes for 0.19.3, 2026-09-30); add
  `--prefer-online` rather than waiting.
- `install.sh` parks caller input on fd 3 and restores it for interactive installation
  and payload-bearing commands; machine installation must use `--non-interactive`.
- Never publish instructions that call a new CLI subcommand before the CLI carrying it ships.

## 10. Record a decision when it closes an alternative — CONVENTION

```bash
python3 decisions/record-decision.py --kind design|direction|stop|steering \
  --summary "..." --closed "the alternative this ruled out" --why "..."
python3 decisions/record-decision.py --render        # read it back
python3 decisions/record-decision.py --timeline      # active/idle per decision
python3 decisions/record-decision.py --graph         # sessions as lanes
python3 decisions/record-decision.py --check         # validate the ledger itself
```

`--check` runs in the parity umbrella. It exists because this is provenance for a
cooperating tool, not a security boundary: `session` comes from the environment
and the ledger is an append-only text file anyone can edit, so the artifact needs
a gate of its own rather than trust. An id is `D-<date>-<hex>`, derived from
every field of the record but the id — content, not position — so ledgers
written on two branches merge by concatenation, and `--check` fails any row
whose id is not what its content derives to (any hand edit moves it). Ids were positional (`D-0062`)
until 2026-08-16 and could not merge; `--migrate` rewrites an older ledger once
and is idempotent after. Appends take an exclusive lock, and a record identical
field for field to one already there is refused rather than written twice.

The bar is structural, not a matter of taste: the tool refuses a record that
closes nothing. Routine implementation choices are not decisions; a rejection, a
deferral, a stop, or a redirect is. Abandoned directions matter most — they are
the ones with no other trace, and the first thing you want when asking where
something went wrong.

The tool owns id, timestamp, branch, HEAD, dirty state, and the session. You
supply meaning only. The session comes from whichever host is running —
`CLAUDE_CODE_SESSION_ID`, or `CODEX_THREAD_ID` under Codex — and on both hosts
that id is part of the transcript's filename, so a decision points at the exact
action stream it belongs to instead of being matched to one by guesswork.
Reading only the first gave every Codex-recorded row a null session, which shares
the `unattributed` lane and resolves no transcript at all.

**Work volume is time, and time is derived rather than recorded.** Tokens are
not usable — billed output is mostly thinking that never reaches the transcript,
so any figure written here would be a guess. Time needs no measuring either:
every action in a session transcript already carries its instant, so duration is
a projection over the action stream. `--timeline` computes it; nothing is stored,
because a stored interval is a derived value frozen outside its source.

Only the transcripts of sessions that actually recorded decisions are read, and
an interval never crosses a session boundary — the wall-clock between one
session's last decision and the next session's first is time away, not work.
Scoping is not cosmetic: the same interval measured 445 actions across all
projects and 92 within its own session.

Consecutive actions less than 15 minutes apart count as active — a main context
waiting on a background task is working, and its results keep landing. A longer
silence is reported as idle, never counted and never dropped, because only a
person can tell a long wait from an absence. `--backfill` marks a decision whose
instant is when it was typed, so every interval touching it reads as unreliable.

The line against session distill is shipping, not subject matter. Distill is a
feature of the deployed package that its users run against their own sessions;
this log never leaves the checkout. `gates/check-package.sh` holds that boundary
in both directions — `decisions/` is declared author-side there, so adding it to
`package.json` files[] fails the gate. Merging it into distill later, or letting
it replace part of distill, is open; until then they are separate because one
ships and one does not.

## 11. Ontology claims come from the implementation, never from authoring — ENFORCED

`ontology/extract.py` derives them and `ontology/check-ontology.py` fails on disagreement —
including the counts stated in `ontology/` prose, which drifted from the data once already. A
dependency map that is confidently wrong is worse than no map, so it is gated like code, not
maintained like docs.

```bash
python3 ontology/impact.py <entity|path>   # what must change with it, and what enforces that
python3 ontology/impact.py --diff          # obligations where one side moved and the other did not
python3 ontology/extract.py                # re-derive the ontology's facts from source
python3 ontology/check-ontology.py         # hold ontology/ against the code (+ --self-test)
```

`impact.py` traversal follows each edge kind's obligation direction, not simply edges out of the
node — `!!` marks an obligation nothing enforces, which is the list worth reading. `--diff`
discloses rather than blocks; only `check-ontology.py` is wired into the gate suite.

## Ontology rounds

The ontology exists to reach correct decisions through complete understanding. A question that
only verifies or reproduces meaning has no utility and can multiply without bound, so it is
inadmissible — every bar below descends from that sentence.

**Two loops, never merged.** The synchronous one runs on every change (`impact.py --diff` plus
the gate suite) and only discloses. The deepening one runs deliberately, bears judgement, and is
expensive. A commit must never wait on a round of semantic judgement.

**Three kinds of gap, three owners.** G1 coverage (implemented, unnamed by the ontology) is
ontology work. G2 fidelity (named, but false or stale) is the gates' work, automatically. G3
enforcement (a true obligation nothing enforces) is **code** work. Mixing them in one round makes
"refining the ontology" and "building a gate" indistinguishable.

**A round is three stages and the order is a gate.** A settle (admit unanimous facts, decide
nothing) → B classify (surface every contradiction and unlinked pair, settle nothing) → C decide
(human, one at a time, with alternatives and a date). A must be exhausted before C: a fact
surfacing later invalidates a decision already made, and deciding requires the blast radius A
produces. Stopping at B is a normal outcome — moving an item from "unknown" to "known
unresolved" is progress. **The reverse direction is the one that gets missed**: when C lands,
re-read the questions and findings whose dependencies it changed, because each was written in an
earlier round's frame and nothing re-examines it on its own.

**A claim is in one of five states.** *admitted* — every site that speaks gives the same answer.
*licensed asymmetry* — sites differ and a declaration exists **as data** naming the differing
site. *contradiction* — sites differ with nothing naming them; this is a decision, and neither
side may be admitted. *unlinked* — the sites were never making the same claim, so the link is
wrong and the fix is in the ontology, not the code. *transitional* — the shape exists because
work is in flight, and the answer is finishing it. "A general rule covers it" does not qualify:
a declaration naming no site excuses every site, and an enumeration that happens to exclude
something has not named it. That last rule binds gate scopes and exemption lists too, not only
licences — every entry carries its own reason.

**Question admission.** Name the decision that changes when the answer changes, and that decision
must descend from a stated purpose clause; be answerable by evidence rather than opinion; and
change something either way. A new entity is admitted only when a supported question demanded it,
so the loop cannot invent its own work. A clause describing a future state licenses **foreclosure
questions only** — "does current work make this impossible or expensive later?" — never questions
about an implementation that does not exist.

**Support is site agreement, not source extraction.** Ranking the implementation strongest treats
it as truth. An answer is strong when every site gives the same answer, which is why extractors
return a **site set**: one that folds its sites into a single answer is structurally unable to see
a contradiction. Admissible support is source extraction, runtime probe, or user decision;
inference is not support, and an unsupported answer is not admitted.

**The ratchet.** unguarded down → undecided down. `unguarded-accepted` — decided *not* to enforce,
with the reason recorded — counts as closed. Driving every unguarded edge to zero is the Goodhart
failure: for some obligations enforcement costs more than the risk, and a check people learn to
ignore is worse than none. Convergence is two consecutive dry rounds plus a budget ceiling, and
every round records why it stopped, or "a round was run" is unfalsifiable.

**A round's output unit is a check, not a note.** Closing a G3 item means a new gate assertion
**and its negative control**; "recorded it" closes nothing. Decision records carry claim / sites /
options / consequence / decided (date, choice, rationale) / prevents — the last field is what
stops the same contradiction returning, and an open decision with one option is a conclusion
wearing a decision's shape. Two traps this repo has paid for: a negative control that indexes a
live list stops testing when that list empties, silently, so new controls build their own rows and
resolving an item means re-reading the controls for ones that went quiet; and after editing
`install.sh`, expect `check-ontology.py` to fail on drifted evidence literals before any test
does — fix those by re-measuring, never by editing the number to match.

**The judge.** Admission is judged inline; each round ends with one cross-family pass, and that
pass is the only independence the loop has. Re-measuring from inside the same context has been
wrong repeatedly. Same-provider agreement is high-confidence but blind-spot-sharing: a shared
"clean" from one reviewer kind is an absence of objection, not verification.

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
failure; it does not make the failure the environment's. Working at the OS level is not the risk
this rule names: POSIX interfaces are the most standard ones available, and process boundaries
are what give the code isolation and control. Leaning on what they do not promise is.

## Before you believe a green gate

A green gate means "it ran", not "it checked your change".

- **A gate that never scanned your file is green about nothing.**
  `gates/check-lexicon.py` builds its file set from `git ls-files`, so a new
  untracked file is not scanned and the gate passes without seeing it. Run
  `git add -N <file>` before trusting a lexicon or concept-home result.
- **Assert the subject set is non-empty before any "no bad X" claim.** An empty
  set satisfies everything. The gates model this themselves — `check-parity.sh`
  guards required dirs and files up front, and `check-lexicon.py`
  fails a concept home that matches no file.
- **Know which legs run.** Default private `verify` checks stored runtime state,
  not author-side mirrors. Compatibility `cmd_verify` runs the parity gate only
  when `ko/` exists; npm excludes it. Run the author-side umbrella directly from
  the checkout for mirror and instructions checks.
- **A gate you have not seen fail is not a gate.** Most gates here ship a
  `--self-test`; `check-parity.sh`'s own runtime-projection module
  (`gates/check_parity.py`) and `launch/check-prompting-targets.sh` do not, so do
  not read the umbrella's green as every leg having a negative control.
  `check-package.sh` gained one on this branch, and its four newest legs were each
  shown to pass a planted violation first — the flag had been rejected rather than
  implemented, which is honest and proves nothing. When you add a check, add its
  negative control, and prove a new rule fires by planting a violation and
  watching it fail by name. Then revert the fix and watch the control fail: a
  control written against a bug it does not actually test will survive a faithful
  revert, and two on this branch did. `gates/control-audit.py` runs that test for you
  across the Python gates: it removes one failure statement at a time and asks whether
  that gate's own `--self-test` notices. It discloses and exits 0, because which
  uncovered check deserves a control is a judgement, and a gate on a judgement call is
  one people route around. Shell gates, and any gate whose failure statements live only
  inside `self_test`, are named in its output as ungraded rather than counted clean.
  Every re-measure so far has found well under half the checks covered, and the denominator itself has moved three times as review taught the finder new emission shapes — re-run it for the current figure; a number copied here would be stale within rounds. Sinks are classified in the tool (FAIL_SINKS/DATA_SINKS) and an f-string append to a name in neither is reported loudly, so the next uncatalogued sink is a printed line, not a silent hole.
- **A check that cannot fire is not a check.** `check-package.sh` registers every
  leg's subject set through `leg(name, subjects)` and refuses to report clean when
  any leg judged nothing, so this is structural rather than remembered. It reports
  per leg and never aggregates — an aggregate count is how a zero hides, which is
  exactly how a scan here passed while its only subject had been deleted in the
  same commit that added it.
- **Ask what it operated on, and who reads the result.** A positive control proves
  the mechanism can fire on the input you chose; it says nothing about the inputs
  that exist, nor about anything downstream changing. Two questions catch what
  that misses: enumerate the real subjects and look at them, and `grep` for the
  consumers of any new field or label — if the only reader is the thing that
  produced it, it does nothing yet. `audience: author` was such a label: obliging
  a stated prerequisite still left the gate as its only reader, and the guide
  went on being installed by every selection until `compose/assemble.py` began
  withholding it. A label that changes only what a gate tolerates changes nothing
  a user receives.
- **Verify against the artifact, not a document about it.** Design records,
  handoffs, and dashboards are dated claims — count the ledger, read the code.

## Where authority lives

One value has one owner, and every other surface is generated from it. Generating makes a
one-sided edit impossible instead of merely detectable. A restatement survives only where the
second surface is a semantic transformation of the first — a translation, or a compression to a
different altitude — and then it is anchored and the reason is declared. A gate holding its own
copy of the value is a third restatement, not a guard. The rules above are this one's cases;
where a case still gates a restatement that could be generated, that is a debt, not a design.

Re-derive these relationships from their owners; use `ontology/impact.py` for the
obligations currently represented in the graph.

| Concept | Authority |
| --- | --- |
| Canonical instruction text | `claude/CLAUDE.md` — Codex is projected from it; the private catalog and store select session content |
| Codex + ko/codex trees | `gates/emit-mirrors.py` — owns the projection rule |
| Terminology and concept homes | `ontology/instances/graph.json` §lexicon → `LEXICON.md` (generated), operated by `gates/check-lexicon.py` |
| Delivery surfaces and their admission bars | `SURFACES.md`, held against the installer, compiler, and session adapters by `gates/check-surfaces.py` |
| npm payload boundary | `package.json` `files[]`, enforced both ways by `gates/check-package.sh` |
| Instructions classification | `compose/domains.json`, gated by `compose/check-domains.py` |
| Launch bindings and projection | `launch/agent-launch.toml`, `launch/agent-launch.py` |
| Runtime-projection checks | `gates/check_parity.py` (`--list`, `--only`) |
| Cost accounting | `session-cost.py` |
| External tools and versions | `DEPENDENCIES.md` |

The README entrypoints are gate-bound to their detailed documentation links.
`gates/check_parity.py` checks layout coverage in `CONTRIBUTING.md` and its Korean
reference, plus the launch contracts in `docs/advanced-launch.md` and its Korean
reference. `gates/check-parity.sh` anchors the guide inventory in `docs/instructions.md`
to the staged-workflow guide, so relocating a contract includes its check.

`IMPLEMENTATION_MAP.html` describes current structure and names the commands
that derive live state. Keep dated measurements and completion records outside it.

## What this file deliberately leaves out

General engineering discipline — tool traps, verification menus, spawn policy,
review contracts — is not repeated here. It is available through the instructions
selected for an activated session; plain CLI and Vanilla do not receive it
automatically. Instructions payload files are not instructions for developing this
repo. Only repo-specific working rules belong in this file.

## Traps that cost a real attempt here

- **A gate that runs `git init` under the hook's exported `GIT_DIR` rewrites the real
  `.git/config`** (`core.worktree`) and breaks `git status`. Scrub `GIT_DIR`/`GIT_WORK_TREE`
  before creating a scratch repo inside a gate (`compose/instructions-state.py` `own_repo_env`); the
  hook now detects and restores the value, but only after the damage.
- **`git add -A` sweeps files that other sessions left untracked in the tree** — it once
  widened a PR with somebody else's work in flight (`1acdd65`). Add by name.
- **A launcher run without `--config launch/agent-launch.toml` reads the DEPLOYED profile**,
  not the tree's; a probe that "passes" may be probing the last release. Options go before
  the positional host.
- **The Bash tool is zsh**: `$var` does not word-split, `$ref:path` is a history modifier — a
  probe loop that reports uniform results is a reason to check the instrument first.
- **`cost` follows `learn`'s fd-3 rule** (§9): a stdin payload for either subcommand must be
  parked on fd 3 by the caller.
- **An intent-to-add entry (`git add -N`) breaks the commit hook**: the index snapshot the
  hook materialises has no content for it, while `check-package.sh --self-test` copies every
  `git ls-files` path and dies on the missing file, reported as "self-test missed a planted
  violation". `-N` is for running the lexicon gate by hand; `git add` fully (or `git reset`
  the path) before committing.
- **Editing `install.sh` makes `ontology/ONTOLOGY_MAP.html` stale**: the map embeds, by live
  extraction, the line numbers of the `verify_match`/`verify_present` call sites, so any edit that
  shifts lines fails `check-ontology.py`'s projection-freshness leg — inside `install.sh verify`
  and inside the commit hook — with a message that names the map, not your edit. Run
  `python3 ontology/emit-map.py` after the last `install.sh` edit and stage the map with it
  (2026-08-26: two checkout deploys failed on this before the cause was attributed).
- **`bash gates/test-install-guides.sh` reads itself incrementally**: editing the file while a
  run is in flight shifts bash's offset into the middle of a line and the run dies with a
  syntax error that is not in the file. Copying it elsewhere does not help — it `cd`s to its
  own parent for `REPO`.
- **A restored module can still run as its mutant**: Python's bytecode cache records the source mtime to the second, so a file copied back and re-imported within the same second keeps running the cached mutant, and `python3 -B` does not help (it stops writes, not reads). Delete `__pycache__` before and after every revert experiment; a file run as `__main__` is not cached.
- **Machine-wide pipe memory runs out, and the failure names a test line**: XNU caps all pipe
  buffers together at 16 MiB (`PIPE_KVAMAX`, a compile-time constant); every new pipe starts at
  512 bytes and grows on write only below the cap. On 2026-10-25 a desktop app's long-lived child
  processes held about 12 MiB, and five `codex_run` cases failed with `printf: write error: Broken
  pipe` on every branch, because the gate's fake `codex` exited without reading a 1.5 KB prompt
  (§12: ours, exposed by the environment's). When a hook fails with a broken pipe or a wait on a
  child's output hangs, measure the headroom first — open up to 20 pipes non-blocking, write
  64 KiB into each and count how many grow past 512 bytes — and never stress the cap: every
  session on the machine shares it.

## Commits

Declarative-sentence titles stating the insight, not the mechanics — "Review independence is
the axis; the enum was the blocker". Releases: `Release vX.Y.Z`.
