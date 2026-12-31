# piece-6: rg158, sunflower, panther

## State
- **rg158**: built anew, signed in both weights, 1.535 g and 1.525 g, nothing failing. The light weight saves 0.01 g (0.7 %): very little, because the band already stands on its 1.0 mm floor. Knife edge at (-1.82, 1.71, 9.23) gone, no twin. Likeness NOT judged by a reader.
  Printers 9 of 10: formlabs_form3 refuses a V 0.15 mm wide between two stones. Casting machines 10 of 10.
  Sheet (photo, gold, five views, clay): `agent/pieces/rg158/sheet.jpg`. Spec sheets: `piece-6_rg158_spec.pdf`, `piece-6_rg158_light_spec.pdf`.
  Build and sign: `python tools/sign_record.py sign rg158=<photo>` (9 min).
- **sunflower**: being rebuilt, not signed.
- **panther**: not touched; it may stand too close to a famous house's panthers. Waits for the lead's word. Its knife edge is not mended.

## Tool and check faults
1. `quick_check` sees neither a stone that is not held, nor a wrong opening, nor an unread seat: all three came out only in the full sign-off.
2. The library's seat leaves a ledge under small stones (0.08 mm here); it alone made 5 of 10 printers refuse. Way round: `round_seat_cutter(clearance=0)` and a cone opened upwards.
3. `gem_fit` cannot read a `head` seat under beads: the beads fill the recorded cutter.
