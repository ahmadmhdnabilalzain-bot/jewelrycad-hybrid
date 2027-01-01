# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run lines, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- **Judges 5 (18k pair) and 6 (22k pair) on `145fde24`: same piece yes, luxury NOT YET.** The gold is cut planes meeting in crisp edges; ours is soft clay with even marks. List under "Next".
- **1 January: head recut as planes, folds and steps; the lead said yes to the clay (`f8380558`) with four mends. Mends, hand marks and four castings are made, measured, NOT signed; sent to the lead for the word before the sign-off.** `gold_sides.jpg`, `gold_front_back.jpg`, `gold_marks.jpg`, `gold_near.jpg`: photo beside the 18k metal, same camera (`GOLD=1`, a simple gold light in `see.py`, not a render).
- The sheets `sheet_*.jpg`, `handwork_*.jpg`, `section_18k.png` and README's sha256 belong to the older head, signed on `f030ab06`.

- Under way after that: one short round the lead asked for (ears' cuts, ruffs, crest's front tuft, no wall under .25 at a notch, cheek smoothed). The code holds it; no metal is made from it yet, so the table and the pictures below are of `e329fcd8`.

## Metal of the new head (25.97 x 18.65 x 20.11 mm; museum 25.4 x 19.1 x 20.6)
| | grams | saved | wall / at the neck's end | casting check | masses wanting a feeder |
|---|---|---|---|---|---|
| 18k | 17.43 | | .80 / .66 | warn: flow only | 8, none severe |
| 18k light | 15.67 | 1.76 g, 10.1 % | .70 / .66 | warn: flow only | 11, none severe |
| 22k | 22.08 | | .90 / .82 | warn: flow only | 6, none severe |
| 22k light | 20.18 | 1.90 g, 8.6 % | .80 / .82 | warn: flow only | 7, none severe |

- Thickness, print, clearance, weight pass in all four; one closed body each, 5 saw teeth (13 allowed). `cast.py check` only, the sign-off has not run.
- Hollow: the guard that holds it .50 mm (18k) or .60 (22k) from the cut outside had nothing to move. Bar 1.77 mm thick.
- **Ear rims with their marks, 18k: .1 mm under the crest .20 mm at the thinnest (right), .27 (left); under .35 in 10 of 67 and 20 of 114 cuts, where a notch or a hammered plane crosses. In clay without marks it was 3 of 114 and none, thinnest .31. At .25 mm down .39 or more everywhere.**
- Commands, minutes, memory, sha256: README, "Run". A rubber mould needs cutting round; the narrow gap may fill.
- Way out: a ball of 5.5 mm (18k) or 5.4 (22k) passes the neck beside the bar. The mouth is a 1.2 mm slot, not a vent.

## Form, measured on the older metal, not again yet
- Outline miss, 95 %: front .24, right .24, left .32, back .47 mm. A fit, not an independent test.
- Ruff scallops, median, gold / metal: .30/.29, .42/.32, .30/.20, .42/.32 mm (front left, front right, back left, back right). Back left was .33: one tiny crest more is counted; its deepest is .74 (gold .65).

## Decisions taken alone
- Eye rings .28 to .29 mm wide, outside within 5 % of the gold's (the gold's own .07 to .31 cannot be cast); the cups are narrower for it.
- A pinched valley floor behind the left ruff filled by .1 mm at most: it was refused as a nick in the 18k light.
- The neck keeps its casting wall; only its end is bevelled and torn, so it is not as thin as the gold's sheet.

## Not done, not checked
- Shrinkage, sprues, how head and bar are joined (one casting now), any wearable fitting. Order kind "ornament": no check says the size is wearable.
- Holes through the outside were not checked against a photo. Sign-off had no camera.
- The castings are not in git (150 MB each); README's commands write them in 70 minutes, signing takes 44 more.

## Weak
The gold's strokes are more broken; its eye rings are hammered, ours even. The crest's left side is out of focus in the photo. Back outline; chin set by eye.

## Traps
- **The work folder can be older than the code.** Deliver only what a fresh checkout makes; delete old logs and stl first.
- **What rounds an edge is a later step**: fill valleys before cutting. Moves read off the outer skin must stop .35 mm from it, or the hollow gets ledges (161 saw teeth).
- **Nothing heavy beside `cast.py sign`** (10.2 GB).
- A feather edge is cured by cutting it back; a thin leaf is thickened as one body along a line.
- After a change in `ears.py` or `tent.py` delete `parts_*.npz`; after one that carries an outline run `sculpt.py W ease`; after any form, `detail.py W` in full.

## Next
1. The lead's word on the pictures; then `cast.py sign` for all four, new sheets, sha256, commands from a fresh checkout.
2. Seen by me, not mended: left ruff's lower feathers flatter and narrower than the gold's; the crest's front lobe rounder than its squared tuft; the left ear's chevrons more even than the gold's.
3. Later: a fitting, shrinkage, sprues. Method: `agent/skills/animal_heads.md`, points 10 to 14; to add: a row of strokes must be one relief, each groove as wide as the distance to the next, or it reads as stamps (`comb` in `detail.py`).
