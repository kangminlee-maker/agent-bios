---
guide_id: claude-prompting
language: en
status: active
use_when:
  - composing a prompt, packet, or tool description for a claude-family model
  - dispatching cross-family review to the claude side from a Codex main
  - prompting claude subagents, or prompting yourself when the main is Claude
  - porting a prompt written for an older claude model
  - deciding a reasoning-effort level for claude work
core_rules:
  - choose guidance by the actual target model — effort defaults, thinking controls, initiative, and how much verification to ask for differ per model, and a technique measured on one model is re-checked before it is applied to another
  - effort level names do not carry across models; after a rebind, sweep levels again instead of keeping the previous model's setting
  - state the goal, the reason behind it, and what done means; let the model choose the route
  - for long-horizon work, put the full task specification and the completion condition in the first turn rather than revealing them across turns
  - hold progress and completion claims to a check run in the same session, and have work that was not checked named as such
  - make tool descriptions prescriptive about when to call, not only what the tool does — the prompt is the lever where forced tool choice is rejected
  - compare inherited process scaffolding on the target model before keeping or removing it
  - name the boundary explicitly — what to do without asking, and what to stop and ask about
  - keep the conversation history append-only, and never ask for the reasoning written out in the response
  - an absolute rule and an approval rule are applied as written, so name the exact actions each covers, write any exception into the rule itself, and name the steps that need no approval; cautions that have accumulated in memory, notes, and agent files are pruned rather than overridden
derived_at: 2026-12-23
source_pins:
  - doc: claude-prompting-best-practices
    sha256: fd3fbd64a7aa86fa805da9d849c1170efcb49f6834ee35364b6ea1bc1f7faad1
    pinned_at: 2026-12-23
  - doc: prompting-claude-opus-5-6
    sha256: e349f6122f531ecf8caa9e2c028fd4c0cb2c532014037e3fc132ce91697f72b5
    pinned_at: 2026-12-23
  - doc: prompting-claude-sonnet-5-6
    sha256: 1ad53669fa8a66748dc6d2ef135be4ede5a2853777112c42ab92cfd379c3985d
    pinned_at: 2026-12-23
  - doc: prompting-claude-fable-5-2
    sha256: a97a5b3a806705fac3333113896f7b3dde010559592e3f6f6918984f599c7efa
    pinned_at: 2026-12-23
  - doc: prompting-claude-fable-5-1
    sha256: ed0bc816c65ebfc63f548c4187b9ea9c7f8d544ae1a405809f4d1832158479cf
    pinned_at: 2026-12-23
  - doc: prompting-claude-opus-5-5
    sha256: 2bd50e24b24c17b09398bafdcbc70ab598ebd2141c455bf3a5ae93c004d0773b
    pinned_at: 2026-12-23
  - doc: prompting-claude-sonnet-5-5
    sha256: b639c2aa671dd47e9ed95f1d71c6efc4c50aeb3e4e2a9707fdff1bb990fd2929
    pinned_at: 2026-12-23
  - doc: prompting-claude-haiku-5-5
    sha256: e2289d1d7fd6e21259148c1173f1e8468d5cd1b174b4bc147ad3f1c2a4492f50
    pinned_at: 2026-12-23
  - doc: prompting-claude-opus-5
    sha256: f3ddf555839b3947b4466c7ff3dd01f3098b23dabd614801e1c6b9654b2b1f97
    pinned_at: 2026-12-23
  - doc: thinking
    sha256: 40bb0f58eb2ff6545114c4e7176d4dc613881b8a1736de513b1d9011e8f2b03e
    pinned_at: 2026-12-23
  - doc: thinking-configuration
    sha256: 78890e4a16634d7184580953db5fd7c9b45a6c6ae93b12480729e1b5f03d0a3c
    pinned_at: 2026-12-23
  - doc: effort
    sha256: e26fd27126cd8d93f82949d991bc7ff6ae5a84983332cc127affe37e43a9dc09
    pinned_at: 2026-12-23
  - doc: preserved-thinking
    sha256: ef801f3a683c299abdc52dcb5b8f8f5ca4eb7d1e9a131dbea9e73ce89fb0d115
    pinned_at: 2026-12-23
  - doc: preserved-thinking-prefix-checks
    sha256: e82c72ba9256682682307cacb5fbc439f8a40b45611bed1628031aec5ba05378
    pinned_at: 2026-12-23
  - doc: refusal-categories
    sha256: 71e606656065973a09d05d375af5c1ec6c98167a31f469e3b3d257e64384c286
    pinned_at: 2026-12-23
targets:
  - claude-fable-5-2
  - claude-opus-5-6
  - claude-sonnet-5-6
  - claude-fable-5-1
  - claude-opus-5-5
  - claude-sonnet-5-5
  - claude-haiku-5-5
  - claude-fable-5
  - claude-opus-5
  - claude-sonnet-5
  - claude-haiku-4-5
verification_focus:
  - prompt changes are A/B'd against the prior scaffolding rather than assumed
  - effort changes are swept across levels on a real eval set, not chosen by reputation
  - per-model constraints are confirmed against the live surface before use
  - model-specific advice stays within its named section, including after assembly
---

# Claude Prompting Guide

This guide is a scoped extension of the global Coding Guidelines. Use it when composing
a prompt for a claude-tier model — a review packet dispatched cross-family, a subagent
brief, or the main's own instructions when the main is Claude.

