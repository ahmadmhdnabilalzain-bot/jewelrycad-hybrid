# rehearsal_r5: where it stands, 2 January 2027, 01:30 UTC (WIP, NOT signed)

Branch `claude/night-piece-2`. `sign_off.json` is the record of an OLDER form; it proves nothing about this one. NOTES.md is older than
this page where they differ (stones, end bars, beds).

## FIRST: the front casting is refused
Full check, standard, part `arc` alone: 19 masses need their own feeder, 20 to 22 hot spots over 4 grid poses, the limit is 16. The old form had
11. So one of this round's changes did it; WHICH is not measured. Suspects: closed beds under 18 rubies and 10 white stones (their light holes are
gone), the floors under the heads. Look where the hot spots lie (`castability.check_flow`, its list `hot`) before changing anything. Likely cure, not tried:
core from behind, out of sight; never by taking from the seen side. All else of the arc passes: pegs 0, walls, edges, 9 printers, a casting route, facets 2.64, no nicks.
The arms have the same changes: expect the same there. Their light versions stood at 14 and 15 already.

## The six points of the lead's look (museum views _1, _4, _5)
| point | state | where, figures |
|---|---|---|
| 1 rubies | done, seen in front.jpg, view_5.jpg | lab-grown ruby (`ruby`), own outline between cushion and oval (`body.RUBY_OUTLINE`); 18 of 4.5 x 3.3, 8 of 3.4 x 2.7 on the arms, 3 of 3.8 x 2.7 on the clasp; bed closed and even, gold. Dome stands 0.58 over the bars; photo _1, right arm: 0.46 |
| 2 white stones | done, same pictures | cubic zirconia, cushion outline turned 45 degrees, flat, table 0.8: 10 of 3.1 (was 2.6), 4 of 2.5 on the arms, 12 pears 3.6 x 2.9; beds closed and plated white (`body.bright`), as the silver foil under old stones. Frame 0.5; the photo says 0.35, refused by the wall rule |
| 3 ears | done, ears.jpg | `lions._ear`: one closed bud, 12 pleats 0.13 deep, blunt tip, nothing free |
| 4 inside | done in both weights' code, wrist.jpg | `lions.cavity`: floor 0.7 standard, 0.55 light (`body.Walls.floor`), 1.0 at the slot's rim; slot 2.1 wide, round end, rim rounded 0.45; heel sloped 0.85 (`lions.HEEL`). Thinnest measured on one head: 0.66 and 0.50 |
| 5 facets | done, clasp.jpg, end_bar.jpg | chain wire 40 sides (was 16), links 96, clasp collars 120, balls by size (`body.segments`) |
| 6 black floors | done, text | build.py Work 6: black rhodium by brush or pen, where; white rhodium on the white stones' beds; no liver of sulphur |

Also: hinge and end bar flowers are fluted buds (`body.bud`, photo _5); eyes at the arm ends chamfered.

## Castings (11) and grams, 18k yellow, standard
| part | before the six points | now |
|---|---|---|
| arc | 40.8 | 41.78 |
| arm_left, arm_right | 20.17, 20.36 | 20.69, 20.88 |
| clasp_box, clasp_tongue | 3.78, 1.24 | 3.90, 1.24 |
| endbar_left, endbar_right | 1.78 each | 1.85 each |
| flower_front_left, _right | 0.16 each | 0.21 each |
| flower_back_left, _right | 0.11 each | 0.11 each |
| together | 90.4 | 92.8 |

The change is all of this round together, not the floors alone: closed beds and the buds add, too. Light weight: NOT built in this form.
Right-hand end bar and flowers are counted as their left twins.

## Proven, standard weight, this form
- walls (`check_hollow_walls`) and thin edges (`check_feather_edges`): pass for each different casting alone (8 of 11; the other three are mirrored twins)
- the whole, by the full check: built 92.82 g, 55 stones, 11 castings; pegs 0; facets p95 2.68 (limit 5); assembly, split and setter: nothing refused;
  closures: nothing refused (pins go in, clasp held by 0.25 mm, strain 0.32 % of 0.42 % hardened, screws 0.021 play)
- `test_clasp.py` 3 of 3; 55 stones; `making.yaml` passes the lead's checker against a made-up record
- tool change `check.py` (ends cast in files of their own), f7907ad0: five test files exit 0

## Not proven (open before signing)
- standard: feeders, printers, casting route, facets and nicks of the ten castings other than the arc: the full check was stopped at 01:25
- light: everything, and what it loses to the eye beside the standard one
- true walls (`engine/castability.py` true_walls, 0.25 mm) on both written files, and `final_check.check_drain`
- The way out of the heads for wax, investment and polish: each hollow is one space, open to the slot, to the rail and to its twin; by the form, no drain check read yet
- `FEEDERS` in build.py: figures of the OLD form. Put in the measured ones
- merge the lead's tip and `claude/night-how-made` at 322de60a (making.py, test_making.py), then run that test on the signed record
- NOTES.md: stones, 11 castings, end bars cast, closed beds; guessed: mouth inside, bead count, ears between two heads
- then two judges

## Commands (from the repository's root) and how long they take
- full check, both weights: `.venv/bin/python -u agent/pieces/rehearsal_r5/full_check.py` : over 1 hour a weight is likely: in the standard one the build took 13 min, the questions on the whole 8 more, the single castings were not through after 30; one weight: add `standard` or `light`
- pictures: `.venv/bin/python agent/pieces/rehearsal_r5/pictures.py data/r5_pictures` : build 9 to 12 min, then about 1 min each
- clasp: `cd engine; PYTHONPATH=.:../agent/pieces/rehearsal_r5 ../.venv/bin/python ../agent/pieces/rehearsal_r5/test_clasp.py` : 2 min
- signing: `.venv/bin/python tools/sign_record.py sign rehearsal_r5` : 1 hour for the standard weight, the light one after it
- the museum's views: the address in photo.yaml with _1, _2, _4, _5, _6 in place of _2. Our name _1 is the file `_2.jpg`, our _0 and _5 are one picture

## Traps
- Needs 10 GB and more: nothing heavy beside it, or the system kills one of the two without a word.
- A stone face on face with its bed is drawn grey: keep `AIR`.
- `check_hollow_walls` names only the worst place. Test the small castings alone first: seconds, not 15 minutes.
- 120 sides on a thin rod gave the tongue a feather edge; take `body.segments`.
- A bud's ribs shut in a hollow without `core` in `body.bud`.
- Mirror names: in the front picture the left arm lies on the right.
- `engine/bench/test_solids.py` fails on this branch for another piece (`met451068/shape.py:add`), not for this one.

## The other two
- rehearsal_r4: last changes (1309c466, 7d07274f) never built or tested. Then: its test_bangle.py, feeders per half (limit 16), walls in both weights, one line where the 13 and 18 g come from, pictures with hinge and clasp from both sides to the lead, sign.
- rehearsal_r6: thin walls, 14.2 mm2, at (-0.9, 13.8, 5.7), (1.5, 13.9, 5.7), (-1.0, 14.7, 5.5). Not begun.
