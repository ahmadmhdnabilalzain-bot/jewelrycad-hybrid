# Night "casting" (claude/night-casting)

## State
- Point 1, c79a5a0: a wall of even thickness under 0.12 mm over 0.04 mm2 is refused (`castability.thin_walls`).
- Point 3, d2966e8: an undeclared thin wall of a hollow on a ring is refused away from a seat (`wall.declared`).
- Point 2, 6b69a88: 0.12 wire and 0.38 ring wall refused. The same wall on a pendant is NOT refused.
- Point 4, e6bbaaf: narrow straight holes and corner joints refused; ten-kinds table in `bench/fault_bank.py`.

## Thin patches by depth and area (old reading, files that carry one; 36 designer files, 26 of ours)
| thinner than | designer: >=0.05 / 0.25 / 0.5 / 2 mm2 | ours: >=0.05 / 0.25 / 0.5 / 2 mm2 |
|---|---|---|
| 0.05 | 6 / 2 / 1 / 0 | 6 / 2 / 0 / 0 |
| 0.08 | 10 / 4 / 3 / 0 | 12 / 12 / 7 / 1 |
| 0.12 | 13 / 11 / 5 / 1 | 16 / 13 / 9 / 1 |
| 0.18 | 23 / 12 / 6 / 3 | 18 / 14 / 11 / 1 |
| 0.25 | 29 / 13 / 7 / 3 | 18 / 14 / 11 / 2 |
No depth-and-area line refuses the planted membranes and passes the designers: they carry tips and tapers that thin.
So only EVEN walls are judged (within 0.02 mm), measured straight through; the thickness map missed membranes
under 0.6 mm across. Number: `printers.csv printer.heygears.pac10` "min wall 0.12 mm" (confidence L).
9 designer files carry such walls: told (warn), not refused. A new number from a caster replaces 0.12.

## Planted, ten kinds and more
Refused: closed hollow, knife edge, pinhole, trapped investment (0.3 x 2.4 well), corner joint, parts 0.02 apart,
inverted normals (all, one shell), membrane, 0.12 wires, 0.38 ring wall.
Stopped, not by a named line (nothing is signed): hole in the surface, sheet with no thickness (`sign-off stopped`).
Heavy lump behind a thin neck: refused only when it unbalances the piece (`pendant.tilt`); else flow tells it
("castable with its own feeder", the standing decision). `n_severe` is not steady enough to refuse on.
NOT refused: wall 0.38 over a bore on a pendant (told, `wall.hollow`); between two bores (not even told); ripples
(06); stone on two beads (08).

## Our pieces that now fail (old: warn)
- met446732, met451447, rehearsal_r4, rehearsal_r5: fins 0.03 to 0.07 mm (seen in sections).
- panther: undeclared 0.23 mm skin over a hollow (`wall.declared`).
- rehearsal_r6: straight 0.36 mm holes 2.7 mm long (`hole.narrow`; it failed before for other reasons).
Their builders must mend or declare. Designer files: no new refusal from castability; `final_check` never reads them.
`hole.narrow` passes all 35 designer files that are closed solids.

## Traps
- `wall.hollow` must stay a warn: designed flanges, rims and bead crevices read like a bore's skin. Sky share
  (planted 0.07 to 0.08, ours 0.00 to 0.20) does not separate them. It would also speak on many designer files.
- `check_wall` refuses only where a hollow lies behind, and not beside a sealed void (`voids` has that file).
- A test hollow must be drained, or `voids` does the refusing and the wall rule is never exercised.
- `manifold.ray_cast` searches the segment's whole box: cast long rays in 0.5 mm steps.
- `castability.analyse` peak memory is unchanged (3.2 GB on the largest of our pieces tried).

## Next
1. A builder declaration for non-ring hollows, then `wall.hollow` can refuse.
2. Name the two "stopped" cases in `sign_off` (closed-solid test first).
3. A caster's own minimum wall to replace 0.12.