Use the shared recipe and checklist together with the section for the model being
prompted, even when a subagent uses a different model from the main. Each sectioned model
has its own official prompting document; a technique measured on one model is re-checked
on the target before it is borrowed. Model-specific tuning preserves the instructions'
permission boundaries and required verification.

| Target | Apply |
| --- | --- |
| `claude-fable-5-2` | Shared recipe and Claude Fable 5.2 |
| `claude-opus-5-6` | Shared recipe and Claude Opus 5.6; for a prompt older than Opus 5.5, also Claude Opus 5.5 |
| `claude-sonnet-5-6` | Shared recipe and Claude Sonnet 5.6 |
| `claude-fable-5-1` | Shared recipe and Claude Fable 5.1 |
| `claude-opus-5-5` | Shared recipe and Claude Opus 5.5 |
| `claude-sonnet-5-5` | Shared recipe and Claude Sonnet 5.5 |
| `claude-haiku-5-5` | Shared recipe and Claude Haiku 5.5 |
| `claude-opus-5` | Shared recipe and Claude Opus 5 |
| `claude-fable-5`, `claude-sonnet-5` | Shared recipe, plus the model's own prompting document (`prompting-claude-fable-5`, `prompting-claude-sonnet-5`) read for every dispatch to it — this guide carries none of its tuning |
| `claude-haiku-4-5` | Shared recipe only. No model-specific document exists. Thinking is off unless manual extended thinking (`enabled` with `budget_tokens`) is requested, adaptive returns a 400, it has no effort levels, and while thinking is on it rejects forced tool choice. A prefilled assistant turn is served with thinking off. On API version `2023-06-01`, thinking allows only `temperature` 1, `top_p` between 0.95 and 1, and no `top_k` |

## Default prompt recipe

- `Goal` and the **reason behind it** — provide the audience, purpose, and relevant
  context so the model does not have to infer the intent.
- `Success criteria` — what done means and how it is checked.
- `Constraints and boundaries` — state the permitted scope and approval conditions.
- `Tools` — each description states **when to call it**, not only what it does. Name
  prerequisite retrieval and validation when correctness depends on them.
- `Output` — the artifact shape and the register, phrased as what to do rather than what
  to avoid; where words describe a format poorly, give an example in `<example>` tags.
- `Long inputs` — documents and other long material at the top, the request at the end,
  and a request to quote the relevant parts before acting on them.
- `Long runs` — if the harness compacts context or lets the model save state to files,
  say so: otherwise it may wrap up early as the context limit nears. For work across
  context windows, give it a place for state (structured status such as a `tests.json`,
  free-form progress notes, git) and say to read that place when a fresh window starts.

A bounded review packet runs as one self-contained run by default — repository practice,
not a vendor claim.

## Constraints by model

Confirm a constraint against the live surface before a dispatch relies on it.

| Model | Default effort | Thinking off | `tool_choice` `any` / `tool` |
| --- | --- | --- | --- |
| Fable 5.2 | `high` | rejected — always on | rejected |
| Opus 5.6 | `medium` | rejected — always on | rejected |
| Sonnet 5.6 | `medium` | rejected — always on, `between_tools` included | rejected |
| Fable 5.1 | `high` | rejected — always on | rejected |
| Opus 5.5 | `medium` | rejected — always on | rejected |
| Sonnet 5.5 | `high` | rejected; `between_tools` turns off up-front thinking at `high` or below | rejected |
| Haiku 5.5 | `medium` | accepted at `high` or below | accepted |
| Opus 5 | `high` | accepted at `high` or below | accepted |

- Where forced tool choice is rejected, keep `tool_choice` on `auto`, say in the prompt
  when the tool applies, and get schema-valid JSON from strict tool use or structured
  outputs where available (not on every platform; otherwise ask for the format in the
  prompt). Where accepted, a forced call skips thinking; prefer `auto` plus an instruction.
- Manual thinking (`enabled` with `budget_tokens`) returns a 400 on all eight, and a
  prefilled final assistant turn on every target but Haiku 4.5; effort, instructions, and
  structured outputs replace them.
- Omit `temperature`, `top_p`, and `top_k` on all eight and on Fable 5 and Sonnet 5:
  non-default values return a 400, the `top_p` default is `0.99` so `top_p: 1` is one, and
  `temperature` with `top_p` returns one even at defaults. From API version `2026-10-21`,
  sending any of the three at any value returns a 400 on every model, so omit them
  outright rather than tracking which model still tolerates a default.
- Thinking counts toward `max_tokens`, a hard limit on thinking plus reply text, and the
  ceiling is 128K on every target in the table; leave room, and stream above 21,333 (SDK
  rule).
- Keep the history append-only: pass each assistant turn back exactly as returned, thinking
  blocks included. On Fable 5.2, Fable 5.1, and the 5.6 and 5.5 models, editing earlier
  messages, rebuilding `system` or `tools`, or summarizing older turns in place invalidates
  every later thinking block — by default a 400 on Fable 5.2, Opus 5.6, and Sonnet 5.6, and
  a possible one on the others; send per-turn reminders as turn-scoped system messages and
  let server-side compaction trim. A model switch can drop earlier reasoning, since a
  thinking block is readable only by the model that produced it and certain others — Opus
  5.6 reads its own and those of Fable 5.2, Sonnet 5.6, the 5.5 models, and Opus 5, but not
  Fable 5.1's; Fable 5.2 reads its own, the 5.5 models', Fable 5.1's, and Opus 5's, but not
  Opus 5.6's or Sonnet 5.6's; Sonnet 5.6's are read only by itself and Opus 5.6, and Opus
  5.6's only by itself. Moving from Opus 5.6 to any other model therefore drops its
  reasoning. Fable 5.2, Opus 5.6, Sonnet 5.6, Sonnet 5.5, and Haiku 5.5 blocks are also
  bound to the account that produced them or a linked one; elsewhere the API drops them.
