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

## Group 3: other rings (15 of 33 run, then stopped)

Stopped on the coordinator's word: the base this table measures is about to be replaced. **18 rings were not
run** and read "no result" in REPORT.md: CB07, CB08, CB09, CB11, CB12, CB13, CB14, ring008, rg112, rg154, rg168, N4, rg158, rg180, rg188, rg190, dragon, panther.

| Design | Every failing check | Cause in one line (the PlanGap's parts) | Kind | Seconds |
|---|---|---|---|---|
| CB01 | job, castability, ring_id, weight, stone_seats, watertight | figurative relief; pavé 48 of 140 laid; no layout rule for marquise eyes and cabochon | missing part | 332 |
| CB02 | job, castability, ring_id, weight, stone_seats, watertight | bead-set pavé; scale texture; pavé 46 of 160 laid | missing part | 221 |
| CB03 | job, castability, ring_id, weight, stone_seats, watertight | figurative relief; stones the layout does not carry | missing part | 639 |
| CB04 | job, castability, ring_id, weight, stone_seats, watertight | figurative relief; hand engraving; stones the layout does not carry | missing part | 235 |
| CB05 | job, castability, ring_id, weight, stone_seats, watertight | champlevé enamel; figurative relief; stones the layout does not carry | missing part | 392 |
| mermaid | job, castability, ring_id, weight, stone_seats, watertight | pavé 100 of 120 laid | missing part | 382 |
| rg193 | job, castability, ring_id, weight, stone_seats, watertight | openwork motif frame; ginkgo motif | missing part | 237 |
| rg230 | job, castability, ring_id, weight, stone_seats, watertight | open head; bezel tube; twisted round wire; scroll motif; no layout rule for the stone | missing part | 141 |
| scrollband | job, castability, ring_id, weight, stone_seats, watertight | repoussé relief; scroll, acanthus and fleur-de-lis motifs; stones the layout does not carry | missing part | 375 |
| N1 | job, castability, ring_id, weight, stone_seats, watertight | channel shank | missing part | 127 |
| N2 | job, castability, ring_id, weight, stone_seats, watertight | band open at the head; tension head | missing part | 137 |
| N3 | job, castability, ring_id, weight, stone_seats, watertight | channel shank; milgrain | missing part | 93 |
| stark | job, castability, ring_id, weight, stone_seats, watertight | no cached sketch, and the reading needs parts with no builder | missing part | 77 |
| r46 | job, castability, ring_id, weight, stone_seats, watertight | same | missing part | 60 |
| sunflower | job, castability, ring_id, weight, stone_seats, watertight | same | missing part | 63 |

All 15 built no piece: their failing checks follow from that and are not separate defects.
For stark, r46 and sunflower the parts were not listed by this run (the job stops at `image_to_3d`).

## All causes, by designs blocked (47 measured designs; none passes)

| Rank | Designs | Cause | Kind | Where in the code |
|---|---|---|---|---|
| 1 | 23 | no CAD builder for bracelet, pendant, earrings, necklace | missing part | `engine/cad/categories.py` `BUILDERS` (37); refused at `engine/job.py` (2285) |
| 2 | 12 | rings whose reading asks for parts no builder claims or lays | missing part | raised at `engine/cad/plan.py` (1582) |
| 2a | 8 of those | stones: pavé lays far fewer than read, or a shape has no layout rule | missing part | stone layout in `engine/cad` |
| 2b | 4 of those | figurative relief | missing part | no builder |
| 2c | 2 each | channel shank (N1, N3); scroll motif (rg230, scrollband) | missing part | no builder |
| 3 | 7 (+2) | offline, the photo-vs-CAD judge cannot answer a new build; sole failure of 7, also on H6 and pavedome | offline limit | `engine/cad/compare.py` `SessionProvider`; `engine/verify.py` `undeliverable_steps` |
| 4 | 3 | no sketch and not designable from the reading (stark, r46, sunflower) | missing part | `engine/job.py` `designs_without_sketch` (1890) |
| 5 | 2 | culets buried, band too narrow under the head (H6, pavedome) | real defect | `engine/cad` seats and shank; measured in `cad/quality.py`, `final_check.py` |
