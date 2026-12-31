# ram: gold ram's head, Met 547771 (night of 30 December)

Branch `claude/night-ram`. Form with both judges' last points worked, fine detail laid, solid and hollow through `locks.finish`. Waiting for the judges on the detail.
Look at: `analysis/night/ram/`: four views, `customer_size.jpg`, `detail.jpg` (photo | clay | gold, drawn from the finished solid), `before_after_1.jpg` (photo | judged 9cc5484e | now, form only), `casting_solid.json`, `casting_hollow.json`.
Order and older history: `handover/sessions/ram.md`. Numbers and guesses: `analysis/opus_sculptor_ram/README.md`.

## Done since 9cc5484e
- Judge 1: throat 153 to 157 px wide over front rows 170 to 245, photo 158 to 163, was 126 to 138; sides straight; joint line on the left ear's stalk gone (a hard ramp in the ear's middle line); right horn's hollow before the tip filled up to .13, a small notch stays at the very end (see the front picture).
- Judge 2: ears close to a point under the roll, lower wall leans back (left profile, opening at row 950: 770 to 802, photo 770 to 803); left tip full on its upper edge, blunt; nostril a round hole with a narrower cut; two lumps over the right ear eased.
- Detail as a layer (`detail.py`, `ribs.json`), laid again in 2 min when the form moves: 52 + 54 horn ribs, 8 + 6 ear ribs, 15 rungs, 9 strokes of hair.
- Hollow: tapers into the roots of horns, ears and loop, wall 1.5.

## Numbers
| outline miss mm, median / 90 % / worst | 9cc5484e | now, form |
|---|---|---|
| front | .08 / .36 / 2.76 | .08 / .33 / 2.73 |
| left profile | .05 / .15 / .84 | .05 / .15 / .84 |
| right profile | .09 / .27 / .55 | .09 / .27 / .55 |
| three-quarter | .10 / .29 / 3.52 | .10 / .28 / 3.50 |

| with all detail | solid | hollow |
|---|---|---|
| cm3; g in 18k yellow | 4.28; 66.3 | 3.06; 47.4 |
| `locks.finish` | closed, 1 body, 0 teeth | closed, 1 body, 4 teeth (not refused) |
| thickness, print, clearance, weight, watertight, drains | pass | pass |
| flow | WARN: 3 feeders, 0 severe | WARN: 4 feeders, 0 severe, no abrupt step (was 10 to 11 and 34) |

## Decided
- 15 rungs for the photo's 17 (.6 mm pitch: gold keeps .3 cut and .3 rung). Horn ribs .18 deep, the worn original .03 to .1. Seventh rib of the right ear left out: it lies in a corner too tight to cast.
- Hair band .4 mm lower than the photo's, because our cobra's foot ends that much lower; coarser too (.65 pitch).
- The hollow's two drains (nape, jaw) are in no photo.

## Wrong or weak
- Hair band is the weakest detail: a neat fringe where the photo has a fine, irregular band. A better one needs the cobra's foot .4 mm higher: a form move, not made.
- Not done of judge 2's small list: upper lid over the eye's top edge, cobra's snout still a cushion, step at its foot.
- Ribs are more even than the hand-cut ones; the horns' back ribs are guessed. Inner back of the ears, throat: guesses.
- Three-quarter worst 3.50 is a pinhole the photo shows and our traced outline does not.
- Flow WARN is not cleared: a caster must place the feeders. No casting has been made.

## Traps
- `cams.py`, `horns.py` never again. `arms.py` rewrites `arms.json`.
- `detail.py` and `metal.py` with detail take up to 11 GB: nothing heavy beside them. The .045 field is 2 GB, the finished STL 140 MB: not in the repo, made by the run lines in the README.
- `checks/kit/all.sh` takes 11 min; never two at once.

## Tests after merging the lead's tip
`test_image_sources`, `test_knowledge_agrees`, `test_workflows`, `test_docs_current`, `test_knowledge_pages` pass. `test_know` fails on one question ("how thick must a ring shank be"); the lead's tip alone fails the same way.

## Next
Judges on the detail. On MEND FIRST: form points in `form.py`, then `detail.py`, `metal.py` again (12 min).
