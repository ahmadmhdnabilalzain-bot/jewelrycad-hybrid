# cb01: open ring ending in a pavé big-cat head, 18k

Build scripts, traces and pictures of this piece are kept out of the public repository.

## State (2026-12-22 20:21 UTC)
- Last **signed** round (the one judged): not castable, 13.5 g as built, 170 stones, median girdle gap 0.075 mm. Judges
  **1 of 3** by `agent/JUDGE.md` (2 needed).
- It failed on: band 0.303 mm thick and 0.5 mm wide at the chin tip (limit 0.6); 8 enamel fills in solid metal; 1
  degenerate STL face.
- Round in work, not signed, not judged. A trial coat of it: 175 stones (0.8: 45, 0.9: 28, 1.0: 28, 1.1: 26, 1.2: 10,
  1.3: 18, 1.4: 13, 1.5: 7), 305 beads, 112 grains, median gap 0.067 mm, no crevice, `machines.no_route` empty.

## What the readers named wrong
1. Mouth and chin (WRONG, all 3): lip line melted, chin barely paved, lower part a bare rounded shelf. Wanted: crisp
   gold-rimmed lip, clear mouth line, squared chin paved to its lower edge with a row of about 5-6 round stones.
2. Beads (WRONG 1, WEAK 2): large balls stand proud and roughen the outline. Wanted: low flush grains.
3. Cheek and muzzle (WEAK, all 3): bare gold below the eye, before the ear, along the jaw.
4. Band's free end (WEAK, all 3): flattened top, nicked outline, ragged recesses (one reader: an open hole and a torn pit).
5. Smaller: lid line too thick and blunt, lashes short and thick, a stray step line inside the shank, openings under the
   head missing.

## Tried
- Camera: `camera.refine` moved the lens from 311 to 805 mm for overlap 0.955 -> 0.960; kept 311 mm (the traces were
  made with it) and A lined up.
- `grains=True`/'round' over the whole head: bead clutter. `gap_mm` .07 without 'round' reads more as stones.
- A recut of the chin rim flattened its front and lost stones.
- `bead_over_mm` was not obeyed on small stones (0.15 asked, 0.28 stood proud): fixed in `bench/pave.py`.

- Hull patches over the pits in the band's free end: worse, they left rings. A closing (grow 0.8 mm, shrink 0.8 mm), a
  plug between the side faces and one smoothing gave a clean end; the two recesses are then cut anew.
- A raised wire round the eye plate: reads as a frame the photo does not have. Only smoothed now.
- Enamel sunk 0.03 mm to hide ragged edges: sign-off refuses it. Cut each cell with a clean tapered groove and take the
  fill as exactly what was cut out.
- `warp` was not needed: `face.check` finds all 9 creases within 0.05 to 0.18 mm and the marks within 0.23 mm (one mark is
  hidden behind the lip). Chance is high (54 to 98 %), so the overlay decides, not the percentages.

## Next
1. Coat running on the new jaw: four 0.8 mm stones a side round a squared chin, on a 0.2 mm base rim. Then sign off and
   `judging.pack`.
2. Look at: last degree of the upper lip (0.24 to 0.52 mm in the trial, limit 0.6; its underside is flatter now), jaw row,
   bare gold beside the bridge.
3. Not started: openings under the head; the stray step line inside the shank still shows.
Camera: lens 311 mm. Finger hole 16.23 mm. `bead_over_mm` 0.15, `gap_mm` 0.06, `grains` True.
