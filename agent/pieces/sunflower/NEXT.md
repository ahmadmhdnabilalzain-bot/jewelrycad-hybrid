# Sunflower: where it stands and what comes next

Written 2 January 2027, 01:00 UTC, branch `claude/night-piece-6`. **Drawn, NOT signed.** `sign_off.json` here belongs to an OLDER shape: it proves nothing about this one.

## Stands, accepted by the lead
| what | where in build.py | figures |
|---|---|---|
| 21 ovals over the head, 40 on the shank | `oval`, `side_wall`, `LOW`, `shank_rail` | open at least 0.31 (head), 0.36 (shank) |
| rosette, 10 spokes (photo 12 to 14) | `rosette`, `SPOKES` | spoke 0.30 thick; no patch refused for wax |
| grid inside the shank, 7 rows | `shank`, `ROW`, `SET_BACK` | 0.30 open between rows |
| `slurry` on the leaf, honeycomb of grains | `slurry`, `hexagonal`, `leaf` | 56 grains, 52 seen, photo 52 |

`slurry` closes one whole group as one smooth field, as casting slurry does: no plugs, no crumbs. Its ball (0.17) must be wider than the later
closing of the whole ring (`VALLEY` 0.16), or that one adds plugs again.

## Drawn since, NOT yet seen by the lead
| what | where | measured on the group alone |
|---|---|---|
| petals: two open slots each, 1.20 x 0.29 mm | `outer_petal` | ropes 0.33, row wire 0.32; 0.59 mm2 of wall under 0.40, none refused; no cut under 0.13 |
| seed head: rings 1, 6, 12, 16 (photo's outer ring: 14) | `flower`, `SEED_RINGS`, `SEED_STAND` | ball 0.21: looked at, NOT measured. The same head with another ring and ball 0.17: nothing refused |
| leaf: 5 small grains at point and edge | `leaf`, `small` | looked at, NOT measured. Still bare near the point |
| buds, shoulder strips: larger grains, one field | `bud`, `BUD_STAND`, `shoulder_strip` | no patch refused, no cut under 0.13, closing adds nothing |

The slots reach only half the photo's length: nearer the flower than radius 5.4 there is no room for rope, slot, grain, slot, rope at wax sizes.
Seen and not mended: a few dark pits at the seed head's foot; the petal's tip grain hangs lower than the photo's; a pale bed shows behind the
slots' upper end. Pictures (single groups, coarse, own renders): `handover/night/piece-6_sunflower_try_*.jpg`.

## Whole ring
THIS shape (build.py of 7669644a, unchanged since), standard weight, built once: one watertight body, nothing loose, 454.5 mm3, **7.068 g** in 18k,
6.2 M faces, no open edge, no stray peg, no notch left. 1654 s with other jobs beside it, **peak memory 10.8 GB even with `CHUNK` 40**: so the
smaller chunk did not bring the whole build under 10 GB. Band checks: size, closed and
width pass; thickness 0.91 and 0.80 warn; **`wall.declared` FAILS: a hollow wall of 0.25 mm over 1.0 mm2** (thinnest 0.21; limit 0.50). The place
is NOT found yet. It passed without the flower, leaves and buds at cd674490, so look first at what came after: the sheets under the new petals,
seed head, buds and strips. Mend it by making that sheet thicker, not by a declaration. The sign-off refuses the ring until then.
NOT known for it: printers, casters, wax, walls under 0.25, cuts. Light weight not built.
Pictures from this file: `handover/night/piece-6_sunflower_whole_{front,petals}.jpg`. Beside the photo the slots are open and the same piece is
read; still different: seed head lower in contrast, grid inside coarser, last ovals by the shank small, leaves and bud stand closer together.
Last whole build that was fully checked (0e3d35b3, an older shape): 6.663 g, every band check passes, 10 of 10 casters, 6 printers usable, wax NO
(311 mm2 under 0.40), a V cut of 0.133 at (0.89, -0.15, -9.69), 1.3 mm2 under 0.25 on 22 places.

## Next, in this order
1. The same whole build again with all checks (command below), alone on the machine: the built file is not in git. Look at the crops beside the photo.
2. Find and mend the hollow wall of 0.25 (`wall.declared`), then what else it shows; then the V cut at the bottom inside (0.20 or more asked) and every slot under 0.20: open it or fill it with a round floor.
3. Crops (front, lattice, seed, leaf, petals) from the final file and the wax proof to the lead. WAIT for the word.
4. Merge the newest `claude/eloquent-mccarthy-i5h0l3`; sign both weights; say the light one's saving honestly (`LIGHTER` holds the old figure).
5. Customer's sheet: one plain line with the reason (wax needs 0.40) for each change: oval wire, 10 spokes, 7 rows, slots half as long, 16 grains
   in the outer ring, fewer grains on buds and strips. Then `NOTES.md` (its figures are of the old shape), `lessons.yaml`, pictures, spec sheets.

## Commands
From the repository's root. The photo is `f1.jpg` in `training_originals.zip`, release `training-data-v1`, sha256 35a689f6...78f79. It has no
licence line: never commit it or a picture that shows it. Take ONLY that picture out of the archive: the STL is closed to you.

    export SUN_W=/some/scratch; mkdir -p $SUN_W/w $SUN_W/photos        # f1.jpg goes into photos/
    .venv/bin/python agent/pieces/sunflower/measure/part2.py leaf      # one group beside the photo: petal seed leaf bud strip rosette grid wall
    .venv/bin/python agent/pieces/sunflower/measure/pmeas.py           # petal and seed head: refused for wax, cuts, what closing adds (3 min)
    .venv/bin/python agent/pieces/sunflower/measure/bs.py              # the same for bud and strip
    .venv/bin/python agent/pieces/sunflower/measure/win3.py            # openings of the ovals
    .venv/bin/python agent/pieces/sunflower/measure/bandq.py           # band checks without the head (2.5 min)
    setsid nohup bash agent/pieces/sunflower/measure/full.sh NAME &    # the whole ring, all checks, crops; ends with $SUN_W/w/NAME.done
    .venv/bin/python -u tools/sign_record.py sign sunflower=$SUN_W/photos/f1.jpg

`part2.py` takes 0.5 to 4 min a group. Of the full run the build is about 20 to 30 min, the checks 30 min more. A picture of the whole ring beside the checks was killed
for want of memory.

## Traps
- Memory: `valleys.fillings` took 9.9 GB with `CHUNK` 110. 2f549734 sets 40 (same volume and face count on a trial group), yet the whole build still peaks at 10.8 GB. Two heavy jobs at
  once were killed for want of memory: one at a time.
- ef24d064 (`valleys.py`: a stretch without metal stopped the filling; with a test) is new and goes to the lead with 2f549734.
- Checks that turned red before: band thickness at 133 degrees (`SET_BACK`, `LOW`), undeclared wall under 0.45 (`SET_BACK`): run `bandq.py` after
  any change at the shank.
- No `Order.wall_mm` declaration; no limit moved. The smooth filler for `crevices` is awaited from the casting session; ad8cbe99 is NOT it.
- Do not search the repository for `f1.jpg`: `analysis/` answers with notes on the designer's file, and the piece is built from the photo alone.
