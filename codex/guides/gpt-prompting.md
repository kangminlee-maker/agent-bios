---
guide_id: gpt-prompting
language: en
status: active
use_when:
  - composing a prompt, packet, or tool description for a gpt-family model
  - dispatching cross-family review to the gpt side from a Claude main
  - prompting gpt subagents, or prompting yourself when the main is Codex
  - porting a prompt written for an older gpt model
  - deciding a reasoning-effort level for gpt work
core_rules:
  - apply the shared recipe and the section for the actual target model. When migrating a prompt to GPT-6.3 Astra or asking it for a review, use its section
  - describe the destination, not the route — state outcome, success bar, real constraints, and available evidence
  - keep only what changes behavior; cut repeated statements, style rules, and examples that do not
  - replace blanket ALWAYS/NEVER with decision rules naming the condition each choice applies under
  - fix the prompt before raising effort — first check for a missing success criterion, dependency rule, tool-routing rule, or verification loop
  - prompting habits carried from older gpt models cost tokens and can cost accuracy
derived_at: 2026-12-23
source_pins:
  - doc: model-guidance-gpt-6p3
    sha256: a48c75fc37493033c36fad902bbbaf249e618638607bf10e95785b25bd9df709
    pinned_at: 2026-12-23
  - doc: model-gpt-6p3-astra
    sha256: 80500627f25b9deb1b49d732b50323a97fa3f43eb8969d459e8037ec4d20c45a
    pinned_at: 2026-12-23
  - doc: model-guidance-gpt-6p2
    sha256: d51a271ccee79b94428bc1d1a1591f9f98c424f2d9d084a37ccc4358dada40c0
    pinned_at: 2026-12-23
  - doc: prompt-guidance-gpt-5p6
    sha256: a70b454d61224494fdbc73ad860902afbfc55a852cc1498f78d417046f8a5fd1
    pinned_at: 2026-12-23
  - doc: model-guidance-gpt-5p6
    sha256: bcbc002991e3ff6491ba5c4d38d8f5c497fa785c0b11ea27d92c9d34676ab460
    pinned_at: 2026-12-23
  - doc: upgrading-to-gpt-5p6-sol
    sha256: 59484b7370078d3482d972dfeb7f79fe862e410571881f9983e1bca7dea89ebe
    pinned_at: 2026-12-23
  - doc: model-gpt-6p2-astra
    sha256: febc8a004499a8566c05cf6251922cc905c66531d5b33b4970e100b9c7a78ace
    pinned_at: 2026-12-23
  - doc: model-gpt-6p2-sol
    sha256: ebd7db535c5f8c88a11a0dd4cf87f22ab4fa8527d5ce53b0c7c1d8ae33cc7a11
    pinned_at: 2026-12-23
  - doc: model-guidance-gpt-6-astra
    sha256: b12f5dde985df0ac1e03ea5eaa40dfcdb0e4620a1bf1ae4d78cdd81f8c7f4c3a
    pinned_at: 2026-12-23
  - doc: model-gpt-6-astra
    sha256: 00102d1e23258124cc870f5215d85335c54b5f62ce90f26d9c2d598489f9bac3
    pinned_at: 2026-12-23
  - doc: model-gpt-6p1-sol
    sha256: 2e2fc3ea4d5f7d5cb89ebf93e5445275d43d97db5aceecf8cf0d0c5cd52342f3
    pinned_at: 2026-12-23
  - doc: model-gpt-6p1-terra
    sha256: 3eb28c6585b046ab96d4349f2bd828ed0e2caf050417f450bcd8d0c0f1935ad0
    pinned_at: 2026-12-23
  - doc: model-gpt-6-sol
    sha256: ba1dfacd4d5a2725cceb6aa7ef5b353b5fdc6bc54194c793f274e39476a2d21d
    pinned_at: 2026-12-23
  - doc: model-gpt-6-luna
    sha256: d9ca7ed2544fb392016a6527e404ccf1148c593ef79d91511665164e6c48cde8
    pinned_at: 2026-12-23
  - doc: reasoning
    sha256: 210340506cc4ea09308930057ce6f9d3230166d85ced2bcffdd5f7da84ffdd4a
    pinned_at: 2026-12-23
  - doc: persistent-reasoning
    sha256: b13ee9c2215b58c4b3bc04c6ba18745abfe511b805285753fca43a365389be45
    pinned_at: 2026-12-23
  - doc: codex-models
    sha256: 56d3b7ae1dac1e8545cc143a48ccb1422c38939953afd160f6adec44e0e81aab
    pinned_at: 2026-12-23
  - doc: prompt-caching
    sha256: 68fb0a314e92aa6deabcb9411963cc3fb126b4c252dadaf9e9c911ced46b9c14
    pinned_at: 2026-12-23
  - doc: responses-multi-agent
    sha256: 3e8b35551f2e7f935d4e7309708033d48ac1250831dcb5a895456104cf7042e9
    pinned_at: 2026-12-23
  - doc: structured-outputs
    sha256: 20466938d5d6b7c080773521620b60a5f48966ab33025820fa51e0eb627daa0c
    pinned_at: 2026-12-23
  - doc: tools-programmatic-tool-calling
    sha256: 875b7a26e3f58dfe457ffca570c992572af8a7871a700c7501032622145e8b90
    pinned_at: 2026-12-23
