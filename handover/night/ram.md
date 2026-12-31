# ram: gold ram's head, Met 547771 (night of 30 December)

Branch `claude/night-ram`. Form stands (both judges); the detail layer is laid anew after their verdict on db866a3e ("pressed on by machine"). Solid and hollow through `locks.finish`. Waiting for the judges.
Look at: `analysis/night/ram/`: four views, `customer_size.jpg`, `detail.jpg` (photo | clay | gold, drawn from the finished solid), `before_after_1.jpg` (photo | db866a3e | now, ten places), `casting_solid.json`, `casting_hollow.json`.
Order and older history: `handover/sessions/ram.md`. Numbers and guesses: `analysis/opus_sculptor_ram/README.md`.

## Done since db866a3e
- Ears: 10 and 9 ribs side by side from the rim to under the upper edge, .23 crest to valley, fading at the top; no free ends.
- Ladder: 17 raised rungs as in the photo, .59 pitch, joined to both cords; cords down into the foot.
- Hair band: 9.1 mm from horn to horn (was 9 loose bars), 25 strokes, .1 deep, a thin line under it.
- Horns: narrow cuts, broad low ribs, to the tips, raised cord along the inner face. Teeth on the outline .061 left, .066 right (5 to 95 %; bare form .020 and .048); wished for .05.
- Lids over the eyes, hollow in the eyeballs, right tear narrower, cobra's eye oval, softer ear facets, thread at the left horn root gone, gap over the right ear filled smooth, nostril cut thins out.
- Way, spacing and depth vary, seeded. Fine beads on the steep ribs, made by the finishing, found and cured (edges turned over 20 degrees in the right ear: 54 to 5 per thousand).

## Numbers
| outline miss mm, median / 90 % / worst | db866a3e | now, form |
|---|---|---|
| front | .08 / .33 / 2.73 | .08 / .33 / 2.70 |
| left profile | .05 / .15 / .84 | .05 / .15 / .84 |
| right profile | .09 / .27 / .55 | .09 / .27 / .55 |
| three-quarter | .10 / .28 / 3.50 | .10 / .28 / 3.46 |

| with all detail | solid | hollow |
|---|---|---|
| cm3; g in 18k yellow | 4.30; 66.7 | 3.08; 47.8 |
| `locks.finish` | closed, 1 body, 0 teeth | closed, 1 body, 3 teeth (not refused) |
| thickness, print, clearance, weight, watertight, drains | pass | pass |
| flow | WARN: 2 feeders, 0 severe | WARN: 6 feeders, 0 severe, no abrupt step |

## Decided
- The cobra's foot stays: the band already lies close under it, so it sits .4 mm lower than the photo's.
- Ear opening end-on left as it is: measured equal to the photo in the left profile (row 950: 770 to 802, photo 770 to 803); .3 mm would leave the photo's line.
- The hollow's two drains (nape, jaw) are in no photo.

## Wrong or weak
- Not done: cobra's snout still a cushion; the right ear's upper edge still has a slight swell before the tip in three-quarter; the left gap's straight edge is not rounded.
- Hair band is lower and plainer than the photo's. Horns' back ribs, inner back of the ears, throat: guesses.
- Three-quarter worst 3.46 is a pinhole the photo shows and our traced outline does not.
- Flow WARN is not cleared, and the hollow now asks for 6 feeders (4 before): a caster must place them. No casting has been made.

## Traps
- `cams.py`, `horns.py` never again. `arms.py` rewrites `arms.json`.
- `detail.py` and `metal.py` with detail take up to 11 GB: nothing heavy beside them. The .045 field is 2 GB, the finished STL 140 MB: not in the repo, made by the run lines in the README.
- `checks/kit/all.sh` takes 11 min; never two at once.

## Tests after merging the lead's tip
`test_image_sources`, `test_knowledge_agrees`, `test_workflows`, `test_docs_current`, `test_knowledge_pages` pass. `test_know` fails on one question ("how thick must a ring shank be"); the lead's tip alone fails the same way.

## Next
Judges on the detail. On MEND FIRST: form points in `form.py`, then `detail.py`, `metal.py` again (12 min).