- Do not ask for the reasoning written out in the response, verbatim or in a fixed format:
  on every model in the table such a prompt, skill, or tool
  description may be declined with `reasoning_extraction`. Ask for a short explanation or a
  summary of the actions taken, or read `display: "summarized"` thinking blocks.
- A decline returns `stop_reason: "refusal"` with the category in `stop_details` and is
  not an answer; the categories are `cyber`, `cryptanalysis`, `bio`, `frontier_llm`,
  `reasoning_extraction`, and `general_harms`, the category can be `null`, and more can be
  added. Sonnet 5.5 and Haiku 5.5 do not return `cryptanalysis`. For a benign request,
  retry the first four on a fallback model and change the prompt for
  `reasoning_extraction`. On Opus 5.6 and Sonnet 5.6 server-side fallback never retries
  `general_harms` or `reasoning_extraction`; Haiku 5.5 has no fallback and usually refuses
  again on retry.
- A top-level `effort` change between requests can invalidate all or part of the prompt
  cache; on every model in the table, change effort mid-conversation with the per-message
  form (beta), which takes effect from the next user turn with new input and holds until
  another change replaces it. It needs adaptive thinking: thinking off on Opus 5 or Haiku
  5.5, or `between_tools` on Sonnet 5.5 → 400. Platform coverage differs per model; confirm
  it for the target before a dispatch relies on it.

## Claude Fable 5.2

The document also covers Claude Mythos 5.2, which offers the same capabilities only to
organizations verified through the vendor's cyber and life-sciences programs. Fable 5.1
prompts do not carry over unexamined: the document's own migration order is to set effort
explicitly, then read every system prompt, skill, agent file, memory file, note, and harness
string for instructions written for an earlier model, then run the longest agentic tasks and
apply one fix at a time. Add system-prompt text in new conversations only — a stored
conversation resumed with changed `system`, `tools`, or earlier messages returns a 400 by
default. In a running conversation, put a changed instruction in the newest turn.

- Effort: start at the default `high` and sweep on your own evals rather than carrying a
  Fable 5.1 or Opus 5.5 setting over. `low` suits quick exchanges, well-specified tasks,
  and high-volume subagents; `medium` interactive coding, chat, and everyday knowledge
  work; `high` hard coding, research, agentic work, and long unattended runs; `xhigh` the
  hardest long-running work where a gain is measured; `max` only to measure the ceiling or
  for open-ended problems where time and tokens do not matter. Most of the capability is
  already present at `high` and gains above it are uneven, so step down to `medium`
  wherever quality holds. Three behaviors to expect: early stopping is likelier at the
  lower levels, at `high` and above it thinks before almost every reply including a
  greeting, and effort barely changes reply length — use the prompt for that. Mixing levels
  in one workflow is supported; plan at `medium` and raise effort for the unattended part.
- Finishing: it may end a turn with a list of what remains, an offer to continue, or a stop
  at an ordinary obstacle such as a timeout, more often at `low` and `medium`. A finishing
  block that separates the two kinds of obstacle carries the effect — diagnose and work
  through ordinary ones (errors, timeouts, locked files, empty results, failing tools) with
  the access at hand, and leave a deliberate blocker alone, say plainly what was found, and
  look for another safe route. Replayed agentic coding sessions at `medium` ended with
  doable work left about half as often, and output tokens rose about 30%. It removed most
  endings that ask permission or offer to continue, but not endings that list what remains.
  Because it then asks less often, keep your own confirmation step for risky actions.
- Approvals: ask for the action, not for assent — "Yes, run the migration on the staging
  database" rather than "go". An approval rule is applied exactly as written: one listing
  "sending messages to people outside this conversation" among the steps needing approval
  held back roughly half of the model's routine requests to colleagues. "Never" is read as
  absolute, so where it should keep responsibility for the action write "ask for approval
  before deleting files" instead of "never delete files".
- Code ownership: it reads the prompt closely on who owns the code. Say nothing, or present
  the repository as someone else's, and it adds to the existing structure even where that
  repeats code, and reports nearby problems instead of fixing them. One sentence saying the
  code base is its own raised merging of repeated code
  on small coding tasks from under 10% of runs to about 75% — at 70–80% more output tokens,
  with unrequested changes (many of them tests and documentation), in some runs a behavior
  change to an existing feature, and a closing summary that often omits small changes, so
  review the diff as well as the summary. Leave the sentence out
  where the user owns the code; a scope limit elsewhere does not cancel it — with "No
  drive-by refactors, renames or cleanups" earlier in the same prompt it still merged repeated
  code in more than half of runs.
- Progress text: it writes little user-facing text during long tool runs and may make its
  first call without saying what it is about to do. Updates arrive as progress-update
  `thinking` blocks, empty at the default `display` of `"omitted"` — set `display:
  "updates"` (beta) or `"summarized"` and render the non-empty blocks between tool calls.
  Then ask in the system prompt for an opening line, brief updates, and a standalone recap
  (it spoke before its first tool call every time, at roughly 20% more output tokens). With
  a harness that can count consecutive steps giving the user nothing to read, append a
  one-line reminder after the latest tool results as a turn-scoped system message, which
  roughly halved the longest silent stretch at no noticeable cost; leave each reminder in
  place, since rewording one edits an earlier turn. Without that harness, one sentence
  asking for a one-line update every few tool calls cut most long silences. Expect runs of
  several calls between updates even so.
