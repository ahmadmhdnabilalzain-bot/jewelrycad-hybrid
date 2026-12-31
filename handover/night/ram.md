# ram: gold ram's head, Met 547771 (night of 30 December)

Branch `claude/night-ram`. 840a4cb3 is with judges 1 and 2, the form is frozen. Since then only metal: sprues, drains and the engine's own sign-off.
**`agent/pieces/met547771`: standard 66.7 g and lightweight 52.1 g both castable, nothing failing, 10 of 10 printers, 10 of 10 casting machines** (NOTES.md there; 50 min, 13.5 GB, alone).
Look at: `analysis/night/ram/`: four views, `customer_size.jpg`, `detail.jpg` (photo | clay | gold), `before_after_1.jpg` (photo | 2f0e0d2d | now, 15 places): SOLID, the hollow one has the same skin.
`hollow_inside.jpg`: HOLLOW, drains and cuts. `feeding.jpg`: both on their sprues, places named. `casting_solid.json`, `casting_hollow.json`: bare piece; `casting_*_on_sprues.json`, `feeding_*.json`: with sprues.
Order and older history: `handover/sessions/ram.md`. Numbers and guesses: `analysis/opus_sculptor_ram/README.md`.

## Done since 2f0e0d2d
- Cobra's ladder: fine raised rungs (.11) on the breast's own level between soft rails, first ones faint, raised pad as the lowest field. No sunk ground, no slots, no frame.
- Brow: the crease in front of the eye is a wide soft fold that dies away before the bridge, both sides.
- Eyes: ram's, one uneven hollow under the upper lid, no ring; cobra's, an irregular bead in an off-centre soft socket.
- Ears: small soft nub at each tip instead of cut facets; right ear one upper curve; no slivers or forked rib in the opening.
- Horns: full ribs from the root and up under the ears, no loose grooves.
- Left gap: the square block was our own filler; round now. The thin web (.64) between left horn and ear stalk is gone, the .31/.33 mm gaps are closed.
- Hollow: wall 2 mm (was 1.5), thinner at three roots, lips of the drains rounded.

## Numbers
| outline miss mm, median / 90 % / worst | 2f0e0d2d | now, form |
|---|---|---|
| front | .08 / .33 / 2.70 | .08 / .33 / 2.68 |
| left profile | .05 / .15 / .84 | .05 / .14 / .84 |
| right profile | .09 / .27 / .55 | .09 / .26 / .55 |
| three-quarter | .10 / .28 / 3.46 | .10 / .28 / 3.46 |

Ear tips in the front photo: ours x 15 and 1365, photo 16 and 1365 px. 1.2 % of the skin moved more than .1 mm, all in the places above, most .56 (left gap).

| with all detail | solid | hollow |
|---|---|---|
| cm3; g in 18k yellow | 4.31; 66.7 | 3.36; 52.1 |
| `locks.finish` | closed, 1 body, 0 teeth | closed, 1 body, 0 teeth |
| thinnest 1 % | 1.2 mm | 1.3 mm |
| narrow gaps, abrupt steps | none | none |
| casting check on its sprues | PASS (7 sprues) | PASS (5 sprues) |
| bare piece, no sprues | flow WARN: 2 masses want a feeder | flow WARN: 1 (2 in the sign-off's frame) |

## Decided
- The bare piece must warn: the check asks for feeders and there are none on it. `metal.fed` joins piece, sprues and runner and runs the same unchanged `castability.analyse`.
- The horns' sprues stand on their plain inner side, off every rib. The solid one needs one more, at the loop's foot.
- Delivered as it hangs: 49 degrees out of the museum's front view; both drains lie against the chest.
- The hollow's wall was called 2 mm; measured it is 1.9, and 1.4 where drawn thinner at three roots. The order declares 1.4 and the engine holds it to that; it refused the drain low on the jaw (1.19 mm beside it), which moved 2.5 mm up.
- One change of the frozen skin: a groove's crumb behind the right ear's stalk, refused by `bench.nicks`, is gone: .036 mm, within 1 mm of it; nothing else moved (.00001).
- All sprues sit on the back. The hollow's drains (nape, jaw, 2.2 mm, in no photo) are closed with a gold plug, soldered or laser welded, filed flush, polished.
- Cobra's foot sits .4 mm lower than the photo's: the hair band already lies close under it.

## Wrong or weak
- Not done: the right profile's horn edge is not calmer: .065 mm (left .061; bare form .048 and .020).
- Hair band lower and plainer than the photo's. Horns' back ribs, inner back of the ears, throat: guesses. Cobra's snout still a cushion.
- Three-quarter worst 3.46 is a pinhole the photo shows and our traced outline does not.
- Sprues are 4.4 to 5.5 mm thick and leave large places to file. No casting has been made.

## Traps
- `cams.py`, `horns.py` never again. `arms.py` rewrites `arms.json`.
- `detail.py` and `metal.py` with detail take up to 11 GB: nothing heavy beside them. Field and STL are not in the repo, made by the run lines in the README.
- `form.Clay.facet`: a negative `off` leaves more gold. `checks/kit/all.sh` takes 11 min; never two at once.

## Tests after merging the lead's tip
`test_image_sources`, `test_knowledge_agrees`, `test_workflows`, `test_docs_current`, `test_knowledge_pages`, `test_know` pass on 1e98a482 merged. That tip looks harder for narrow gaps: all four casting checks and `final_check` were run again with it, same verdicts, no gap.

## Next
The judges' answer. Then the lead's four on the form: left profile's ear a clear small cone with a bright tip; hair band higher; cobra's snout; right profile's horn edge. After any change of form run `build.py` again.