targets:
  - gpt-6.3-astra
  - gpt-6.2-astra
  - gpt-6.2-sol
  - gpt-6-astra
  - gpt-6.1-sol
  - gpt-6.1-terra
  - gpt-6-sol
  - gpt-6-luna
  - gpt-5.6-sol
  - gpt-5.6-terra
  - gpt-5.6-luna
verification_focus:
  - prompt changes are validated by re-running the same evals, not by inspection
  - removals are tested one group at a time so the cause of a delta is known
  - effort changes use values the target model accepts and are compared against the baseline
  - family-level advice is checked against the family document, per-model facts against each model page, and Codex-only values against the Codex documents
---

# GPT Prompting Guide

This guide is a scoped extension of the global Coding Guidelines. Use it when
composing a prompt for a gpt-tier model — a review packet dispatched
cross-family, a subagent brief, or the main's own instructions when the main is
Codex.

Use the shared recipe below together with the section for the actual target model.
The model being prompted decides the section, including when it is a subagent on a
different model from the main. These sections tune prompts within the existing
permission policy; they do not change tool permissions or approval requirements.

| Target | Apply | Pinned source |
| --- | --- | --- |
| `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna` | GPT-5.6 | `prompt-guidance-gpt-5p6`, `model-guidance-gpt-5p6` |
| `gpt-6-astra`, `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-sol`, `gpt-6-luna` | GPT-6 family | `model-guidance-gpt-6-astra` plus the model's own page |
| `gpt-6.2-astra`, `gpt-6.2-sol` | GPT-6.2 | `model-guidance-gpt-6p2` plus the model's own page |
| `gpt-6.3-astra` | GPT-6.3 Astra | `model-guidance-gpt-6p3`, `model-gpt-6p3-astra`, and `persistent-reasoning` |

## Per-model facts

Accepted `reasoning.effort` values and tool-calling routes, from each model's page or
family guide. An omitted effort takes the documented default.

