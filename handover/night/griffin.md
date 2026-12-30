# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run line, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- Two judges said MEND FIRST on `c03035a` and gave ten points. **All ten are worked through; the new sheets are not judged yet.** My own look: every point better, the rest under "Weak".
- For the judges: `sheet_{front,right,left,back}.jpg` (3200 px). Photo / judged state / now: `before_after_*.jpg`, enlarged in `ten_points_near.jpg`.
  Our light is one fixed light, not the museum's; the ear bowls look too dark in the front view for that reason (README).
- Not done: fine work (one trial). Metal is rehearsed on this state, to be run again on the accepted form.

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
Back outline (it is form, not the neck's cut end: chin tips .2 to .4 too low and the crest's flank .3 short, where front and back photo disagree); shield's far grooves run out early; a trace of an arc on the beak above the lip; the ledge under the left eye a little hard from the front; the brows' faces end softly; chin tips set by eye (README).

## Traps
- After a change in `ears.py` or `tent.py` delete `parts_*.npz` in the work folder; after one that carries an outline run `sculpt.py W ease` again.
- A crease broken from cell to cell leaves stairs; a finer grid keeps them.
- Lowering brows by script also took the lids along once: look at the sockets after every change there.
- `facets.even` leaves a whole mesh per round in a reference cycle: a whole head ran out of memory at 14 GB. `cast.py` collects every 3 s: 5.4 GB. For the owner of `engine/bench/facets.py`.
- Look from below and behind as well: a side view does not show the chin tips.

## Metal, rehearsed on `ab440fb` (`metal.py` hollow, `way_out.py`, `cast.py` hand-over and sign-off)
| | wall / neck edge / floor | thinnest at neck / lips (1 %) | weight | sign-off |
|---|---|---|---|---|
| 18k standard | .80 / .60 / .50 | .65 / .81 mm | 17.8 g | castable, nothing failing |
| 18k light | .70 / .60 / .50 | .65 / .73 mm | 16.1 g | castable, nothing failing |
| 22k standard | .90 / .75 / .68 | .81 / .77 mm | 22.4 g | castable, nothing failing |
| 22k light | .80 / .75 / .68 | .81 / .84 mm | 20.6 g | castable, nothing failing |

- About 40 minutes from an accepted form to all four signed. The files stay out of git until the form is accepted. No judge has seen the metal; the order kind is "ornament", which has no size rule and no fitting of its own.
- `locks.finish`: 9 to 11 teeth (13 allowed), one closed body. Visible skin against the clay: median .011, 99 % .04 mm. Over .1 mm at .2 % of places: slots under .2 mm wide between locks closed (before and after by eye: no difference).
- Way out: a ball of 5.4 to 5.6 mm passes the neck beside the bar (4.0 is enough for one hole). The mouth is only a 1.1 mm slot, not a vent.
- Open warnings: 4 patches under the .5 mm a caster takes: the lip corners (.25) and the lower edge of the ear on the head's left (.45). **They are visible form: decide in the form round.** 12 to 15 masses need a feeder of their own (none severe). 3.6 mm2 of gaps under .4 mm may fill.
- The hollow's feather edge inside the lips (.24 mm) is taken off in `metal.py`, at least .5 mm behind the outer skin.
- Not done: shrinkage, sprues, how head and bar are joined (now one casting).

## Tool marks, trial (`detail.py`, right ear): `analysis/night/griffin/trial_ear_marks.jpg`
- 20 strokes read off the right photo one by one, 11 on the back and 9 across the rim, .05 to .15 mm deep; no metal is added. The form off the marks stays within .02 mm at 90 % of places (cells .035, evened by .05).
- They must be cut on cells of .035: at .07 a stroke is three cells wide. The whole head at .035 will not fit in memory at once, so patches must be cut and joined: not written.
- The rim's marks take up to .15 from an ear edge that is already the thinnest place.

## Next
1. The judges' GONE or STILL THERE. With it the lead's own remark on the front: the fan should start higher between the brows and be wider at its top, and the brows end there in one clear break. 2. Detail: hatching on crest and ears, rim notches. 3. Metal: `metal.py`, `way_out.py`, `cast.py` again.
