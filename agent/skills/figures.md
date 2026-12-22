# Skill: a figure (animal, person) from one photo

Tools: `bench.forms` (clay as strokes), `bench.figure` (camera, landmarks, lines on the clay, comparison), `bench.look`.
Worked example: `pieces/panther/build.py`. Tests: `engine/test_figure.py`.

**`bench.forms`:** use it when you model the figure yourself from the photo, stroke by stroke, with no sketch to start from.
**`bench.clay`:** use it when a generated or scanned form already exists and must be fitted, mirrored, carved and sharpened.
(It is another session's module and was not in the tree when this page was written: read its header first.)

1. **Count before you build.** Every toe, claw, ear, crease, opening and strand, with its pixel. An opening shows where the
   figure is hollow and how thick its wall is. Write down which side you cannot see, and what you decide for it.
2. **The camera comes from the ring, not from the figure.** An outline full of animal gives a wrong turn. Trace the finger
   hole's two rims and the stone row: `figure.ring_from_rims`. Draw them back over the photo before you trust it.
3. **Block out in few large forms** (`Limb` for trunk, neck, legs; `Ball` for skull and joints) at a step of 0.08 mm.
   `figure.place` turns a pixel into mm once you state one coordinate, usually how far sideways the part lies. Look from the
   photo's camera and from four free sides: the free sides show legs that float and bodies that are too fat.
4. **Model the head on its own,** in its own frame (nose forwards, unit = half the skull), both sides mirrored, and set it
   with `figure.pose` from named landmarks. Judge it large and alone before it goes on the neck. Order: skull, cheeks,
   muzzle, nose bridge, whisker pads, jaw; then sockets cut; then eyeballs; then the forehead with the brow over the eyes;
   then lines, nostrils and ears.
5. **Crisp is a choice of blend.** Flesh into flesh 0.3 to 0.5 mm. One form lying over another (brow over eye, toe beside
   toe, paw on rock) 0.10 to 0.15. Never under twice the grid step: the edge gets saw teeth. A finished head is one tuple
   of strokes, so that joining it to the neck does not soften the face.
6. **Lines are carved last,** from the photo: `figure.on_surface` lays the traced pixels on the clay, a thin `Limb` cuts
   them. A line under 0.2 mm wide does not survive print and polish; make it 0.25 or leave it out and say so.
7. **Openings** are cut along the line of sight (`figure.through`), so their outline is the photo's own. Leave 1.0 mm of
   metal round them.
8. **Paws:** one limb per toe with a raised knuckle, a ball at the last joint, a claw that hooks down into the band. The
   claw is at least 0.35 mm at its root and ends inside metal, never as a free needle.
9. **Hand over under 600,000 faces:** build at 0.045 mm, then let the facets leave the clay by 0.0015 mm (`FACET`).
10. **Finger hole, seats, beads** are cut afterwards by exact CAD (`seats`, `wires.finger_hole`), never in clay.
11. **Measure the inside too:** `figure.compare_lines` for traced creases, `landmark_table` for eyes, nose, elbows. A mean
    distance only counts when it is well under `chance_mm`. A good number is not a good face: look at it.

Mistakes already made:
- The outline overlapped 0.94 while the face was still wrong. Outline and likeness are two questions.
- The brow made as a tube reads as a headband. It is the lower edge of the forehead: one form, wide blend above it.
- Eyelids as thin tubes round the eye came out as torn rings. At this size (a 4 mm head) an eye is one almond in a socket
  under a brow; more needs a finer local grid.
- Two round nostrils in front read as a pig. They sit at the sides, under the edge of the nose.
- A limb that ends in the open leaves a ball on the shoulder. Start it inside the trunk.
- Widths joined by straight lines leave facet bands on a polished flank: `Limb` uses smooth ones.
- Toes traced where the paw hangs over the band's far edge miss the clay: `on_surface(beside=True)`, only there.
- `export.Stone.position` is the middle of the girdle, not its lower edge: 0.026 mm too low buried 1.3 % of each stone.
- A toe that only grazes the band shuts in a speck of nothing and the solid is refused: press it in deeper.

Not solved: planes. Strokes of this kind give round, inflated muscles; a polished cat needs flat planes that meet in edges.
