# Session findings (branch claude/night-findings)

## State
- Findings table: 165 rows, 142 fixed, 12 partly, 7 open, 2 founder, 2 at the switch. Every row not fixed
  says why and names an owner; every fixed row names a test (`tools/test_findings_fixed.py`).
- Mended tonight: PC-06; PC-05 and JB-07 as far as they go without a workflow run or rebinding signed
  pieces; PC-12, FF-10, AG-07 (broke on re-test); TD-09/10/11 got a test; audit-05 merged with a source
  for `BEAD_MOST_SMALL`.
- Re-test of 20 "fixed" rows: seed 20261230, `random.Random(seed).sample(sorted fixed ids, 20)`.
  Three broke (mended), RJ-03 is only partly fixed.

## Not done, by owner
- freeform: FF-04, FF-05, FF-06, FF-09. merge-a: WN-09. merge-b: RJ-03, RJ-04, SP-09.
- merge-d: PS-11, SF-02. reds: TD-08, WB-04. founder: PC-04, RJ-01, WB-09.
- findings, left: PC-05 (three signed builds cannot be bound), JB-07 (proven only at the switch), CS-16.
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

## Traps
- Designer STLs draw no stones. A "seat cup = stone" figure takes the stone from the cup and proves nothing.
- `test_jeweller.py` and the pavé suites take many minutes; more than three at once slows all of them.

## Next
1. RJ-03: show the judge the underside, then one live reading (needs a key).
2. More designs with a stated stone size before any change to seat fit.
