---
created_at: 2026-11-29T00:47:00+09:00
head: 2245338
kind: design
supersedes: none (amends design §4's "Seat (default)" column, in 2026-10-20T1942--9684f05--mechanism-design.md)
---

# Distill's seats take their launch-profile tier, and no stage sits on SWEEP

## Decision

Owner, 2026-11-29, on the two defaults offered (D-20261129-946698):

1. Distill's stage seats come from the launch profile's tiers. SWEEP is not used. Cross review stays.
2. The tiers are read from the checkout's own `launch/agent-launch.toml`, not from a user's saved preset.

## Why this changed

Until today `session-distill/seats.json` pinned each stage to a model name (`stage_seats`), taken from design
§4 with the owner's dated departures (Judge B 2026-11-12, S7b and S9b 2026-11-13, all three to gpt-6.2-sol
2026-11-24). Asked what the seats rested on, the record showed design judgment, owner decisions and the
2026-11-24 generation move, but no per-stage measurement. Each model move in the launch profile also needed a
second, hand-made move in distill. Most of the seats already matched a HELM or WORKHORSE binding; the two
absence sweeps (claude-sonnet-5-5/medium, gpt-6-luna/medium) matched no tier.

## The table

`seats.json` `seat_tiers` names one tier per run.json seat key:

| Key | Work | Tier | Resolves to today | Before |
| --- | --- | --- | --- | --- |
| S3 | read and stitch | claude WORKHORSE | claude-sonnet-5-5/high | same |
| S4 | form | claude HELM | claude-opus-5-5/high | same |
| S6.A | Judge A | claude HELM | claude-opus-5-5/high | same |
| S6.B | Judge B, cross review of A | codex HELM | gpt-6.2-sol/xhigh | same |
| S6.sweep_a | absence sweep | claude WORKHORSE | claude-sonnet-5-5/high | claude-sonnet-5-5/medium |
| S6.sweep_b | absence sweep, cross review of sweep_a | codex WORKHORSE | gpt-6.2-sol/high | gpt-6-luna/medium |
| S7 | propose | claude HELM | claude-opus-5-5/high | same |
| S7b | cross review of S7 | codex HELM | gpt-6.2-sol/xhigh | same |
| S9b | each row's Korean against its English payload | codex WORKHORSE | gpt-6.2-sol/high | same |

A stage takes the tier its work matches. A cross review takes the tier of the work it reviews, on the other
host. S9b is the one reviewer on another tier than its producer (S7, HELM): its check is per row, which is
WORKHORSE's work. No stage sits on FRONTIER today. The actor strata of S8 and S10b are not tiers: they keep
design §8.4's rule (the window's most-used seat per stratum), because their purpose is to test on the models
the owner actually uses.

## What holds it

- `gate.resolved_seats` resolves each key through `[hosts.<host>.tiers.<tier>]` of the launch profile, and
  names `SEAT_TIER_UNKNOWN` (no seat key, not `host:tier`, a tier distill does not know or the profile does not
  bind) and `SEAT_TIER_EXCLUDED` (SWEEP). `gate.SEAT_TIERS` is frontier, helm and workhorse.
- `seats.json` `cross_review` maps each reviewing key to the key it reviews. The pair must resolve to different
  hosts (`CROSS_REVIEW_SAME_PROVIDER`; `CROSS_REVIEW_UNSEATED` for a pair seat_tiers does not seat). Sitting on
  the same tier is the convention `seat_tiers` states, not a check, because S9b departs from it on purpose.
- `gate.seats_problems` runs all of this beside the pin checks, so the commit hook fails on a broken tier and
  on a tier the profile moved to a model with no `seat_capacity` row (`CAPACITY_UNDECLARED`).
- `runlib/dispatch.py`'s self-test holds `seat_tiers` to the owner's table (`owner_tiers`, copied by hand,
  replacing design §4's copy and `owner_departures`) and checks every stage seat against its own reading of the
  profile.
- `distill.py declare --from` (S0) calls `declare.fill_seats`: every key the declaration leaves out takes its
  tier's seat, and `run.json` records `seat_resolution` (the keys filled, each one's tier, the profile's sha256).
  A key the declaration names is kept. A declaration carrying its own `seat_resolution` is refused.
  `declare.create` fills nothing, so a run.json without a stage's key is still refused by that stage.

## Consequences

- A model change in the launch profile moves distill's seats with it. What remains is the capacity row for each
  newly resolved model, which the hook names, and the measurements `session-distill/REPIN.md` lists.
- The absence sweeps run on stronger seats than before. Design §16 estimated about 380 sweep calls per run, the
  largest share of S6. How much more a run uses with the sweeps at high and on gpt-6.2-sol is not measured.
- `seat_capacity` drops the rows no seat resolves to (claude-sonnet-5-5/medium, gpt-6-astra/xhigh and /high,
  gpt-6-luna/medium), following D-20261104-71deb3.
- Nothing ships: `session-distill/` is author-side.

## Not established

No model was called. Whether the stronger sweeps change S6's results, and by how much they raise a run's usage,
is unmeasured. The Codex host allowance (needed only by S3, a Claude seat) and the Codex capture shape on
codex-cli 0.171.0 stay as D-20261124-5a7971 left them.