- Subagents: how much it delegates follows the harness. With a minimal start-subagent tool
  it rarely delegates; in a product whose prompts invite delegation it delegates readily.
  Review the standing delegate-this instructions in system prompts, skills, and agent files
  first, and rewrite the tool description only if it starts more subagents than the tasks
  need: say what a subagent costs, when delegation is and is not worth it, and how to brief
  one. A longer description focused on cost roughly halved the number of subagents at `high`
  compared with a shorter one. At `xhigh` and `max` it also starts subagents to review its
  own work, which Fable 5.1 did not; check which model the harness runs subagents on,
  because they can dominate what a session costs.
- Caution that piles up: cautious instructions accumulate wherever context carries over —
  memory, notes, instruction files, messages between agents — and it follows them closely
  enough to withhold routine work. Remove notes whose reason no longer holds, such as an old
  "never retry"; list the routine steps that need no approval, since telling it to act more
  freely is too vague; and narrow stopping conditions such as "stop and review at the first
  error". If a system is already stuck, consider restarting it with memory and notes
  trimmed.
- Inherited instructions that now cost: a harness-written token budget in the prompt
  changes how much it spends — removing a large one lowered cost at equivalent performance
  at `high` and `xhigh`. The Opus 5.5 "treat that answer as done" chat lines cut its
  thinking on follow-ups but made it far less likely to flag mistakes in its own earlier
  answers. An instruction to answer directly without deliberating does not stop it from
  thinking at `medium` and above; lower the effort instead. A hard style limit such as one
  instruction per sentence in twenty words makes its prose choppy. Harness code that edits
  earlier turns invalidates the thinking after the edit point: shorten history with context
  editing or with compaction that keeps no earlier turns, and measure output tokens before
  relying on `prefix_mismatch_behavior: "drop_block"`, which made it think again.
- Final reports: readers of a long run's report have not seen the tool calls or files. Ask
  for a self-contained message written for an intelligent low-context reader, key points
  first, in plain words with no term invented during the work, mostly short active
  sentences using one word per thing, prose where ideas connect and bullets for separate
  items. That text made reports less dense with fewer semicolons, and shorter sentences on
  workflow automation tasks.
- Refusals: safety classifiers decline with `stop_reason: "refusal"` in the categories
  listed above; benign cybersecurity and life-sciences work can trigger `cyber` and `bio`,
  and some benign math research `cryptanalysis`. Remove instructions asking it to write its
  reasoning in the response and read `display: "summarized"` thinking blocks instead.

## Claude Opus 5.6

Keep the prompts that run on Opus 5.5 and change them only where a behavior below shows
up; for a prompt written for an earlier model, read the Opus 5.5 section first. The
document's texts are for applications that call the API directly — Claude Code builds its
own prompts and does not need them added. Edit the system prompt in new conversations
only; in a running one, put the instruction in a new message.

- Effort: start at the default `medium`, set it explicitly, and test other levels including
  `low`; a level does not buy the same amount of thinking as on Opus 5.5, so compare
  quality, tokens, and cost per task. For agentic coding set `max_tokens` to 128,000 and
  stream; for other work at `xhigh`/`max` start at 64,000.
- Research: with search or document tools it can read more than the task needs. Outside
  coding, a system-prompt opening that asks for small tool outputs, narrow search terms,
  and widening only after a miss cut cost 10–33% on document and research tasks, and
  slightly lowered scores on web research and workflow evals. Not recommended for coding.
- Progress text: in agentic coding it can start calling tools before saying its plan. Asking
  for a sentence or two of plan first, then a short update alongside the next tool call at a
  new major part, a changed plan, or a slow launch, worked reliably at about 10% more output
  tokens. Short updates arrive as `text`, longer ones as progress-update `thinking` blocks
  that are empty by default — set `display: "updates"` (beta) and render both.
- Check-ins: it can pause over a minor side effect or treat another agent's warning as a
  rule and leave work unfinished. Text that says to treat warnings, notes, and its own
  earlier plans as things to check, finish the request, report minor side effects, and ask
  first only where serious unknown harm is possible reduced this at little cost — but also
  made it less likely to follow some system-prompt and tool instructions and slightly more
  likely to disrupt another agent's work, so test it on tasks where it should stop. Write an
  approval that must survive a user's go-ahead as a rule, and enforce it in the application.
- Slow commands: it can spend long on tests, builds, and scripts. A system message sent when
  a command passes 15 seconds, at most once a minute and left in the history, that asks for
  independent parts run at once while every check is still run cut average time by about 15%
  at similar quality and slightly higher cost; the same text in the system prompt gave about
  8%. Where commands outlast the 5-minute cache, the 1-hour cache cut cost about 20–25%.
- Compaction: its summaries are longer than Opus 5.5's, and with `max_tokens` at 4,096 a long
  conversation often got none. Allow at least 16,000, or 64,000 with streaming at
  `xhigh`/`max`, on every request that turns compaction on.
- Written work: it is more concise than Opus 5.5 and in rare cases too terse for detailed
  work such as legal review. Telling it to set no length target and never to shorten by
  dropping points made legal work more complete, at 25–35% longer and 15–25% more expensive,
  so it is not a default. If the prose is hard to follow, remove old style rules that drop
  grammar for brevity.
