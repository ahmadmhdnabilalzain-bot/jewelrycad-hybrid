# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run line, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- Judge 1 on `ab440fb`: MEND FIRST, five points. **All five and the small ones are worked through; not judged again yet.**
- For the judges: `sheet_{front,right,left,back}.jpg` (3200 px). Photo / judged / now: `before_after_*.jpg`; near: `five_points_near.jpg`, `mouth_and_eyes_near.jpg`; `from_below.jpg`.
  Our light is one fixed light, not the museum's; the ear bowls look too dark in front for that reason (README).
- Found by the picture from below, mended: the chin's locks were chopped in two, no photo shows it.
- **Metal on this form is REFUSED** (18k standard only was run): 18 places need a feeder of their own, a proven file has 13 at most; `ab440fb` had 12 to 15 and passed. Not done: fine work.

## Numbers (built with .07 mm cells)
- Head and bar: one closed body each, 26.0 x 19.8 x 18.5 mm (museum 25.4 x 20.6 x 19.1; why the depth stays: README). 742 mm3, about 14.3 g in fine gold.
- Wall as the gold has it, 5 / 50 / 95 %: .30 / .56 / 1.30 mm; at the neck .25 / .34 / .56. Too thin to cast: see the metal plan.
- Outline miss, 95 %: front .24, right .21, left .29, back .46 mm (judged: .23, .21, .29, .46).
- Nothing else moves: outside brows, fan, beak, eyes, mouth and ruff 99 % of the skin moved under .04 mm against `ab440fb`; .23 % moved more than .1, most .22 (cheek beside the mouth's corners, crest's break).

## What was learned (method page: `agent/skills/animal_heads.md`, "A head sculpted after sharp photos")
One calm ground, every form measured from it once, nothing smoothed after. The way goes by the form: drawn relief for what is seen square on, a body per lock, bowls carved along the sight line, ruled planes for crest and beak. The outline miss goes back into the ground, not into the finished skin.

## Decisions taken alone
- The rule "nothing else moves more than .1 mm" could not hold for the change of method itself: the whole head was laid anew. It held only within the later single steps, and there I looked and measured outlines; I did not run `tools/moved.py` on each.
- Ears and crest are eased broadly (2.2 mm): 1.1 mm fitted the sides .01 to .02 mm better but swelled the ear corners into beads.

## Weak
Tips under the chin show in front on the picture's right half only, the gold shows both; back outline (chin, crest's flank); beak flats wave a little under the fan's rim; hair-fine light line down the valley; fan's pits more even than the gold's; chin set by eye (README).

## Traps
- After a change in `ears.py` or `tent.py` delete `parts_*.npz` in the work folder; after one that carries an outline run `sculpt.py W ease` again.
- A crease broken from cell to cell leaves stairs; a finer grid keeps them.
- Lowering brows by script also took the lids along once: look at the sockets after every change there.
- `facets.even` left a whole mesh per round (14 GB); `cast.py` collects every 3 s: 5.4 GB. The lead mends it.
- `cast.py skin` can refuse: look at the date of the stl before you measure it. An old one gave me wrong numbers once.
- Slim locks: valleys of .06 mm left 300 saw teeth (13 allowed). Cure: join .14, lean .3 instead of .5, valley fill .1: 7 teeth.
- Look from below and behind as well: a side view does not show the chin tips.

## Metal, rehearsed on the OLDER form `ab440fb` (`metal.py` hollow, `way_out.py`, `cast.py` hand-over and sign-off)
| | wall / neck edge / floor | thinnest at neck / lips (1 %) | weight | sign-off |
|---|---|---|---|---|
| 18k standard | .80 / .60 / .50 | .65 / .81 mm | 17.8 g | castable, nothing failing |
| 18k light | .70 / .60 / .50 | .65 / .73 mm | 16.1 g | castable, nothing failing |
| 22k standard | .90 / .75 / .68 | .81 / .77 mm | 22.4 g | castable, nothing failing |
| 22k light | .80 / .75 / .68 | .81 / .84 mm | 20.6 g | castable, nothing failing |

- About 40 minutes from an accepted form to all four signed. The files stay out of git until the form is accepted. No judge has seen the metal; the order kind is "ornament", which has no size rule and no fitting of its own.
- `locks.finish`: 9 to 11 teeth (13 allowed), one closed body. Visible skin against the clay: median .011, 99 % .04 mm. Over .1 mm at .2 % of places: slots under .2 mm wide between locks closed (before and after by eye: no difference).
- Way out: a ball of 5.4 to 5.6 mm passes the neck beside the bar (4.0 is enough for one hole). The mouth is only a 1.1 mm slot, not a vent.
- Then 4 patches were under the .5 mm a caster takes (lip corners .25, ear .45). `metal.py` now thickens them behind the skin (.05 mm outward at most): on the new form 1 patch is left, .48 mm. 4.1 mm2 of gaps under .4 mm may fill.
- **Open: the kind "ornament" has no size rule, so no check says this size is wearable. Open: holes through the outside were not checked against a photo.**
- The hollow's feather edge inside the lips (.24 mm) is taken off in `metal.py`, at least .5 mm behind the outer skin.
- Not done: shrinkage, sprues, how head and bar are joined (now one casting).

## Tool marks, trial (`detail.py`, right ear): `analysis/night/griffin/trial_ear_marks.jpg`
- 20 strokes read off the right photo one by one, 11 on the back and 9 across the rim, .05 to .15 mm deep; no metal is added. The form off the marks stays within .02 mm at 90 % of places (cells .035, evened by .05).
- They must be cut on cells of .035: at .07 a stroke is three cells wide. The whole head at .035 will not fit in memory at once, so patches must be cut and joined: not written.
- The rim's marks take up to .15 from an ear edge that is already the thinnest place.

## Next
1. The judges' GONE or STILL THERE. 2. Metal: 18 feeders down to 13 or fewer (even out the solid lumps: lips' corners, ear roots, chin locks), then all four versions. 3. Detail: hatching on crest and ears, rim notches.