| Model | `reasoning.effort` | Tool calling | Vendor positioning |
| --- | --- | --- | --- |
| `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna` | `none`, `low`, `medium` (default), `high`, `xhigh`, `max` | Responses API for reasoning with tools; Chat Completions function tools only with effective `none` — an omitted effort is `medium` and breaks that combination | Sol flagship capability; Terra intelligence/cost balance; Luna efficient, high-volume work |
| `gpt-6.2-astra`, `gpt-6.2-sol` | the API rejects `none` and documents no list or default; the vendor starts a new integration at `medium` and moves `none` or `minimal` to `low`; the Codex catalogue offers `low` through `max` and `ultra` | Responses API; Chat Completions only without tools; no Flex processing | Astra the most demanding tasks; Sol complex work at lower cost, Codex's everyday model |
| `gpt-6.3-astra` | API fixed effort `low`, `medium`, `high`, `xhigh`, `max`. Omit fixed effort in Responses API persistent mode. | Responses API for tool work, including video understanding; Chat Completions is also supported. Accepts audio input | demanding coding, visual design, and research |
| `gpt-6-astra` | `low`, `medium`, `high`, `xhigh`, `max`; no `none`; no documented default | Responses API; Chat Completions only without tools | the most demanding reasoning, coding, computer use, and professional work |
| `gpt-6.1-sol` | `low`, `medium` (default), `high`, `xhigh`, `max`; no `none` or `minimal` | Responses API; Chat Completions only without tools | near-Astra performance at lower cost |
| `gpt-6.1-terra` | `none`, `low`, `medium` (default), `high`, `xhigh`, `max` | Responses API; Chat Completions only without tools | fast, efficient visual reasoning, computer use, and writing |
| `gpt-6-sol` | `none`, `low`, `medium` (default), `high`, `xhigh`, `max` | Responses API for reasoning with tools; Chat Completions function calling only with `none` | complex coding and agentic workflows; its page points to 6.1 Sol as the newer Sol |
| `gpt-6-luna` | `none`, `low`, `medium` (default), `high`, `xhigh`, `max` | as `gpt-6-sol` | focused, high-volume tasks |

## GPT-5.6

- **Simplify first.** State the outcome, constraints, evidence, and completion bar,
  then leave the model room to choose its path. Start from a working prompt; remove
  one group of repeated instructions, examples, or irrelevant tools at a time and
  re-run the same evals. Keep a process instruction when it changes behavior.
- **Calibrate brevity.** GPT-5.6 tends to be more concise than GPT-5.5. Re-test broad
  brevity instructions before carrying them over; they can make answers too thin, and
  stay only when they produce the required result. Where the API exposes
  `text.verbosity`, use it for the default detail level and the prompt for the
  task's length, structure, and required content. Shorten repetition before evidence,
  decisions, caveats, or next actions.
- **Define collaboration separately from tone.** Briefly name when to ask, assume,
  take initiative, and explain uncertainty. Distinguish inspection or planning
  requests from requests to implement. Name safe local actions and approval
  boundaries once so ordinary in-scope work does not pause unnecessarily.
- **Tune effort after the prompt.** Preserve the current effective effort as the
  baseline, then compare it and one supported level lower on representative tasks.
  Use `low` when latency matters and quality holds; `medium` is a balanced starting
  point; use `high`/`xhigh` when evals show a gain and reserve `max` for the hardest
  quality-first work. The table above lists the accepted values; verify the host.

## GPT-6 family

OpenAI's GPT-6 prompting document ("Using GPT-6") predates GPT-6.2, which has its own (the
next section). Its best practices address behavior observed with GPT-6 Astra and are offered
as a starting point across the family, to be evaluated with the chosen model and workload.
The five behavior bullets below are therefore Astra observations; for `gpt-6.1-sol`,
`gpt-6.1-terra`, `gpt-6-sol`, and `gpt-6-luna` the vendor states no model-specific prompting
behavior, and what differs per model is the API facts in the table above, taken from each
model page. Re-derive this section when a GPT-6 model other than Astra gets a prompting
document of its own.

- **Initiative and follow-through.** Astra is more likely to ask when input could
  materially change the result, and asks non-blocking questions while working. For
  action requests, prompt it to infer routine details from context and complete
  authorized work, including validation, before answering; a plan or an offer to
  continue does not complete an action request. Ask when missing information changes
  the outcome and continue independent authorized work while waiting. If a later step
  needs approval, prepare the concrete, reviewable result first. Keep existing
  permission boundaries; add no approval steps on hypothetical risk alone. Astra stays
  coherent over long tasks better than GPT-5.6 Sol and earlier models.