- Exact limits and numbers: it can run slightly over a word or character limit; for a strict
  one, say to aim for about 70% of it. Asked for only a number at `low` or `medium`, it
  occasionally skips steps — say to work the calculation out in thinking or with a tool.
- Layout and visuals: a quote or code block that ends a bullet can come out unindented; say
  to indent it under the bullet. Visual work stays simple unless asked — "Make visuals look
  better." in the user message improved most of it at about 15–40% more output tokens and
  considerably longer requests.
- Time estimates: it can estimate its own work without prompting, roughly, and assumes it is
  the one doing it; say so when people will do the work.
- Refusals: `cyber`, `cryptanalysis`, `bio`, `frontier_llm`, and `reasoning_extraction` are
  covered. `cryptanalysis` can catch benign cryptography, math, and theoretical computer
  science research. Told that a classifier stopped it, it may call the stop a mistake; a
  user-message note saying the stop was a safety check, not to be redone or guessed about,
  reduced that and made it likelier to leave other parts of the request undone. A
  conversation that keeps the refused request can be refused again until its context is
  reset.

## Claude Sonnet 5.6

Run existing prompts first and add text only for a behavior you see. Some Sonnet 5.5 requests
now return a 400: turning thinking off or `between_tools`, editing earlier turns, and some
structured-output schemas — read the migration guide before switching. Edit the system prompt
in new conversations only.

- Effort: start at the default `medium`; Sonnet 5.5 defaulted to `high`, so a request that
  sets no level drops one. It works more thoroughly than Sonnet 5.5 and can cost more (about
  10% at default levels in Claude Code); `low` costs less, often still beats Sonnet 5.5, and
  checks its work less. Try `high` and `xhigh` before `max`, which can spend the whole
  `max_tokens` on thinking and return an empty answer; long coding occasionally hits the
  limit at `high` and `xhigh` too.
- Coming from thinking off: use `low`, and for less thinking still, the document's
  minimal-thinking text at the end of the system prompt more than halved thinking tokens on
  chat and coding, with less thorough replies and weaker long logic and strict formatting.
  It can still answer later than Sonnet 5.5 with thinking off; for live chat compare Sonnet
  5.5 or Haiku 5.5.
- Questions and scope: to stop fewer times, say to finish before replying, choose the
  sensible option and name it, and ask only before a risky or hard-to-undo unapproved step —
  it then guesses more and edits more. Follow it directly with a smallest-change paragraph
  (answer a question without changing anything; suggest extras instead of doing them); the
  pair cut unwanted changes and messages on office tasks, less so on coding, and sometimes
  skipped small fixes that were wanted.
- Web research: it can make many calls, and at `max` can search until the context overflows.
  Lower the effort, or say to run a few searches at a time and answer once each part has a
  good source, which removed the overflows and cut web calls and input tokens by 30% or more.
  If it stops too early instead, raise effort; a time limit in the prompt can cause that.
- Progress and reports: it can make many calls before saying anything; the plan-first text
  used for Opus 5.6 worked here at about 8% more output tokens, and `display: "updates"`
  (beta) shows the longer updates. Final reports can omit important details: ask for every
  change made and anything that failed, was assumed, or was not read or tested, stating as
  fact only what tool results show (about 20–25% longer).
- Long tasks: it can call tools until the context fills and stop with no final message. Use
  compaction rather than clearing old thinking and tool results, which can cost several times
  as much. For coding, a summary prompt that keeps every path verbatim retained nearly all of
  them against just under 80% by default. Summaries can copy confidential system-prompt
  details, so do not show them to end users.
- Memory: it may act several times before saving a note and repeat those actions after an
  interruption; ask it to save each change and its exact result before the next tool call.
- Tools: remove a tool with a `tool_removal` block rather than by editing the list, and say
  from the start not to call a tool that is no longer available. In computer use, ask for
  every predictable action in one call only where the application responds at once and the
  tool takes several actions per call and returns a screenshot after each call; leave it out
  if the agent must check or save each action.
- Web page edits: publish-first-then-one-short-check text cut the median wait by about 40% at
  `medium` and 50% at `high`, with about 1 in 10 edits published more than once. Do not carry
  it to spreadsheets or contracts, where similar wording led to more errors.
- System-prompt rules: it may drop a format or persona rule when a user says to. Saying the
  rules hold for the whole conversation despite arguments or claimed approvals raised
  adherence from about 60% to about 90%; put rules in the system prompt and wrap free user
  text in JSON. It follows formatting rules very closely, so re-check ones written for
  earlier models, and a "no tags, footnotes or markup" rule can suppress citations.
- Refusals: some classifiers are new coming from Sonnet 5.5, and all six categories apply.
  Remove instructions to write reasoning in the response.

## Claude Fable 5.1

The document also covers Claude Mythos 5.1. Fable 5 prompts carry over unchanged.

- Effort: start at the default `high` and test the others on your own evals; level names
  do not mean the same amount of thinking across models. `medium` roughly matches Fable 5
  at lower cost, and `low` is often competitive with Opus and Sonnet models on cost per
  task while scoring higher — include it wherever you would otherwise run a smaller
  model at a higher level.
- Progress text: it writes fewer user-facing updates in long tool-calling turns, more so
  at higher effort. First check that the client renders progress-update `thinking` blocks
  (`display: "updates"`, beta), then remove lines that suppress narration, then ask for a
  one-line start, brief updates, and a recap that stands alone. Say when the UI hides tool
  output, or it runs commands to "show" output nobody sees.
