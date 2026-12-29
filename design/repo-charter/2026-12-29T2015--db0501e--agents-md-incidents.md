---
created_at: 2026-12-29T20:15:00+09:00
head: db0501e
kind: design
---

# Incidents and figures that left `AGENTS.md`

`AGENTS.md` at `head` was 45,958 bytes, and a Codex session held its first 32,713. The file was
cut to under 27,000 bytes so a session holds all of it. Every rule stayed, in the file or in the
file it now points to. The dated incidents and measured figures that produced those rules left,
and this record keeps them, quoted as they stood at `head` under the section each left.

## Where the rest went

| Passage at `head` | Home now |
| --- | --- |
| "Ontology rounds" procedure | `ontology/rounds.md` |
| UI wheel rebuild (§6) | header of `gates/build-ui-runtime.py` |
| Prompting-source pins: where they live, when to run `--online` (§7) | header of `gates/check-prompting-sources.py` |
| Why work volume is time and not tokens (§10) | header of `decisions/record-decision.py` |
| How the hook, the leg runner, the full run and each gate work (§3, §6, §10, green gate) | already stated in their own headers; removed |
| "Where authority lives" table | merged into "What goes where" |

## §3 — the gates

- "Twelve at a time made a signal-timing test fail under load (2026-12-26), so raise it only for
  a run you attend."
- "the same tree took 559s on a quiet machine and 921s beside two other umbrellas (`9e13f0d5`,
  2026-12-26)."
- "staging a bad file and restoring it on disk used to commit clean."
- "the live index is shared, and a `git add` landing mid-run used to give the legs a path list
  with no bytes behind it."
- "Line numbers are omitted deliberately: they were wrong within a day of being written."

## §9 — deploying

- "The exact pin itself fails with `ETARGET` until npm's metadata cache catches up (about five
  minutes for 0.19.3, 2026-09-30)".

## §10 — the decision ledger

- "Ids were positional (`D-0062`) until 2026-08-16 and could not merge".
- "Reading only the first gave every Codex-recorded row a null session, which shares the
  `unattributed` lane and resolves no transcript at all."
- "Scoping is not cosmetic: the same interval measured 445 actions across all projects and 92
  within its own session."

## §11 — ontology

- "the counts stated in `ontology/` prose, which drifted from the data once already."

## Before you believe a green gate

- On `gates/control-audit.py`: "Every re-measure so far has found well under half the checks
  covered, and the denominator itself has moved three times as review taught the finder new
  emission shapes".
- On per-leg reporting: "an aggregate count is how a zero hides, which is exactly how a scan here
  passed while its only subject had been deleted in the same commit that added it."
- On labels with one reader: "`audience: author` was such a label: obliging a stated prerequisite
  left the gate as its only reader, and the guide went on being delivered to every selection."

## Traps

- "`git add -A` sweeps files that other sessions left untracked in the tree — it once widened a
  PR with somebody else's work in flight (`1acdd65`)."
- "XNU caps all pipe buffers together at 16 MiB (`PIPE_KVAMAX`, a compile-time constant); every
  new pipe starts at 512 bytes and grows on write only below the cap. On 2026-10-25 a desktop
  app's long-lived child processes held about 12 MiB, and five `codex_run` cases failed with
  `printf: write error: Broken pipe` on every branch, because the gate's fake `codex` exited
  without reading a 1.5 KB prompt".
