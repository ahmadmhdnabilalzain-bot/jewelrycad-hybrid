# ram: gold ram's head, Met 547771 (night of 30 December)

Branch `claude/night-ram`. The judges' round (brow and eyes, cobra, ribs, ears, hollow) is in and was signed; a second round is open, see Now.
**SIGNED again at aeeff31f, with the form of eac4025f: standard 66.1 g, lightweight 51.8 g with its plugs; both castable, nothing failing, 10 of 10 printers and 10 of 10 casting machines. Waits for the judges.**
Look at `analysis/night/ram/`: four views, `customer_size.jpg`, `detail.jpg` (photo | clay | gold), `before_after_1.jpg` (photo | 0f8ef7fc | now): SOLID, the hollow one has the same skin.
Close in gold: `cheek_gold.jpg`, `eyes_recut.jpg` (photo | 6cfa5ab3 | now | now in gold), `stripes.jpg` (cd991d05 | now). `hollow_inside.jpg`: drains and cuts. `feeding.jpg`: both on their sprues. `casting_*`, `feeding_*.json`: bare and on sprues.
## Now
- Calmed after the lead's look at cd991d05: the triangle before the eyes, the brow's end, the facets by nostril and mouth, both sides. 1.3 % of the skin moved over .1 mm, at most .32; eyes unmoved, outline miss as before.
- The first signing of this form was REFUSED for the lighter weight: the nape's plug showed from below and above (1.86 and .31 mm2). Its drain now sits 3 mm lower, 8 mm from the jaw's; no judged view meets a plug. Check untouched.
- Sprues: the cobra's neck one sits .8 mm higher and 1 mm to the viewer's right; of five plans the only one that passed both weights on two states of the form.
- `judge3_places.jpg` is older (photo | 0460a761 | 6cfa5ab3): its eyes and cheeks are not today's.
- CORRECTION: "PASS on its sprues" for the piece signed on 30 December at 22:26 was measured on an earlier form.
- Weak: no short groove between nose and mouth (two tries were ragged, left out); a tiny pinch where the brow meets the horn; cobra's foot lacks the knobbed corners; lower horns' last ribs not measured to the tip.

Order and older history: `handover/sessions/ram.md`. Numbers and guesses: `analysis/opus_sculptor_ram/README.md`.

## Done since 0f8ef7fc
Brow corners, sockets, eyes and gutters; cobra's snout, saddle and mouth; ribs up to both ears; right horn's root ribs apart; lower horns round cords; right ear's edge; hair band, ladder foot, horn tips, nostrils, mouth cuts, sun disc, loop, lump behind the right ear.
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
| g in 18k yellow | 66.1 | 51.8 with plugs |
| `locks.finish` | closed, 1 body, 0 teeth | closed, 1 body, 0 teeth |
| thinnest wall / spot / gap, mm | 1.26 / .95 / .31 | 1.18 / .96 / .32 |
| casting check on its sprues | PASS (8 sprues) | PASS (5 sprues) |
| bare piece | flow WARN: 2 masses want a feeder | flow WARN: 3 |

sha256 and the build line: NOTES.md there, point 10; run in this repository, not in a fresh clone. The gap of .31 is the cut between lid and ball of one eye.

## Decided
- The bare piece must warn: the check asks for feeders and there are none on it. `metal.fed` joins piece, sprues and runner and runs the same unchanged check.
- All sprues sit on the back, the horns' two on the plain inner side; right one moved nearer to the ear's joint, which stayed unfed.
- Delivered as it hangs, 49 degrees out of the museum's front view; both drains lie against the chest.
- The delivery check refused the hollow once, for the word "join" in a remark about the wall. The rule stays; the remark now says the head is one casting and the plugs are turned from rod.

## Wrong or weak
- Hair band straighter and more like a comb than the photo's. Cobra's head softer. A short run of ribs fades under the right ear in the front view.
- On sprues the largest mass left is .29 mm3 (solid) and .13 (hollow), the limit .5; small changes of form flip this check, so run it again after any.
- Horns' back ribs, inner back of the ears, throat: guesses. Three-quarter worst 3.46 is a pinhole our traced outline lacks.
- Sprues are 4.4 to 6 mm thick and leave large places to file. No casting has been made.

## Traps
- `cams.py`, `horns.py` never again. `arms.py` rewrites `arms.json`. Nothing heavy beside `metal.py` or the build (12.6 GB).
- A clean sign-off can still hide a hook: read `machines.measures` spot and gap against the last version.

## Next
The judges' answer. After any change of form run `build.py` again.
