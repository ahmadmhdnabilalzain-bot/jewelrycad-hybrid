# ram: gold ram's head, Met 547771 (night of 30 December)

Branch `claude/night-ram`. The judges' round (brow and eyes, cobra, ribs, ears, hollow) and two more rounds are in, see Now.
**SIGNED at feb7d9ab with the judges' third list: standard 66.1 g, lightweight 51.9 g with its plugs; both castable, nothing failing, 10 of 10 printers and 10 of 10 casting machines. Judged; mend first, see Next. The clay on this branch is newer and NOT signed.**
Look at `analysis/night/ram/`: four views, `customer_size.jpg`, `detail.jpg` (photo | clay | gold), `before_after_1.jpg` (photo | 0f8ef7fc | now): SOLID, the hollow one has the same skin.
Close in gold: `cheek_gold.jpg`, `eyes_recut.jpg` (photo | 6cfa5ab3 | now | now in gold), `stripes.jpg` (cd991d05 | now). `hollow_inside.jpg`: drains and cuts. `feeding.jpg`: both on their sprues. `casting_*`, `feeding_*.json`: bare and on sprues.
## Now
- Calmed after the lead's look at cd991d05: the triangle before the eyes, the brow's end, the facets by nostril and mouth, both sides. 1.3 % of the skin moved over .1 mm, at most .32; eyes unmoved, outline miss as before.
- The first signing of this form was REFUSED for the lighter weight: the nape's plug showed from below and above (1.86 and .31 mm2). Its drain now sits 3 mm lower, 8 mm from the jaw's; no judged view meets a plug. Check untouched.
- Third round (all three judges: same piece, luxury not yet): both eyes cut free all round and the viewer's-left one set back, fringe of upright strokes, comma nostrils, mouth line, ear root, calm ducts. `round3_eyes.jpg`, `round3_fringe_nose_ear.jpg` (photo | clay | gold). .6 % of the skin moved over .1 mm, outline as before.
- Sprues: solid one under the jaw (7 mm) for the nose; light one at the cobra's neck 4.2 mm.
- `judge3_places.jpg` is older (photo | 0460a761 | 6cfa5ab3): its eyes and cheeks are not today's.
- CORRECTION: "PASS on its sprues" for the piece signed on 30 December at 22:26 was measured on an earlier form.

Order and older history: `handover/sessions/ram.md`. Numbers and guesses: `analysis/opus_sculptor_ram/README.md`.

## Done since 0f8ef7fc
Brow corners, sockets, eyes and gutters; cobra's snout, saddle and mouth; ribs up to both ears; right horn's root ribs apart; lower horns round cords; right ear's edge; ladder foot, horn tips, nostrils, mouth cuts, sun disc, loop, lump behind the right ear.
Hollow: tapered plug bores, nape hole 1.5 mm lower, no room lower than 1 mm, order of the plugs on the spec sheet.
Found in gold before signing and mended: a kink between right brow and horn, a hook at the left brow's crease, beads in the rib valleys, and a free-hanging hook of .27 mm on the right lid.

## Numbers
| outline miss mm, median / 90 % / worst | 0f8ef7fc | now, form |
|---|---|---|
| front | .08 / .33 / 2.68 | .08 / .33 / 2.67 |
| left profile | .05 / .14 / .84 | .05 / .14 / .84 |
| right profile | .09 / .26 / .55 | .08 / .26 / .55 |
| three-quarter | .10 / .28 / 3.46 | .10 / .28 / 3.46 |

| sign-off | solid | hollow |
|---|---|---|
| g in 18k yellow | 66.1 | 51.9 with plugs |
| `locks.finish` | closed, 1 body, 1 tooth (14 allowed) | closed, 1 body, 1 tooth (14 allowed) |
| thinnest wall / spot / gap, mm | 1.17 / .97 / .36 | 1.24 / .95 / .39 |
| casting check on its sprues | PASS as drawn, 2 of 4 orders (8 sprues) | PASS from the kept file 4 of 4; from the signed STL WARN 2 of 2 |
| bare piece | flow WARN: 3 masses want a feeder | flow WARN: 2 |

sha256 and the build line: NOTES.md there, point 10; run in this repository, not in a fresh clone.

## Decided
- The bare piece must warn: the check asks for feeders and there are none on it. `metal.fed` joins piece, sprues and runner and runs the same unchanged check.
- All sprues sit on the back, the horns' two on the plain inner side; right one moved nearer to the ear's joint, which stayed unfed.
- Delivered as it hangs, 49 degrees out of the museum's front view; both drains lie against the chest.
- The delivery check refused the hollow once, for the word "join" in a remark about the wall. The rule stays; the remark now says the head is one casting and the plugs are turned from rod.

## Wrong or weak
- Hair band more even than the photo's. Cobra's head softer. A short run of ribs fades under the right ear in the front view.
- Near its limit the casting check on sprues turns on rounding: the same rods united in four orders gave light 4 passes, solid 2 (.76 mm3 at the nose tip, .63 behind the hood, limit .5). CORRECTION: the light one's signed STL, same shape, volume and sprues, gives WARN in 2 of 2 (1.85 mm3 at the right horn, 1.0 at the loop): the noise is larger than the limit, for both weights. The form before, without these nostrils, failed 1 of 2. One PASS there proves little.
- NEW, CLAY ONLY, not in the signed files (they are feb7d9ab): the side of the face before both eyes turned to the front (`SIDE`, `turn`), `round3_eyes.jpg`. Lid, duct's far edge and rim now .03 to .15 mm off the two photos in the mean (were .13 to .63); skin moved 2.6 %, at most .65, outlines as before. Rest: the ball's front tip lies .3 (viewer's left) and .5 (right) too deep; lifted there it became a snout outside the outline, taken back. After the lead's look: the viewer's-left brow runs out to the lid's corner in one line (.05 mm off the photo, was .2), both balls flatter with a dent a third of their length, in both photos at the same place; its depth, .14 mm, is our reading. In gold it still reads as a ringed pit. Next build, with the judges' list (lead's word): a slow fall, only the lower edge crisp, no kink in the ball's edge from the front; if still a pit, half the depth (`DENT_SIZE`). Next: room back behind the eye, metal, one signing from a fresh checkout.
- `analysis/night/ram/sprue_orders.py` runs the sprue check in several orders. `agent/pieces/met547771/making.yaml`: for the guide. Judge 3 (eea3d341, eyes left out): yes expected once the eyes sit. For the next build: viewer's-left eye .2 mm inside the brow, gap near .3; the line under the hair: lip round, ends fading into the horns. `tools/sign_record.py` calls `build()` only, so what `main()` writes (plug STL, customer card) is missing there: the sheet now carries sizes and the customer's words itself and names no file.
- Horns' back ribs, inner back of the ears, throat: guesses. Three-quarter worst 3.46 is a pinhole our traced outline lacks.
- Sprues are 4.4 to 6 mm thick and leave large places to file. No casting has been made.

## Traps
- `cams.py`, `horns.py` never again. `arms.py` rewrites `arms.json`. Nothing heavy beside `metal.py` or the build (12.6 GB).
- A clean sign-off can still hide a hook: read `machines.measures` spot and gap against the last version.

## Next
**`agent/pieces/met547771/NEXT.md`**: the judges' joint list on eea3d341 (solid: same piece yes, luxury no), where it is in the code, commands, durations. Measuring scripts: `analysis/night/ram/kit/`.
