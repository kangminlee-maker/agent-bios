# Findings — open implementation defects

Live queue, kept current. **Only open items live here.** Closing one means deleting its entry,
not annotating it — the reasoning belongs in that round's dated record, where it stops needing
maintenance.

A per-entry status field is the thing that goes stale, because closure often arrives as a side
effect of a decision taken under another name and nobody walks back to mark it. A file with no
status field cannot drift that way, so `gates/check-lexicon.py` fails if resolution markers
appear here.

These are defects in the **product**, not in the ontology. Judgements about the ontology's own
claims live in `ontology/instances/graph.json` (`verdicts`, `decisions`), which is a deliberate
split: a decision about a golden relationship and a decision about the CLI surface answer to
different authorities.

Every entry names its alternatives. An item with one path is not a finding, it is a task.

---

## F-17 — conditional prohibitions in the selected startup instructions need evaluation

`claude/CLAUDE.md` embeds prohibitions inside longer conditional bullets, including
runtime enforcement, lifecycle ownership, destructive operations, and spawn policy.
The private compiler preserves the selected rule text in startup snapshots. Moving
its delivery out of native global files does not establish that a model recognizes
and follows those clauses under context pressure; child reach is a separate question.

The structural observation is supported by the current canonical text. A comparative
behavior result for the current private delivery path is not established here. Review
must preserve each prohibition's intended scope and use a relevant activated snapshot;
a count of clauses or a shorter rewrite alone does not demonstrate better behavior.

Alternatives:

1. **Extract standalone boundaries within a reduction.** Remove the clauses being
   replaced and show their scoped meaning at the new location. Risk: a standalone
   prohibition may lose the condition that made it correct.
2. **Keep the current wording.** Accept the unresolved recognition risk if an
   appropriately scoped comparison does not justify the change.
3. **Enforce decidable boundaries in the owning tool.** Use capability, validation,
   or ownership checks where the action can be controlled; retain prose for judgments
   and surfaces without that authority. Each change needs its own negative control.
4. **Evaluate another current delivery surface.** Compare guide, requested procedure,
   or session-specific delivery against startup placement using `SURFACES.md`.
   Stay within the canonical always surface's 20 KiB ceiling and test main/child reach
   separately before adopting a placement.

These alternatives remain open; enforcement and prose placement can be combined
for different clauses. Any behavior experiment needs a bounded question and scope.

---

## F-18 — an activation orphaned by a killed launcher stays pending with no way out

`claude_evidence` in `compose/instructions_session.py` accepts exactly one proof that a
requested session became real: a native transcript at
`<config home>/projects/<slug>/<session id>.jsonl`. Claude does not create that file until
the user submits a first turn. `launch` handles the ordinary case: when the Claude child
exits and no transcript entry exists for the requested session, it removes the activation
directory, because nothing writes a transcript after the host exits. A transcript that exists
but that `claude_evidence` refuses (a link, an unreadable file, another working directory)
keeps the activation.

The remaining case is a launcher that dies while Claude runs (killed terminal, `SIGKILL`).
Its loop never sees the child exit, so the intent stays `PREPARED`. `recover_activations`
cannot tell an orphaned intent whose Claude already exited untouched from one whose Claude
is still running, applies no age test, and the journal's `created` field is read nowhere.
Such an intent prints "activation(s) lack host evidence" on every later launch, and
`_active_intents` in `compose/instructions_install.py` makes `uninstall` preserve the
release directory. Removing the journal directory by hand is the only route.

Alternatives:

1. **Widen the evidence set.** Accept a host artifact that exists from session start, such
   as the per-session environment directory. Risk: those paths answer to the host and to
   hook configuration rather than to a contract agent-bios holds.
2. **Retire an intent by age.** Read `created` and drop an evidence-less intent past a
   threshold. Risk: the threshold is a judgement.
3. **Record the child's process identity.** Store the Claude PID and start time in the
   journal so recovery can see that the host is gone. Risk: a new journal field and a
   platform-specific liveness probe for a rare path.
4. **Expose an explicit cleanup path.** Add a command that lists evidence-less intents and
   forgets a named one. Risk: the operator must know the command exists.

## F-33 — a forked Codex thread's activation pins no transcript until a fork's naming is measured

A Codex activation resolves the rollout the host wrote in two steps, and since review X round 2
both steps go through one test (`_rollout_of_thread` in `compose/instructions_session.py`): the
candidate must lie inside the resolved configured home's sessions tree, have one link, and carry
exactly one id in its name, that id being this thread's. The host's index row is an association
by itself, but it carries only a path, so it is held to the same test — and a rollout the host
names with two ids, which is how a fork is written (`rollout-<when>-<parent>-fork-<child>.jsonl`),
is refused by the single-id rule.

The effect is a class of sessions, not an edge case: every activation of a thread the host forked
records `rollout_path: null`, `rollout_id: null`, `rollout_method: "rollout_unresolved"`, with both
attempts named on stderr. To the inventory that pin reads `rollout_unresolved` on its own
`--pin` evidence path, and the rollout itself, which no pin then names, reads `unpinned` or
`rollout_unmatched` depending on the state's other pins. Nothing is wrongly attributed; a forked
session's selection and delivery are simply unknown.

This follows D-20261111-18c350 deliberately — a path is not an association, and a wrong join
attributes one session's delivered bytes to another — and the refusal is the safe direction. What
is not established is the premise the rule rests on for forks: which of a fork name's two ids is
the thread the row answers for. Evidence (the lead's independent reproduction over
`062b76d..49477a0`, 2026-11-11): the probe `index_row_fork_named_file` resolves `index` on
6bdb4db, where the index step took the last id of the name, and resolves nothing on acc301c and
49477a0. No measurement of a real fork exists; the 2026-11-11 measurement under a temporary
`CODEX_HOME` covered a new unforked thread only.

Closing it needs that measurement on the installed host: what the host names a fork's rollout,
whether the file's `session_meta.id` is the fork's own thread id or the parent's, and whether the
index row for a forked thread points at the fork's file or the parent's. Then one of these:

1. **Admit the fork shape in the index step only.** The row is the association, so take the path
   it names and read the id from the fork position of the name. Risk: it rests entirely on the
   naming convention being stable and on the fork position being the thread the row answers for;
   if either is wrong the join is silent and wrong, which is the failure this rule exists to
   prevent.
2. **Admit it in both steps.** A fork-named path from `thread.path` is this thread's by the same
   reading. Risk: the same, plus `thread.path` carries no association at all, so a stale path to
   a fork of another thread would be accepted on its name alone.
3. **Carry the row's claim as a weaker evidence kind.** Resolve the fork's path but record it as
   its own `rollout_method`, so a reader can tell a name-agreed join from a row-only one. Risk: a
   new evidence grade that no current reader distinguishes, which reads as a join until every
   consumer is taught the difference.
4. **Leave it refused and say so to the user.** Keep the rule and name the fork case in the
   activation's message, so a forked session's owner knows why its pin records no transcript.
   Risk: a whole class of sessions stays unknown for as long as nobody measures the naming.
---

## F-32 — two of C2's thirteen calls had their structured output refused inside the host

Found by WP-08e's reading of C2 (2026-11-10, the run's usage and call records, counts only). S3's window 8 of the
Codex child and S4's formation call each made two main requests in one call: the host refused the first structured
output and asked again, so the second request carried the first answer and the refusal on top of the packet. The
two second requests added 1,118 and 584 tokens beyond the first request and its answer, and read 61,030 and 26,794
input tokens. Neither call failed: the stage accepted each second answer.

WP-08e budgets the retry (`dispatch.RETRY_ERROR_TOKENS`, the retry line of S3's estimate, S4's claim) and does not
reduce it. At C2's rate a retry is about one call in seven, and each one costs a second request of the whole packet
and a first answer.

Alternatives:

1. **Name the constraint the refused answers broke, and state it in the packet.** The refusal is in each call's
   capture; reading it is reading the run's text, which WP-08e did not. Risk: a rule written for one refusal adds
   packet bytes to every call and may not be the next refusal's.
2. **Hand the constraint to the stage's own check.** Where the stage re-checks what the schema states, the schema
   could state less, so the host refuses less and the stage's one corrective retry carries the message. Risk: the
   dispatcher's retry is a new call with the whole packet, dearer than the host's in-call retry.
3. **Accept the rate and keep budgeting it.** Risk: the retry stays about one call in seven and each costs a packet.

## F-34 — the proposal schema cannot be sent to a strict-schema provider

