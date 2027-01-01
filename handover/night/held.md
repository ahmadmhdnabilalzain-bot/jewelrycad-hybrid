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

## Gold in the set picture that is not in the casting (remarks only; `held.set_gold`, tolerance 0.01 mm3 ours)
Per stone, added / removed near it. Pieces with their own set drawing:
N5 1.58 / 7.44, clean. N6 3.48 / 6.36, clean (both weights). met447021 9.08 / 0.00, 16 of 16 from nothing (+1.17 worst).
ring008 0.65 / 0.00, 13 of 13 (+0.065). scrollband on 8bc7c48: 0.358 a stone / 0.00; with `claws.press` 0.147 / 0.147.
All others, rg154, rg173, rg193 and rg230 among them: set state not drawn. Not read: met238030, rehearsal_r2, r5
(the build needs a photo this machine could not give).

## Walls: lip over the edge, its thickness, crown (`held.cover`)
| piece | walled | edge covered as set | lip / crown height | lip / thickness | thinner than 0.45 |
|---|---|---|---|---|---|
| met447021 | 16 | 100 %, 0.10-0.14 in | 0.32-1.77 | 0.52-0.87 | 0 |
| neck10010 | 1 | not drawn | 0.52 | 0.43 | 1 |
| rehearsal_r4 | 3 | not drawn | 0.38-0.47 | 0.65-0.82 | 0 |
| rehearsal_r7 | 40 | not drawn | 0.35-1.27 | 0.50-0.88 | 6 |
| rg173 | 1 | not drawn | 0.59 | 0.95 | 1 |
| rg230 | 1 | not drawn | 0.61 | 0.63 | 1 |

What a setter needs, from the pool: rim at least half the crown height over the girdle (BZ-001); metal on the crown at
least 10 % of the crown distance (BZ-002, BZ-003); cast wall at least 0.45 mm (BZ-007; our rows go to 0.25 at the lip).
No source for lip height against thickness. Public designer files were not read (closed to this session).
Rule for builders: a photo shows the finished rim's opening, not the stone (`agent/skills/stones.md`, `bezel_height`).

## The one set state: `bench.claws.press(metal, stones, claws=())`
The casting's own claws (sheared) and rims (closed until 0.12 mm over the edge) are moved, then the stones take some
away; it raises ClawError if any stone ends with gold nobody cast. A builder may still draw his own: the sign-off reads
it (`held.gold_lines`, told, not refused). Near a stone now takes in its whole cast rim (1.0 mm was short of 0.98 thick
walls). Tried: rg230 rim 0 to 100 % covered (+0.057 / -0.067 mm3); rg173 0 to 100 % (+0.048 / -0.054); met447021 16
rims 97-100 % (+24.3 / -34.1, volume -0.55 %); scrollband claws +0.147 / -0.147. Not tried: ring008, owl.
