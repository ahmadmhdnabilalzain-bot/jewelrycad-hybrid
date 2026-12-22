# Skill: shanks

## Coiled and overlapping-segment bands (serpent, spiral, bypass): `bench.coil`

1. **One chart for everything** (`Coil`: theta round the finger, t across, h above the finger hole, falling `pitch` per
   turn). Segments, rails, openings, seats and beads are all placed on it, so no joint is left for a boolean to find.
2. **The camera and the coil are solved together** from segment corners, front and far side. Front corners alone give a
   camera that looks right and a coil with a turn too many; check `look.outline` before building detail.
3. **No necks:** one unbroken liner (1.0 mm or more) under all segments, segments joined to it with their full width.
4. **Weight out under a pavé plate with `Coil.window`**, never a straight extrusion: a straight cutter's floor is a chord
   and dips into the liner, which the flow check reads as a neck at every segment.
5. **Flow:** every mass at most about 1.3 x the liner's modulus. The plate over a window keeps one thickness, segment
   end walls stay short (0.3 to 0.4 mm), and solid tips are hollowed like the rest.
