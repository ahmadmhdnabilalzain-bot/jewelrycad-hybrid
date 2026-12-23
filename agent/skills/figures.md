# Skill: a figure (animal, person) from one photo

Tools: `bench.forms` (clay as strokes), `bench.figure` (camera, landmarks, lines on the clay, comparison), `bench.look`.
Worked example: `pieces/panther/build.py`. Tests: `engine/test_figure.py`.

**`bench.forms`:** use it when you model the figure yourself from the photo, stroke by stroke, with no sketch to start from.
**`bench.clay`:** use it when a generated or scanned form already exists and must be fitted, mirrored, carved and sharpened.
Its page is [sculpting](sculpting.md).

1. **Count before you build.** Every toe, claw, ear, crease, opening and strand, with its pixel. An opening shows where the
   figure is hollow and how thick its wall is. Write down which side you cannot see, and what you decide for it.
2. **The camera comes from the ring, not from the figure.** An outline full of animal gives a wrong turn. Trace the finger
   hole's two rims and the stone row: `figure.ring_from_rims`. Draw them back over the photo before you trust it.
3. **Block out in few large forms** (`Limb` for trunk, neck, legs; `Ball` for skull and joints) at a step of 0.08 mm.
   `figure.place` turns a pixel into mm once you state one coordinate, usually how far sideways the part lies. Look from the
   photo's camera and from four free sides: the free sides show legs that float and bodies that are too fat.
4. **Model the head on its own,** in its own frame (nose forwards, mm), and set it with `figure.pose` from named landmarks.
   Read the corners on the photo in pairs (both ears, both ends of the brow, both sides of the nose): the turn is right when
   a pair comes out alike. Every landmark within 3 px (0.12 mm) before you model anything.
   **Build it from planes, not balls:** `forms.Facets`, one cell each for the cheeks, the muzzle block, the bridge, nose,
   jaw and ears, from corner points (`Facets.around`) or planes. Then the forehead over them as one smooth form, cut off by
   planes under the brow. Then an almond socket with a flat floor and a round eyeball that leaves its corners open.
   Judge it large and alone beside the photo, and from the front, the side and three quarters, before it goes on the neck.
5. **Crisp is a choice of blend.** Flesh into flesh 0.3 to 0.5 mm. One form lying over another (brow over eye, toe beside
   toe, paw on rock) 0.10 to 0.15. Never under twice the grid step: the edge gets saw teeth. A finished head is one tuple
   of strokes, so that joining it to the neck does not soften the face.
   `Facets` have an edge radius of their own: 0.05 to 0.15 for an edge that must read, 0.3 to 0.45 where two planes should
   flow into each other. A plane cut (`Half`) leaves about 0.85 of its blend as radius where it meets the form squarely.
6. **Lines are carved last,** from the photo: `figure.on_surface` lays the traced pixels on the clay, a thin `Limb` cuts
   them. A line under 0.2 mm wide does not survive print and polish; make it 0.25 or leave it out and say so.
7. **Openings** are cut along the line of sight (`figure.through`), so their outline is the photo's own. Leave 1.0 mm of
   metal round them. A hollow that opens to the finger goes through the finger hole's own wall, or a skin stays across it.
8. **Paws:** one limb per toe with a raised knuckle, a ball at the last joint, a claw that hooks down into the band. The
   claw is at least 0.35 mm at its root and ends inside metal, never as a free needle.
   **Hands** never end in a blunt tube (readers flag the stump): narrow the wrist, widen into the hand, part the fingers.
9. **Hand over under 600,000 faces:** build at 0.045 mm, then let the facets leave the clay by 0.0015 mm (`FACET`).
10. **Finger hole, seats, beads** are cut afterwards by exact CAD (`seats`, `wires.finger_hole`), never in clay.
11. **Two colours:** keep the figure's strokes in a list of their own; that list grown by 0.05 mm is the plated area
    (`Piece.plated`). The picture then shows white on rose; the casting is still one.
12. **Measure the inside too:** `figure.compare_lines` for traced creases, `landmark_table` for eyes, nose, elbows. A mean
    distance only counts when it is well under `chance_mm`. A good number is not a good face: look at it.

