# ram: gold ram's head, Met 547771 (night of 30 December)

Branch `claude/night-ram`. Form only, in clay; no ribs, no rungs, no metal. The judges' ten points are worked; waiting for the same two: GONE or STILL THERE.
Look at: `analysis/night/ram/` (photo | clay | clay in the photo's light; four views, `customer_size.jpg`; `before_after_1/2.jpg` = photo | judged state 62154b7 | now).
Order and older history: `handover/sessions/ram.md`. Numbers and guesses: `analysis/opus_sculptor_ram/README.md`.

## Done, by the judges' points
1. Bridge rolls into the cheek, second ridge gone, brow firm only to its corner; forehead on both profiles' outline (it stood up to .4 proud).
2. Loop one calm face, rolled edges, no trench, ring or ripple. 3. Eye an almond in thin lids, one cut at the front corner.
4. Horn roots one soft line. 5. Ears flare from the head, turned-over lip at the bowl's inner end, round tips.
6. Horn ends: flat facet, one ridge, fades in; neck under the right ear full on its inner side. 7. Comma nostrils, mouth line fades in the middle.
8. Cobra: narrower snout, cord to the eye, slim stem without a box, foot a rolled lip. 9. Disc slimmer, on a low band. 10. Small openings rounded, back of loop one curve, jaw straight.

## Numbers (mm, judged state -> now)
| outline miss, median / 90 % / worst | judged | now |
|---|---|---|
| front | .08 / .30 / 2.70 | .08 / .31 / 2.67 |
| left profile | .05 / .19 / .41 | .05 / .14 / .84 |
| right profile | .11 / .35 / .58 | .09 / .28 / .55 |
| three-quarter | .09 / .28 / .74 | .10 / .28 / .52 |

Size 35.7 x 36.8 x 30.4; 4.31 cm3. One body, every edge shared by two faces (as built; merging equal points pinches a few, as before).

## Wrong or weak
- Front worst 2.67 did not go away with the rounding: it sits at the opening beside the left ear, where the museum's wire and white padding lie.
- Left profile worst .41 -> .84: one place under the chin where horn and jaw meet (crop px 671,1255).
- Right horn: tip in front median .05 -> .14; upper arm worst .21 -> .31, outer edge .19 -> .26; neck's outer edge under the ear still .2 to .3 narrow.
- Nose ball about .1 to .2 proud in both profiles, the lower lip as much short in the left one. The widest place of the brow .66 too high (was .58).
- Hood at row 380 5.62 for 5.89 (was 5.65). Hood foot reaches about .3 lower in front than the photo's.
- Bowl of the ear seen end-on: the hollow still shows beside the leaf; so it does in the photo, but there softer.
- Turn from throat to hood is still a fairly firm tone line in front. Backs, throat and wire-hidden places are guesses.
- Castability not checked at all: no wall, no gap, no `locks.finish`.

## Traps
- `cams.py`, `horns.py` never again. `arms.py` rewrites `arms.json` (20 s).
- `checks/kit/stage.py` caches every stage (200 MB each) in `CACHE`: clear it now and then. Photos in `PHOTOS`, not in the repo.
- `checks/kit/all.sh` takes 11 min; do not start a second one: both write the same files.
- `Clay.meet` and a late soft cut leave creases far from the place: move the form's own curve instead.

## Next
1. Judges. On STILL THERE only their spots. 2. On READY detail: horn ribs, cobra rungs (about .6 pitch), ear ribs, hair band. 3. `locks.finish`, castable sign-off.
