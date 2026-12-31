# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run line, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- Judge 1 on `ae8d3e5`: same piece YES, MEND FIRST on two points, fan and ruff; the rest of the form stands. **Both and the two minor ones are worked through; not judged again yet.**
- For the judge: `sheet_{front,right,left,back}.jpg`; photo / judged / now: `fan_and_ruff_near.jpg`, `before_after_*.jpg`. (`five_points_near.jpg`, `from_below.jpg` show older rounds against `ab440fb`.)
- **Metal on this form: 18k standard castable, nothing failing**, under the lead's new casting rules (merged). The other three alloys, fine work: not done.

## Numbers (built with .07 mm cells)
- Head and bar: one closed body each, 26.0 x 20.0 x 18.5 mm (museum 25.4 x 20.6 x 19.1; why the depth stays: README). 745 mm3, about 14.4 g in fine gold.
- Wall as the gold has it, 5 / 50 / 95 %: .30 / .56 / 1.34 mm; at the neck .26 / .34 / .55. Too thin to cast: see the metal plan.
- Outline miss, 95 %: front .25, right .21, left .29, back .50 mm (judged: .24, .21, .29, .46).
- Ruff's scallops, median mm, gold / judged / now: front left .30/.15/.24, front right .42/.23/.32, back left .30/.17/.21, back right .42/.08/.17 (`scallop.py`).
- Outside panel, ruff, chin and the place under the right eye nothing moved over .03 mm.

## What was learned (method page: `agent/skills/animal_heads.md`, "A head sculpted after sharp photos")
One calm ground, every form measured from it once, nothing smoothed after. The way goes by the form: drawn relief for what is seen square on, a body per lock, bowls carved along the sight line, ruled planes for crest and beak. The outline miss goes back into the ground, not into the finished skin.

## Decisions taken alone
- The rule "nothing else moves more than .1 mm" could not hold for the change of method itself: the whole head was laid anew. It held only within the later single steps, and there I looked and measured outlines; I did not run `tools/moved.py` on each.
- Ears and crest are eased broadly (2.2 mm): 1.1 mm fitted the sides .01 to .02 mm better but swelled the ear corners into beads.

## Weak
Ruff on the back's right side still flatter than the gold; tips under the chin show in front on the picture's right half only; back outline (chin, crest's flank); beak flats wave a little; chin set by eye (README).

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
- **On the newest form, 18k standard:** 0 teeth, 17.8 g, 12 feeders (16 allowed; it was 18 with 13 allowed, cured by lighter lumps inside the lips' corners). `metal.py` thickens lips and ear edge behind the skin. One warning: the narrow ring round the picture's right eye cup is .22 mm at its crest (visible form, left alone; decide at the detail stage). 2.7 mm2 of gaps under .4 mm may fill.
- **Open: the kind "ornament" has no size rule, so no check says this size is wearable. Open: holes through the outside were not checked against a photo.**
- The hollow's feather edge inside the lips (.24 mm) is taken off in `metal.py`, at least .5 mm behind the outer skin.
- Not done: shrinkage, sprues, how head and bar are joined (now one casting).

## Tool marks, trial (`detail.py`, right ear): `analysis/night/griffin/trial_ear_marks.jpg`
- 20 strokes read off the right photo one by one, 11 on the back and 9 across the rim, .05 to .15 mm deep; no metal is added. The form off the marks stays within .02 mm at 90 % of places (cells .035, evened by .05).
- They must be cut on cells of .035: at .07 a stroke is three cells wide. The whole head at .035 will not fit in memory at once, so patches must be cut and joined: not written.
- The rim's marks take up to .15 from an ear edge that is already the thinnest place.

## Next
1. The judge's word on fan and ruff. 2. All four alloys on the accepted form. 3. Detail: hatching on crest and ears, rim notches, hammered surface.
