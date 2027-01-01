---
created_at: 2027-01-01T22:11:00+09:00
head: 8fda14de          # the commit the content was true at
kind: review
supersedes: —
---

# Three gate legs catch the faults that passed them

This closes F-68 of `FINDINGS.md`. Each of its three planted faults passed the legs that cover its area. Each leg now
holds a check the fault fails, and each was run with the fault planted and without it.

| Fault | What let it pass | The check now | Leg |
|---|---|---|---|
| The Custom menu's review entries built once before its loop | The gate opened the review menu once, and one showing is served by a list built before it | The menu is shown and review turned off, the main moved to SWEEP, and the menu shown again, each answer one the menu offers; each showing is compared with the entries of the plan as it stands, and a control fails where the two showings are the same | `review_by_target_surface` |
| A registered capability's command quoted while the profile is loaded | The subject handed over a config already read | The same capability is read from a profile file; the loaded command, the status and the rendered row are held | `deep_review_surface` |
| The warning about a reviewer's folder left behind, withheld for a Claude reviewer that exited 0 | The folder check ran on the Codex recorder alone | Both hosts, each with a failing and a clean exit | `reviewer_runner` |

With the fault planted: the menu leg named the stale entries on both hosts, the profile leg showed the quoted command
and the method dropped, and the runner leg named the Claude reviewer with exit 0. Without it all three legs pass.

The finding placed the first fault under `deep_review_surface` and `launcher_module_api`; the Custom menu's drive is in
`review_by_target_surface`, which is where the check went.
