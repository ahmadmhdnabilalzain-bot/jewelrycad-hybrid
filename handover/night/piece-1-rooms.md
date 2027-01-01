# The room under each stone (a remark on the sheet, refuses nothing; the lead decides on more)

`engine/bench/under_stone.py`, test `engine/bench/test_under_stone.py`. Straight down from each stone's underside on a grid:
depth, volume, share of the stone over it, the way out of the back, the gold behind. The sheet tells a closed pocket that
the builder does not declare (`Order.hollow`): 1.5 mm3 or more, under a quarter of the stone or more, and no way out as
wide as a drain hole (2.0 mm, `final_check.DRAIN_HOLE_MM`). The first two are OURS, set from this table, no source.

The hole: `wall.hollow` passes an undeclared pocket under a stone with 0.35 mm of gold behind it (planted in the test).

## Stored pieces, as built (deepest room of each piece)
| piece | stones | stone | deep mm | room mm3 | share | way out mm2 | told |
|---|---|---|---|---|---|---|---|
| met447021 standard | 16 | all | 0 | 0 | 0 | 0 | 0 |
| met447021 light | 16 | 0 bezel | 1.81 | 43.5 | 0.60 | 0 | 0: declared, meets the condition |
| N6, both | 2 | 0 prong | 2.18, 2.29 | 0.64, 0.45 | 0.02 | 23 | 0 |
| glbr0031 | 31 | 29 prong | 4.49 | 31.2 | 0.50 | 14.0 | 0: box with a 2.4 mm hole in its floor |
| H5 | 47 | 0 pave | 0.12 | 0.02 | 0.25 | 0.2 | 0 |
| rg173, both | 8 | 7 bezel | 1.04 | 0.24 | 0.17 | 0.7 | 0 |
| rg230, both | 1 | 0 bezel | 0 | 0 | 0 | 1.1 | 0 |
| rg193, both | 7 | 0 prong | 0.41 | 0.14 | 0.21 | 0 | 0 |
| rg154, both | 14 | 0 prong | 0.18 | 0 | 0.01 | 1.2 | 0 |
| ring008, both | 13 | 0 prong | 0.08 | 0.01 | 0.21 | 0.2 | 0 |
| neck10010 | 1 | 0 bezel | 0 | 0 | 0 | 2.6 | 0 |
| rg158 | 6 | 0 bead | 0 | 0 | 0 | 0.5 | 0 |
| scrollband | 3 | 0 prong | 0.42 | 0.10 | 0.06 | 4.1 | 0 |
| panther | 5 | 2 pave | 1.05 | 0.61 | 0.55 | 0.3 | 0: a small blind bore, under the volume |

Not measured: the CB pieces (no `build.py` here), rehearsal_r5 (no photo row), N5 (stopped).
The first version told three boxes of glbr0031: a ray through the hole in the floor ended on the far side of the necklace
and the box read as closed. That is why the way out is measured; both directions are planted in the test.
Time: 22 s for 31 stones on 236,000 faces.
