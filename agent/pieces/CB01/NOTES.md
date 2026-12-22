# cb01: open ring ending in a pavé big-cat head, 18k

Build scripts, traces and pictures of this piece are kept out of the public repository.

## State (2026-12-22 20:10 UTC)
- Last signed round: **not castable**, 13.5 g as built, 170 stones, median girdle gap 0.075 mm.
- Judges by `agent/JUDGE.md`: **1 of 3** "same piece" (2 needed). Card verdicts older than this card do not count.
- Failing checks: band thickness 0.303 mm and width 0.5 mm (both limit 0.6) at the chin tip, 17 deg from the head
  (bead tops reach past the end plane); 8 black enamel fills 25-58 % inside solid metal (they were sunk 0.03 mm to clean
  their edges: undo, cut the cells); 1 degenerate STL face.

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

## Next
Rebuild jaw, lip wire and tail end as forms; run `bench.face.check` and `bench.warp` on mouth and chin
(`agent/skills/figures.md`); then beads, cheek cover, lid and lashes; sign off; judge pack with `judging.pack`.
Finger hole 16.23 mm (first round). Running: the builder is on the jaw rebuild.
