# piece-6: rg158, sunflower, panther

## State
- **rg158**: third build, for every point of the three judges' cards. Signed in both weights, 1.534 g and 1.491 g, nothing failing. Printers 10 of 10, casting machines 10 of 10, both. Likeness and luxury of this build NOT judged by a reader.
  New: carved metal round the stones (`part_library/scallop`), rounded peak and arm ends, round strut 0.42, clean loop joint, beads cast open (the pictures show them pushed over).
  Light weight: a soft channel on the finger's side, saves 0.04 g (2.8 %), nothing seen lost.
  Still differs or risky: beads 0.36 (photo 0.20 to 0.24, floor 0.35); ribbon wider at its ends; openings beside the strut 0.76 and about 0.5 of the photo's; rim at the end stones 0.31 to 0.33 and carved tips 0.22 to 0.30, under a casting service's 0.5; end stones held by three beads, open 174 degrees from bead to bead; stone 0 has 0.02 to spare on its way in; ripple not measured.
  Pictures: `piece-6_rg158_{standard,lightweight}_{B,C}.jpg` (gold, clay); spec sheets `piece-6_rg158_spec.pdf`, `piece-6_rg158_light_spec.pdf`. The photo has no licence line: picture A is not in git, `agent/pieces/rg158/sheet.jpg` shows the FIRST build, out of date (it stays on the closed list of tools/kept_photos.tsv).
  Build and sign: `python tools/sign_record.py sign rg158=<photo>` (12 min).
- **sunflower**: built anew, signed in both weights, 5.158 g and 5.091 g, nothing failing. The light weight saves 0.07 g (1.3 %): little, almost everything on it is seen or at its floor. Knife edge at (-5.17, -4.84, 10.47) and its three mirrored twins gone; `edge.feather` passes on both delivered STLs. Likeness NOT judged by a reader.
  Printers: 2 of 10 (standard), 1 of 10 (light): crevices between touching grains are 0.05 and 0.03 mm. Casting machines 10 of 10, both.
  The order declares a wall of 0.20 mm (`Order.wall_mm`): the sheet behind the shank's touching wires. Undeclared, the sign-off refuses it. Under a casting service's 0.5 mm: marked RISKY.
  Still differs: rims inside the bottom wider and lattice coarser, ovals near the lower right turn smaller, scroll by the shank half hidden, bottom thicker than the photo's.
  Pictures: `piece-6_sunflower_{standard,lightweight}_{B,C}.jpg` (gold, clay); spec sheets `piece-6_sunflower_spec.pdf`, `piece-6_sunflower_light_spec.pdf`. Picture A holds the photo (f1.jpg), which has no licence line: not in git.
  Build and sign: `python tools/sign_record.py sign sunflower=<photo>` (about 25 min).
- **panther**: not touched; it may stand too close to a famous house's panthers. Waits for the lead's word. Its knife edge is not mended.
- **brand markers**: Carrera y Carrera added at search-snippet level; the pages themselves were not reachable.

## Tool and check faults
1. `quick_check` sees neither a stone that is not held, nor a wrong opening, nor an unread seat: all three came out only in the full sign-off.
2. The library's seat leaves a ledge under small stones (0.08 mm here); it alone made 5 of 10 printers refuse. Way round: `round_seat_cutter(clearance=0)` and a cone opened upwards.
3. `gem_fit` cannot read a `head` seat under beads: the beads fill the recorded cutter.
4. The full sign-off refused the sunflower twice after `quick_check` was green: it does not run band thickness, the declared wall or ripple.
5. castability calls a lattice shank solid from 0.70 coverage of the finger's side; the bottom's direction jumps in 5 degree steps, so a piece near 0.70 is open in one mesh and solid in the next.
6. The detail gate reads a curved strip along a wire's flank as one wide flat facet. Way round: the facets run in a slow spiral.
7. `crevices.close` had no result after 15 min on a mesh of 2.7 M faces.