- **Instruction and skill sensitivity.** Astra follows longer instructions better and
  is more sensitive to context: unclear or conflicting guidance in a skill file can
  make it pause and block work early. Audit the loaded skills and instruction files,
  and make explicit user instructions outrank skill workflow preferences within
  higher-priority instructions and permission constraints. When a skill causes a
  pause, an approval request, or unfinished work, require it to name and link the
  exact skill file, quote the rule, and say whether that rule is explicit or inferred;
  an inferred reading of an optional guideline is not a requirement.
- **Writing style.** Astra tends toward detailed responses, lists, tables, and
  recurring phrases across sessions. Specify length and structure for the audience.
  For plain prose, request concise paragraphs, familiar words, active verbs, and the
  main point first, with lists only for parallel, sequential, or comparable content.
  Retain the technical detail needed to assess the result; name unwanted stock
  phrases and contrastive framing when they recur.
- **Subagent delegation.** Astra may delegate less often than a workflow needs and
  responds well to prompting for how and when to delegate. State when independent
  work is delegated, the intended parallelism, each subagent's scope, and when to keep
  work local, within the existing spawn gates, seats, and budget; "be proactive" does
  not specify delegation. Require legible inter-agent messages with proper spacing.
- **Testing and verification.** Astra can over-test small coding changes. Name the
  relevant checks and the completion bar; avoid tests that only mirror a reversible,
  low-impact implementation. Complete required checks, and broaden or repeat them only
  when a new edit, a failure, or an unresolved concern warrants it. Required
  repository gates and validation of the changed behavior stay in force.

### Reasoning effort

- Preserve the current effective effort where the model accepts it: a prompt that ran at
  `none` moves to `low` on Astra or 6.1 Sol, and one that ran at `minimal` starts at `low`
  and is compared on representative tasks. When effort is not `none`, drop `temperature`,
  `top_p`, and the log-probability options (`top_logprobs`; `logprobs` in Chat Completions;
  `message.output_text.logprobs` in a Responses `include`). To change effort between
  responses, add a `configuration_update` item (GPT-6 and later; standard single-agent
  requests; it updates the effort and the response format, `json_schema` or `text`) and
  leave the request-level effort unchanged so the cached prefix survives; the response keeps
  reporting the request-level effort. Such a history can use automatic compaction through
  `context_management`, where the API re-emits the latest settings after the compaction
  item, but automatic truncation and `/responses/compact` reject it; to compact it
  explicitly, add a `compaction_trigger` item in a `/responses` request, then a fresh
  `configuration_update` restating every changed setting, format included, before the next
  user message. Fix a missing success criterion, dependency rule, or verification loop
  before raising effort (the GPT-5.6 guidance): effort is a tuning knob, not the primary way
  to recover quality.
- **Under Codex.** `ultra` is a Codex effort, not an API value — the API's effort list ends
  at `max`. It is a different mode, not the next rung: the client catalog describes it as
  maximum reasoning with automatic task delegation, it runs the task with subagents, and it
  suits work that divides into meaningful parts. The catalog offers it for every listed
  Astra, Sol and Terra model, GPT-6.2 included; Luna goes up to Max and refuses Ultra, and
  most tasks need neither. Take the supported levels for a seat from the host's catalog, not
  from the API ladder: the two disagree, and for GPT-6.2 only the catalog lists them. A run
  that omits effort inherits the client's default, which can differ from the API default
  (the client catalog sets `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-sol` and `gpt-6.1-terra`
  to `low`; the API default for 6.1 Sol and 6.1 Terra is `medium`) — pin it in the launch
  config. The client's model catalog also places per-model instructions under your prompt:
  GPT-6.2 Astra and Sol carry the vendor's GPT-6.2 coding sample, which skips new tests
  unless they are requested, required by the repository, or needed for a regression the
  existing tests would miss, so a 6.2 run that must add tests needs that requirement named;
  GPT-6 Astra, 6.1 Sol, 6.1 Terra and 6 Sol carry a version of the GPT-6 testing calibration
  above; and GPT-6.3 Astra and GPT-6 Luna carry no testing instruction, so name the checks a
  run on either must complete. Codex has removed GPT-5.6 Sol and Terra from the model picker
  for most users and moves their threads to 6.2 Sol and 6.1 Terra (`codex-models`); the API
  models are unaffected by that change. (Catalog facts: the local Codex model cache,
  `client_version` 0.179.0, read 2026-12-23; not a published document.)