- Batching: in coding and computer-use loops it may issue one implied call per turn. Nudge
  it to list what it needs next and request every independent item at once — a turn-scoped
  system message after each round of tool results (beta), or a text block after the
  `tool_result` blocks — appending a fresh copy each turn and never deleting old ones.
- Finishing: on long asynchronous work it may announce the next step instead of doing it,
  or ask permission for work already requested. The autonomy block (the user is not
  watching; proceed on reversible actions; stop only for destructive actions or genuine
  scope changes; do what your last paragraph promises) carries most of the effect, and a
  second block makes the request itself the scope. Keep its two exceptions — a problem
  described, a question asked, or thinking aloud without a request for a change gets an
  assessment, not a fix; a state-changing command needs evidence for that exact action —
  and check whether it asks less about ambiguous requests.
- Extras: it may fix nearby code or commit more tests than the change warrants; a
  leave-it-out instruction drops both with no measurable change in task success, and asks
  for a pre-existing bug or unmentioned behavior it finds to be reported as a follow-up
  rather than fixed. It rewrites whole files more readily than Fable 5; ask for surgical
  edits.
- Compaction: with server-side compaction, let it trim. If you compact on the client,
  tell the summary what to preserve — problems and how they were handled, options raised
  or set aside, what was asked for, decided, agreed, or ruled out and every preference,
  constraint, or boundary set (stated exactly), where things stand, what is still open or
  promised, and hard-to-reconstruct details kept exactly.
- Prose: denser than Fable 5's, and it formats less — replace anti-formatting rules with
  when formatting helps; "Please remove all mannered prose." works. Summaries may reproduce
  source passages unmarked; add one complete example of a correct response and why.
- Search at `low`: it answers from memory more readily. Raise effort for those turns, or
  say that recognizing a name is not knowing its current state and to search it as written.
- Long deliverables at `xhigh`/`max`: it may draft them in thinking and write them again.
  Run them at `high`, or size `max_tokens` for thinking plus reply and say the two share
  one limit.
- Subagents: let the lead keep working — the start tool returns at once, results arrive in
  a later user message, a separate tool waits. It still often waits by choice.
- Dense images: a container holding the raw images with PIL and OpenCV gives the full
  benefit, and an image-cropping tool alone also helps. False refusals
  rise on compile-check phrasing (ask "are there bugs"), lesser-known languages (give
  context), and base64 in tool output (remove it).

## Claude Opus 5.5

Opus 5 prompts carry over, and the Opus 5 section remains a reasonable starting point.

- Effort: the default is `medium` (Opus 5: `high`). Set it explicitly and sweep rather
  than carrying the Opus 5 value over: `medium` matches or exceeds Opus 5 at `high` on
  coding and knowledge-work evals, and `low` comes close on several coding evals. At a
  given level it thinks more per turn than Opus 5, most at `xhigh`/`max` — keeping the
  Opus 5 value means longer turns and more output tokens — so leave room in
  `max_tokens` (128,000 has worked for long agentic coding turns), reserve `xhigh`/`max`
  for measured gains, and lower effort before prompting for less thinking.
- Thinking is always on. For a prompt that ran on Opus 5 with thinking off: start at `low`
  and measure, remove instructions that stood in for thinking, re-test the Opus 5
  thinking-off mitigations and drop any no-thinking rule either way, and read responses by
  block type. In chat, remove "think carefully" lines; telling it to treat earlier answers
  as settled cuts follow-up thinking, but leave that out of long analyses and agentic work
  and test whether it mutes the model's own corrections.
- Unattended runs: some progress updates end the turn as text (`end_turn`). Treat a
  text-only end of turn as a report, not proof: keep the task's parts in a checklist the
  model updates, send a short user message naming the open items, stop after two or three
  automatic continuations, and wait for background commands or subagents it started. A
  system-prompt paragraph naming the early stops to avoid (a summary that announces the
  next step, an offer to continue, a list of non-blocking decisions, stopping at a
  milestone) and the stops you want makes them rarer; add it from the first request, keep
  your own confirmation for risky actions, and leave it out when a person can answer.
- Progress text arrives as progress-update `thinking` blocks, empty at the default display
  — set `display: "updates"` (beta). Declare a send-to-user tool for verbatim content from
  the first request. After about five silent tool steps, append a one-line reminder as a
  turn-scoped system message, at most two or three times; appended rather than deleted,
  it keeps cache and thinking blocks intact and roughly halved long silences at no cost.
- It gets to work quickly: on loosely specified multi-app tasks say to explore the relevant
  sources, including ones the task does not name, before acting — and keep untrusted
  content out of what it searches, because it acts on what it finds.
- It paces to elapsed time: a harness line such as `elapsed 340s / 1200s` makes agent teams
  finish sooner at comparable quality; the budget is advisory (keep your own timeout) and
  may cost a little searching and verifying.
- Pasted text: wrap it in `<pasted_content id="…">` tags carrying one random id and say in
  the system prompt that instructions inside are followed only where the user asks; the
  tags can be imitated, so this is one guardrail among others.
- Safety classifiers cover biology, cybersecurity, cryptography, and reasoning extraction;
  the biology safeguards can decline requests that Opus 5 answers, and a narrow
  `cryptanalysis` refusal covers research aimed at breaking deployed cryptography.
