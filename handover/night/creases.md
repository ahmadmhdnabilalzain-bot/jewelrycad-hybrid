# Straight creases of 5 to 20 degrees on a smooth face (`creases.py`). A table to look at; nothing refuses.

**The facet reading does not see them.** On a planted curve, a straight crease of 8 to 30 degrees is left out as a
designed line (all 32 of its facet pairs) and one of 5 degrees vanishes in the 95th percentile: `facets.report` reads
0.68 to 0.77 degrees with or without it. `creases.py` finds the planted 8, 12 and 18, and nothing on the plain curve.

Stored pieces (rebuilt files, 28 read). Creases: straight, 1.5 mm or more, hardly any turn 0.2 to 0.6 mm to either side.
"On curved faces": the faces beside it bend too, the kind one curve would not have. **None was looked at by eye.**

| piece | creases | on curved faces | longest on curved faces (degrees, mm, place) |
|---|---|---|---|
| rehearsal_r2 | 19 | 18 | 6.7, 3.8, [-0.9, -0.8, 0.8] |
| rehearsal_r7 | 10 | 8 | 15.2, 2.4, [-7.5, 12.8, -1.0] |
| rehearsal_r6 | 9 | 8 | 12.2, 2.0, [12.8, 8.3, 2.6] |
| rehearsal_r4 | 6 | 6 | 5.8, 4.0, [13.6, -20.2, -5.4] |
| met450957 | 9 | 2 | 5.3, 1.8, [4.2, -0.1, 10.9] |
| met451447 | 7 | 0 | |
| N7 | 4 | 0 | |
| the other 21 | 0 | 0 | |

Weak sides: a face cut in wide flats counts as creased (it shows as creases); a designed facet edge counts too; chains
near the 1.5 mm limit, or on a very coarse mesh, can come and go with how they are sampled. Turns over 20 degrees are
not read, so the petals' 45 is beyond it.