## A face that must be the photo's face

`bench.face` measures a build through the photo's camera; `bench.warp` moves the clay until it agrees.

1. **Trace once,** on the photo: 4 to 8 landmarks (nose tip, chin tip, eye middle, mouth corner, ear tip) and every crease
   a reader would name (bridge, nose, mouth, brow, lid, cheek pad, ear rim). Say for each landmark which point of the build
   it is.
2. **Check before and after every change:** `rep = face.check(cam, figure.see(cam, visible), marks, creases, planes)`, then
   `face.table(rep)` and `face.overlay(photo, rep)`. `visible` is metal, enamel and stones together: bare metal shows every
   enamel pocket as a crease.
3. **Read `found` against `chance`.** Chance near found means the surface is full of lines there (ripples, stripes' walls):
   iron it first, or the number says nothing. Look at the overlay: blue is where the build's line runs.
4. **Move first, carve second:** `warp.move(clay, cam, marks, reach, hold)` pulls landmarks across the line of sight; give
   all marks in one call and `hold` what must stay. `warp.flatten(clay, cam, outline)` for a face that should be one plane.
   Then `clay.carve` or `clay.sharpen` along the same traced lines, so that the check and the cut cannot disagree.

   **Depth and thickness** (too flat, too deep, a thick leaf): `warp.deepen(clay, cam, {'nose': (place, 1.5)}, reach,
   hold)` pushes each place that many mm towards the lens (minus: away). One mark moves at most 0.28 of `reach`; hold
   places on the far face to thicken or thin. It refuses a fold and a wall under 0.5 mm; see it from the side after.
**Which head tool.** `bench.heads` when the animal is one of its five: click every landmark you can see, not six (with a
muzzle 30 % longer, six leave 0.8 to 2.6 mm on a 15 mm head, all of them 0.3 to 1.0), then `fit_photo.head_miss`.
`bench.cage` for any other animal, or when the miss stays over 0.5 mm: back of head, mane, horns, crest.

5. **A face in flat relief** (a height map, no clay): the same check, but `warp` does not apply; see [CB15](pendants.md).

Mistakes already made:
- The outline overlapped 0.94 while the face was still wrong. Outline and likeness are two questions.
- The brow made as a tube reads as a headband. It is the lower edge of the forehead: one form, wide blend above it.
- Eyelids as thin tubes round the eye came out as torn rings. At this size (a 4 mm head) an eye is one almond in a socket
  under a brow; more needs a finer local grid.
- Two round nostrils in front read as a pig. They sit at the sides, under the edge of the nose.
- A limb that ends in the open leaves a ball on the shoulder. Start it inside the trunk.
- A bent arm or leg built in pieces read as a pointed stump with no joint. It is one continuous form, shoulder to hand,
  with a full elbow at the bend.
- Hair read as missing when it had no strands and a hollow ran round the face. It is a solid combed mass that touches the
  face, no trench between, with the strands grooved into it.
- Widths joined by straight lines leave facet bands on a polished flank: `Limb` uses smooth ones.
- Toes traced where the paw hangs over the band's far edge miss the clay: `on_surface(beside=True)`, only there.
- `export.Stone.position` is the middle of the girdle, not its lower edge: 0.026 mm too low buried 1.3 % of each stone.
- A toe that only grazes the band shuts in a speck of nothing and the solid is refused: press it in deeper.

- The head made of balls read as inflated whatever the blends were. The same landmarks in planes read as a cat at once.
- A whole cell with one small edge radius reads as folded paper, a large one as a cushion. Give the cell the large radius
  and cut the one edge that must be sharp (brow, cheek's back edge, lip) with a plane.
- Four corners that nearly share a plane leave a diagonal crease across the cheek. Give a large flat face as a plane.
- A cell needs a plane on every side that shows: an open side runs on as a slab until its box ends.
- Teeth like a rope along an edge: a blend under three grid steps, or two planes that meet at a sharp angle. Use a wider one.
- An eyeball that fills its socket reads as a coffee bean, a thin one as a slit.
- A shoulder drawn as a round limb beside the trunk reads as a tube. Make it wide and flat (1.25 by 0.85 mm), let it start
  deep inside the trunk and blend it 0.8 mm; a groove cut beside it as well only doubled the line.
- A limb that starts under the skin near an opening shows its round end in the opening. Start it in the thick metal.
- White metal beside rose shows rose reflections. Check the plated area by distance before you call it a gap.

- Rails modelled in clay beside a stone row were cut away by the seats' clearance. Add them after the seats, clear of the
  girdles.
- A hollow whose round end grazes the finger hole leaves a 0.11 mm feather. Put its middle near that wall, so that it
  meets it squarely; and end it well before the next opening.

- The photo's far half gives the depth: on a mirrored head, slide each point of the near lip along its ray until its mirror
  image falls on the far lip's line. It moved a chin's front by 3.5 degrees, and the thin end it had left was gone.
- A lip, brow or jaw edited out of a torn sketch stays torn. Build it as a form in the field (a wall ruled between two
  traced edges, a fine wire along the lip) and finish the metal again; patches cut into the finished metal leave seams.

- An eye plate reads as a plate only with an edge: `clay.press(clay, patch(clay, cam, outline, soft=.07), -0.12)`, then mirror
  that half (`clay.mirror` centres its ball on the plane: make it reach the far plate). Without the step it melted into the brow.
- Readers count stones badly in shine. Trace both halves of a mirrored field and lay one on the other: agreement proves the rows.
- A thin end cut blunt for casting must be cut as one whole face. Cut only up to some height it left a notch and a pointed
  tab under a nose, and readers named that first. Look at the bare form from the photo's camera after every casting fix.
- A chin or jaw edge that has to carry a row: sweep the wall first (room to the outline, metal beside the seat) and put
  the clicks where both are zero. A leftover of 0.002 mm is enough for the pave to drop a clicked stone; 0.03 to 0.06 mm
  more wall brought a whole row back.
- Count the stones in sight per place (`stones_seen.built` with an outline round the chin) before every pack, and compare
  with the build before: a fix at the hole's edge had taken a chin stone without anyone looking there.
- `versions.two_versions` may take the lightweight's gold out of a recess that the photo sees, with stepped walls. Render both
  versions side by side before calling the lighter one the same piece. A clean one: loft one cutter from smoothed sections
  round the finger, wide enough to cover the whole old recess, and hand it over as `lighter=` (CB01: 14.6 % less gold). And `Piece.photo_stones`: `None` means not counted;
  `[]` means the photo shows no stone, and the sign-off then fails every stone set.
- `pave` keeps the sign-off's least gap (`stone_gap.FLOOR_MM`) on the finished stones since 2026-12-23: it nudges them apart
  and names in `report['changed_for_gap']` any it had to make smaller or leave out. A pave laid before that is laid again.

- Animal heads on a shank built as swept bodies never passed the card (Met 450957, rounds 3 to 6): a smooth sweep read as
  another animal, and separate small parts (comb, eye on a strut) read as hardware. A matching silhouette did not help.
  Use this page's method for any head that the customer would name.

Not solved: the soft swelling of a real muzzle and lids round the eye. A 4 mm head at a step of 0.045 mm has no room for lids.

## When the generated body is wrong, not only the face

Lessons from an animal ring built from one photo that passed the card and the sign-off (2026-12-22).

- A part that ends more than about 3 mm short of the photo, or a thin, broken band, is **built from the photo's outline**
  (a round bar along its line, or a section swept from the finger hole out to the outline), not pulled out of the clay.
- Read the finger hole in the photo: if the head itself is the hole's upper edge, fill the gap under it. A lining left to
  arch there reads as a second ring.
- A scalloped collar is **one** solid with a waved outline and lower edge. Separate discs or beads read as beads.
- A working box for a new part must reach all of it: one that stopped at a fixed height cut the part without any error.
  Look at the clay after each step from the photo's camera.
- A bought sizing strip is a `findings` entry: shown in the pictures, never in the STL, and it does not count against the
  ordered finger size.
- After changing claws or collars, run `cad.quality.gate(.., checks=('stones',))` alone before the long sign-off.