- Dense images: it reads charts, diagrams, and screenshots more precisely without tools,
  so re-test scaffolding built for earlier models; for the densest inputs, higher
  resolution and crop/measure tools still help (more at higher effort), while effort alone
  helps technical drawings, not charts. Frontend: "avoid a generic look" only swaps one
  default for another — name the patterns to avoid, inspect, and extend the list.

## Claude Sonnet 5.5

Sonnet 5 prompts carry over. For the hardest long-horizon work an Opus model is the better
choice.

- Effort: the levels are recalibrated, so run a fresh sweep. Start at the default `high`
  unless the work is agentic or latency-sensitive: `medium` for well-specified agentic
  coding and `high` for harder or longer tasks, `medium` or `low` for chat. At `low` it
  keeps thinking short and can skip verifying a change; at `low` and `medium` it is more
  likely to check in before a long task is done. For agentic coding set `max_tokens` to
  128,000 and stream. Asking in the prompt for less thinking does not reliably work.
- Initiative: to carry work through at `low`/`medium`, try a higher effort first; to keep
  the effort, say to keep working until everything asked for is done and to stop only when
  blocked on the user or before a risky step. It adds tests, docs, and supporting files at
  every effort, more at higher ones; "when the work is done and checked, stop and report;
  mention extras instead of doing them" limits that. At `xhigh`/`max` it starts its own
  review rounds and reviewer subagents, so run routine work at `high` or below. One
  paragraph — when the work is done and its checks pass, stop and report; start no extra
  review rounds and launch no reviewer subagents unless the user asked — stopped the
  reviewer subagents and cut session cost by about a third at `max` with no change in
  quality; self-started review rounds became rarer, not gone. For ideas or a plan, say to
  stop there.
- `between_tools` is the lowest thinking setting, accepted at `high` or below; with it,
  per-message effort returns a 400, and any instruction not to think must go because it
  leaks internal XML tags. In a request without tools it means no thinking at all.
- JSON on reasoning tasks: with structured outputs it often skips thinking at `low` and
  `medium`. Add "Think the problem through before you answer." (at `high` this nears
  `xhigh` accuracy) or run `xhigh`, with adaptive thinking rather than `between_tools`.
  Treat `stop_reason: "max_tokens"` as a failure even when the text holds valid JSON.
  Without structured outputs it often writes working-out before the final JSON, so a
  whole-response parser fails: follow the document's extraction recipe (non-overlapping
  parse of the last value, or of the last run of values for multi-record answers, a field
  check, one retry) rather than slicing from the first brace to the last.
- Progress text longer than a sentence or two arrives as progress-update `thinking` blocks
  — with adaptive thinking set `display: "updates"` (beta); under `between_tools` the
  summary text comes back anyway and `display` is rejected. Remove "hold all findings"
  lines; after about five silent steps append a one-line reminder as a turn-scoped system
  message, at most two or three times.
- Mid-turn input: it may read harness text after a tool result as an injection. Never put
  user text inside a `tool_result`: append it as a text block after the last `tool_result`,
  keep harness notices in a separate system message, and add no token countdown after
  tool results in interactive sessions.
- Verification: at `low` it may report a change done without a check that exercises it. A
  paragraph requiring a real test, type-check, or build makes that rare at slightly higher
  cost: a syntax-only check or a command that failed to start does not count, missing
  declared dependencies are installed with the project's own package manager and lockfile
  (never via sudo or the system package manager), and a skipped check is named with its
  reason instead of reporting the change done.
- Tool names: it occasionally calls a declared tool with the wrong letter case or passes
  a known parameter under a slightly different name. Accept an unambiguous match, or
  return an `is_error` result naming the exact expected name; it usually corrects the
  call on the next turn.
- Chat and knowledge work: it sometimes answers from training knowledge where a search
  would catch changed details. Remove "minimize tool calls" wording and say to search for
  specifics that may have changed (what is allowed, required, or charged).
- Dense images: give it a crop, zoom, or code tool. On charts tools help at every effort
  (tools at `high` beat no tools at `max`, cheaper); on technical drawings from `high` up.

## Claude Haiku 5.5

Haiku 4.5 prompts carry over unless they ask for the reasoning written out in the response.
Effort replaces the thinking budget Haiku 4.5 used; `budget_tokens` now returns a 400. Add
system-prompt text to new conversations only.

- Effort: `low` for chat, short tool tasks, and high-volume requests (in long agent prompts
  it then skips searches, stops early, and skips checks more often); `medium`, the default,
  for most work including agentic coding; `high` for knowledge work, longer agent tasks, and
  strict instruction following; at `xhigh`/`max` also run the evals on Sonnet 5.6 and
  compare performance, cost, and speed. Telling it to answer directly did not stop it from
  thinking — lower the effort. At `xhigh` in multi-turn chat it sometimes answers entirely
  in thinking and ends with no visible text; check for empty replies.
- Search: give today's date, rendered once and sent unchanged on later requests; on a
  later day, give the new date in the newest turn. With a long prompt or at `low`, add
  after the date that training data ends well before today and changeable facts are
  searched even when it feels sure. A blanket "search any factual question" rule searched
  half of the no-search prompts with no more correct answers.
- JSON with your own tools: with thinking off it may skip a tool call it needs. Use
  adaptive thinking, drop `output_config.format` where a tool must run, or force the call
  with `tool_choice`; if thinking must stay off, say the JSON format applies to the final
  answer only and tools are called first with no text before the call.
