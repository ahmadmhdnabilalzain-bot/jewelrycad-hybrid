# Session findings (branch claude/night-findings)

## State
- Findings table: 165 rows, 139 fixed, 15 partly, 7 open, 2 founder, 2 at the switch. Every row not fixed
  says why and names an owner; every fixed row names a test (`tools/test_findings_fixed.py`).
- Mended tonight: PC-06; PC-05 and JB-07 as far as they go without a workflow run or rebinding signed
  pieces; PC-12, FF-10, AG-07 (broke on re-test); TD-09/10/11 got a test; audit-05 merged with a source
  for `BEAD_MOST_SMALL`.
- Re-test of all 143 "fixed" rows (`analysis/audit_2026-12-23/retest.md`): 129 held, 11 broke (10 mended,
  CS-07 in part), 3 partly (RJ-03, AG-01, JB-03). Of the held rows outside the 20-row sample (seed 20261230),
  52 by a new probe, 52 only by their own test run again, 9 by code read.
- Limits on held rows: PC-02 (a moved hole keeps the shape digest), RJ-07 (all minor elements unseen can
  still be a yes), PC-09, PC-10.

## Not done, by owner
- freeform: FF-04, FF-05, FF-06, FF-09. merge-a: WN-09. merge-b: RJ-03, RJ-04, SP-09.
- merge-d: PS-11, SF-02. reds: TD-08, WB-04. founder: PC-04, RJ-01, WB-09.
- findings, left: PC-05 (three signed builds cannot be bound), JB-07 (proven only at the switch), CS-16;
  CS-07 (trillion 4, 5, 6 mm heads turn 5.6 deg on the lower rail); AG-01 (needs a depth comparison, merge-b's file).
- founder: JB-03 (the app sells 21k and 22k white and rose; the agent's order refuses them).
- At the switch: JB-11, SP-10, TD-16. Nothing to mend: PC-13 (no longer applies), SF-10 (retired path).

## Stone seats (lead's decision: engine unchanged)
Read on the designers' practice files. Only two designs state their stone size, one per setting type, so no
ratio is a rule. The claw design draws its claws running inside the girdle over a sloping ledge, with no
bearing groove: the setter cuts it. The bead design draws no girdle seat at all, only a small cup under each
stone. No bezel or grooved channel with a stated size. No file draws a stone-shaped pocket or metal closed
over a crown, so (inference) they are meant for setting after casting.
- Setter-set seats in `engine/seats.py` use fit 0.0. +0.03 is the cast-in-place fit, and also the default of
  `channel_head`, `tension_head` and `engine/cad/heads.py`.
- Stuller's 95 and 98 % are cutter scales (channel; pilot holes and divots), not claw seats.
- `BEAD_MOST` stays 0.18: Stuller's "15 %" gives that or more from 1.2 mm up. Under 1.2 mm it is more than 15 %.
  `BEAD_MOST_SMALL` 0.11: source in `handover/sessions/fix-05.md`.

## Red after the merge of the lead's tip 0554bca3 (same on that tip alone, so not from this branch)
- The lighter-version refusal "metal is gone" (`bench.versions`, c55674d6): `test_handed_over.py`,
  `test_handed_over_folder.py`, 7 of 66 tests in `test_jeweller.py` (59 pass).
- `cad/test_reading_heads.py`: ring008 on a plate, a 0.023 mm wire.
- `tools/test_ci_shards.py`: one shard needs 1500 s, over 900.

## Traps
- A claw head that reads faceted is now built finer (`heads.FINER`): its shape digest differs from before.
- Web tests in a copy need web, engine, knowledge, tools, agent and docs, and the project's python on PATH.
- Designer STLs draw no stones. A "seat cup = stone" figure takes the stone from the cup and proves nothing.
- `test_jeweller.py` and the pavé suites take many minutes; more than three at once slows all of them.

## Next
1. RJ-03: show the judge the underside, then one live reading (needs a key).
2. More designs with a stated stone size before any change to seat fit.