Found by the S11 review of 2026-11-13 (round 1, question on the proposal's wire form). `packet.schema_bytes`
accepts `session-distill/schemas/propose.schema.json`, but `provider_schema(host_schema(schema), 'codex')` returns
four `STRICT_OPTIONAL_PROPERTY` errors and `provider_schema_bytes` raises `SCHEMA_UNPROJECTABLE` before dispatch.
The schema has optional properties on the operation (`anchor`, `content`, `entry`, `units`, `unit_states` among
them), which a strict provider does not admit. It predates `unit_states`: removing that property leaves the same
four locations.

Reach: S7's seat. A run whose `seats.S7` is a Claude seat is not affected, and that is the only configuration
release 1 has run. A run that declares a strict-schema provider for S7 is refused before its first call, by name,
with nothing spent.

Alternatives:

1. **A provider wire schema beside the validation schema.** Every operation field required and nullable on the
   wire; the code-enriched proposal still validated by the present schema. `unit_states` leaves the wire, since
   code owns it. Needs an offline control over the real `provider_schema_bytes` path.
2. **Refuse the seat at declaration.** State in the seat table that S7 takes no strict-schema provider, so the
   refusal comes at S0 and names the reason. Cheaper, and closes a seat choice.

## F-35 — two branches that close a run over one base ledger allocate the same entry id

Found by the S12 review of 2026-11-13 (round 2). `stage_close.next_ids` numbers new entries in the series after the
highest `S<n>` the base ledger holds. Two runs closed on two branches from one base both allocate `S<n+1>-01`, for
different lessons, and each result passes `ledger.check_pair` against that base. Freezing the allocation inside a
run (`close/allocation.json`) makes one run repeatable; it says nothing across branches.

Reach: two checkouts or branches each closing a run before either is merged. The merge then meets two appended
entries of one id in one JSON array - a textual conflict where git sees one, and a duplicate id `validate_ledger`
refuses where it does not. It is not silent, and it is not prevented.

Alternatives:

1. **A run-specific id.** Derive the series from the run (its id or the confirmation's digest) instead of a
   counter, as `decisions/record-decision.py` moved from positional to content ids for the same reason. Changes
   the id form §12 and every reader of `S<n>-<m>` hold.
2. **Renumber at merge.** A merge-time tool that reallocates the later branch's ids and rewrites its `resolves`
   references. Keeps the id form; adds a step someone must run.
3. **Accept it.** One owner, one checkout, one close at a time is release 1's actual use; the collision is caught
   by the ledger's own validation at merge.

## F-36 — a read packet's call id and due list are outside the measure a window is cut against

Found by the first three-day run of 2026-11-14 (S3's dry measure). S2 holds a window to the bound by
`views.make_window`'s measure: the packet's fixed overhead, the window's text, and the omission list at its
longest. Two parts of the packet S3 really builds are still not in it: the call id, whose length follows the run
id and the view's file name, and the list of expected observations due (`stage_read.expected_text`), which S2
cannot know. Both fit only in what the fixed overhead leaves over (`packet.py --self-test` prints the room; 449
bytes for a read packet with a 13-character call id).

Reach: a window cut to within that room of the bound, in a run with long view names or with observations due.
S3 measures the packet before any call and refuses it by name (`WINDOW_OVER_BOUND`), so nothing is sent and
nothing is spent; the run stops until S2 is run again. On the run that found this, the due list was empty and the
longest view name was 144 characters.

Alternatives:

- S2 measures the call id it can derive (the run id and the view's name are known when the window is cut), and
  the declaration states a reserve for the due list that S3 holds its list to.
- S3 splits a window that its own additions push over the bound, instead of refusing it.

## F-37 — a window cut to the bound cannot be retried: the retry's correction is outside the measure

Found by the first three-hour live run of 2026-11-14 (S3). When the gate or the stage's check fails a window's
answer, the dispatcher sends the window once more with the failure's lines appended (`gate.correction`, which the
dispatcher's own docstring calls unbounded). The second packet is measured against the same bound as the first,
and S2 cut the window against the first. A window within the correction's size of the bound is therefore refused
on its retry (`WINDOW_OVER_BOUND`, the `-a2` call id): on that run one window of 116,205 allowed bytes came to
116,549 with its correction.

Reach: any window near the bound whose first answer is refused; most windows of a dense session are near the
bound, since S2 fills them. Nothing is sent and nothing is spent for the refused attempt. Under the production
posture the unit is quarantined by name and its session is handed back as failed, so the run goes on without that
session's reading; under the other postures the stage stops.

Alternatives:

- S2 reserves a declared number of bytes for a correction, and `gate.correction` holds its text to that number
  (the first lines that fit, and a line saying how many were left out).
- The retry is measured against its own bound: the first attempt's bound plus the declared correction reserve.

## F-38 — a Codex usage limit is read as an unrecognised stop, and no command ends that stop

Found by the first three-hour live run of 2026-11-14 (S6's Judge B). The Codex host answered a call with an error
frame whose detail is `{"error": {"type": "usage_limit_reached"}}` and no reset time. `breaker.codex_signals`
reads that frame as `unrecognised`, so the provider's breaker opens with `resets_at: null`, and an unrecognised stop
"stays stopped until the operator resets it" (`Breaker.reset`). Nothing in `distill.py` calls that reset: the run's
operator has to import the module and call it. Until then every Codex call of the run is deferred without being
sent, including after the limit has lifted - the first resume on that run made no call at all.

Reach: any run with a Codex seat that meets the account's limit. Nothing is sent and nothing is spent while the
breaker is open; the stage ends `partial`, and the next stage refuses it by name.

Alternatives:

- Read `error.type == "usage_limit_reached"` as a limit (a structured field, not message text), and give the
  breaker's reset a driver command that names the provider and records who reset it.
- Keep the frame unrecognised, and add only the command.

## F-39 — the review states a non-proposal row's candidate in English, and a group row states none of its members

Found by the first three-hour live run of 2026-11-14, when the owner opened the review (54 rows, 656 KB) and could
not review it. The page now prints what each row's candidate says (a row whose candidate has no text of its own
says that; an obsolete hint names its unit by id, without the unit's text) and each judge's reason for a disputed
or rejected requirement, and keeps the rest of what the judges wrote in its appendix. S7b's per-item reasons are
not in S7b's document, so the page names where they are instead of printing them. Two things remain:

- The candidate's words are its source's, which are English (S4's candidates, the ledger's lessons); only a
  proposal's reasons are written in Korean, by S7. A Korean reader gets the subject of 49 of that run's 54 rows in
  English.
- A group row (the legacy groups, the left-out hints) names its members by id in the appendix and says nothing of
  what any member is, so a decision on the group is a decision on ids.

Reach: every review a run renders. Decisions are parsed correctly either way.

Alternatives:

- Give the subject a Korean rendering made by a model seat (S9b's, which already judges Korean), with the English
  kept beside it, and print each group member's lesson in the appendix.
- Keep the subject in English and say so on the page; print the members' lessons only.

## F-40 — an approved `none` on a candidate with no entry leaves no ledger row

Found by the first three-hour live run of 2026-11-14 at S12. The owner approved five formed candidates whose
disposition is `none`. `closed_ledger` gives such an item no entry (`target_of` is `new`, and a `none` allocates
none), so the decision exists in the run's `close.json` and nowhere in the checkout. The close's report says so,
and S9's and S10b's pages now say that a `none` changes no file and that one on a new candidate is kept in the
run's record alone. Two things remain: the Korean reason S7's model writes for such a proposal may still tell the
owner the item "is recorded in the ledger", since S7's packet does not say otherwise, and a later window has no
ledger row telling it this lesson was already seen and left alone.

Reach: every approved `none` on a candidate that has no ledger entry - in RR-1, every approval of a formed
candidate. Nothing wrong is written.

Alternatives:

- Give an approved `none` on a new candidate a ledger entry in a state that names it as seen and left alone.
- Keep it out of the ledger, and have S7's packet say that a `none` on a new candidate is kept in the run's record.

## F-41 — the coverage state is keyed by session ids, and its default home is still a tracked, shipped file

Found by the first three-hour live run of 2026-11-14 at S12: `promote_coverage` wrote 3.2 MB, 7,398 transcript
keys, into the tracked `session-distill/coverage.json` of the checkout, and the close printed a `git add` of it.
The close now leaves the coverage state out of the commit command and names it local state, the repository
ignores `session-distill/local/`, and the driver's help names that path (owner, 2026-11-15: keep it inside the
checkout, untracked). The guide's census and close examples name `session-distill/local/coverage.json`, and say
that a periodic close without `--checkout-coverage` is refused (`COVERAGE_UNNAMED`). What remains is in the code,
not the advice: `census --coverage` still defaults to the tracked, shipped `session-distill/coverage.json`, S0
pins whatever path the caller hashed, and nothing refuses a `--checkout-coverage` that names a tracked path, so a
caller who names the tracked file still dirties it (uncommitted by the printed command). A census that keeps its
default after a periodic close reads the empty tracked state: refused (`COVERAGE_BASE_STALE`) when the declaration
pinned the promoted state's hash, and counted from nothing, every session read again, when it pinned the tracked
file's. The state also stays on one machine.

Reach: every periodic run that closes with `--checkout-coverage`.

Alternatives:

- Move the coverage state out of the checkout to the state root, with S0, S1 and S12 reading one declared place,
  and drop the tracked empty file from the package.
- Keep it in the checkout, make the ignored path the default of S0, S1 and S12, and drop the tracked empty file.

## F-43 — S5b's delivery evidence is not sound enough for a verdict to depend on it

Found by Codex's second review rounds of WP-11b (S5b delivery, F1 to F11, F13, F14) and WP-10 (the delivery
evidence, F2, F3, F7), pinned at 367ad83b, 2026-11-15. S5b answers, per (session, unit, decision), whether the unit
was delivered, and the reviews found that several of its answers are stronger than its evidence: inputs it reads
outside the run's admitted set (F1, F10, F11), a Codex thread's decisions read under its last rollout file's session
(F2), an absent copy entry or a failed, unsupported or partly redacted read turned into a reading claim (F3, F4, F6,
F13; WP-10 F3), native delivery that ignores S2's recorded certainty and ownership (F5), shell output credited to a
file without evidence the command read it (F7), release lookups under the wrong identifiers (F8), `not_delivered`
paths that need a release completeness S2 cannot publish (F9), a shared-fragment coverage that needs a field real
session assembly never produces (WP-10 F2), an inert `executable_consumed` threshold (WP-10 F7), and whole-value
controls that compare substrings (F14).

Reach in release 1: no verdict. S6 does not read S5b (`stage_judge.DELIVERY_WAITING`), and S9 shows each row's
delivery as `delivery_assembly_waiting`, so S5b's answers reach the run's records and no decision. The owner chose
to queue these for release 2 rather than fix them before the publish (D-20261115-faea56). They become blocking the
day S6 consumes S5b.

Alternatives:

- Fix each finding in S5b before S6 is wired to read it, under the same two-round review cap.
- Narrow S5b to what S2 records with certainty (a recorded occurrence the session's own owner holds), and answer
  every other pair `unknown` by its reason, so the stronger claims are not made at all.
- Keep S5b out of release 2's S6 as well, and leave delivery to S8's measured outcomes.

## F-44 — five author-side checks can pass the violation they name

Found by Codex's second review round of WP-10, pinned at 367ad83b, 2026-11-15. Each is a check that holds a
property of the code, and each passed a planted violation in the reviewer's probe: `dispatch.py`'s `SCRIPT_RUNS`
accepts a different program when names inside the proven path are shadowed (F4); `controls.py`'s expected-verdict
seal is bypassed by opening a link alias relative to a directory descriptor (F5); `gates/check-self-test-legs.py`
keeps crediting a suite whose executable self-test leg was replaced by code that never runs it (F6);
`stage_retrieve.py`'s output-preservation control compares lesson and quote values by substring (F8); and
`stage_judge.py`'s all-packet blindness control passes when it reads no packet contents (F9).

Reach: none of these changes what a run does or what a user receives; each weakens the evidence that a property
holds. The seal (F5) guards against S6's own code reading the expected verdicts; the judges are model calls in
other processes and never run this code. The owner queued them for release 2 (D-20261115-faea56).

Alternatives:

- Fix each check and add the negative control that the reviewer's probe is, so the mutation fails by name.
- Record each as `unguarded-accepted` with its reason where the property is held some other way (for F5, S6's
  packets are built from named inputs, and a computed read is what the seal exists to catch), and fix only the rest.

## F-45 — the write path S7 to S12 interprets one change in several places, so it is closed in release 1

Found by Codex's fourth review round of the write path, with a design review, pinned at 2b901850, 2026-11-16.
The round returned rework with seven major findings (C1 to C7) and named five structural causes across the write
path's sixteen reviews (D1 to D5). The two that explain most of them: each stage reads "what this operation changes"
for itself - S7's checks, sequencing, the review page, S11's plan (D1) - and the owner's decisions, keep releases and
the ledger's transitions are not carried as one transaction, so a confirmed merge can change files before S12 finds
the ledger entry it needs missing (D2, C7). The others are keep records a proposal cannot all name and an approved
`keep 해제` that S12 never applies (C1 to C4), a route that escapes its target layer's rules and a one-layer rule that
refuses a coherent multi-layer artifact set (C5, C6), checks that cannot exclude a writer between the check and the
write (D4), and controls without exact or independent oracles (D5).

Reach in release 1: none of these runs. Release 1 changes no library file (D-20261116-7853bc): `place`, `correct`,
`re-deliver`, `reduce` and any operation are refused by name (`RELEASE_1_NO_LIBRARY_CHANGE`) at S7, S7b, S10b and
S11 (`session-distill/runlib/placement.py`, `release_problems`), and a keep release arises only from a `reduce`
approval. S12 refuses, by the same name, to close a run whose confirmed set held a change or whose S11 record holds
an effect - a run an earlier version applied - because its close would record those transitions, the lost keep
release (C4) among them; the confirmation review of the closing found that path (2026-11-16). The closed path keeps
its controls, run under the scope `all`. The review's result is the lead's
`work/lead/write-path-x-r4-review.json`, outside the repository.

Alternatives:

- The redesign the review names and the owner chose, after release 1's npm publish: one version-bound plan of every
  file effect, keep record, release and ledger transition, built before approval and read by S9, S10, S10b, S11 and
  S12, with ledger feasibility decided before the owner confirms.
- An isolated candidate tree that distill writes and the owner transfers, which removes the live-checkout writer
  (D4) and leaves D1 and D2 to be solved inside it.

## F-46 — the effect audit reads a function only its own module's suite calls as suite code

Found in release 1's third confirmation round of the closing, by a revert trial, 2026-11-16.
`session-distill/runlib/destinations.py` (`_effect_reachable`) treats a function as test-only when every caller in
its own module is test-only. A module's public function that other modules call at runtime, and that only the
suite calls inside the module, is therefore outside `effect_audit` and `effect_scope`. `drift.library_place` is
one: it resolves symlinks and asks ancestors whether they hold `claude/` and `codex/`, and drift's "spawns nothing
and reads no environment" audit did not see it, nor a version of it that read `os.environ` (the record
`design/session-distill/2026-11-16T1415--c457abe--the-closing-after-its-third-review.md`). Its docstring states
the filesystem question it asks.

Alternatives:

- Read the module's callers across the shipped tree, so a function another module calls is a root.
- Make every public top-level function a root and leave only underscored helpers to the reachability rule; this
  widens each module's audit at once and may name effects the suites now pass.

## F-47 — an author-only guide is delivered to users who do not have the checkout

`compose/assemble.py` `author_only` has gates as its only callers. `compose/instructions_catalog.py` compiles
`audience: author` guides like any other, so a session of a packaged install lists `session-distill-workflow.md`,
which sends its reader to `design/session-distill/` files the package does not carry. Found by the cross-provider
review of the global installer's removal, 2026-12-26; the retired installer withheld these files, the private one
never did.

Alternatives:

- Leave author-only items out of the compiled snapshot when the package root is not a checkout, and keep them in the
  inventory migration reads.
- Drop the audience and make each such guide useful without the checkout.

## F-48 — migrate does not see a global installation when the private state root is redirected

The retired global installer always recorded its deployment under `$HOME/.local/share/agent-bios`.
`compose/instructions_install.py` looks for that record under `AGENT_BIOS_STATE_DIR` when the variable is set, so
the preview names nothing to retire and the private install then refuses the old launcher as somebody else's file.
Found by the same review.

Alternatives:

- Resolve the old deployment's record from `$HOME` whatever the private root is, and refuse when both roots hold one.
- Refuse migrate under a redirected root when the home root holds a manifest, naming the command to run without it.

## F-49 — migrated learning records are submitted again

`compose/instructions_install.py` moves the global installation's learning events into the private store and leaves
their upload state (`personal/.learnings-upload-state.json`) behind, so with a configured transport the next `learn`
submits records that were already accepted or permanently rejected, up to its per-run limit. Found by the same review.

Alternatives:

- Transfer the settled ids of the transferred events into the private per-host upload state, under the upload lock.
- Rely on the receiving service to discard a known `learning_id`, and record that dependency in `ENDPOINTS.md`.

## F-50 — the launcher shows no version and no update notice on a private installation

`launch/agent-launch.py` `version_label` reads `version.json`, which only the retired global installer wrote. A
private installation therefore shows neither its version nor an available update, and never starts the daily
`agent-bios update --check`. Found by the same review.

Alternatives:

- Read the active package's `package.json`. This also starts the daily registry lookup for every private
  installation, which is the owner's call.
- Show the version only, and leave the lookup to an explicit `agent-bios update --check`.

## F-52 — a Codex launch command line passes what an npm shim takes on native Windows

The launcher hands a Codex host its instruction snapshot on the command line, in
`-c developer_instructions=`. Written as Windows writes a command line, the argument list measured 28,617 to
30,120 UTF-16 units for `balanced` and `deep-review` from a default private installation, and 25,404 to 28,463
for the four shipped presets from another installation on Codex 0.180.0. `CreateProcessW` takes 32,766, so a
Codex installed as a program starts with 2,600 to 7,400 units to spare. `cmd.exe`, which runs the `.cmd` shim
npm installs, takes 8,191: such a launch is refused before it starts, with the form, the length and the limit
(`compose/instructions_session.py` `start_refusal`). Measured on macOS from the argument list; no Codex launch
was run on Windows. A Claude launch hands its text by file
(`design/windows-install/2026-12-28T1418--92566056--a-claude-launch-hands-its-text-by-file.md`).

Four things beside the length, read from the code and not run on Windows. The length turns on the
instructions installed and selected. On an installation in the default selection mode, a launch with
`--instructions-domains none` measured 5,981 units for `solo` on macOS, which fits the shim, and 7,958 to
9,085 for the presets that delegate, which do not: their child configuration stays on the line. A reviewer's
measurement, not derived again here, has all four presets fit on an installation of selected instructions
and on one of none. The
questions a launch asks Codex first, its version and its protocol schema, are started by
`wrappers/codex_protocol.py` with lines of their own that `start_refusal` does not see; the schema line holds
a folder under the temporary directory, so a temporary directory with `&` or `%` in its path reaches `cmd.exe`
unchecked. The reviewers `agent-launch --review` starts are started outside the rule as well
(`launch/agent-launch.py` `run_reviewer_command`). And a reviewer's calculation, not derived again here, has a preview
pass at 32,765 units where the launch is refused on a line of 32,773.

Alternatives:

- Write the instructions to a profile layer under the Codex home and start the session with `--profile`. The
  file then sits in a directory the user owns, and `app-server` takes no profile, so the session start and the
  resume read it by different routes.
- Start and resume the session through `app-server`, which takes the text in the request, and hand the user a
  terminal attached to that thread.
- Keep the refusal, and name in `docs/windows.md` the program inside the npm package as the backend command.

## F-53 — commands a session is told to type are not in the syntax of a native Windows shell

`shell_words` writes a command for a POSIX shell, and on Windows by the C runtime's argument rules
(`subprocess.list2cmdline`). A process parses that text; the shells a session types into there read it another
way. PowerShell takes a quoted first word as a string and needs the call operator before it, Git Bash drops the
backslashes of a path that got no quotes, and Command Prompt splits at an `&` in a path that got none. The
reviewer start, the Codex built-in review command and the tool paths of the other routes all go through that
function. Derived from the code and the shells' documentation; not run on Windows.

Alternatives:

- Write each command for the shell the host's session uses there, chosen per host when the text is rendered.
- Give the session a form no shell parses: the launcher writes the reviewer's arguments to a file at launch,
  and the command is the launcher with that one path.
- State native Windows as unsupported for the routes that hand a session a command, until one of these is
  built.

## F-54 — an extensionless npm shim is accepted as a backend path on native Windows

`resolve_command` accepts a configured path that has a separator when the file exists and
`os.access(path, os.X_OK)` holds, and on Windows that call does not say whether the file can be started. npm
writes `codex`, `codex.cmd` and `codex.ps1` side by side, and the first is a shell script. A backend set to that
path makes the seat available and is then handed to `Popen`, which cannot start it. A bare command name
resolves through `PATHEXT` and is unaffected. Derived from the code; not run on Windows.

Alternatives:

- On Windows accept a path only with an extension in `PATHEXT`, and try those extensions for a path that has
  none.
- Decide availability by starting the CLI with `--version`, once per launch.

## F-55 — a relative backend command is resolved against each reader's working directory

`[backends.<host>].command` written as a relative path (`./bin/claude`) is resolved by the launch against its
working directory, and by the reviewer runner, which reads the profile again, against the directory the
session ran it from. A printed reviewer start run from two directories started the executable found at that
path in each, exit 0 both times: the seat was called available for one file and the reviewer ran another. The
main session's own backend has one reader, so the route with a second reader is where it shows.

Alternatives:

- Resolve a relative backend command against the folder of the profile that names it, for every reader.
- Refuse a backend command that is a relative path with a separator when the profile is loaded.
- Have the rendered start carry the executable the launch resolved, and the runner start that file.

## F-56 — a reviewer runner stopped without a turn leaves its folder and its CLI

The runner removes the reviewer's folder and stops the CLI from a handler for SIGTERM and SIGHUP and a
`finally` block. A stop that gives the process no turn skips both: SIGKILL anywhere, and on Windows
`TerminateProcess`, which `Popen.terminate` and a task manager use. The folder stays under the temp location
and the CLI runs to its own end. Derived from the code for Windows. A folder the runner cannot remove, such
as one holding a directory the reviewer made read-only, stays as well; the runner names it on stderr.

Alternatives:

- On Windows start the CLI in a job object that ends with the runner.
- On every platform have a runner remove reviewer folders older than a day when it starts.

## F-57 — a profile that configures one host fails when private instructions are on

`launch/agent-launch.py` `main` sets `config["hosts"]["codex"]["agent_templates"]` whenever private
instructions are enabled, before it knows which hosts the profile configures. A profile with no `[hosts.codex]`
table ends there with `KeyError: 'codex'` on a Claude launch, a dry run included. A profile with no
`[hosts.claude]` table launches on Codex. So with private instructions on, the deep route's handling of an
other host that is not configured (reviewers on the session's family, with the cause shown) is reached from
a profile that configures Codex alone and not from one that configures Claude alone.

Alternatives:

- Set the templates only where the profile has that host.
- Refuse a profile without both hosts when it is loaded, with a diagnostic that names the missing table.

## F-58 — the receipt chain's real mode picks the adapter by the launch host

`gates/check-receipt-chain.py --real` asks `host_dispatch_command` for the host of the first covering launch,
while the launcher picks a method's mechanism by the host of its binding (`review_mechanism`). For a
cross-family row the two differ, so the real mode can call a chainable method unchainable or chain it through
the other host's adapter. The gate runs the offline mode, which pins a stub to the plan's seat.

Alternatives:

- Take the host from the row's binding, as the launcher does.
- Have the real mode read the mechanism the launcher resolved for the row and resolve none itself.

## F-59 — a rule keeps naming a guide that is switched off

A guide, the rule that names it and a skill are items a user selects one by one (`compose/domains.json`). The
instructions compiler rewrites a guide's path to the private copy only for a guide that is selected
(`compose/instructions_catalog.py` `_resource_rewrites`). With `guide-review-request` off and the rule that
names it on, the session's instructions keep
`${CLAUDE_CONFIG_DIR:-$HOME/.claude}/guides/review-request.md`, a path outside the private store, which a
private installation does not write. The `deep-review` skill and the named deep route send a session to the
guide where its instructions name it, so that session is sent to that path. Where no file is there the read
fails and the procedure is what the session has. Where a file is there, left by a global installation, the
session reads it: the guide its user switched off, in whatever version that file holds. The same holds for
every guide a rule names. Two reviewers reproduced it on an installation with `builder-base` selected and
that guide switched off, one of them with a file placed at the kept path, which the session's path then
read; read here from the compiler.

Alternatives:

- Switching a guide off switches off the rules that name it, or asks about them.
- The compiler leaves out a rule's sentence that names a guide that is not selected.
- A selection is refused while a selected rule names a guide that is off.

## F-60 — a registered review method's tool path is written into the session's text as it stands

`render_review_method` fills `{command}` of a method on an adapter other than the reviewer runner's with the
mechanism's command as it stands: the resolved dispatcher for the panel, and for a registered capability the
command as its profile spells it. The session types that text into a shell, so the shell reads the path:

- The shipped panel template names the slot bare (`dispatch {command} as a fresh read-only process …`), and
  a path with a space splits.
- A `$NAME` in the path is expanded, bare or inside double quotes. With `tools$EDITION/proof` registered,
  `EDITION` unset and a second program at `tools/proof`, the session's command ran the second program and
  the method's row read OK. Inside single quotes the path stays literal.
- A registered `~/tools/proof` is found when the method is resolved, where `~` is expanded, and runs bare;
  inside either kind of quotes the shell leaves `~` as it is and the command ends with 127.

A launcher that quoted the path would break the templates that quote it themselves, which is why the command
is left as it stands, as on the base launcher. The three cases were typed into `/bin/sh` from the rows the
launcher rendered.

Alternatives:

- The launcher quotes the path and refuses, by name, a template that quotes `{command}` itself.
- A second slot carries the quoted form and the shipped templates move to it.
- Templates own the quoting, and the shipped panel template quotes the slot.

## F-61 — a cross-family native launch does not say when its review runs

Each reviewing setup's sentence in `REVIEW_SETUPS` names its occasion, "when review gates fire", and a
same-family launch carries the sentence. A cross-family launch of `native-panel` renders its review section
in `_cross_review_route` and leaves the sentence out: with the dispatcher available it says to run every
review route on the other family's models and how to dispatch one, and on the native floor it says
same-family subagent review is used. A session of the deep setup whose contract stated its procedure and no
occasion reviewed a change alone when asked for a review
(`design/review-process-learnings/2026-12-26T1241--9e13f0d--deep-review-one-procedure.md`), so a session of
this launch may do the same; no session was run on it. No shipped preset selects `native-panel`; the Custom
menu reaches it. Two reviewers read it from the contracts both hosts render and from the seven such cases
in `gates/goldens/review-matrix.json`.

Alternatives:

- `_cross_review_route` opens the native dispatch with the occasion, in the words the setup's sentence uses.
- The cross-family section carries a sentence of its own for the setup, which names the other family's
  reviewers and the occasion.
- The `native-panel` setup leaves the menu, as no shipped preset selects it.

## F-62 — a Claude session started in the background is not tied to the instructions its launch chose

`launch` in `compose/instructions_session.py` starts Claude with `--session-id <id>` ahead of the
forwarded arguments, waits for that process, and pins the activation once a transcript for that id
appears. With `--bg` (`--background`) among the forwarded arguments, Claude Code 2.1.358 returns in
about a second with exit 0, prints "--bg manages the session id; ignoring --session-id", and runs the
session under an id of its own. No transcript ever carries the requested id, so the launch removes the
activation and prints that Claude exited without creating a session, while that session runs with the
instructions the launch composed. Nothing pins it: `launch` reads the pin of a session it is asked to
resume, so a later `--resume-session` of the background session is refused, and the snapshot it runs
from is retained for no session. A `--resume` among the forwarded arguments is Claude's own option,
which the launcher passes on unread behind a new `--session-id`; that was not run. Before the
removal was added the activation stayed pending on every later launch instead, with the same
missing pin.

Run once on macOS, hooks and tool servers off; the background session was stopped and removed
afterwards. Not run: `--tmux`, a session dispatched from `claude agents`, and a foreground session
moved to the background before its first turn, whose transcript could appear after the launch has
closed the activation.

Alternatives:

1. **Refuse the option.** `launch` stops when `--bg` or `--background` is among the forwarded Claude
   arguments and says a background session cannot be tied to the chosen instructions. Risk: a list of
   host options the launcher has to keep current.
2. **Pin the id the host reports.** Read the short id Claude prints, resolve the full one through
   `claude agents --json`, and pin that session. Risk: two host output formats become a contract.
3. **Keep the activation and recover by transcript.** Leave the activation pending when the host
   returned at once, and let recovery match a transcript by working directory and start time. Risk:
   the match is a judgement, and F-18's orphan case widens.

## F-63 — an activation kept for a moved configuration link stays pending for good

When Claude exits with no transcript for the requested session and the configuration folder it reaches
is not the one recorded at the start, `launch` keeps the activation (D-20261226-e6d2b3). Where that
session wrote no transcript, nothing closes the activation afterwards: `recover_activations` finds no
evidence for it and lists it as pending on each later launch of Claude, also once the link leads back
to the recorded folder. Run with a stand-in host that moved the link and wrote nothing: the activation
was pending on each recovery run after the link was put back. The cost is one line on stderr per launch
and a retained snapshot.

Alternatives:

- Recovery closes a pending Claude activation when the folder reached equals the recorded one and holds
  no entry for the session, as the exit check does.
- A launcher option lists the pending activations and closes the ones the user names.
- It stays: a session whose link moves under it and that writes nothing is rare.

## F-64 — a transcript out of sight when Claude exits costs the session its activation

The exit check compares the resolved path of the configuration folder with the recorded one and, where
the two are equal, looks there for an entry named for the session. Equal paths do not show that the
folder held the transcript throughout. A reviewer ran three cases with a stand-in host that wrote a
transcript carrying the requested id and working directory: the folder renamed after the write, a link
moved to a second folder and back with the write made while it led there, and a profile's shared
`projects` link redirected after the write. In each the launch said Claude created no session, removed
the activation and left no pin, and a resume was refused once the transcript was back in sight. Not run
again here; whether Claude itself writes through a link that is redirected while it runs is not
measured.

Alternatives:

- The journal records the folder's device and inode at the start and the exit check compares them too.
  It covers the rename and not the link that returns.
- The exit check stops closing, and recovery closes an activation at a later launch when the folder is
  reached as recorded and holds no entry (F-63's first alternative), so a transcript that comes back
  in sight in between is pinned.
- It stays: each case needs the folder changed under a running session.

## F-65 — recovery ends a launch on a failure it does not name

`recover_activations` passes a journal that is gone when it is read and reports a `SessionError` as a
pending activation. Another failure ends the launch with a traceback, for either host where it arises
before the host filter:

- A journal the launcher cannot read gives `PermissionError` at the read. Run with a stand-in host:
  with read permission taken from a live activation's journal, a Claude launch and a Codex launch both
  ended there.
- A journal rewritten while its owner removes the activation. `atomic_json` writes a temporary file
  beside the journal and renames it, so an activation holds two files for that moment, and the rename
  fails with `FileNotFoundError` when the folder went in between. A reviewer reproduced it with three
  processes and pauses; not run again here. D-20261226-05b362 says the journal is the only file in an
  activation and the read the one point where the record can vanish; this is a second point.
- A Codex activation whose recorded working directory is gone. Recovery starts the app server in that
  directory and handles `SessionError` alone, so the system's error ends every later Codex launch until
  the directory is back. A reviewer reproduced it; the code path was read here.

Alternatives:

- Recovery passes over a record it cannot process, lists it as pending and says why, for any `OSError`.
- Each of the three is handled where it arises.
- It stays: each needs a changed permission, a removed directory or a three-way interleaving.

## F-66 — the launcher's exit status differs from the host's in three cases

- A host ended by a signal. `launch` returns the negative return code Python reports and the launcher
  passes it to `SystemExit`, so a host ended by SIGTERM gives 241 where a shell gives 143. Read from the
  code; a reviewer ran it on both hosts.
- The recorded working directory replaced by a link while the host runs: the evidence check raises
  `SessionError` and the launch exits 2 where the host returned 3. A reviewer's run.
- The activation folder made unwritable while the host wrote valid evidence: writing the pin raises
  `PermissionError` and the launch exits 1. A reviewer's run.

Alternatives:

- A negative return code becomes 128 plus the signal's number, and a failure after the host has exited
  is reported on stderr with the host's status returned, as a failed removal is.
- The signal alone is mapped.
- It stays.

## F-67 — a menu entry or a skill listing offers a review the launch cannot run

- `native-panel` on a Claude main with the Codex CLI missing. Availability asks whether the `codex-run`
  wrapper is there, and the wrapper calls `codex` from PATH. The menu and the launch summary say the
  review runs cross-family, and the dispatch the contract names exits 127. On a Codex main the same
  question resolves the Claude executable itself. Read from the code; a reviewer reproduced it.
- The composable provider picker says "Review runs on codex" with `codex-run` absent, and the launch
  then gives the panel to the main. A reviewer's run.
- A SWEEP main with `builder-base` selected lists the `deep-review` skill, while its contract and its
  tools allow no reviewing setup. A reviewer's reading.

Alternatives:

- Availability of a reviewer that a wrapper dispatches asks for the wrapper and for the CLI it calls,
  and the picker reads the same answer.
- The skill is left out of the listing for a main whose tier allows no reviewing setup.
- It stays, with the fallback disclosed after the choice as now.

## F-68 — four planted faults in the launcher pass the gate legs that cover them

One fault at a time on a23117d8, where the unplanted tree passed every leg named and a reversed occasion
sentence failed `deep_review_surface`:

- The Custom menu's entries built once before its loop and not each time the menu is shown:
  `deep_review_surface` and `launcher_module_api` pass. The gate rebuilds the selection with
  `apply_review_plan` and does not drive `customize`.
- A registered capability's command quoted when the profile is loaded: `deep_review_surface`,
  `launcher_review_contract` and `reviewer_runner` pass.
- The warning about a reviewer's folder left behind withheld for a Claude reviewer that exited 0:
  `reviewer_runner` passes.
- The profile path made absolute for the print option alone: the same three legs pass.

Whether each fault changes what a session or a user sees was not run. A planted fault is run for the
checks that guard the goal of the change in hand (D-20261227-4f4082), so these wait for a change to
their area.

Alternatives:

- Each leg is strengthened when its area is next changed.
- All four are strengthened now.
- It stays.

## F-69 — the override line references of the destinations table are stale

`derived_at_line` in `session-distill/tables/destinations.json` is, in the table's own words, "for a
reader; nothing reads it". In the row of `launch/agent-launch.py` at a23117d8 the six override
references point at lines that hold other code: `AGENT_BIOS_UPDATE_CHECK_STATE` says 8712 and is read
at 8728, `AGENT_LAUNCH_VERSION_FILE` says 8321 and is read at 8721. The `fixed_roots` reference, which
`destinations.py` reads, is right.

Alternatives:

- The derivation writes the field each time it runs.
- The field leaves the override rows.
- It stays, as the table says it is not authority.

## F-70 — a path with a character outside the Basic Multilingual Plane breaks the Codex launch values

The Codex launch passes its contract, each child description and template path, and each server
command as `-c KEY=VALUE` with the value written by `json.dumps`. A character outside the Basic
Multilingual Plane, an emoji for one, is written as two `\uXXXX` halves, and TOML takes neither half
as a character: `tomllib` refuses `"/x/\ud83d\udd2c lab"`. A `by-target` or `deep-review` contract
carries the path of the launcher and of the profile, so an installation under such a folder hands
Codex instructions whose command names a path that does not exist. Run at 231f0f06 for the value;
the session side is a reviewer's run through the repository's own Codex decoder, without a live
Codex session. The same value written with `ensure_ascii=False` parses.

Writing every value that way changes the stored bytes of 42 of the 142 review cells, which hold an
em dash as `\u2014`, so it is a change of its own.

Alternatives:

- One writer for a TOML string, used by every `-c` value and by the private instruction serializer,
  with the stored cells regenerated in that change.
- The launch refuses an installation or profile path that holds such a character and says why.
- It stays.

## F-71 — a removed public name kept in a trailing comment answers K3 no

`--review-choice` reads a public name as removed when no added line holds it. A comment line of its
own is left out of the added lines; a comment that trails code on an added line is read with the
line. Changing `parser.add_argument("--old")` to `parser.add_argument("--new")  # replaces "--old"`
answers `K3 no` and, with every other answer no, the built-in review; the same comment on the next
line answers `K3 yes — --old`. `docs/advanced-launch.md` says a comment that mentions the removed
name does not keep it. Run at 231f0f06.

Alternatives:

- The added lines are read without their trailing comment, per the comment form of the file's
  language.
- The documentation says a comment line of its own, and names the trailing form beside the other
  limits of reading text.
- It stays.

## F-72 — a file named like an answer option stops the second run of the choice command

With a file named `--yes-to` in the folder, `--review-choice files a.txt --yes-to none` exits 2 with
"'--yes-to' is the name of a file here and reads as an option", for every target form; a file named
`--asked` does the same to `--asked deep`. The check that guards a target path against reading as
an option reads the answer options too. `--yes-to=none` and `--asked=deep` are accepted there. Run
at 231f0f06.

Alternatives:

- The check reads the words of the target alone.
- The refusal names the `=` spelling.
- It stays.

## F-73 — saving a Custom preset needs the Codex child templates on a machine without Codex

On a standalone installation whose profile holds both host tables, with the Codex CLI missing and
no templates under the Codex home, Save in the Custom menu of a Claude session with delegation on
is refused: "would write a preset that no longer builds on codex (cannot load Codex agent template
…)". Start from the same menu launches. Save rebuilds the plan for each configured host and
projects its arguments, which reads the templates of the host that is not there. A reviewer's run,
on 3ac92f56 and on its parent.

Alternatives:

- Save checks the inactive host as far as its plan builds and leaves what that host's machine
  state decides to its own launch.
- The refusal says which host's files are missing and that removing that host's table from the
  profile lets the save through.
- It stays.

## F-74 — a dry run of a resume starts the session

`agent-launch --dry-run --resume-session <id> <host>` resumes the session: the resume is decided
before the dry run is looked at (`launch/agent-launch.py` `main`, the `args.resume_session`
branch), so the host is started with the pinned arguments. Read from the code on 99fce8af and on
its base c2aeb8f9; a reviewer's run reported the same on both.

Alternatives:

- The two options together are refused, with what a resume starts.
- A dry run of a resume prints the host command the pin records and starts nothing.
- It stays.

## F-75 — the files of a Claude launch stay under the state root

A Claude launch of a private installation writes its prompt file and child tiers to
`sessions/launches/<digest>/` (`compose/instructions_session.py` `launch_files`). The folder is
named by what it holds, so launches with the same instructions and preset share one, and a pinned
session needs its folder to be resumed. Nothing removes a folder no pin names, nor the staging
folder, `.<digest>.staging-<id>`, that a reviewer's run had a launch leave beside them when it was
killed while it wrote. A folder measured 28 KB on disk for `solo` and 116 KB for a preset that
delegates.

Alternatives:

- The store's cleanup removes the folders no pin and no pending activation names, as it does for
  snapshots.
- It stays, and the size is what a change of instructions or preset adds.

## F-76 — excluding the global instructions is refused for every Windows path

A Claude launch that excludes the global instructions (`--exclude-global-instructions`,
`docs/advanced-launch.md`, Claude Code 2.1.263 and later) names the files to exclude by path, and refuses a
path that holds a glob character (`compose/instructions_session.py` `_claude_global_instruction_patterns`).
The characters it tests for include the backslash, which every Windows path holds, so on native Windows the
launch ends with `global instruction exclusion does not support glob metacharacters in the config path; keep
inclusion enabled` for a configuration folder such as `C:\Users\name\.claude`. A reviewer's run of the test
with Windows path objects reported it on 99fce8af and on a31e48a4, and the line is the same in 0.21.5.
Inclusion, the default, is not affected.

Alternatives:

- On Windows the path is written with forward slashes before it is tested and handed over, once a run on
  Windows shows which spelling Claude Code matches an exclusion by.
- The refusal stays, and its message says exclusion is not available on Windows.

## F-77 — a relative state directory is recorded as it was given

With `AGENT_BIOS_STATE_DIR` set to a relative path, a session's pin holds the snapshot's path relative, as
the root was given (`compose/instructions_store.py` keeps the root as given; `compose/instructions_session.py`
`prepare`). A resume finds the pin under the state directory as it is given then, and reads the snapshot's
recorded path from the folder the command is run in. By where those two lead, no pin is found
(`no instructions pin for claude session …`), the recorded path leads outside the store (`session pin names
an unowned snapshot`), or both lead to the one store and the session is resumed, as from a sibling folder
that names it `../state`.

What the host is handed is absolute: the files of a launch, and the snapshot's plugin folders, which
`_claude_plugin_paths` resolves when the session is composed. So where a store was moved and is found again
under its relative name, a resume validates the plugin folders at the store's new place and hands the host
the recorded ones at its former place. A reviewer's run showed that for a 0.21.5 session started with
`--instructions-native`, on 0.21.5's code and on this one's; no changed plugin was run. The reviewer's
earlier run on a31e48a4 and d26251ca had a resumed session read a prompt file left at the former place, while
the launch files were still named relative. The default state directory is absolute.

Alternatives:

- The state directory is made absolute where it is read from the environment, so every path a session
  records is.
- A relative `AGENT_BIOS_STATE_DIR` is refused, with the absolute path it stands for.
- It stays.


## F-78 — a folder Windows refuses to rename is waited for, for ten seconds

Windows refuses to rename a folder while any program has a file inside it open, and a scanner opens a new
file as its writer closes it. A launch of 0.21.6 on a Windows PC ended there: `the launch files could not be
written at …: [WinError 5]`, at the rename that publishes its folder, while the snapshot and the release of
the same installation, renamed after a pass over their files, went through. The four places that publish a
folder by renaming it — the launch folder, the snapshot, the release, the Windows release — ask again for
`RENAME_WAIT_S`, ten seconds, while nothing stands under the folder's name (`compose/host_platform.py`
`rename_folder`), say what they wait for after two, and a launch still refused then names the rule in its
message.

Measured on a `windows-2022` runner, 2026-12-28: a rename with a file of the folder held open was refused
with `PermissionError`, `winerror` 5, and went through once the file was closed; of 400 folders written as
a launch writes them and renamed at once or 50 ms later, none was refused, with Microsoft Defender's
real-time scanning off as the runner comes and with it turned on and its exclusions removed. So which
program held the file on that PC is not known, nor for how long such a program holds one; the Windows
qualification gives the refusal with a reader of its own.

Not covered:

- A program that keeps a file of the new folder open for longer than the wait. The launch stops and nothing
  is left under the folder's name.
- The places that replace one file by renaming another over it. A scanner opens a file with sharing that
  lets its own rename through, and none of them was reported.
- An installer of an earlier release that loads this release's store in its own process. It fails at the
  store's import of `rename_folder`, as an installer before 0.20.1 does at `jsonl_lines_for`. An update
  runs the installer of the release it installs.

Alternatives:

- Where the wait runs out, the files are written under the folder's name in place, and a launch that finds
  a folder another one is still writing waits for it.
- The launch folder is read back before it is renamed, as the snapshot and the release are, so that a
  scanner is done with its files by then.
- It stays.


## F-79 — the shell connection is not in every shell, and in PowerShell it reads the typed line

Install connects the person's shell so that `claude` or `codex` typed alone opens the launcher
(`launch/shell_integration.py`, `docs/advanced-launch.md` § Shell connection): a block in `.zshrc`, and on
Windows a block in the profile of each PowerShell edition. The PowerShell block defines no command and
binds no key. It wraps `PSConsoleHostReadLine`, the function a PowerShell console calls for each line a
person types and which PSReadLine defines: a line that is one of the two names alone is returned as
`agent-launch <name>`, and every other line as it was read. After install writes a profile it starts that
edition once, in a console that is not shown, and keeps the block only if that session reads its lines
through the connection.

The Windows qualification (`packages/windows/script-smoke.py` `connection`) runs this on Windows PowerShell
5.1 with PSReadLine 2.0.0 and on PowerShell 7 with PSReadLine 2.4.5: it opens a session of each edition in a
console of its own and writes key events to it. With the block, `claude`, `Claude` and `codex` alone start
the launcher, also when the line is recalled from the history and under a profile that gives the Enter key
a handler of its own; a call with arguments, among them a standalone `--`, an unquoted list and a
single-dash argument with a colon, reaches the CLI as typed, with its piped input and with `$?` false
after a status of 7; `AGENT_LAUNCH_TUI=0` makes the bare name run the CLI; and a function the person names
`claude` runs in the launcher's place. Without the block every one of those lines reaches the CLI.

`codex` alone is returned as typed where the first file the session finds for `codex` among programs is a
`.cmd` or `.bat` file, the form npm installs: the launcher starts that form through `cmd.exe`, and a Codex
launch that carries instructions is longer than `cmd.exe` takes (F-52). 0.21.7 sent that line to the
launcher, so a person whose `codex` opened Codex met a refusal in its place. The qualification types
`codex` where it is the three files npm writes, a shell script under the bare name, a `.cmd` file and a
`.ps1` file: in both editions the first program found is the `.cmd` file, `codex` alone starts the CLI
with no argument, and `claude` alone starts the launcher.

Not covered:

- The rule reads the form of `codex`, not whether a launch would be refused. An installation whose
  selection of instructions leaves a Codex line short enough for a `.cmd` file (F-52) has `codex` alone
  run as typed all the same, and so does a person whose launch profile names another Codex program than
  the one `PATH` gives; `agent-launch codex` opens the launcher for both. A Codex that npm installed was
  not run: the stub host stands in the three files' place.
- Shells without a connection: bash and fish, cmd.exe and Git Bash. Install says so and names
  `agent-launch claude`. zsh is recognised by `$SHELL`, so a person whose login shell is another one and who
  starts zsh by hand is told there is no connection; `agent-bios shell restore` connects them.
- A person's own `claude` or `codex` in zsh. The zsh connection takes the two names
  (`launch/agent-launch.zsh`): an alias of the person's under either name is turned off and a function is
  replaced, before each command, where the PowerShell block leaves a person's alias or function in
  control. The options the alias added and what the function did around the CLI no longer apply, and
  nothing on the screen says so; `shell-shadow.log` under the state directory holds one line for each name
  in each shell. Up to 0.21.6 only a person who asked for the connection met this, and an update now
  connects whoever has no choice recorded. `agent-bios shell remove` takes the connection out, and a new
  terminal has the alias or the function again.
- A PC whose execution policy refuses scripts: `Restricted`, `AllSigned`, or no scope defined, which is how
  Windows PowerShell 5.1 comes on a Windows client. Install writes nothing for that edition and says so. A
  policy that turns to refusing after the block was written makes each new window print PowerShell's own
  refusal of the profile, until `agent-bios shell remove`.
- A PowerShell window whose lines PSReadLine does not read: the PowerShell ISE, a session started for a
  screen reader, a session held to the constrained language mode, and a host other than the console. The
  block does nothing there, and install reports the edition as not connected where its one session shows
  it.
- What a profile does to `PSConsoleHostReadLine` after the block. A line that defines it anew takes the
  connection off, and nothing reports that: install starts an edition only when it writes that edition's
  profile. A line that wraps it and calls the one it found keeps the connection, and install's session,
  which looks at the outermost function, reports that edition as not connected and puts its profile back.
  An editor's terminal integration wraps the function after the profile has run; that was run with a
  wrapper of the same shape, not with an editor.
- A session into another computer or another process (`Enter-PSSession`, `Enter-PSHostProcess`). The
  block returns the line as read where `$Host.IsRunspacePushed` is true. The property reads false in the
  typed sessions of both editions; a session where it is true has not been run.
- A profile that waits for an answer when it loads. The session install starts on it does not end, install
  ends it at 60 seconds, and that edition is reported as not connected with its profile put back. A program
  such a profile started stays running until it ends by itself.
- A profile that someone writes while install has its edition started on it. Their bytes stand. Where that
  session did not read its lines through the connection, the block stays in the profile with its row in the
  record, `agent-bios shell` shows the edition as connected, and `agent-bios shell remove` takes the block
  out.
- The real launcher's menu opening from the typed line. The qualification puts a launcher that writes its
  arguments down first on `PATH`, and no automated check drives the menu from a typed `claude`. A person's
  own terminal program and PSReadLine releases other than the two above have not been run either.
- A profile under a Documents folder that a sync service carries to another PC. The block holds no path, so
  on a PC without agent-bios it finds no launcher and leaves every line as typed. The record stays on the PC
  that wrote the block: removing or uninstalling there takes the block away from the other PC too, and an
  agent-bios of another release on the other PC reads the block as edited and leaves it.
- The line that says what install did, on an update by the one-line commands. `packages/posix/install.sh`
  and the Windows bootstrap refresh the work environment without showing its output, so an update that
  connects a shell, or finds it turned off, prints nothing about it; `agent-bios shell` shows the state.
- An install of an earlier release over a state directory that holds the off record. That release reads
  any record as a receipt of a zsh connection and refuses with `shell connection receipt does not match
  HOME/ZDOTDIR`; `agent-bios shell restore` of this release leaves a receipt it reads.

Alternatives:

- A connection for bash and fish, by the same block and record in their startup files.
- In zsh, leaving a name to the person's own alias or function where their startup files define it before
  the block, as the PowerShell block does: for a connection install makes by default alone, or for every
  connection. Weighed 2026-12-29 and not taken: the zsh connection keeps both names, and
  `docs/advanced-launch.md` § Shell connection and the release note say what that does to an alias or a
  function of the person's.
- On Windows, a command file named `claude` ahead of the CLI on `PATH` in place of the profile block. It
  would serve every shell under every execution policy; it takes the order of `PATH` as something agent-bios
  owns, and every call would pass through it.
- On Windows, functions named `claude` and `codex` in the profile in place of the line-reading function.
  They serve a bare name typed in a script as well. Measured on both editions, 2026-12-28, with the CLI as
  a program and as a command file: PowerShell binds a function's arguments by its own rules, so
  `claude mcp add x -- npx -y pkg` reached the CLI without its `--` and `Bash,Read` as two arguments, and
  `$?` was true after a failed call.
- On Windows, a handler on the Enter key of PSReadLine in place of the line-reading function: the line
  turns into `agent-launch claude` on the screen and in the history. Measured on both editions,
  2026-12-28: it carries every line above where Enter has its standard binding. A profile that gives Enter
  a handler of its own has to be left unconnected, and a profile line that sets the edit mode after the
  block puts Enter back to its standard binding without a report.
- The one-line update commands print the connection's line from the refresh they run.
- It stays.

## F-80 — app defaults reach every session of a host, and what they do not cover

`agent-bios app defaults use` gives sessions started without the launcher one preset's child tiers and the
saved instruction selection, through the host's user configuration (`compose/instructions_app.py`
`AppDefaults`, `docs/advanced-launch.md` § App defaults): a user rule and three user agents for Claude;
three role entries in `config.toml` and one block in `AGENTS.md` of the Codex home, with the role files
under the state directory. It is off until a person turns it on.

The text goes to Codex through the home `AGENTS.md` because the desktop app hands its threads no
`developer_instructions` from the settings file. The launcher's Codex delivery stays as it is, so a session
the launcher starts reads the selection twice; this was chosen over moving the launcher's text to the
instruction file, which ranks lower than the developer message it is in. In the settings file app defaults
own the exact lines they recorded, because a pair of begin and end comments would hold the tables the Codex
app adds later. The role files hold no selection text: a child reads the home instruction file.
A capture of a person's instruction files reads a source without the block (`compose/instructions_import.py`
`_own_text`): the product's text is not offered back as the person's, and a refresh between a setup's
review and its capture leaves the reviewed source the same.

Measured 2026-12-29 on Claude Code 2.1.358, Codex CLI 0.180.0 and both desktop apps:

- Claude CLI (`claude -p`): a file in the user `rules/` folder reaches the session, and a child agent reads
  it; `--settings` with `claudeMdExcludes` naming the file leaves it out of the session and of its child.
  `--disallowedTools "Agent(<name>)"` refuses an agent type, and the option takes several values, so a prompt
  placed after it is read as more of them.
- Claude desktop app, Code tab: the session and a child agent read the user rule, and an agent from the user
  `agents/` folder is offered with its description.
- Codex CLI (`debug prompt-input`): `developer_instructions` of `config.toml` reaches a developer message and
  `-c developer_instructions=""` removes it; the home `AGENTS.md` reaches a user message and stays under that
  override. A role under `[agents.<name>]` is listed in the spawn tool's `agent_type` description, which
  tells the session to omit it unless explicitly asked, so the text names the roles. A role passed with `-c`
  takes the place of the same-named role of the file and leaves the others listed. A role whose
  `config_file` names no file is left out, with exit 0 and nothing on stderr. In a `codex exec` run a child
  held both the folder's `AGENTS.md` and its role file's instructions.
- Codex desktop app: the thread did not have the configured `developer_instructions`, read the home
  `AGENTS.md`, and ran a configured role with its file applied. The app writes `config.toml` itself.
- The app's writer (`codex app-server`, `config/value/write`): a comment at the end of the file stays last,
  and new tables are written above it. With a comment above each entry and nothing below, the entries stayed
  byte-identical through a replaced and a new root key, a changed key of another table, a new table and a
  sibling role.
- `project_doc_max_bytes`, 32,768 bytes, cuts project files only. A 40,066-byte home `AGENTS.md` and a
  5,632-byte project file were delivered whole; a session with 31,158 and 2,054 bytes answered and showed one
  line, that combined user instructions use more than the setting and that the limit applies only to project
  files. The launcher's Codex instruction text was 27,109 bytes for `balanced` and 27,551 for `deep-review`.
- Who else holds a text carried in the home `AGENTS.md` (`codex exec`, real calls): a call with the
  reviewer's options (`--ignore-user-config`, `--no-subagents`, `--ephemeral`) quoted the home file, so
  that option leaves out `config.toml` alone; a child role quoted the home file, the project file and its
  role file. The same call with the launcher's `balanced` text as its project file used 20,600 input
  tokens against 14,327 without it: about 6,300 a reading.
- This repository's own `AGENTS.md`, 45,958 bytes, in `codex debug prompt-input`: the session holds it up
  to byte 32,713 and nothing after. A 40,200-byte project file was delivered whole with
  `project_doc_max_bytes = 65536` in the person's `config.toml`, with the same key after `-c`, and with
  it in a trusted project's `.codex/config.toml`; it stayed cut while the project was not trusted.

Not covered:

- A process killed during a second `use` leaves old Claude files that `status` shows as changed and `use`
  refuses until they are moved away.
- An update by a one-line install command, the Windows script update among them, does not show a refused
  refresh; `status` does.
- On native Windows a Claude session the launcher starts reads the text twice until the path spelling
  `claudeMdExcludes` accepts there is measured.
- A refresh reads `AGENT_LAUNCH_CONFIG` from its own environment, so it takes the launch profile that
  environment names.
- The Codex CLI labels the `-c` option "Deprecated. Override a legacy configuration key.", and the launcher's
  Codex delivery uses it.
- A process killed while a person's Codex file is being replaced can leave a temporary file beside it,
  with that file's text and its mode.
- The person's Codex files carry no lock that Codex honours. Each is read once more as the last step
  before it is replaced or removed; a save that lands between that read and the replacement, a few
  system calls apart, is lost.
- A process killed between two writes of one `use`, `off` or refresh can leave lines, a block or role
  files that the record does not hold, and after a move to another Codex or Claude home the old home
  keeps them. `use` then names what to remove by hand.
- A write that fails where the preview could not see it, a full disk among them, undoes its own host. A
  host that `off` or an uninstall took away before it stays off; running the step again finishes it.
- A file app defaults made is removed by `off` when only blank text is left in it.
- Where a file had no final line end before `use` and lines were later added right above the product's,
  `off` leaves the last of them without its line end.
- A block whose two marker lines were both changed counts as the person's text: a refresh adds a new
  block, and `off` leaves the old one unnamed.
- Replacing a person's file keeps its permission bits. Extended attributes and access-control entries
  of the old file are not carried over.
- A capture reads every source without the text between the two marker lines, a person's notes inside a
  block among them, and a selection text that holds the closing line ends that cut early. A capture
  taken while the block was missing from a file with no final line end reads as changed after the
  refresh that adds the block back.
- A Claude session the launcher starts under another configuration folder is handed the same exclusion
  and denials, and a tier's name inside another forwarded tool rule counts as that tier's denial.
- On native Windows the command-length check of a launch preview runs before the three denials are
  added.
- `status` does not verify the files of the published snapshot that the delivered text names.
- An agent under another file name that carries a tier's name is not detected.
- No test reads the Studio's notice of a refused refresh.
- A save of another program between two writes of one `use`, followed by a failure of the second
  write, leaves the first write's role entries in place with no record; `use` then names them.
- `off` finds a folder that gives no access at all, and a role file that cannot be read, only when
  the removal runs: an uninstall can end with files left in such a folder, or stop after the other
  host is gone.
- A stop right after the record is replaced or removed leaves the record and a host's files apart:
  `status` says `off` while files stay, or `changed` for files never written.
- Putting a file back after a failure is not preceded by a last read of it.
- A role under another name counts as naming a role file only where its `config_file` is spelled as
  recorded.
- A recorded role of a tier this release has no more goes with a refresh even where the person
  edited it: its role file is removed and the edited entry stays, unnamed.
- A file of the product's that another program removes while a call runs comes back where a later
  step of that call fails, and a refused `off` for Codex writes each role file again as it was read,
  with the product's mode, whether or not the call had removed it.
- The command a refusal and `status` give is quoted for a POSIX shell. A preset whose name begins
  with a hyphen or is empty, which the preset screens do not make, and a Windows shell read it
  otherwise.
- A refused refresh names the preset the record holds right after the refusal; a host switched or
  turned off in that instant is named with the one before.
- An empty role folder stays where its parent takes no change.
- No test protects the last read before `AGENTS.md` is replaced or a person's Codex file is removed,
  the reading of the record under the lock, the Codex role folder in the removal preview, the
  removal of a retired role file, the role `status` names, or the line the learning collector prints.
- With the Codex host on, a session the launcher starts on Codex, each of its children and each Codex
  reviewer hold the selection once more than without it, about 6,300 input tokens each; Codex has no
  setting that leaves the home file out for one process.
- A capture taken before `use` from an `AGENTS.md` with no final line end reads as changed after `use`,
  which adds the line end; capture again.
- A Codex session in this repository holds the first 32,713 bytes of its `AGENTS.md`; nothing here
  raises `project_doc_max_bytes`.
- No automated check starts either desktop app, and the versions of the two apps measured were not recorded.

Alternatives:

- On native Windows, measure the spelling of a path in `claudeMdExcludes` and name the text with it.
- The one-line update commands print the refused refresh.
- In a session the launcher starts on Codex, deliver the selection once, by moving the launcher's text to the
  instruction file or by leaving the block out of that session.
- The launcher leaves the selection out of a Codex child's role file while the home file holds the same
  text.
- This repository's `AGENTS.md` goes under the limit, or the launcher passes a higher
  `project_doc_max_bytes` to a Codex session.
- It stays.