## GPT-6.2

OpenAI's GPT-6.2 document ("Using GPT-6.2") offers its prompts as a starting point
across the GPT-6.2 family; its examples address behavior seen with GPT-6.2 Astra and
Sol. It says nothing about delegation or skill sensitivity: for those, the GPT-6
bullets above are an Astra 6 starting point to evaluate, not a 6.2 observation.

- **Writing style.** More concise and direct by default than earlier models: revisit
  "be concise" carried from older prompts instead of adding more brevity pressure.
  Ask for the terminology the user and the sources use, the key points first, and
  enough context to follow the reasoning; for material sent to an outside audience,
  ask it to supply the background that audience lacks, and when editing, to keep the
  author's content and wording.
- **Self-contained final answers.** Over long tasks the model can carry shorthand from
  its reasoning, tool calls or subagent briefs into the final answer. Ask for a final
  answer that a reader who skipped the progress updates can follow, written anew for
  that reader.
- **Task completion.** When intent is unclear the model may propose a next step and wait.
  For work that can proceed unsupervised, state the outcome to complete and which decisions
  need the user, and where the application offers an async question tool, let it ask there
  and continue independent work; let it make reasonable, reversible assumptions within
  scope, state them, and keep working, stopping only for a significant scope change, a
  concrete block, a decision the user must make, or an irreversible or destructive action.
  Ask it to check that every part of the request is done before it finishes; higher effort
  can help it persist through those final checks. These tune behavior within the existing
  approval rules, which stay as they are.
- **Coding style.** It writes more efficient code by default. Describe the codebase's
  conventions and the behavior callers rely on: when to reuse existing logic, how
  narrowly to scope a change, and when a test is wanted. The vendor's coding sample
  asks for readable code over the shortest code and warns against indirection that adds
  no value; its test rule is above, under Codex. Required repository gates stay in force.
- **Visual work.** For a particular look, name the imagery and typography; give it a
  reference to render against and refine.

What changes in the API from GPT-6.2 on:

- **An edited prefix drops reasoning.** The Responses API drops reasoning items after an
  edit to earlier history (rewriting an earlier developer message or tool result), some
  model changes (downgrades among them), or a different end user or organization
  (`safety_identifier`); answers can degrade and the model repeats work. Deleting an earlier
  message is such an edit too; appending new items after the reasoning is not. Change
  settings between responses with `configuration_update` rather than by rewriting the
  prefix, and read `input_transformations` in the response to see a removal.
- **Top-level `instructions` move after `input`.** They sit past every cache breakpoint,
  bill at the uncached rate even on a cache hit, and do not carry over with
  `previous_response_id`. Put reusable instructions in the first `developer` message of
  `input`; keep top-level `instructions` for guidance meant for the current request only.
- **Caching parameters (GPT-5.6 and later).** Coming from GPT-5.5 or earlier,
  `prompt_cache_options.ttl` replaces `prompt_cache_retention`: `"30m"` by default, `"12h"`
  in the Responses API. Cache writes bill at 1.25× the uncached input rate for 30 minutes
  and 2.5× for 12 hours; reads bill at 0.1× on most of these models and 0.05× on 6.3 Astra,
  6.2 Astra and Sol, and 6.1 Sol and Terra.
- **Processing.** No Flex processing; background mode offers discounted two- and
  eight-hour completion windows for long requests.
- **Multi-agent beta.** Available on 6.3 Astra, 6.2 Astra and Sol, 6.1 Sol, and GPT-5.6. The
  API adds its own developer message on delegation to the root agent and every subagent,
  which cannot be edited, so write yours to add to it. With it on, `/responses/compact` is
  unavailable, automatic compaction is on, `reasoning.summary` and `max_tool_calls` are not
  supported, and three subagents run at once by default.
