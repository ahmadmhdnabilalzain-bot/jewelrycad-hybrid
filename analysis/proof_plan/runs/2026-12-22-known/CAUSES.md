# What each failure is (hand-written; the measured table is REPORT.md)

Engine `6066e91` plus the runner's `--attempts` option (`2aae3a6`). One attempt per design, no escalation, renders off,
no paid call. Kinds: **missing part** (a PlanGap), **wrong check**, **real defect**, **offline limit** (nothing is
measured as wrong: the run cannot answer it).

## Group 1: rings with no missing parts (9 of 9 run)

**Nothing passes. Seven of nine fail only on the offline judge; two have real geometry failures.** Renders are off, so
for those seven the render checks are still unmeasured: they are not proven castable deliveries.

| Design | Verdict | Every failing check | Cause in one line | Kind | Seconds |
|---|---|---|---|---|---|
| H1 | escalated | job | photo-vs-CAD judge has no recorded answer for the new build | offline limit | 910 |
| H2 | escalated | job | same | offline limit | 710 |
| H3 | escalated | job | same | offline limit | 658 |
| rg173 | escalated | job | same | offline limit | 652 |
| fivestone | escalated | job | same | offline limit | 611 |
| ring021 | escalated | job | same (designed with no sketch) | offline limit | 583 |
| adcad323 | escalated | job | same (designed with no sketch) | offline limit | 617 |
| H6 | escalated | job, castability, stone_seats | band 0.5 mm wide under the head (limit 0.6); princess culet 0.53 % inside metal (limit 0.5 %) | real defect | 687 |
| pavedome | escalated | job, castability, stone_seats | band 0.2 mm wide under the head (limit 0.51); pavé culets buried, stones sunk, 290 stones against a reading of 200 ± 40 | real defect | 1311 |

"Real defect" means a check measured the built geometry over its limit. No check was re-measured by hand here.
H6's culet is 0.03 points over its limit.

## Where the fault is, by designs blocked

| Designs | Fault | Code |
|---|---|---|
| 9 | offline, a new build's comparison sheet has no answer, so `compare_0` is a stub and check `job` fails | `engine/cad/compare.py` `SessionProvider` (line 255); `engine/job.py` `step_compare` (2048); `engine/verify.py` `undeliverable_steps` (724) |
| 2 | stone culets buried or stones sunk in metal | builder: `engine/cad` seats and pavé; measured in `engine/cad/quality.py` `stone_checks` (341) |
| 2 | band too narrow under the head | builder: `engine/cad` shank under the head; measured in `engine/final_check.py` (387-400) |

## Group 2: non-rings (23 of 23 run)

**All 23 stop at `cad_intent` for one reason: there is no CAD builder for their kind.** Kind: **missing part** (the
refusal `no_builder_for`, not a PlanGap). Their other failing checks (castability, weight, stone_seats, watertight)
follow from no piece being built: they are not separate defects.

| Missing builder | Designs | Ids | Seconds |
|---|---|---|---|
| bracelet (bracelets and bangles: the reading calls both `bracelet`) | 10 | H4, CB23, glbr0013, glbr0020, glbr0031, CB20, CB21, CB22, N7, N8 | 5-20 |
| pendant | 6 | CB10, CB16, N5, neck10010, crossrod, gpd0006 | 6-63 |
| earrings | 6 | H7, CB17, CB18, CB19, N6, earring122 | 6-96 |
| necklace | 1 | H5 | 13 |

Code: `engine/cad/categories.py` `BUILDERS` (line 37) holds only `ring`; `engine/job.py` (2285) refuses every other
category before anything is built.

## Group 3 (other rings)

Running; their rows read "no result" in REPORT.md until they are pushed.
