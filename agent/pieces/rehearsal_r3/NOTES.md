# rehearsal_r3: pair of granulated hoop earrings with domed rows (18k yellow, 14 x 17 mm)

## Next
1. Neck above the granules: add the crosswise row of big domes from the disc to the front row (the one WRONG left, 1 reader of 3).
2. Granules: break the regular grid; all three round-3 readers call it too regular. Domes slightly larger on the lower right.
3. Hinge: the post, pin and seat are drawn by hand and **not proven to move or hold**. `bench.hoop_closure` landed on the
   base while this piece was being built; use it and drop `closure*` / `hinge_parts` from `build.py`.
4. Printers: five refuse a 0.07 mm V cut (0.04 to 0.07 mm deep) that slit filling does not touch. Likely cause, not
   tested: the dome blend went from 0.14 to 0.07 mm for crisper domes. Try 0.10 to 0.14.
5. `openings.compare` still names the far earring's narrow opening (about 2 times the photo's; no reader named it).
6. `bench.crevices.close` takes about 9 minutes a casting of 1.4 M faces; it is most of the build time.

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
| readers (card, 2 of 3 passes) | 0 of 3 | 2 of 3 |
| main WRONG | see-through opening, granules, front domes, domes beside disc (EXTRA: hinge slot) | neck dome row (1 reader) |

Round 2 in between: 0 of 3, all on one element (dome rows packed into a cluster). The readers saw round 3 as built with
slits under 0.10 mm filled; the final build fills to 0.13 mm (microns of difference, not read again).

Root fixes, each with its test: `engine/bench/openings.py` (see-through openings against the photo, line in METHOD),
`engine/needles.py` (a zero-area face the STL repair could not flip, one call in `export.clean_for_stl`).

## Run
```
uv run python engine/bench/cutout.py <photo> <cut.png>
PYTHONPATH=engine uv run python agent/pieces/rehearsal_r3/build.py <cut.png> <out> standard|light
```
Builder: 635 to 703 s and 5.1 to 6.2 GB peak a weight (4 cores). The photo stays out of git (CC0, Cleveland Museum of Art 1920.251).
