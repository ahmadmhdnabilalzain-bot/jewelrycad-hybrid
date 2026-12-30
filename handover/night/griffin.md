# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run line, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- All seven regions of the old judges' list are built again, by another way (below). **Not judged.** Fine work (hatching, notches, tool marks) and metal NOT begun; `locks.finish` and the castable sign-off NOT run.
- For the judges: `sheet_{front,right,left,back}.jpg` (3200 px, photo and ours, same camera). Photo / before (`eba9245`) / after: `before_after_*.jpg`.
  Our light is one fixed light, not the museum's; the ear bowls look too dark in the front view for that reason (README).

## Numbers (built with .07 mm cells)
- Head and bar: one closed body each, no air shut in. 26.0 x 19.8 x 18.6 mm (museum 25.4 x 20.6 x 19.1; why the depth stays: README). 749 mm3, about 14.5 g in fine gold.
- Wall, 5 / 50 / 95 %: .30 / .56 / 1.36 mm; at the neck .26 / .34 / .54. The gold's own rim is .2 to .35. This is thin for casting: to settle at the metal step.
- Outline miss, 95 %: front .23, right .26, left .31, back .45 mm. **A little worse than before** (.18, .23, .27, .43): the old clay was eased onto the outlines last, and that melted its forms. The limit set for the front (.24) holds.

## What was learned (method page: `agent/skills/animal_heads.md`, "A head sculpted after sharp photos")
One calm ground, every form measured from it once, nothing smoothed after. The way goes by the form: drawn relief for what is seen square on, a body per lock, bowls carved along the sight line, ruled planes for crest and beak. The outline miss goes back into the ground, not into the finished skin.

## Decisions taken alone
- The rule "nothing else moves more than .1 mm" could not hold for the change of method itself: the whole head was laid anew. It held only within the later single steps, and there I looked and measured outlines; I did not run `tools/moved.py` on each.
- Ears and crest are eased broadly (2.2 mm): 1.1 mm fitted the sides .01 to .02 mm better but swelled the ear corners into beads.

## Weak
Ear corners rounder than the gold's three small planes; wrinkles under the right ear's root; shield grooves run out early; ruff on the photo's left a little narrow; the ten tips under the chin are set by eye.

## Traps
- After a change in `ears.py` or `crest.py` delete `parts_*.npz` in the work folder; after one that carries an outline run `sculpt.py W ease` again.
- A crease broken from cell to cell leaves stairs; a finer grid keeps them.
- Lowering brows by script also took the lids along once: look at the sockets after every change there.
- Look from below and behind as well: a side view does not show the chin tips.

## Next
1. Two fresh judges on the four sheets. 2. Mend what they name, one form at a time. 3. Detail: hatching on crest and ears, rim notches. 4. Metal: `locks.finish` (branch `claude/master-b-sculpting-surface`), neck wall, castable sign-off.