- **Under Codex.** Default context is 272,000 tokens for 6.2 Astra and 500,000 for 6.2 Sol
  (`codex-models`). Check model availability in the target client and account.

## GPT-6.3 Astra

- **Migrate one prompt change at a time.** Start with the working prompt and its
  current effort. Test removing broad style or formatting rules one group at a
  time. Keep project conventions, output contracts, and review criteria. Compare
  each change on the same representative tasks at the effort used in production.
- **Ask for independent judgment.** Give the reviewer the intended behavior,
  evidence, and criteria. Ask it to weigh new feedback against that evidence and
  to revise its conclusion when the evidence changes.
- **Define completion and recovery.** Give the model an observable completion check and room
  to try another approach within scope. Ask before changing the deliverable. If one part is
  blocked, finish the independent parts and name the blocker. When progress is visible, say
  how often to report and what: the plan up front, then meaningful findings or changes in
  direction, with routine updates skipped during an unchanged wait. The vendor's sample asks
  for a brief update roughly every 60 seconds.
- **Write for the recipient.** Give the model the audience, purpose, and facts
  that audience needs. Keep internal troubleshooting in the work record. For a
  visual motion task, describe the intended movement and verify key frames when
  the model can inspect them.
- **Use persistent reasoning for work that can check itself.** This Responses API beta lets
  Astra keep improving one task for up to 24 hours, such as resolving constraints or testing
  fixes. Set `reasoning.experimental.persistent.deadline` to `"24h"`, include the `clock`
  tool, and leave effort unset; background mode avoids client timeouts. Tool waits count
  toward the deadline, and a run that passes it ends `incomplete`. It does not work with
  multi-agent, `truncation`, or the Conversations API.
- **Pin the Codex settings.** The local Codex catalog (`client_version` 0.179.0, read
  2026-12-23) lists `low` through `max`, `ultra`, and `persistent`, and defaults Astra to
  `medium`; its default context is 272,000 tokens. `ultra` runs separate parts of the task
  in parallel subagents; `persistent` is for work with several stages. Keep Codex effort,
  API reasoning mode, and service tier distinct. The public API supports Fast and lists Pro
  and Ultrafast as unavailable on this model, so a request moved from 6.2 Astra drops `mode:
  "pro"` and changes an `"ultrafast"` service tier.

## Shared prompt recipe

Arrange the finished prompt in this order; draft the success criteria first (the
checklist below); omit any block that would not change the artifact.

- `Role` and `Personality` — who is acting and in what register. Omit
  personality when it does not change the output.
- `Goal` and `Success criteria` — the outcome, and the bar that decides done.
  Draft them before the rest; if you cannot state the bar, the prompt is not ready.
- `Constraints` — safety, business, and scope limits that must hold. Real
  constraints only; preferences belong in output shape or nowhere.
- `Tools` — only task-relevant ones. Each description states what it does, when
  to use it, its important return fields, and its error behavior.
- `Output` — the artifact shape. Under a forced schema the model writes fields in the
  schema's key order and every field is required; this repository therefore puts evidence
  fields before the verdict they justify (a design choice to confirm on your evals) and
  gives an explicit way to report an incompatible input instead of forcing a value; for a
  nullable field, say when to return `null`, since the type alone also admits an empty
  string. The Agents API can reorder keys, so read fields by name there and do not rely on
  the order. `Stop rules` — when to stop looping and answer.

## When to add blocks

- Coding and debugging: name the validation to run after changes — targeted
  tests for the changed behavior, type/lint checks, build, a minimal smoke test, a
  render of any visual artifact. Require prerequisite lookups before edits. If
  validation cannot run, require the reason and the next best check.
- Review: carry the general rules and state the evidence bar and the verdict shape
  explicitly.