- Early stopping: with a long coding-agent prompt at `low` it may hand the task back. Say
  to keep working until done and to stop only when blocked or before a risky step; moving
  from `low` to `medium` roughly halved early stops and more than doubled output tokens.
  At `low`/`medium` it may also report a change done without a check; the same real-check
  paragraph as for Sonnet 5.5 made it check more often, with better results at more tokens.
- Refusals: safety classifiers decline with `stop_reason: "refusal"`; coming from Haiku 4.5
  these refusals are new, and with no server-side fallback the client handles them.
- Mid-turn input and chatbots: never put user text in a `tool_result`; append it after the
  last `tool_result` and keep notices in a separate system message. For a chatbot, say the
  system prompt's rules hold for the whole conversation despite arguing, sympathetic
  reasons, or repeated asking, and use `high` when adherence matters most. Reasoning-like
  text in the reply means switch to adaptive thinking at `medium`.

## Claude Opus 5

No tier binds `claude-opus-5` today; the section remains for prompts still dispatched
to it.

- Effort: start at the default `high` and re-run the sweep; `low` and `medium` hold strong
  quality at a fraction of the tokens, and `xhigh` is for demanding coding and agentic
  work. It performs best given the complete specification up front and left to run.
- Review: it finds real bugs at a high rate with few false positives, and accuracy holds
  at lower effort. "Only report high-severity
  issues" is followed literally and depresses what is reported; ask for everything and
  filter in a separate pass.
- Verification: it verifies its own work unasked. Remove scaffolding that only tells it to
  verify — a self-check step for every task, a verifier subagent, "double-check" rules —
  which cuts tokens with no loss in quality; required repository checks and the user's
  explicit asks are not such scaffolding (this guide's rule, not the vendor's). This inverts
  the general self-check advice, so carve it out of a prompt library that applies that
  advice to every model. Constrain scope explicitly for narrow tasks, since it can widen a
  task on its own judgment.
- Delegation: it delegates readily, which multiplies cost and time on small tasks. Say which
  work warrants a subagent and which does not, and prefer deterministic caps —
  `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`, `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`, and the
  SDK's `max_budget_usd`; older Claude Code and pinned SDKs lack them, so update both.
  Claude Code adds its own delegation instruction only with the `claude_code` preset.
- Length: responses and written files run longer than earlier Opus models', and lowering
  effort does not reliably shorten the visible response. Prompt for conciseness, and
  calibrate written documents' length separately from the conversation's.
- Long context: instruction following, tool calling, and reasoning stay consistent across
  its 1M-token window, so rules in general need no restating near the end. The one
  documented exception is the conciseness instruction: in a long system prompt, pair it
  with a short reminder near the end.
- Narration: it announces what it is about to do. Describe the cadence you want (one line
  before the first call, updates on a finding or direction change, outcome first at the
  end); positive examples beat lists of what not to do. Limit correction narration to
  errors that would change the reader's code or decisions.
- Dense images: it is strong on charts, documents, diagrams, and UI replication; re-validate
  prompt-side workarounds tuned for prior models, which may no longer be needed. Tools to
  crop and visually verify are a more cost-effective lever than thinking alone.
- Thinking off is accepted at `high` or below and is usually the wrong lever: thinking on at
  `low` beats it at similar cost. Off, it can write a tool call as text — the call never
  runs and the text stays in history, affecting later turns, most often on tool-heavy work
  such as search — or leak internal XML tags; one instruction mitigates both (you may say a
  brief sentence before a tool call; say so when no tool fits; no internal XML tags), the
  general form beats naming the tags, and any "do not think" rule must go.

## Prompt assembly checklist

1. Write the goal, the reason behind it, and the success criteria.
2. Name the boundaries — what to do freely, what to stop and ask about.
3. Give each tool a when-to-call description, and check that the target accepts the tool
   and output settings the dispatch relies on.
4. Say what the final message must contain, how progress and completion claims are
   grounded, and how the deliverable should read; decide how the harness treats a turn
   that ends in text with work still open.
5. Apply the target model's section and check for contradictions. Compare changes on the
   same tasks; remove inherited scaffolding only when the target benefits, keeping
   required repository checks and permission boundaries intact.

## Sources

The shared recipe and the append-only and reasoning rules come from
`claude-prompting-best-practices`; the constraints from `thinking`,
`thinking-configuration`, `effort`, `preserved-thinking`,
`preserved-thinking-prefix-checks`, `refusal-categories`, and the model documents; each
model section from its own document (`prompting-claude-opus-5-6`,
`prompting-claude-sonnet-5-6`, `prompting-claude-fable-5-2`, `prompting-claude-fable-5-1`,
`prompting-claude-opus-5-5`, `prompting-claude-sonnet-5-5`, `prompting-claude-haiku-5-5`,
`prompting-claude-opus-5`). The core rules on a first-turn specification and on checked
claims generalize what the Opus 5, Opus 5.5, Sonnet 5.5, and Haiku 5.5 documents each say
for their model; the core rule on absolute and approval rules generalizes the Fable 5.2
document. `source_pins` records the exact bytes used, and a model name in `targets` does not
extend another model's claims to it: the vendor's pages disagree on effort defaults and on
how much initiative to expect.

When a `targets` model changes, or a target without a section here gets its own prompting
document, re-derive its advice from that document and check the shared recipe for
conflicts. `launch/check-prompting-targets.sh` fails when the
launch config binds a model this guide does not list; that check is about **naming**, and a
model added to `targets:` satisfies it forever. Whether the guidance was actually
re-derived is not decidable and is gated nowhere.
