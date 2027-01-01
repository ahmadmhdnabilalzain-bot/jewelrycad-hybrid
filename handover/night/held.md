# held: is there gold over a walled stone's edge? (the delivery check refuses; the lead's figures)

`engine/bench/held.py` `lips(metal, stones)`, test `engine/test_stone_held.py`. Every 4 degrees round each stone set in
a bezel, collet, tray, tube or flush: metal over the stone's edge (top of its upright side), and the lip's thickness.
Needed: faceted, our collet's lip (`seats.collet_lip`) less the girdle; flat back, 0.15. Thickness 0.12 is OURS, the
thinnest lip on a signed piece (rg173); the wall table's 0.25 would refuse our own bezels (0.22).

The hole: `cad.quality.stone_checks` accepts a wall 0.05 over an assumed 3 % girdle; a polki side is 0.5 to 0.8 mm.

## Stored pieces, on the written STL
met447021 (`claude/night-piece-1` 85e89a7b, both weights alike; today all 16 "held"):

| stone (clock) | 1 (12) | 2 (1) | 4 (3) | 5 (4, ruby) | 6 (5) | 8 (7) | 10 (9) | 12 (11) | 13 (12) |
|---|---|---|---|---|---|---|---|---|---|
| held % of the way round | 13 | 69 | 36 | 6 | 23 | 22 | 46 | 39 | 24 |
| widest bare arc, deg | 312 | 92 | 128 | 340 | 160 | 280 | 160 | 220 | 152 |

The other 7 stones, rg173, rg230, neck10010 and the library's collet, round and oval bezel and flush: 100 %, 0 deg.
Not measured: CB04/05/07/17/21/22 (no `build.py` here), rehearsal_r5 (no photo row).

## The rule (`final_check` `stones.held`, on the written STL; all figures ours, no source)
Refused: more than 90 degrees bare in one stretch, or under 60 % held. Remarked (sign-off notes): every bare stretch
over 30 degrees, with stone, clock place, height missing. `extra['open_bezel']` (half bezel, bar; it travels in the
manifest): judged by its two longest held stretches, opposite and together over half the round.
met447021, both weights: 9 stones refused (the judge's nine), 13 remarks. No other new refusal: rg173, rg230,
neck10010, rehearsal_r4 (3 flat bezels) 100 % held; rg193, rg158, N7, H5, rehearsal_r1 have no walled stone;
rehearsal_r2 builds with no stones.

## Claws and beads today (no second check built)
`stones.seated`: metal over the girdle, bare arc at most 150 (pave: 3 places), on the set form. `gem_fit`: seat size,
height, tilt. `bench.setter`: whether a tool gets there. None asks a claw's height before it is bent.
