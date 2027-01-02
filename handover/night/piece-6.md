# piece-6: rg158, sunflower, panther

## State
- **rg158**: seventh round; both judges accept d2fec952 but for one neck at the foot of the ribbon's tail. Signed in both weights, 1.531 g and 1.517 g, nothing failing. Printers 10 of 10, casting machines 10 of 10, both. This shape is NOT judged yet.
  New: tail's foot 0.36 x 0.51 (was 0.24 x 0.48); strut 0.36, at its foot 0.38 (was 0.38 to 0.56), the ribbon's tail 0.07 slimmer on its inner side: slim opening 0.71 of the photo's by overlap, 0.86 by area (was 0.28 and 0.30); big one 0.75 and 0.80, as before. The judge's own reading (0.38, 0.92) is another measure. Two end pins on a slope of 0.07: no judged cut under 0.17. The sheet names a beading tool of 0.35. Stones, beads as set, finger side and scallops untouched.
  Beads: cast 0.36 as open pins, 0.19 to 0.35 over the stones' edges (the earlier sheet's 0.27 to 0.32 was wrong); set, 0.38 wide at the foot with a top of 0.25 (photo 0.21), about 0.64 apart (photo 0.8).
  Walls under 0.25 mm (new rule, reader of claude/night-casting): none in either delivered file. Light weight saves 0.015 g, 1 %.
  Still differs or risky: 0.10 to 0.19 from stone to outline at the tightest place (judge-7 asked 0.30); ribbon up to 0.2 wider at its ends; strut round, not three-cornered; blades 0.25 to 0.34 under a casting service's 0.5; end stones open 141 and 143 degrees (limit 150); stone 0 has 0.01 to spare on its way in; ripple not measured.
  Pictures: `piece-6_rg158_row_as_{cast,set}.jpg`, `piece-6_rg158_{standard,lightweight}_as_{cast,set}_{B,C}.jpg`; spec sheets `piece-6_rg158_spec.pdf`, `piece-6_rg158_light_spec.pdf`. The photo has no licence line: picture A is not in git; `agent/pieces/rg158/sheet.jpg` shows the FIRST build (kept by tools/kept_photos.tsv).
  Build and sign: `python tools/sign_record.py sign rg158=<photo>` (20 min).
- **sunflower, 0.40 round for a wax pattern: drawn, NOT built whole, NOT signed.** Quick coarse pictures of single groups, not the final file: `piece-6_sunflower_try_{windows,rosette10,rosette8,leaf,petals,seed}.jpg`. Against the photo: ovals 21 of 21 over the head, smallest window 0.31; 40 on the shank, smallest 0.36; rosette 10 spokes (photo 12 to 14); grid 7 rows; leaf 52 grains seen of 52, one size, touching; grains of leaf, petals and seed head closed as one smooth field (`slurry` in build.py), no plugs; petals' slots closed but at the tip, grain row sunk 0.08 below the ropes. Whether a wax printer takes the whole ring is not yet measured.
- **sunflower, newest build (0e3d35b3, standard only): NOT signed, waits for the lead's word.** 6.663 g, one watertight body, no stray peg, every band check passes, 10 of 10 casters, 6 printers usable (Form 3 refused: V cut 0.13 and a detail of 0.15; the three wax printers want 0.40 walls). Open: the V cut 0.13 at the bottom inside (asked: 0.20); 1.3 mm2 under 0.25 mm on 22 places, thinnest 0.15; ovals along the shank blind; light weight not built. Pictures: `piece-6_sunflower_{front,lattice,seed}.jpg`.
- **sunflower, older build**: built anew, signed in both weights, 5.158 g and 5.091 g, nothing failing. The light weight saves 0.07 g (1.3 %): little, almost everything on it is seen or at its floor. Knife edge at (-5.17, -4.84, 10.47) and its three mirrored twins gone; `edge.feather` passes on both delivered STLs. Likeness NOT judged by a reader.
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
