# Rerun of the 9 full rings and 23 non-rings on base a505d19

One attempt per design, renders off, offline (no paid call). **0 of 32 pass the automatic pipeline.** The other 33 rings
were not rerun (their last results are in `../2026-12-22-known`, on 6066e91). Numbers and every failing check:
`REPORT.md`. This is the fixed builders' pipeline, not the hand-built agent pieces (`tools/bench_exam.py`).

## Causes, by designs blocked

| Designs | Cause | Kind | Ids (seconds) | Where |
|---|---|---|---|---|
| 9 | only the photo-vs-CAD judge is unanswered offline; every other measured check passes (render checks unmeasured) | offline limit | H1 1223, H2 527, H3 629, adcad323 646, fivestone 501, rg173 643, ring021 758, neck10010 708, glbr0020 807 | `engine/cad/compare.py` `SessionProvider`; `engine/verify.py` `undeliverable_steps` |
| 7 | no builder for earrings (6) or necklaces (1) | missing part | H7, CB17, CB18, CB19, N6, earring122; H5 (12-93) | `engine/cad/categories.py` `BUILDERS` |
| 6 | the reading asks for parts no builder lays (PlanGap) | missing part | see below | `engine/cad/plan.py` |
| 4 | bracelet and bangle builds that the quality gate rejects | see below | H4, N7, glbr0013, glbr0031 (565-1630) | `engine/cad/quality.py` |
| 2 | stones buried or sunk in metal | real defect | H6 762, pavedome 1642 | seats and pavé in `engine/cad` |
| 2 | bangle stones do not fit the piece | builder or reading fault, not told apart | CB20, N8 (9-10) | `engine/cad/bracelets` |
| 2 | no cached 3D sketch, and none may be made offline | offline limit | crossrod, gpd0006 (12-55) | `engine/job.py` `image_to_3d` |

## Missing parts (PlanGap)

| Design | Parts | Seconds |
|---|---|---|
| CB21 | figurative relief; panther motif | 226 |
| CB22 | figurative relief; serpent motif; scale texture | 1345 |
| CB23 | bead-set pavé; flower cluster motif | 353 |
| CB10 | hand engraving; stones the layout does not carry | 15 |
| CB16 | stones the layout does not carry (pear eyes and accents) | 21 |
| N5 | double-C motif | 17 |

## Quality gate rejections

| Design | What the gate measured |
|---|---|
| H4 | head surface against the sketch 0.328, bar 0.35 |
| N7 | lumpy skin 0.59 um (bar 0.4); detail edge 0.104 mm (bar 0.1); turn 8.5 deg (bar 5); less fine metal than granulation needs |
| glbr0013 | 22 set stones against 26 asked by the reading |
| glbr0031 | 24 set stones against 28 asked by the reading |
| H6 | one princess culet 0.52 % inside metal, bar 0.5 % |
| pavedome | pavé culets 0.58 % inside metal (bar 0.5 %), stones sunk 8.8 % (bar 8 %), 400+ findings |

Whether the H4 and N7 measurements or their geometry is at fault was not checked here.

## Against the last run (6066e91)

Bracelet and pendant builders now exist: 6 non-rings reach a finished piece where all 23 stopped before building.
H6 no longer fails castability (band width).
