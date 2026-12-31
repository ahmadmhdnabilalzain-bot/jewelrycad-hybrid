# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run lines, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- Judge 1 on `f657e183`: **the form stands.** The card's four repairs and my own two (fan rays to the rim, ruff less even, tips less blunt) are done.
- Hand work done as an own last layer (`detail.py`: 78 strokes read off the photos, 2092 soft hammer blows, seeded): crest ribs, ear cuts, rim notches, hammered skin.
- Metal in four versions, hollow; all four signed "castable", nothing failing, on the merge `af22b482` (lead's tip of 13:18 UTC). **Hand work and metal have not been judged by anyone but me.**
- For the judges: `sheet_{front,right,left,back}.jpg` (photo beside the 18k metal, same camera), near: `handwork_crest_ears.jpg`, `handwork_face.jpg`, `ruff_back_right.jpg`. All drawn from the 18k metal, not from the clay. (`five_points_near`, `from_below`, `ten_points_near`, `trial_ear_marks` show older rounds.)

## Metal (25.99 x 18.46 x 19.91 mm; museum 25.4 x 19.1 x 20.6)
| | grams | saved | thinnest edge, mm | printers | feeders | narrow gap |
|---|---|---|---|---|---|---|
| 18k | 16.65 | | .48 left ear | 9 of 10 (detail .14) | 12 | 1.3 mm2, .20 |
| 18k light | 14.90 | 1.75 g, 10.5 % | .48 left ear | 9 of 10 (.15) | 13 | 1.3 mm2, .27 |
| 22k | 21.22 | | .47 left ear | 9 of 10 (.13) | 10 | 1.2 mm2, .25 |
| 22k light | 19.29 | 1.94 g, 9.1 % | **.35 right ear tip**, .47 left ear | 9 of 10 (.16) | 12 | 1.1 mm2, .27 |

- All 10 casting machines accept each. Commands, minutes, memory, sha256: README, "Run". Made from a fresh checkout; 18k three times, in two checkouts, the same to the last bit.
- Notes that stay: edges under the .5 mm a casting service asks for (table: it may refuse them); one printer refuses the finest detail; the narrow gap may fill; a rubber mould needs cutting round.
- Metal under the graver's cuts, least: .71 / .67 / .71 / .71 mm.
- Way out: a ball of 5.4 to 5.6 mm passes the neck beside the bar. The mouth is a 1.2 to 1.4 mm slot, not a vent.

## Form, measured on the metal
- Outline miss, 95 %: front .25, right .25, left .31, back .48 mm. A fit, not an independent test.
- Ruff scallops, median, gold / metal: .30/.24, .42/.34, .30/.33, .42/.33 mm (front left, front right, back left, back right).

## Decisions taken alone
- Eye cup crest was .22 mm: ring made .1 mm wider, now at the pool's .3 mm floor for a supported edge; the warning is gone.
- Feather edges inside the lips cut back up to .15 to .3 mm behind the skin.
- The slit in the back rim is closed in the metal. Hatching between the brows is not built.
- "Nothing else moves over .1 mm" could not hold when the form was laid anew; in the later steps I measured outlines, not `tools/moved.py` each time.

## Not done, not checked
- Shrinkage, sprues, how head and bar are joined (one casting now), any wearable fitting. The order kind is "ornament": no size rule exists, so no check says the size is wearable.
- Holes through the outside were not checked against a photo. Sign-off had no camera.
- Files of the castings are not in git (150 MB each); README's commands write them, 40 minutes, signing 30 more.

## Weak
Back outline (chin, crest's flank); chin set by eye; the fan's lower edge fades before the eye (judge: may stay); crest ribs are fewer and softer than the gold's.

## Traps
- **The work folder can be older than the code.** Mine was, and the metal I had signed could not be made again. Deliver only what a fresh checkout makes.
- A cut that stops dead at its box's edge leaves a seam: .03 mm in the hollow, in one alloy a nick the sign-off refuses. Fade it out.
- **Nothing heavy beside `cast.py sign`** (11.8 GB): drawing pictures at the same time got it killed.
- Delete the old `s_*.log` and stl before a run; I read stale numbers twice.
- A feather edge is cured by cutting it back. Thickening moved the thin tip on (.36 to .31), and again at the right ear's tip (.33 to .27): taken back.
- A thin leaf is thickened as one body along a line; one swelling per spot looks like finger joints.
- The narrow-slot filling of `cast.py` took a third of the fan's depth: `FAN` keeps it out.
- After a change in `ears.py` or `tent.py` delete `parts_*.npz`; after one that carries an outline run `sculpt.py W ease`.
- Judge the metal, not the clay: skin, filling and thickening change what one sees.

## Method (skill page `agent/skills/animal_heads.md`, "A head sculpted after sharp photos", points 10 to 12)
Hand work as its own last layer, read off the photo stroke by stroke, a line ends in an edge or fades; judged on the metal.

## Next
Judges 1 and 2 on the whole piece. Then: a fitting (what is it worn as?), shrinkage, sprues.
