# cb01: open ring ending in a pavé big-cat head, 18k

Build scripts, traces and pictures of this piece are kept out of the public repository.

## State (2026-12-23)
- **Not castable on the merged code: stones too close.** `bench.stone_gap` (new in the sign-off) finds 22 pairs under the
  setter's 0.05 mm in the standard, geometry unchanged: 0.031 mm twice (1.3 beside 1.3), then 0.039 to 0.047. Nothing else
  fails. The "castable" lines below are from before that check. No `sign_off.json` is written until the stones are mended.
- New lightweight with clean walls: 11.655 g, 14.6 % less, the same 165 stones, least measured metal 0.67 mm to the skin
  and to the stones, 1.13 mm to the side faces. It fails on the same stone pairs and on nothing else, but `two_versions`
  releases no lighter version while the standard fails. **It differs in the photo view, inside the recess only** (deeper,
  steeper walls, a wider lower end), so it needs its own readers. Not judged.
- Judged by `agent/JUDGE.md`: rounds 1, 2 and 3 **1 of 3** each, round 4 **3 of 3, nothing WRONG: passed**.
- The same build signed: **castable**, no failing check, 13.645 g, 165 stones (0.8: 37, 0.9: 27, 1.0: 35, 1.1: 20, 1.2: 12,
  1.25: 4, 1.3: 15, 1.4: 11, 1.5: 4). Notes of the sign-off: the shank's thickness was not graded by the casting check (no
  finger hole along a world axis), 7 masses need a feeder of their own, the stone count was not checked against the photo.
- Signed again on the merged code with the photo (`break_through`): still castable, no hole the photo does not show.
- Lightweight version (`versions.two_versions`, strategy `open_back`, 0.6 mm wall): **castable**, 12.095 g, 11.4 % less, same
  stones. **Not judged, and it differs in the photo view**: the gold comes out of the open recess inside the band, whose
  walls are then stepped and ragged. The 3 of 3 belongs to the standard version only.

## What the readers named wrong
Round 1: mouth and chin (WRONG, all 3), proud ball beads, bare gold on the cheek, torn free end.
Round 2: the chin is WEAK now. **Nose bridge WRONG in all 3** (main for 2): loose small stones, bare strips, beads without a
stone. Free end: pits read as damage (stamps are not copied). WEAK: eye plate edge soft, lip a wide roll, lid line and
lashes thick, bare gold on forehead and jaw, neck patch wide and ragged.
Round 3: the bridge passed. **Mouth and chin WRONG** (2 of 3): a pointed tab and a notch under the nose, 3 chin stones.
Both came from the casting fixes after round 2 (an end cut only part of the way up, the chin row kept off its lower edge).
Round 4: only WEAK: round ball beads instead of cut grains, cheek stones a little far apart, chin stones small.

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

- What brought round 4: the lip's end cut as one soft face over the whole muzzle, the grooves beside the lip closed, the lip
  wire back to 0.33 mm, the chin's wall flush with its rim, six 0.8 mm stones on the chin (4 front, 1 each side), no grain
  further than 0.35 mm from a stone, and the finger hole cut once more after the pave with 0.004 mm less diameter (on the
  same diameter it left slivers that the quality gate refuses).

- The clean recess: at every 2 degrees round the finger the widest and deepest superellipse that keeps the walls, its two
  sides and its depth smoothed along the ring (a running minimum first, so smoothing never thins a wall), lofted into one
  cutter. It must cover the old recess to its very end, or the old edge stays as a step. Under the head it starts inside the
  old recess and leaves it over its whole width; starting narrow it cut a tongue. The band's blunt end counts as skin.

## Next
1. The 22 stone pairs: open them to 0.05 mm (move or one size smaller, both sides alike), then build the metal again, sign
   both versions, look at the head against round 4 (a changed pave may need readers again), and only then `sign_off.json`.
   Then the lightweight's recess is cut again with the new stones and read.
2. Optional, only if it cannot cost the pass: cut grains instead of balls, cheek stones closer, chin stones larger.
Camera: lens 311 mm. Finger hole 16.23 mm. `bead_over_mm` 0.15, `gap_mm` 0.06, `grains` True.
