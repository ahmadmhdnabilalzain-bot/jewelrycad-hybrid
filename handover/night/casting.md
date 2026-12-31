# Night "casting" (claude/night-casting)

## State
- c79a5a0: a wall of even thickness under 0.12 mm over 0.04 mm2 is refused (`castability.thin_walls`).
- d2966e8: an undeclared thin ring wall of a hollow is refused away from a seat (`wall.declared`).
- 6b69a88: 0.12 wire and 0.38 ring wall refused. e6bbaaf: narrow straight holes and corner joints refused.
- d464435 (lead's review): a thin wall of a bore or cavity on ANY piece is declared (`Order.hollow`,
  `Order.wall_mm`) or refused (`wall.hollow`), the 0.38 pendant walls included; no solid = `solid`.

## Thin patches by depth and area (old reading, files that carry one; 36 designer files, 26 of ours)
| thinner than | designer: >=0.05 / 0.25 / 0.5 / 2 mm2 | ours: >=0.05 / 0.25 / 0.5 / 2 mm2 |
|---|---|---|
| 0.05 | 6 / 2 / 1 / 0 | 6 / 2 / 0 / 0 |
| 0.08 | 10 / 4 / 3 / 0 | 12 / 12 / 7 / 1 |
| 0.12 | 13 / 11 / 5 / 1 | 16 / 13 / 9 / 1 |
| 0.18 | 23 / 12 / 6 / 3 | 18 / 14 / 11 / 1 |
| 0.25 | 29 / 13 / 7 / 3 | 18 / 14 / 11 / 2 |
No depth-and-area line refuses the planted membranes and passes the designers, so only EVEN walls are judged
(within 0.02 mm), measured straight through. Number: `printers.csv printer.heygears.pac10` "min wall 0.12 mm" (L).
9 designer files carry such walls: told (warn), not refused.

## The lead's glbr0031 case (signed at night-piece-4 256be95, castable True)
- That branch's engine has no `thin_walls`. The same build under this branch: castable False, "1 walls under
  0.12 mm, thinnest 0.020 mm" at (9.67, 2.64, -29.56). Its twin at y=-2.61 is just under the area.
- The small spurs at the links' claw corners (seat meets a sloped face, about 39 degrees, at most 0.085 mm2)
  are NOT refused: corners, not walls. 22 of 35 designer solids carry larger ones; N6 none.

## Our pieces that now fail until their builder declares or thickens (none was changed)
- fins 0.03 to 0.07 mm: met446732, met451447, rehearsal_r4, rehearsal_r5. Straight 0.36 holes: rehearsal_r6.
- bore or cavity wall: glbr0031, met238030, met451447, panther, sunflower, rehearsal_r4 to r7.
- warned only, under a stone seat: neck10010, rg173, rg230.

## Traps
- `wall.hollow` would refuse many designer rings (walls 0.02 to 0.40 mm at bores). Never point it at one.
- Under a seat it needs 0.5 mm2 below 0.24, not the median: a drill beside a band's side tapers.
- Flanges and bead crevices are no hollow: it asks only where a bore or cavity is closed all round.
- A test hollow must be drained, or `voids` does the refusing. `manifold.ray_cast`: long rays in 0.5 mm steps.

## Not done
- Fault bank on the merged tree: the five stone rows on the pave piece were not re-run. "collet missing"
  passed 690 seat checks in `bench/gem_fit` without ending (75 s earlier tonight); cause not traced.
  All other rows ran; only the three ripple rows are not caught (06).
- A heavy lump behind a thin neck is refused only when it unbalances the piece.

- `bench/test_sign_off_complete.py::test_the_sheet_says_the_pulled_length_and_the_play` fails (9.1 mm play, wants 9.0):
  the lead's new test, fails the same on the lead branch alone (09ef4be6). Its other 10 tests pass.

## Next
1. Trace the `gem_fit` time on the pave piece.
2. A caster's own minimum wall to replace 0.12 (asked: `questions_for_people.md`, caster set 2, q9).
