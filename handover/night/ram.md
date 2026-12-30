# ram: gold ram's head, Met 547771 (night of 30 December)

Branch `claude/night-ram`. The form in clay, no ribs or rungs yet. The two judges' list on ebc70ef8 is worked; waiting for the same two: READY or MEND FIRST.
Look at: `analysis/night/ram/` (photo | clay | clay in the photo's light; four views, `customer_size.jpg`; `before_after_1/2.jpg` = photo | judged state ebc70ef8 | now).
Order and older history: `handover/sessions/ram.md`. Numbers and guesses: `analysis/opus_sculptor_ram/README.md`.

## Done, by the judges' points
1. Eyes: bead raised, one cut round it, deepest under the brow, open into the tear; no outer ring, no bridge.
2. Ears: pointed leaf, V fold at the head, upper edge overhangs, thin lower edge, small filed faces at the tip.
3. Right horn root: spur and both nicks gone, matches the left. 4. Line over the nose and the dome's edge gone.
5. Left horn tip: underside runs straight into a round tip, no cap. Mouth line one soft line, nose corner round.
6. Forehead: soft cross edge before the cobra's foot; folds beside the foot gone; foot set back onto the outline.
7. Also: hood one cord; nostril head narrower; right facet starts without a shoulder; lobe crease eased; lumps in the horn-ear gap smaller.

## Numbers (mm, judged ebc70ef8 -> now)
| outline miss, median / 90 % / worst | judged | now |
|---|---|---|
| front | .08 / .31 / 2.67 | .08 / .36 / 2.76 |
| left profile | .05 / .14 / .84 | .05 / .15 / .84 |
| right profile | .09 / .28 / .55 | .09 / .27 / .55 |
| three-quarter | .10 / .28 / .52 | .10 / .29 / 3.52 |

Size 36.05 x 36.8 x 30.4 (recorded W 36); 4.30 cm3. One closed body as built; merging equal points still pinches a few edges.
Metal step tried on this very form (`metal.py`), solid and hollow: `locks.finish` 0 teeth, closed; thickness, print, clearance, weight, watertight pass.
That was before the merge of the lead's tip 368ba76, whose `locks.finish` works the grid twice as fine (2.2 M faces). After it: solid the same passes, 1 min check;
hollow NOT proven: its `locks.finish` had not ended after 25 min (9 GB). Give it a longer run, or `hollowed` a rounder inner skin.
Flow WARN, not cleared: solid 2 feeders; hollow (2.85 cm3) 10 to 11 feeders and 34 abrupt steps. This is a trial, no sign-off: the detail comes first.

## Wrong or weak
- Three-quarter worst 3.52 is new: a pinhole between right horn and ear, .12 mm2. The photo shows it at the same place (crop px 1190,1100), our traced
  outline does not hold it. The trace was not changed to suit; so the number stays.
- Front 90 % .31 -> .36, worst 2.76 at the opening beside the left ear, where the museum's wire and white padding lie.
- Horn tips in front: left median .08 -> .16, right .14 -> .19 (worst .36 -> .47): the price of the rounder tips.
- Brow edge over the -x eye up to .3 off the photo pairs (was .25). Hood at row 380 5.68 for 5.89.
- A nick of about .08 where the mouth line meets the outline, right profile; a smaller one left.
- Right horn's facet, inner outline in three-quarter: .3 to .4 inside the photo. Waist under the ear not worked.
- Inner lip of the -x ear still lies partly beside its hollow. Fine marks on the cobra's cords; the detail pass must clear them.
- Backs, throat and wire-hidden places are guesses.

## Traps
- `cams.py`, `horns.py` never again. `arms.py` rewrites `arms.json` (20 s).
- `checks/kit/stage.py` caches every stage (200 MB each) in `CACHE`: clear it now and then. Photos in `PHOTOS`, not in the repo.
- `checks/kit/all.sh` takes 11 min; never two at once: both write the same files.
- Smooth edges only after the places traced in photos have been hit, else "sight lines miss the clay".

## Next
1. Judges. On MEND FIRST only their spots. 2. On READY detail: horn ribs, cobra rungs (about .6 pitch), ear ribs, hair band. 3. `metal.py` again, castable sign-off.