- Research and grounded work: cite only retrieved sources, attach citations to the claims
  they support, and label inference separately from supported fact. Say to narrow the answer
  or report missing evidence rather than guess; absence of evidence is not a factual no. Set
  the search budget by need: one or two real fallbacks when a result is empty or
  suspiciously narrow, and another search only for a missing required fact, not for better
  phrasing.
- Write-capable work: name the safe actions explicitly (read files, edit code, run
  tests). Require confirmation only for external writes, destructive actions, or scope
  expansion the session has not already authorized, and ask for it as the final step,
  after the work is prepared; earlier or strongly implied authorization stays in force.
- Implementation plans: requirements, named resources, state transitions,
  validation checks, failure behavior, privacy/security, open questions.

## How to choose prompt shape

- A bounded review packet runs as one self-contained run with no inherited
  instructions — the hermetic profile — by default (repository practice).
- One run when each step depends on the previous one, the task finishes in one short
  run, or agents would contend over the same mutable state. Fan out when the work
  splits into independent bounded tasks, separate context improves focus, or parallel
  exploration cuts wall-clock time; subagents add token usage, so the split has to earn
  it. Within a run, parallelize independent reads and keep dependent steps sequential.
- Choose reasoning effort from the table and the target model's section. In an API dispatch,
  reasoning and visible output share the output limit and reasoning can exhaust it before
  any visible output appears: budget output capacity for reasoning plus the deliverable (the
  vendor suggests reserving at least 25,000 tokens to start), and count such exhausted runs
  when comparing effort levels.
- Put stable instructions and shared reference material first, changing per-request content
  last, and keep that prefix free of churn. Ordering alone caches nothing: the prefix must
  reach the minimum cacheable length (1,024 tokens on GPT-5.6 and later) and end at a
  breakpoint, and implicit caching writes through a changing suffix, so on GPT-5.6 and later
  mark the stable boundary with an explicit breakpoint where the implicit one misses it
  (with `mode` set to `explicit` and no breakpoint placed, nothing is cached); check the
  reported `cached_tokens` and the cost before and after, and keep the breakpoint only where
  it improves them. From GPT-6.2 on, the stable instructions belong in the first `developer`
  message, not top-level `instructions` (the GPT-6.2 section). Continuing a multi-turn task,
  keep earlier messages and tool results unedited so later turns reuse the full prefix.
  Starting a new bounded task, send a self-contained packet rather than resuming a long
  history that holds context the task does not need.

## Programmatic tool calling

A bounded stage where code processes several tool results and returns a much smaller
structured result. The qualifier is **reduction**, not parallelism: multiple or parallel
calls alone do not justify it, and dependent calls qualify only when code can derive the
later arguments and the limits and failure behavior are explicit.

- Use it for filtering, joining, sorting, ranking, deduplication and aggregation,
  batching across many similar records, repeated deterministic validation, and large
  structured results reducible to a compact schema. Prefer direct calls when one call
  suffices, intermediate outputs are already small, each result may change the next
  decision, an action needs approval, the answer must preserve citations or native
  artifacts, or semantic judgment sits between calls.
- A generic "use programmatic tool calling efficiently" does nothing. State the bounded
  stage, the eligible tools, the output schema, the retry limit, the stop condition, and
  the handoff back to direct judgment; if both routes are needed, define one handoff
  and say not to switch routes or repeat completed work. A running program cannot
  invoke tool search, so require any deferred tool the stage needs to be discovered
  and loaded before the program starts.
- **Test both outputs.** The program's result and the final assistant message are
  separate; a program can return the right records while the message drops a required
  field, citation, or caveat. Compare the two routes on the same tasks, and count lower
  token/latency/cost as an improvement only when the response still passes the evals.

## Working rules

- One clear task per run, with an explicit output contract.
- **Read the assembled prompt for contradictions, and state each authority rule
  once.** The GPT-5.6 guidance reports that GPT-5-class models follow prompt contracts
  closely, so conflicting rules create more instability than missing detail, and that
  repeating "ask first", "do not mutate", or "wait for approval" causes approval
  requests for safe, expected actions. This guide applies both checks to every target
  as repository practice.
