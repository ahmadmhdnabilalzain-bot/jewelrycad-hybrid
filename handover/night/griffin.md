# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run line, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- Two judges said MEND FIRST on `c03035a` and gave ten points. **All ten are worked through; the new sheets are not judged yet.** My own look: every point better, the rest under "Weak".
- For the judges: `sheet_{front,right,left,back}.jpg` (3200 px). Photo / judged state / now: `before_after_*.jpg`, enlarged in `ten_points_near.jpg`.
  Our light is one fixed light, not the museum's; the ear bowls look too dark in the front view for that reason (README).
- Not done: fine work (one trial), metal (planned), `locks.finish`, castable sign-off.

## Numbers (built with .07 mm cells)
- Head and bar: one closed body each, 26.0 x 19.8 x 18.5 mm (museum 25.4 x 20.6 x 19.1; why the depth stays: README). 741 mm3, about 14.3 g in fine gold.
- Wall as the gold has it, 5 / 50 / 95 %: .30 / .56 / 1.30 mm; at the neck .24 / .34 / .54. Too thin to cast: see the metal plan.
- Outline miss, 95 %: front .23, right .21, left .29, back .46 mm (judged: .23, .26, .31, .45). The front's limit is .24.

## What was learned (method page: `agent/skills/animal_heads.md`, "A head sculpted after sharp photos")
One calm ground, every form measured from it once, nothing smoothed after. The way goes by the form: drawn relief for what is seen square on, a body per lock, bowls carved along the sight line, ruled planes for crest and beak. The outline miss goes back into the ground, not into the finished skin.

## Decisions taken alone
- The rule "nothing else moves more than .1 mm" could not hold for the change of method itself: the whole head was laid anew. It held only within the later single steps, and there I looked and measured outlines; I did not run `tools/moved.py` on each.
- Ears and crest are eased broadly (2.2 mm): 1.1 mm fitted the sides .01 to .02 mm better but swelled the ear corners into beads.

## Weak
Back outline; shield's far grooves run out early; a trace of an arc on the beak above the lip; the ledge under the left eye a little hard from the front; the brows' faces end softly; chin tips set by eye (README).

## Traps
- After a change in `ears.py` or `tent.py` delete `parts_*.npz` in the work folder; after one that carries an outline run `sculpt.py W ease` again.
- A crease broken from cell to cell leaves stairs; a finer grid keeps them.
- Lowering brows by script also took the lids along once: look at the sockets after every change there.
- Look from below and behind as well: a side view does not show the chin tips.

## Metal, planned (`metal.py`; the outer skin is untouched, only the hollow is made anew)
| | wall | neck edge | pool's floor | thinnest at neck / lips (1 %) | volume | weight |
|---|---|---|---|---|---|---|
| 18k | .80 | .60 | .50 | .65 / .84 mm | 1139 mm3 | 17.7 g |
| 22k | .90 | .75 | .68 | .81 / .94 mm | 1253 mm3 | 22.3 g |

- Floors: `karat_min_dimensions.csv` `min.wall.*.derived`; .8 is the pool's aim for an outside wall (`workshop.yaml`), up to .2 goes in polishing. Densities 15.5 and 17.8. Head and bar as one closed body, .07 mm cells.
- No wall of the hollow is under the floor (18k, checked at .1 cells: 200 of 21877 places are under .5, none of them backed by the hollow). They are outer relief: ear edges, eye rings (.17 mm wide) and lids, a few lock edges. A new hollow cannot cure these; the FORM or the mark must give. **Open, for the form round after the judges.**
- Core and vents: the neck lets a ball of 5.5 mm (18k) or 5.1 mm (22k) through beside the bar: over the pool's 4.0 for one hole alone, so no drilled vent is needed. The mouth is a second way out, but only a .8 mm slot, under 2.0: do not count it as the vent. Cast the bar apart and solder it in: the neck then opens wider. The slit in the rim is closed in this version, it would fill.
- Not done: `locks.finish`, the castable sign-off, shrinkage, sprues.

## Tool marks, trial (`detail.py`, right ear): `analysis/night/griffin/trial_ear_marks.jpg`
- 20 strokes read off the right photo one by one, 11 on the back and 9 across the rim, .05 to .15 mm deep; no metal is added. The form off the marks stays within .02 mm at 90 % of places (cells .035, evened by .05).
- They must be cut on cells of .035: at .07 a stroke is three cells wide. The whole head at .035 will not fit in memory at once, so patches must be cut and joined: not written.
- The rim's marks take up to .15 from an ear edge that is already the thinnest place.

## Next
1. The same two judges, point by point GONE or STILL THERE; twice STILL THERE means another way for that form. 2. Detail: hatching on crest and ears, rim notches. 3. Metal: `locks.finish` (branch `claude/master-b-sculpting-surface`), neck wall, castable sign-off; its table above was made on the judged state, measure again.
