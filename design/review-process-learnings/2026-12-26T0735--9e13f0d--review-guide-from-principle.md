---
created_at: 2026-12-26T07:35:00+09:00
head: 9e13f0d          # the commit the content was true at
kind: design
supersedes: —
---

# Review-request guide rebuilt from a principle

The review-request guide (`claude/guides/review-request.md`, its Korean source and the generated
Codex mirrors) was a list of fourteen rules, each standing on a measured observation. It is now
seven sections deduced from seven statements about what a review is for. This record holds what
the guide no longer carries: the observations with their numbers, which of them the principle
accounts for, and where each former section went.

The owner's instruction on 2026-12-26: content that does not follow from the principle need not
be kept; rebuild the guide from the principle and the purpose of multi-perspective review.

## The principle

1. A review helps someone decide whether the target can be relied on for its next use. It
   produces checkable discrepancies and an account of what was examined and what stays uncertain.
2. A finding is a discrepancy between something that must hold and what the target actually does
   under the same conditions, with grounds for both sides.
3. A reviewer finds a discrepancy when its work makes it derive both sides and compare them.
   Comparisons the material already spells out are made by any reader, so once is enough.
4. New findings come from deriving a side the material does not state: an obligation nobody
   wrote down, or a consequence nobody traced.
5. Reviewers given the same cues see the same things and miss the same things.
6. Reviewers err in what they find and in how they judge it, so a finding counts once someone
   who did not produce it has checked both sides.
7. A review costs reading and checking, so a reviewer is worth sending when what its work could
   uncover outweighs that cost.

Purpose of multi-perspective review, from 4 and 5: several reviewers are sent so that each
derives a side the material leaves unstated, from cues the others lack.

Statements 1 to 5 were formed from the 2026-12-25 test below and confirmed by the owner. 6 and 7
were added when the rules were derived: without 6 nothing says who must check a finding before it
counts, and without 7 nothing decides how many reviewers to send.

## Where each former section went

| Former section | Outcome | Statements | Now in |
|---|---|---|---|
| Declare the criterion | reshaped | 2 | Frame the review, as one of the sources |
| Demand a failure path, not a gap | kept | 2 | Ask for the return |
| Set a severity floor | reshaped | 1, 6, 7 | Ask for the return: report what could change the decision |
| Forbid carry-forward findings | removed | none | — |
| Stop the loop on provenance, not on count | moved | none | `coding-staged-workflow.md`, Stop Conditions |
| Say what the target is, and what absence means | kept | 2 | Frame the review; Check the returns |
| Bundle the consumer, not just the artifact | kept | 2, 4 | Frame the review, as sources |
| Make evidence structural, not requested | kept | 2, and the global capability rule | Ask for the return |
| Claim only what the evidence proves | reshaped | 2 | Ask for the return |
| Read participation before believing a verdict | kept | 1, 3 | Check the returns |
| Trust an empty result only when it cites what it checked | kept | 1, 5 | Ask for the return; Send each packet |
| Spend deliberation where it adjudicates | removed | none | replaced by the re-check in Check the returns |
| Choose perspectives that can bite | rewritten | 3, 4, 5, 7 | Choose the reviewers |
| Evidence base | moved | none | this record |

Sections with no predecessor: The principle; Send each packet; Report.

Removed along with their sections: the fixed "low" severity cutoff, the fixed `file:line`
citation format, the ranking of a finding's weakest claim, the freeze procedure and the automatic
closure of stale findings, the git commands for building a diff, advice specific to one lens, and
structural review as a request of its own.

## Observations on record

From about 330 recorded multi-lens review sessions across 15 repositories in this environment,
derived 2026-07-16 (1,738 classified issues; 2,466 anchored findings; 278 deliberations; 14,370
lens stances). About 95 percent of the sessions are one model family, so none of this is a claim
about a model. The sessions contain no under-specified request: these are the failures that
survive a good request. Where a share describes how a narrowing splits, read it as a floor (about
19 percent of cases resist classification) and trust the ordering over the magnitudes.

- O1. Findings framed as "not covered", "not verified", "needs evidence" or "document only" were
  dropped 92 to 94 percent of the time (n=118 to 144 each). Findings framed as a defect with a
  cause, or as fix-now, were dropped 3 percent of the time (n=878, 1026). Of 372 rejected
  findings the largest share (about 34 percent) asserted a gap without demonstrating a failure;
  misreading correct code accounted for one.
- O2. Share of findings reaching the deliverable, by severity: blocker 100 percent (n=16), high
  96 (n=366), medium 92 (n=1338), info 5 (n=44), low 0 (n=226).
- O3. Findings classified as deferrable (planned later, watch, defer, out of scope) died 92 to
  100 percent of the time.
- O4. Reviewers given a design without being told its stage filed unimplemented code as blockers.
  One told "this is a pre-implementation design; missing implementation is not a defect" returned
  zero findings and showed what it had compared on both sides.
