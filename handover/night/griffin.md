# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run lines, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- **Judges 5 (18k pair) and 6 (22k pair) on `145fde24`: same piece yes, luxury NOT YET.** The gold is cut planes meeting in crisp edges; ours is soft clay with even marks. List under "Next".
- **Since then, 1 January: the whole head recut as planes, folds and steps, clay without marks, sent to the lead, not accepted yet** (`clay_sides.jpg`, `clay_front_back.jpg`, `clay_near.jpg`; the left side alone was accepted at `dbb85ffd`). Code: `left.py`, `right.py`, `forms.py`, `tent.py`. Against the clay before this pass beak, lips, rear crest lobe and the right ear's back moved nowhere more than .1 mm. Nothing of it is cast: the metal below is the older head.
- Recut, forms kept: crest hair stroke by stroke, tuft planes, facets on both ear rims, chevrons on the left ear, cheek creases as wires, brow edges, irregular blows below, torn neck end. The left cheek's extra lobe is gone.
- All four castings "castable", nothing failing, 10 of 10 printers and 10 of 10 casting machines, signed on merge `f030ab06` (lead's `11c1dd7b`). Later tips change `checklist.py`: not signed on those.
- For the judges: `sheet_{front,right,left,back}.jpg` (photo beside the 18k metal, same camera), near: `handwork_crest_ears.jpg`, `handwork_face.jpg`, `ruff_back_right.jpg`; what the recut changed: `cut_before_after.jpg`; do the edges survive into the file: `section_18k.png`.

## Metal (25.96 x 18.62 x 19.97 mm; museum 25.4 x 19.1 x 20.6)
| | grams | saved | thinnest, mm | feeders | narrow gap |
|---|---|---|---|---|---|
| 18k | 17.32 | | .27 | 9 | 2.4 mm2, .23 |
| 18k light | 15.53 | 1.79 g, 10.3 % | .28 | 11 | 2.6 mm2, .24 |
| 22k | 21.95 | | .30 | 6 | 2.6 mm2, .23 |
| 22k light | 20.05 | 1.90 g, 8.7 % | .26 | 9 | 2.6 mm2, .23 |

- **Thin patches, 7 or 8 under the .5 mm a casting service asks for (it may refuse them), are raised edges, no wall: eye rings .27 to .32, crest's point .27 to .30, brow edges .26 to .37, ears .37 to .48.** The same outside reads up to .05 mm apart from one casting to the next: the check's points fall elsewhere. The sheet says so and tells the polisher to spare the rings.
- Least skin over the hollow: 18k .68, 18k light .58, 22k .78, 22k light .68 mm.
- The front of the left ear's rim is .60 to .68 mm where the lead asked (was .42). Neck edge: wall .66 mm (18k), .82 (22k), .45 mm in from its end.
- Cut edges, sculpt against 18k file: crest hair .113 / .104 mm high, turning 53 / 49 degrees; brow ridge .287 / .261 mm, 28 / 31 degrees.
- Commands, minutes, memory, sha256: README, "Run". A rubber mould needs cutting round; the narrow gap may fill.
- Way out: a ball of 5.6 mm passes the neck beside the bar. The mouth is a 1.2 mm slot, not a vent.

## Form, measured on the metal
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
Marks only after the lead's answer to the clay; no casting before that. Merge the lead's newest before the next casting. Done in clay: ruff both sides, cheeks, brows, V, eye rings with a flat disc, right crest lobes, slot by the left ear closed (`NARROW`), chin (seven uneven low locks), left neck fold. Open, mm:
1. Ear rims (`rims.py`): .25 mm under the crest .43 (left), .49 (right) at least; .1 mm under it, where the edge is rolled, .27 and .31: under the .35 asked in 68 of 114 and 19 of 67 cuts.
2. Neck edge, left: a sharp slit where the fold meets the end; open it or close it before metal. Pit in the knot (5.1,-6.0,-.7): not looked at again.
3. Right ruff: small knob at the root of its third ridge. Chin locks and ear bowls' depth are set by eye.
4. Strokes (crest, ears, fan, hairs (5.9,-.8,0)) one by one from the photo: uneven, running out, some raised, no slot under .4. Fewer oval dents, long burnished planes. The old cheek wires, eye hoops and brow cuts are out of `detail.py`; it has not been run since.
Right already: masses, outline, beak, lips, bar, rear crest lobe. Later: a fitting, shrinkage, sprues. Method: `agent/skills/animal_heads.md`, points 10 to 14.
