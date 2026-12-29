# Ontology rounds

The procedure for deepening the ontology. Read it before running or reviewing a round;
`AGENTS.md` ("Ontology rounds") holds the trigger and the rules that bind work outside a round.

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
