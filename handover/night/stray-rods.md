# Stray rods: the pegs the export's cleaning leaves (lead's job after the judge of met238030)

`export.seal_pinches` lays a rod (or ball) where two surfaces only just touch. `export.clean_for_stl` now records each
one by place and size (`rep['placed']`, and in the manifest under `stl_integrity.cleaning`). `seal_pinches` lays the
same metal as before. `bench/stray_rods.py` measures each on the written STL against the metal before the cleaning;
`checklist.sign_off` calls it, on the whole piece and on each part cast apart.

- under 0.03 mm proud or inside the metal: a count in the notes;
- proud: one remark (spec sheet too), worst first, with the cure "let the two parts sink into each other by 0.05 mm";
- refused: on a stone's seat (within 0.1 mm of the stone), on a bought part, within 1.5 mm of a declared hinge's axis,
  within 2 mm of a brooch pin's joint or catch, or past the front outline / standing in an opening.

Tests: `engine/bench/test_stray_rods.py` (15). Planted: a wire resting edge on edge, two wires touching in a line, a rod
across a seat, on a pin, past the outline; healthy twins sunk 0.05 mm lay no rod and say nothing.

## Weak
- A thread, catch or knuckle modelled in the metal and declared nowhere is not known as one.
- "Breaking the outline / in an opening" is judged from the front only (the camera's, else +Z). A drilled hole or a
  finger bore seen edge on is not covered; rods on the bore's wall are cut out, not added, and are counted.
- A fault reproduces only where the two surfaces share an edge. A wire touching the middle of a flat face lays no rod
  (and the export has nothing to seal).
- The distances (0.1, 1.5, 2 mm) are judgement.

## Table over the stored pieces
(being measured)
