# cb01: open ring ending in a pavé big-cat head, 18k

Build scripts, traces and pictures of this piece are kept out of the public repository.

## State (2026-12-22 21:19 UTC)
- Judged: round 1 only, **1 of 3** by `agent/JUDGE.md` (2 needed).
- Last signed build (round 3, not judged): **not castable**, 13.45 g, 179 stones (0.8: 55, 0.9: 22, 1.0: 34, 1.1: 20,
  1.2: 10, 1.25: 2, 1.3: 19, 1.4: 9, 1.5: 8), 295 beads, median girdle gap 0.065 mm. The enamel fills and the degenerate
  face of round 1 no longer fail. Two causes are left:
  - `ring.size` 15.97 mm (order 16.23), `band.thickness` 0.347 (limit 0.8), `band.width` 0.6 (0.8), `band.width.head` 0.5
    (0.6): the chin's field reached across the gap and set a filler stone on the band's free end, into the finger hole.
  - `band.thickness.head` 0.29 (limit 0.6): the hole of one stone under the nose cuts the lip's last degree; bare 1.49.
- Lightweight version: not tried, `versions.py` wants the standard one castable first.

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

- A row of four 0.8 mm stones a side round the chin needs a rounded corner (1.45 mm): the wall then steps back from the
  square rim and shows a broad ledge, or the outline is 0.56 mm off. The photo has a square corner with no stone across it.

## Next
1. Coat running on a square chin: five 0.9 mm stones, three on the front and one on each side; both causes above left out
   of the fields. Then sign off again.
2. Look at the picture before a judge pack: muzzle above the lip (a rule of mine had left it bare), rim of the chin clean.
3. Castable: `versions.two_versions` for the lightweight one, or its reason.
4. Not started: openings under the head; the stray step line inside the shank.
Camera: lens 311 mm. Finger hole 16.23 mm. `bead_over_mm` 0.15, `gap_mm` 0.06, `grains` True.
