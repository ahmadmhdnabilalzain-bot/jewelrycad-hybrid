# rehearsal_r3: pair of granulated hoop earrings with domed rows (18k yellow, 14 x 17 mm)

## Next
1. **The card is not passed on the delivered files: 1 of 3.** Two WRONG things to correct:
   the arm's blunt end above the disc (the ear gap; it shows from the photo's camera), and the crosswise band of big domes
   missing above the granules, with the bulb reading narrower for it.
2. Granules: break the regular grid. Disc rim: round beads, not radial ribs.
3. Hinge: the post, pin and seat are drawn by hand, **not proven to move or hold**. `bench.hoop_closure` was tried (commit
   `da2e72e`, reverted): gap 203 to 265 degrees, hinge at the far end, disc relieved along the arm's sweep, swings free;
   but its knuckles show in the photo's view. Hinge at the disc end: the gap's relief cuts the end in 5 pieces. A thicker
   end, or a hinge hidden under the disc, is needed.
4. Printers: five refuse a 0.07 mm V cut that slit filling does not touch. Likely cause, not tested: dome blend 0.07 mm.
5. `bench.repeats` with `rows.json` (marks of the left earring, in `bench.cutout`'s pixels) names the missing neck row:
   run it on every change to the domes, before a reader.
6. `bench.crevices.close` takes about 9 minutes a casting of 1.4 M faces. Here it added 0.37 mm3 (5.8 mg) and castability did
   not need it (round 1 was castable without). Still missing in the base: a fast, local version of it.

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
