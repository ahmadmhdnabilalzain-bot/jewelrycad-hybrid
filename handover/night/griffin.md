# griffin: gold griffin head after Met 324171 (public domain)

Branch `claude/night-griffin`. Code and sources: `analysis/opus_sculptor_griffin/` (README: run lines, measures, guesses). Pictures: `analysis/night/griffin/`.

## State
- **1 January: both 18k castings of the recut head are signed (castable, nothing failing), in a fresh checkout, on the files it makes; a second one made them again to the last bit. Fresh judges have not seen them.** The lead's five points (`e329fcd8`) are in the metal. Two files signed before were withdrawn: an old `ease.npz`. Before: judges 5 and 6 on the older head, `145fde24`: same piece yes, luxury NOT YET.
- Pictures, photo beside the 18k metal, same camera: `sheet_*.jpg` (one view each), `gold_sides.jpg`, `gold_front_back.jpg`, near: `gold_marks.jpg`, `gold_near.jpg`, before and after: `rolls_and_cuts.jpg`. A simple gold light (`GOLD=1`, `see.py`), not a render.
- **The signed files belong to commit `8ac9de12`. After it only clay, in no metal yet: ruffs of four rolls a side, each a strip with a ridge, a flat lit face and a hard lower edge over a dark floor, and the two lowest rolls traced anew, with blunt tips (`ruffs_try_clay.jpg`: photo, metal now, try).** Outline scallops gold / try, big rolls in order: front picture-left .47 .65 / .50 .53; front picture-right .45 .42 .29 / .59 .61 .22; back left .16 .65 .38 .23 / .35 .81 .57 .39; back right .73 .61 / .76 .52. A roll too many at the front picture-left (.41, the gold .09). What moved more than .1 mm lies in the ruffs and their lowest rolls' undersides. Weak: on the right the top groove ends in a bowl, the gold's runs out into the valley.
- `handwork_*.jpg`, `section_18k.png` belong to the older head.

## Metal (25.99 x 18.58 x 20.16 mm; museum 25.4 x 19.1 x 20.6)
| | grams | saved | wall / at the neck's end | sign-off |
|---|---|---|---|---|
| 18k | 17.66 | | .80 / .66 | castable; 8 masses want a feeder, none severe |
| 18k light | 15.95 | 1.70 g, 9.6 % | .70 / .66 | castable; 10 masses, none severe |
| 22k, 22k light | 22.08, 20.18 | 1.90 g, 8.6 % | .90, .80 / .82 | not made from the last round, not signed: numbers of `e329fcd8` |

- Told on the sheets, for the caster: raised edges under .5 mm (2 and 3 patches, thinnest .26 and .32: eye rings, in the light one also a tip of .32); a gap of .27 mm may fill; a rubber mould needs cutting round.
- The light one was refused first: the hollow's pocket in the right ear's root 2.08 times as deep as wide (2 allowed), a nick of .022 mm in the beak's tip inside. Cured by .1 mm more wall there (`cast.STOUTER`); the outer skin did not move (0.0 mm at 917 000 points).
- Ear rims with their marks: .1 mm under the crest .29 mm at the thinnest (left), .26 (right), under .35 in 16 of 114 and 4 of 67 cuts; .25 mm down .45 or more.
- Bar 1.91 mm thick at the thinnest, a cord up to 2.95 mm goes round it. Way out: a ball of 5.5 mm passes the neck beside the bar; the mouth is a 1.2 mm slot.
- **How it hangs (`hang.py`, a 2 mm cord round the bar, no friction; the engine's `bench/hanging.py` gives the same angles). The signed files: nowhere at rest, the cord runs to an end of the bar, 25 or 38 degrees askew.** With a saddle on the bar's side towards the head (`compose.SADDLE`, our own change, not seen from behind; bar there 1.49 mm): the cord settles by itself from 3.0 mm left to .1 right, holds against a pull up to 20 degrees aslant, 1.2 degrees to the side. But the head still nods 7.1 degrees to the jaw, for the bar stands 1.2 mm nearer the jaw than the centre of gravity: 7.2 in all, 5 allowed, both weights. **Bar .5 mm nearer the crown (`BAR_UP=.5`, off by default, the lead decides): 4.4 and 4.5, passes.** `hanging_bar.jpg`. Earlier "9 degrees" was wrong: the head nods about the bar's middle, not its inner side.
- The engine's pendant check (`bench/bail.py`) does not fit a cord that comes back out of the neck: it pushes a straight chain through. A plain loop turns the head's side to the front; a knot or a ring over the neck turns the crown.
- Outline miss, 95 %: front .28, right .25, left .32, back .50 mm; most 1.13 (left, the inner end of the beak's slit). A fit, not an independent test. Before the last round .24, .24, .32, .47.
- **Ruff scallops, median, gold / metal: front left .30/.22, front right .42/.30, back left .30/.28, back right .42/.20 mm. Worse than before (.29, .32, .20, .32) but for the back left: our outline now counts five to seven rolls a side where the gold shows three or four. The deepest are as deep as the gold's (ours/gold .43/.65, .51/.45, .82/.65, .78/.73).**
- Commands, minutes, memory, sha256: README, "Run".

## Decisions taken alone
- Ordered at 26.0 mm, our own size from the photos' proportions (README, "Size"); against the museum's 25.4 it would miss the .5 mm allowed by .08. The sheet says so.
- Order kind "ornament" (lead's yes): `engine/bench/crossbar.py`, its own commit `7971c0f8`. The 2 mm cord is our choice.
- Eye rings .28 to .29 mm wide, outside within 5 % of the gold's (the gold's own .07 to .31 cannot be cast); the cups are narrower for it.
- A pinched valley floor behind the left ruff filled by .1 mm at most: it was refused as a nick in the 18k light.
- The neck keeps its casting wall; only its end is bevelled and torn, so it is not as thin as the gold's sheet.

## Not done, not checked
- Shrinkage, sprues, how head and bar are joined (one casting now), any wearable fitting. Hanging is worked out, not tried: no body under it, no knots, no stiff cord.
- Holes through the outside were not checked against a photo. Sign-off had no camera.
- The castings are not in git (150 MB each); README's commands write both in 32 minutes, signing takes 24 more.

## Weak
The gold's strokes are more broken; its eye rings are hammered, ours even. The crest's left side is out of focus in the photo. Back outline; chin set by eye.

## Traps
- **The work folder can be older than the code: it happened again on 1 January and cost a round of signing. Sign only files made by a fresh checkout.** `ease.npz` had no key; now it and `parts_*.npz` carry one (all `.py` here, cameras, earlier files) and `sculpt.py W closed` refuses an old one. Deliver only what a fresh checkout makes; delete old logs and stl first.
- **What rounds an edge is a later step**: fill valleys before cutting. Moves read off the outer skin must stop .35 mm from it, or the hollow gets ledges (161 saw teeth).
- **Nothing heavy beside `cast.py sign`** (10.2 GB).
- A feather edge is cured by cutting it back; a thin leaf is thickened as one body along a line.
- After any change of code run `sculpt.py W ease` before `closed` (it says so); after any form, `detail.py W` in full.

## Next
1. Two fresh judges on the signed 18k pair. 22k only if the lead wants it: the commands are in the README.
2. When the cards are in, one round of metal with everything: ruffs, saddle, bar as the lead decides; measure the hanging again on the files; the sheet names the saddle and why. Also the rear lobe's comb cuts end 9 px short of the outline.
3. Later: a fitting, shrinkage, sprues. Method: `agent/skills/animal_heads.md`, points 10 to 15.
