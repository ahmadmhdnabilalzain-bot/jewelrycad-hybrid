# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run lines, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- Judge 4 on `78b577e7`: same animal yes, same hand and luxury **not yet**: right forms, but edges like warm wax. **The surface has been recut since; the lead finds it the best of the project, no judge has seen it.** After the lead's look: ears traced tooth by tooth, eye rings flat bands.
- Recut, forms kept: crest hair stroke by stroke, tuft planes, facets on both ear rims, chevrons on the left ear, cheek creases as wires, brow edges, irregular blows below, torn neck end. The left cheek's extra lobe is gone.
- All four castings "castable", nothing failing, 10 of 10 printers and 10 of 10 casting machines, signed on `84e7aaa5` (lead's `7d4cb77e`); signing again on merge `f030ab06` (lead's `11c1dd7b`, sheet names both ears): 18k passed, the others still running. Pictures not redrawn yet.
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
- A nick may show in one alloy only: run the nick test on all four before signing.
- A feather edge is cured by cutting it back; a thin leaf is thickened as one body along a line.
- After a change in `ears.py` or `tent.py` delete `parts_*.npz`; after one that carries an outline run `sculpt.py W ease`; after any form, `detail.py W` in full.

## Next
Judges 4 and 2. Then a fitting (what is it worn as?), shrinkage, sprues. Method: skill page `agent/skills/animal_heads.md`, points 10 to 14.
