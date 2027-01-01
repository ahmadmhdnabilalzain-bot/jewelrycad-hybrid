# piece-6: rg158, sunflower, panther

## State
- **rg158**: fourth build, the judges' one round. Signed in both weights, 1.528 g and 1.488 g, nothing failing. Casting machines 10 of 10; printers 9 of 10: Formlabs Form 3 refuses, a corner behind the left end pin is 0.14 wide and its pixel asks 0.17. NOT judged by a reader; the judged cards belong to older shapes.
  New: flat border cut down in a scallop round every stone, arms to all twelve beads, both end beads inside the outline; undersides of the arms rise into the ribbon (no stubs at the finger); front edges 0.15 (were 0.30); strut 0.38 at the top, 0.56 at the foot, openings 0.97 and 0.87 of the photo's (were 0.78 and 0.59).
  Beads: cast 0.36 as open pins, 0.27 to 0.32 over the stones' edges; set, a grain of 0.25 (photo 0.21) on a foot pressed over the stone, same gold within 0.0001 mm3. The setter's sheet says: not closed, press each one.
  Walls under 0.25 mm (new rule, reader of claude/night-casting): none in either delivered file. Film at (-1.91, 1.78, 9.53): gone. Light weight saves 0.04 g, 2.6 %.
  Still differs or risky: grain 0.25 against 0.21; ribbon up to 0.2 wider at its ends; strut round, not three-cornered; border tips 0.22 to 0.32 under a casting service's 0.5; end stones open 148 degrees (limit 150); stone 0 has 0.02 to spare; ripple not measured.
  Pictures: `piece-6_rg158_{standard,lightweight}_as_{cast,set}_{B,C}.jpg`; spec sheets `piece-6_rg158_spec.pdf`, `piece-6_rg158_light_spec.pdf`. The photo has no licence line: picture A is not in git; `agent/pieces/rg158/sheet.jpg` shows the FIRST build (kept by tools/kept_photos.tsv).
  Build and sign: `python tools/sign_record.py sign rg158=<photo>` (11 min).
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
