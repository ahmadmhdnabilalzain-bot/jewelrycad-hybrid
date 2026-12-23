# rehearsal_r3: pair of granulated hoop earrings with domed rows (18k yellow, 14 x 17 mm)

## Next
1. **Round 4 passes the card, 2 of 3**, on the exact delivered files; standard 14.63 g, lightweight 10.04 g the pair. The
   same design has moved between 2 of 3 and 1 of 3 before, so it is near the edge.
2. All three readers: domes too small and too round (make them broader and flatter), granules in ruled rows, disc rim
   smoother than the photo's teeth, hoop a little slim.
3. `bench.repeats` now sizes each bump by what SHOWS (pixels standing over the skin round it, above the soft foot). On the
   delivered build it flags the crosswise neck row as too small (0.73); the other rows read 0.89 to 0.93, inside the limit,
   though readers called them small too. Not rebuilt. `FOOT_SHARE` was set by eye on this piece's render.
4. Wearing: a soldered ear post on the back, leaning 50 degrees from the face so the front view does not show it. **Not tried on an ear**; 5 to 7 g on a post needs a wide friction back. No hinge any more.
5. Printers 4 of 10 accept it (casters 10 of 10). No slit filling (METHOD step 6): castable without.

The text below describes rounds 1 to 3 (hinged post across a gap, slit filling); round 4 closed the hoop, added the
crosswise dome row, round rim beads and shaken granules, and dropped both.

## What it is (read on the photo)
Per earring: a thick oval hoop (superellipse section); single rows of low domes round both faces and two shorter rows on the
outer side; two collars of domes; a granulated bulb at the bottom; an end disc with a plain wire and a ridged beaded rim.
No stones. The two of the photo are one shape (solved as two views of it, mean miss 3 px).

## Decided, not seen
- Wearing: a hinged 0.9 mm post across a gap low on the left side, which the disc hides in the photo's view.
- The back face mirrors the front. The two earrings are identical (the form is its own mirror image).
- Lightweight: the hoop hollow with a 0.70 mm wall and two 1.6 mm holes on the back face.

## Results (both weights, both side by side)
| | first full result (minute 23) | after the root fixes (round 3) |
|---|---|---|
| castable, standard / light | yes / yes | yes / yes |
| grams the pair, standard / light | 17.86 / 11.20 | 13.46 / 8.90 |
| printers that accept it, of 10 (standard / light) | 4 / not recorded | 5 / 5 (round 2: 9 / 7) |
| casters that accept it, of 10 | not recorded | 10 / 10 |
| readers (card, 2 of 3 passes) | 0 of 3 | 2 of 3 before the last slit filling, **1 of 3 on the delivered files** |
| main WRONG | see-through opening, granules, front domes, domes beside disc (EXTRA: hinge slot) | arm end at the disc, neck dome band, bulb shape |

Round 2 in between: 0 of 3, all on one element (dome rows packed into a cluster). Round 3 (slits filled to 0.10 mm) passed
2 of 3; three fresh readers on the delivered files (0.13 mm) passed it 1 of 3. The shape differs by microns, so this is
mostly readers differing: take the piece as on the edge, not as passed. `sign_off.json` holds the reading of the delivered
files.

Root fixes, each with its test: `engine/bench/openings.py` (see-through openings against the photo, line in METHOD),
`engine/needles.py` (a zero-area face the STL repair could not flip, one call in `export.clean_for_stl`).

## Run
```
uv run python engine/bench/cutout.py <photo> <cut.png>
PYTHONPATH=engine uv run python agent/pieces/rehearsal_r3/build.py <cut.png> <out> standard|light
```
Builder: 635 to 703 s and 5.1 to 6.2 GB peak a weight (4 cores). The photo stays out of git (CC0, Cleveland Museum of Art 1920.251).