- Name the current layer of work — research, design, implementation, review, external
  coordination — on long-running tasks, so the model does not move between layers
  silently.
- Persisted reasoning is not a free optimization. It helps while the objective and
  priorities hold; once they move, stale reasoning adds tokens and anchors the model to a
  superseded approach. Where the model supports `reasoning.context` (the GPT-5.6 family,
  which defaults to `all_turns`, and GPT-6.1 Sol; not documented for GPT-6.1 Terra, 6.2, or
  6.3), set `current_turn` when earlier reasoning is no longer relevant. Compact at
  milestones, not every turn, and treat compacted items as opaque.
- Preserve explicit user values. Where the right value is implicit, give decision
  criteria and let the model reason from context or schema rather than installing
  universal defaults or keyword maps.
- Render any visual artifact before finalizing, inspect its layout, clipping, spacing,
  missing content, and visual consistency, and revise until the render meets the
  requirements.
- After each tool result, ask whether the success criteria — required actions and
  validation included — are now met with useful evidence; if yes, answer. Loop
  minimization never outranks correctness, required evidence, calculations, or
  required citations.

## Prompt assembly checklist

1. Write the success criteria first.
2. Add role, goal, real constraints, and the output shape.
3. Add only the tools the task needs, each with when-to-use and error behavior.
4. Add stop rules and the verification the task must pass.
5. Apply the matching model section. Re-read for contradictions and rules inherited
   from a different model; validate targeted changes with the same representative cases.

## Evidence base

The vendor's GPT-5.6 coding-agent sample reported roughly +10–15% eval score,
41–66% fewer total tokens, and 33–67% lower cost with leaner system prompts
(`prompt-guidance-gpt-5p6`). These are directional results for that sample, not
GPT-6 measurements or promised gains on another workload.

## Sources

The GPT-5.6 section is derived from `prompt-guidance-gpt-5p6`, its facts row from
`model-guidance-gpt-5p6` and `upgrading-to-gpt-5p6-sol`. The GPT-6 family section is derived
from `model-guidance-gpt-6-astra` — the GPT-6 prompting document, "Using GPT-6", which the
Astra URL serves — with per-model facts from `model-gpt-6-astra`, `model-gpt-6p1-sol`,
`model-gpt-6p1-terra`, `model-gpt-6-sol`, and `model-gpt-6-luna` — the document calls its
prompts a starting point across the GPT-6 family, so the section is not limited to Astra —
effort semantics, `configuration_update` limits and the reasoning-item removal rules from
`reasoning`, and Codex-only effort values from `codex-models`. The GPT-6.2 section is
derived from `model-guidance-gpt-6p2` ("Using GPT-6.2") with facts from
`model-gpt-6p2-astra` and `model-gpt-6p2-sol`, the caching changes from `prompt-caching`,
and the multi-agent limits from `responses-multi-agent`. The GPT-6.3 Astra section uses
`model-guidance-gpt-6p3`, `model-gpt-6p3-astra`, and `persistent-reasoning`. Default Codex
context figures come from `codex-models`; the Codex effort lists, defaults, and per-model
instructions come from the local client catalog cited beside them. The shared recipe applies
GPT-5.6 guidance on tasks, evidence, tools, and validation across the covered targets, with
prompt placement from `prompt-caching`, run shape from `responses-multi-agent`,
schema-forced output from `structured-outputs`, and the programmatic-stage prerequisite from
`tools-programmatic-tool-calling`. Model behavior claims belong only to their own section;
`source_pins` records the exact bytes used so later vendor edits can be detected.

When a `targets` model changes, re-derive its section from the matching current
document, check the shared rules for contradictions, and re-run representative evals
rather than extending another model's behavior claims to it.
`launch/check-prompting-targets.sh` only checks that every bound model is **named** in
`targets:`; whether the guidance was re-derived is not decidable and is gated nowhere.
