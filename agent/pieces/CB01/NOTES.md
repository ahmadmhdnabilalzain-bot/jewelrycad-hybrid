# cb01: open ring ending in a pavé big-cat head, 18k

Build scripts, traces and pictures of this piece are kept out of the public repository.

## State (2026-12-22 22:17 UTC)
- Judged by `agent/JUDGE.md`: round 1 **1 of 3**, round 2 **1 of 3** (2 needed).
- Round 2's build signed: **not castable**, 13.44 g, 172 stones (0.8: 43, 0.9: 27, 1.0: 34, 1.1: 18, 1.2: 12, 1.25: 2,
  1.3: 18, 1.4: 10, 1.5: 8). Three checks, all at the two thin ends:
  - `ring.size` 16.17 (order 16.23, 0.05 allowed): one grain on the chin's lower edge reached 0.07 mm into the hole.
  - `band.thickness` 0.687 (limit 0.8) on the last angle step of the free end.
  - `band.width.head` 0.2 (limit 0.6) on the last step of the lip.
- Lightweight version: not tried, `versions.py` wants the standard one castable first.

## What the readers named wrong
Round 1: mouth and chin (WRONG, all 3), proud ball beads, bare gold on the cheek, torn free end.
Round 2: the chin is WEAK now. **Nose bridge WRONG in all 3** (main for 2): loose small stones, bare strips, beads without a
stone. Free end: pits read as damage (stamps are not copied). WEAK: eye plate edge soft, lip a wide roll, lid line and
lashes thick, bare gold on forehead and jaw, neck patch wide and ragged.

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

- Nose bridge: readers saw "about 3 across", the photo shows **two** columns: 3 mirrored pairs of 1.0 mm at an even pitch of
  1.02 mm. Both columns were traced; mirrored on each other they agree within 0.1 to 0.4 mm.
- `grains='round'` over the whole head, again: 616 balls in clumps. Back to `True`.
- Local smoothing balls on the free end left dents. What worked: unroll the end along the finger, where it is convex, and
  take its hull there (4000 directions), blended into the band.

## Next
1. Coat running: bridge pairs in a field of their own, eye plate raised 0.12 mm with a sharp edge, lip wire 0.26 mm thick,
   thinner lid line and lashes, clean free end, both ends cut blunt before and after the pave.
2. Look, pack for the judges, sign off.
3. Castable: `versions.two_versions` for the lightweight one, or its reason.
4. Not started: openings under the head.
Camera: lens 311 mm. Finger hole 16.23 mm. `bead_over_mm` 0.15, `gap_mm` 0.06, `grains` True.
