---
guide_id: review-request
language: en
status: active
use_when:
  - writing a review request, packet, or reviewer role for any model
  - choosing which reviewers to send and what each one works on
  - reading what reviewers returned, including an empty result
core_rules:
  - frame the review by the decision it serves, the target at a named revision and stage, and the sources both sides are derived from
  - a finding gives the condition, what must hold and what the target does, with grounds for both sides
  - one reviewer covers the comparisons the material states; each further reviewer derives one side it leaves unstated
  - every reviewer gets the same shared statement and its own assignment alone, once, in a fresh context
  - re-check both sides of each finding yourself before it counts
verification_focus:
  - each return says what was compared, and an empty one says it for both sides
  - what each reviewer examined matches what you meant it to examine
  - each finding that stands was checked on both sides by someone other than its originator
  - the report gives the findings that stand, each named concern, what was covered and what stays uncertain
---

# Review Request Guide

Use this guide when you ask for a review and when you read what came back.

## The principle

A review helps someone decide whether the target can be relied on for its next use. It produces
checkable discrepancies and an account of what was examined and what stays uncertain.

A finding is a discrepancy between something that must hold and what the target actually does
under the same conditions, with grounds for both sides. A reviewer finds one when its work makes
it derive both sides and compare them. Comparisons the material already spells out, any reader
makes, so they need covering once. New findings come from deriving a side the material leaves
unstated: an obligation nobody wrote down, or a consequence nobody traced. Reviewers given the
same cues see the same things and miss the same things, so several reviewers are worth sending
when each derives a side from cues the others lack.

Reviewers err in what they find and in how they judge it, so a finding counts once someone who
did not produce it has checked both sides. A review costs reading and checking, so a reviewer is
worth sending when what its work could uncover outweighs that cost.

Every rule below follows from these. Where a case falls outside the rules, reason from them.

## Frame the review

Every reviewer receives the same shared statement. It gives:

- **The decision** the review serves and the next use of the target: who relies on it, and under
  what conditions.
- **The target** at a named revision (a commit or a content hash) and its stage, with what is due
  at that stage: in a design before implementation, the implementation is still to come.
- **The sources** as paths to the originals: the defect criterion the review runs under, the
  declared purpose quoted, and what the target relies on and what relies on it (the code that
  reads a field, the parent document, the log that shows the behaviour).
- **The return** to send back (next section).

The defect criterion is chosen in
`${CLAUDE_CONFIG_DIR:-$HOME/.claude}/guides/review-defect-criteria.md`. Severity, and when and
how often to review, are in `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/guides/coding-staged-workflow.md`.

A comparison whose source lies outside what a reviewer can read is uncovered: widen the sources,
or record it as uncovered.

## Ask for the return

Ask each reviewer for:

- what it compared;
- each discrepancy: the condition, what must hold, what the target does, and the grounds for both
  sides, retraceable to the sources;
- the outside facts a conclusion depends on;
- anything it met outside its assignment;
- what stays uncertain.

A finding claims what its grounds show, over the surface they cover; a cause or a fix is a
further claim with grounds of its own. For something missing, the two sides are why it is due at
this stage and what shows its absence in the material read. Something set against one side only
(unverified, uncovered) is an uncertainty. An empty return says what was compared on both sides.
Reviewers explore freely and report what could change the decision, since each reported
discrepancy costs a re-check.

Where the route has a schema or a validator, it requires each part.

## Choose the reviewers

One reviewer covers the comparisons the material states.

For the sides it leaves unstated, start from the next use. Work backward from each party that
relies on the target (a caller, an implementer, an operator, the declared purpose, recovery after
a failure, the tests that must catch it) to what must hold for it. Work forward from what the
target does (the path a request takes, a concrete case at an edge, its effect on what already
exists) to what follows. Scan the quality axes (consistency, connections, dependencies, meaning,
real use, change, what is missing, what is superfluous, purpose) privately to spot a comparison
nobody makes.

A perspective is a task that makes one reviewer derive an unstated side and compare it with the
target. Write three things: the starting point (the original source the side is derived from),
the work (something built that shows the derivation: the calls a user would make with their
outcomes, a step-by-step trace, a table from failures to the tests that expose them), and the
comparison to make. Leave the result for the reviewer to derive. A persona names whose goals,
knowledge and constraints the reviewer takes on; use one when that changes what the reviewer
derives.

Keep a candidate when you can answer "what could this work uncover even if every other reviewer
did its job?" and the answer could change the decision. Merge candidates that derive the same
side. The count is yours to judge: each further reviewer costs a read of the target and your
re-check of its return.

Give each concern the requester named an explicit check: put its facts in the shared statement
and route the question to the reviewer whose work answers it.

Which kind of reviewer to route to is in
`${CLAUDE_CONFIG_DIR:-$HOME/.claude}/guides/verification-discipline.md`.

## Send each packet

Each packet is the shared statement followed by that reviewer's assignment alone, with the source
its side is derived from. Planning, hypotheses, summaries and other reviewers' work stay in the
main session. Check that each packet lets its reviewer reach an account that differs from yours.

Start each reviewer once, in a fresh context, from its packet alone. The same packet on unchanged
material returns the same result: for more assurance on a side, change the source or the work,
and after a change to the target, send the comparisons the change touches. Phrasing for one model
family is in the prompting guides.

## Check the returns

First establish what was examined. Match each assignment to its return, the revision it ran on
and the material it read, and compare the items returned with the totals the route reports.
Record missing work and any difference in revision or scope as a limit on the review. When a
reviewer process failed, read its low-level log, as the global operations rule sets out.

Then re-check each distinct discrepancy on both sides against the sources, with the context the
packet left out. Count agreement among reviewers who shared cues as one observation, and settle
a disagreement by reproducing the comparison. A finding holds for the revision it was derived on:
when the target has moved since, re-check it on the current one. For a finding you originate,
obtain another reader's check. A note about something outside an assignment is a candidate for a
further perspective.

## Report

Report the findings that stand with their grounds, the outcome of each concern the requester
named, what was covered, what stays uncertain, and what each means for the next use. A review in
which nothing was examined is incomplete, and is reported as incomplete.