- O5. Reviewers repeatedly reported that they could not check the most load-bearing claim because
  what it depends on (the code that reads a field, a parent document) was outside the packet.
- O6. Where the submit schema refused output without a location anchor, and refused an empty
  result without a rationale, all 2,466 findings carried an anchor and all 981 empty results a
  rationale; 0.3 percent of issues ended unresolved after argument.
- O7. When a finding was narrowed after challenge, the defect itself survived 97 percent of the
  time (n=212). What was cut was the causal attribution (45 percent) or the surface the claim
  covered (34 percent); the proposed fix 10 percent. In about 17 percent of narrowings the only
  disagreement was how severe the defect is.
- O8. Seven sessions reported zero findings while zero of N reviewers had participated. In 22
  sessions a failure label blamed the output format while the nested error stream showed a
  usage-limit refusal before any model output existed.
- O9. Diff-based review tools left out staged but uncommitted changes from a commit-range diff,
  and untracked files from any diff.
- O10. 42 percent of reviewer invocations returned nothing. Those had larger inputs and came
  later in a repository's review sequence: they were re-reviews of targets already fixed.
- O11. 66 percent of issues never needed deliberation among reviewers. In 25 of 27 cancelled
  sessions the user stopped after the consolidated finding list and before deliberation.
  Deliberated survivors were material 94 percent of the time against 74 percent undeliberated.
  One deliberation resolved 22 of 22 issues as "no deliberation needed".
- O12. One lens concerned with naming, redundancy and abstraction produced the fewest findings;
  43 percent of its candidates were rated low.
- O13. Where no perspective covered the real risk, a reviewer filed "a review-governance gap, not
  a defect in the target".
- O14. One external campaign of 13 review rounds on a local API adapter: in the last two rounds 3
  of 6 and 6 of 10 findings were caused by the previous round's fix, all traceable to a two-line
  fix that introduced a new namespace. One campaign, so a mechanism and no rate.

From one test on a complex real case on 2026-12-25: a design document with a roadmap and five
source files, about 98K characters, every reviewer the same frontier-tier model in a fresh
context.

- O15. Seven identical plain-read requests returned the same four confirmed defects of medium
  severity or above, in all seven.
- O16. One plain read plus six assigned perspectives returned six confirmed. The plain read found
  the same four. The additions came from "derive what a caller needs from its call paths" (one
  confirmed, one more that depends on an outside fact) and "trace a request through the pipeline"
  (one confirmed). Perspectives on the index, on ordering, on citations and on the declared
  purpose added none.
- O17. Nine quality-axis lens packets, each with its own domain document, returned seven
  confirmed, with thirteen low-severity and three refuted clusters besides. Yield per lens ranged
  from one to seven; two lenses each found seven alone.

One case and one model tier: O15 to O17 show a mechanism at work, and the counts are that case's.

## What the principle accounts for

Accounted for as a mechanism, with the rates and rankings left empirical: O1 (statement 2), O4
(1, 2), O5 (2, 3), O7 (2, 6), O13 (1, 2), O15 (5), O16 (3, 4, 5), O17 (4, 5, 6).

Outside the principle: O2, O3, O6 (the global capability rule accounts for it), O8, O9, O10, O11,
O12, O14. The rules that stood on these are the ones that left the guide. O14 keeps a rule, in
the workflow guide that owns the review loop.

## How the text was produced

Two drafts were written independently from one blind packet holding the principle, the
observations, the former guide and this instruction system's design principles: one by the main
agent, one by the other provider's frontier-tier model in a hermetic read-only run. Both arrived
at the same skeleton (frame, choose, send, check, report). The second draft carried rules only
and was the stricter on derivability; six things the main agent's draft had kept in reduced form
were removed on its showing. Kept from the main agent's draft: the principle stated inside the
guide, reporting by relevance to the decision, and the method for finding and writing a
perspective.

## Session-start sentence for a deep review on a Claude seat

`launch/agent-launch.py`, the `ultracode` setup's Claude contract:

> Deep review: follow the review-request guide. One reviewer covers what the material states;
> each further frontier-tier reviewer derives one side the material leaves unstated, in a fresh
> context with its own packet. Re-check both sides of every finding and report coverage and
> uncertainty.

The tier is named by its role, so the reviewer follows whichever model the frontier tier is bound
to. The number of reviewers has no cap; the main agent judges it against statement 7.

## Open at the time of writing

- How a Claude main starts a frontier-tier reviewer in a fresh context (the existing frontier
  subagent, a lean reviewer definition, or a headless process) and at what effort.
- The Claude deep reviewer a Codex main dispatches (`[review_methods.ultracode]`, and the legacy
  cross-family sentence) is still the keyword-opened workflow. The sentence above reaches a
  Claude main under same-family review only.
- The base panel (`[review_methods.panel]`) asks for three passes over three fixed perspective
  names with a majority vote. Statement 5 and O15 say identical passes return the same result.
- The crossover the second model proposed, on a fresh case, has not been run.
