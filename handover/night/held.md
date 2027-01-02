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

## Set gold that was never cast is REFUSED (`held.gold_refusal`: over the piece, 0.01 mm3 a stone)
Would refuse by the table: met447021, ring008, scrollband's old `pressed`. No set drawing: told with the stone
count; rg154, rg173, rg193, rg230 have none.
Cure: `claws.press(metal, stones, claws)` (claws, rims); `claws.raise_grains(metal, stones, grains)` (beads).
press raises unless its result gains no gold, loses none (0.01 mm3 a stone) and every stone is retained. A rim level
now stops where it meets the stone (it used to be driven in and trimmed: 0.12 mm3 off a plain collet).
Real pieces: rg173, rg230 pass. Refused: ring008 and scrollband (not retained), met447021 (1.85 mm3), owl (0.22).
Open: small gaps where shared walls split (seen on met447021 and scrollband before they were refused).
A faceted stone's collet at or above its lip floor with open air outside is no hollow wall any more; flat backs keep
the open line (test_planted_faults expects it).

## Do the three finished pieces hold their stones (measured, folders untouched; gold over the stone 10 % of the crown run)
rg193 7 of 7, rg173 8 of 8 (the bezel after its push), rg154 14 of 14 (row 90-96 deg bare, engine 96-103).
CORRECTED: rg154 stones 6 and 8 were first told as not held. The ray started 4 mm up and dropped samples under
the petal. Start a ray just over the beads, and check it against `hold_gap_deg`.

## Bare arc (the lead's ruling: 180 deg or more is not held)
Already refused: a claw, bead or pave stone over 150 deg is "not retained" (`cad/test_bare_arc.py` plants the row
end without its outer beads). Metal ending at the girdle's upper edge counted as holding by rounding: now 0.0002 mm
above it is asked. Sweep of 27 stored pieces, cast and set: no stone changes. Not built: rehearsal_r2, r5 (photo).

## The low walls against BZ-001 (rim at least half the crown over the girdle; a faceted rule) and BZ-007 (wall 0.45)
rg173 0.59, rg230 0.61, neck10010 0.52: height within the rule; thin at the lip (0.12, 0.20, 0.36).
rehearsal_r4 0.38-0.47: cabochons, the rule does not speak of them; no pool figure. rehearsal_r7: 4 of 40 under half
(6.7 round 0.35, 6.0 pear 0.43): a real shortfall on faceted stones.
