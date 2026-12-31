# piece-6: rg158, sunflower, panther

## State
- **rg158**: built anew, signed in both weights, 1.535 g and 1.525 g, nothing failing. The light weight saves 0.01 g (0.7 %): very little, because the band already stands on its 1.0 mm floor. Knife edge at (-1.82, 1.71, 9.23) gone, no twin. Likeness NOT judged by a reader.
  Printers 9 of 10: formlabs_form3 refuses a V 0.15 mm wide between two stones. Casting machines 10 of 10.
  Sheet (photo, gold, five views, clay): `agent/pieces/rg158/sheet.jpg`. Spec sheets: `piece-6_rg158_spec.pdf`, `piece-6_rg158_light_spec.pdf`.
  Build and sign: `python tools/sign_record.py sign rg158=<photo>` (9 min).
- **sunflower**: built anew, signed in both weights, 5.158 g and 5.091 g, nothing failing. The light weight saves 0.07 g (1.3 %): little, almost everything on it is seen or at its floor. Knife edge at (-5.17, -4.84, 10.47) and its three mirrored twins gone; `edge.feather` passes on both delivered STLs. Likeness NOT judged by a reader.
  Printers: 2 of 10 (standard), 1 of 10 (light): crevices between touching grains are 0.05 and 0.03 mm. Casting machines 10 of 10, both.
  The order declares a wall of 0.20 mm (`Order.wall_mm`): the sheet behind the shank's touching wires. Undeclared, the sign-off refuses it. Under a casting service's 0.5 mm: marked RISKY.
  Still differs: rims inside the bottom wider and lattice coarser, ovals near the lower right turn smaller, scroll by the shank half hidden, bottom thicker than the photo's.
  Pictures: `piece-6_sunflower_{standard,lightweight}_{B,C}.jpg` (gold, clay); spec sheets `piece-6_sunflower_spec.pdf`, `piece-6_sunflower_light_spec.pdf`. Picture A holds the photo (f1.jpg), which has no licence line: not in git.
  Build and sign: `python tools/sign_record.py sign sunflower=<photo>` (about 25 min).
- **panther**: not touched; it may stand too close to a famous house's panthers. Waits for the lead's word. Its knife edge is not mended.

## Tool and check faults
1. `quick_check` sees neither a stone that is not held, nor a wrong opening, nor an unread seat: all three came out only in the full sign-off.
2. The library's seat leaves a ledge under small stones (0.08 mm here); it alone made 5 of 10 printers refuse. Way round: `round_seat_cutter(clearance=0)` and a cone opened upwards.
3. `gem_fit` cannot read a `head` seat under beads: the beads fill the recorded cutter.
4. The full sign-off refused the sunflower twice after `quick_check` was green: it does not run band thickness, the declared wall or ripple.
5. castability calls a lattice shank solid from 0.70 coverage of the finger's side; the bottom's direction jumps in 5 degree steps, so a piece near 0.70 is open in one mesh and solid in the next.
6. The detail gate reads a curved strip along a wire's flank as one wide flat facet. Way round: the facets run in a slow spiral.
7. `crevices.close` had no result after 15 min on a mesh of 2.7 M faces.
