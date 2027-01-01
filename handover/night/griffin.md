# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run lines, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- Judge 4 on `78b577e7`: same animal yes, same hand and luxury **not yet**: right forms, but edges like warm wax. **The surface has been recut since; nobody but me has judged it.**
- Recut, forms kept: crest hair stroke by stroke, tuft planes, facets on both ear rims, chevrons on the left ear, eye rings and cheek creases as wires, brow edges, irregular blows below, torn neck end. The left cheek's extra lobe is gone.
- All four castings "castable", nothing failing, 10 of 10 printers (was 9) and 10 of 10 casting machines, signed on merge `d2a4ce8f` (lead's `b91329ae`). Later tips change `castability.py`: sign again after merging.
- For the judges: `sheet_{front,right,left,back}.jpg` (photo beside the 18k metal, same camera), near: `handwork_crest_ears.jpg`, `handwork_face.jpg`, `ruff_back_right.jpg`; what the recut changed: `cut_before_after.jpg`; do the edges survive into the file: `section_18k.png`.

## Metal (25.96 x 18.62 x 19.97 mm; museum 25.4 x 19.1 x 20.6)
| | grams | saved | thinnest, mm | feeders | narrow gap |
|---|---|---|---|---|---|
| 18k | 17.32 | | .26 | 9 | 2.7 mm2, .24 |
| 18k light | 15.53 | 1.79 g, 10.3 % | .27 | 11 | 2.5 mm2, .24 |
| 22k | 21.94 | | .26 | 6 | 2.4 mm2, .23 |
| 22k light | 20.04 | 1.90 g, 8.7 % | .26 | 9 | 2.5 mm2, .24 |

- **Thin edges, 8 or 9 patches under the .5 mm a casting service asks for (it may refuse them): eye rings .26 to .28, crest's point .26 to .29, brow edges .29 to .39, right ear .32 to .36, left ear .40 to .48.**
  They were .48 before the recut. The crest's point and the ear are peaks of solid metal, not walls; the rings are the photo's thin rings. Kept sharp because the judge asked for cut edges.
- The front of the left ear's rim is .60 to .68 mm where the lead asked (was .42). Neck edge: wall .66 mm (18k), .82 (22k), .45 mm in from its end.
- Cut edges, sculpt against 18k file: crest hair .113 / .104 mm high, turning 53 / 49 degrees; brow ridge .287 / .261 mm, 28 / 31 degrees.
- Commands, minutes, memory, sha256: README, "Run". A rubber mould needs cutting round; the narrow gap may fill.
- Way out: a ball of 5.6 mm passes the neck beside the bar. The mouth is a 1.2 mm slot, not a vent.

## Form, measured on the metal
- Outline miss, 95 %: front .24, right .24, left .32, back .47 mm. A fit, not an independent test.
- Ruff scallops, median, gold / metal: .30/.29, .42/.32, .30/.20, .42/.32 mm (front left, front right, back left, back right). Back left was .33: one tiny crest more is counted; its deepest is .74 (gold .65).

## Decisions taken alone
- Eye rings .27 mm wide (.17 stood on a neck and the casting check warned).
- A pinched valley floor behind the left ruff filled by .1 mm at most: it was refused as a nick in the 18k light.
- The neck keeps its casting wall; only its end is bevelled and torn, so it is not as thin as the gold's sheet.

## Not done, not checked
- Shrinkage, sprues, how head and bar are joined (one casting now), any wearable fitting. Order kind "ornament": no check says the size is wearable.
- Holes through the outside were not checked against a photo. Sign-off had no camera.
- The castings are not in git (150 MB each); README's commands write them in 75 minutes, signing takes 42 more.

## Weak
Ear facets and chevrons are more regular than the gold's; its strokes are more broken. The crest's left side is out of focus in the photo. Back outline; chin set by eye.

## Traps
- **The work folder can be older than the code.** Deliver only what a fresh checkout makes; delete old logs and stl first.
- **What rounds an edge is a later step**: fill valleys before cutting. Moves read off the outer skin must stop .35 mm from it, or the hollow gets ledges (161 saw teeth).
- **Nothing heavy beside `cast.py sign`** (10.2 GB).
- A nick may show in one alloy only: run the nick test on all four before signing.
- A feather edge is cured by cutting it back; a thin leaf is thickened as one body along a line.
- After a change in `ears.py` or `tent.py` delete `parts_*.npz`; after one that carries an outline run `sculpt.py W ease`; after any form, `detail.py W` in full.

## Next
Judges 4 and 2. Then a fitting (what is it worn as?), shrinkage, sprues. Method: skill page `agent/skills/animal_heads.md`, points 10 to 14.
