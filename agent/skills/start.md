# The first step: from a photo to a first shape

    python -m bench.start <job folder>          # from engine/; the folder holds order.json and photo.png

It writes `start.md` (what was read), `start.png` (red: where the shape and the photo differ), `cutout.png`,
`elements.yaml` and `build.py`. No model is called: **you** read the photo, split the piece into the things a jeweller
makes separately, write them into `elements.yaml` (the template says how), and run it again. Seconds each run.

1. **Read the top of `start.md`.** `Ask first` means a dimension or the camera is missing. A flat piece with no
   dimension needs `scale:` (two points, mm).
2. **Camera,** before any depth (`camera:` in `elements.yaml`):
   - ring or bangle: `ring: {head_foot, head_top, ignore}` with `inner_diameter_mm` in the order (`camera.fit_ring`;
     add `inner_px`, `outer_px` where the hole is not seen). Look at `camera.png`; under 0.95 overlap, mend the marks.
   - a turned flat piece: `stone: {outline, mm}` or `length: {ends, mm}` with `round:` (`bench.flat_camera`).
   - without marks it is taken as face-on, which is right only for a flat piece shot straight.
3. **Elements:** `wire` (points along the middle, `width_px`), `plate` and `dome` (outline, `holes`), `stones` (the
   outline of one field: the stones in it are found, `bench.stones_on_photo`; where some are missed or wrong, add
   `marked: [[[x1,y1],[x2,y2]], ...]`, the two ends of every stone's long axis read off `stones_on_photo.enlarged`. Where start.md asks "polished beads or stones?", answer it there with
   `marked:` or `beads: true`). With `marked:` give `table:` and `claws:` too (agent/skills/stones.md), `hoop` (the band the ring camera found,
   no points). Count what you see; give each a name. Round a finger, `plate`, `dome` and `wire` lie on the head's top
   plane or on the plane across the finger, whichever the camera sees better (column `plane` of the table).
   - **Heights from the photo's own symmetry** (large forms only, 100 mm and up: see [measuring](measuring.md); flat piece, mirrored or repeating, seen 20 deg or more aside; `camera:` with
     the real `focal_px`): name places and their twins and say which part stands on which:

     ```yaml
     depth: {mirror: true, zero: base, need_mm: 0.5, places: {base: [[412,633],[655,640]], tip: [[420,310],[610,305]]}}
     elements: [{name: boss, shape: dome, points: [...], base: base, top: tip}]
     ```

     `start.md` lists each height with its error, and by name each place left out and each part that therefore keeps its own
     size. A cage takes them with `twin_form.raise_rings(cage, kept)` (rings named like places). Read the warning about wrong
     twins in [measuring](measuring.md) first.
4. **Read the table** (mm the shape is wider or narrower than the photo, nine regions) and mend the outlines that miss.
5. **Then work on `build.py`:** one `part_<name>` per element. See it with
   `python -m bench.live look <job>/build.py <job>/cutout.png --folder <job>/live`. Replace each
   solid by the right tool ([METHOD](../METHOD.md) lists them). Once you have edited it, the command writes
   `build.new.py` instead and leaves yours alone.

## What it does not read (yours to settle)

- **Depth and thickness:** one face-on photo shows none (a piece seen aside and repeating itself does: `depth:` above). Set `thick_mm`, `height_mm`, `z_mm` from a second view, the
  order or the kind of piece.
- **A head** (a plate or dome over the finger's middle line) takes the band away from its underside up and welds into it.
  Its thickness along the finger starts as the band's width: a guess too large smears the outline once the view leans.
- **The ring camera** needs a round band: a hand-made, out-of-round one can stay just under 0.95. Box figured shoulders
  out; do not use its depth while the page says BELOW.
- **A chain** has no camera here.
- **A photo that is not on a plain ground** is refused: `python preprocess.py <original> <job>/photo.png`.

## Design

One command, no new dependency. Reused: `bench.cutout`, `camera.facing`, `camera.fit_ring`, `flat_camera`, `stones_on_photo.find_stones`,
`fit_photo.regions`, `finished.most_like` (give `vocabulary:` ids), `agent/LIBRARY.md`. Solids are the simplest that lie
on an outline, so that shape, count and place are wrong only where the reading is, and depth is visibly a placeholder.
- **Outlines are what you see.** A plate's or dome's points are its outline on the photo, walls included; the solid stays
  inside it on a slant. A part thinner than its own depth vanishes there: give a smaller `thick_mm`, or a `wire`.
- **Welds** in the page are metal nobody saw (a 1 mm wire between parts that did not touch): move the parts until they meet.
- **A ring camera under 0.95 is refused,** with the reason: nothing is built. Fix the marks, look at camera.png.
- **Openwork:** draw one outline round each cluster (several plates for one head); ground seen inside becomes openings by
  itself. Without `thick_mm` an upright plate is as deep as its strokes are wide. A raised part (a bezel) is its own element.
- **A stone seen just past the body** (within one of its widths) gets a small cup risen under it: the outline there was
  drawn short. Look at it in start.png; a stone farther off is listed as missing the body.
- **Earrings** (`bench.pair`, run by `bench.start` itself): each patch of the cut-out is one earring, read by the elements on
  it, built face-up, delivered side by side and laid as photographed by `Piece.poses`; cast post seat and bought post on each.
  A turned one: `camera: {left: {round: [..], nearer: [x, y]}}`. Where a post shows, its lean tells the
  tilt the round outline misses: `{left: {tilt_deg: [lean, turn]}}`, and read the red in start.png. Earrings read no other
  `camera:` form; a known size goes in `scale:`. A mirror pair: describe the left only. Settings, links and
  hooks are yours to build (engine/seats.py, cad/heads.py, findings.py).
- **"flat draft, no depth"**: nothing was read yet, so no score is given.
- **Pendant**: a library loop (cad.pendants.loop_bail) is added over the body's middle of weight and `Order.bail` is set, so it
  can be signed off; `chain_width_mm` in order.json sizes it. Drawn a bail yourself, or want a tube or hidden one
  (cad.pendants.tube_bail): `bail: none` in elements.yaml, then set `Order.bail`. The back is flat: hollow it yourself.
- **Oval bangle**: one element `{shape: oval, points: [the tube's middle line, all round, 5 or more], width_px: tube}` and no
  `camera:`. `inner_mm: [major, minor]` if the order says; without it 0.85 is assumed and the lean rests on that. The hinge,
  clasp and boxes are yours (cad/bracelets).
- **It takes several passes, and they are yours.** Run it, open start.png, correct what the red shows (an outline, the lean,
  a depth, plate instead of dome: a dome only where the face visibly swells), run again. Three passes is normal.
- **The overlap says nothing about depth or likeness.** A plate is a slab cut to the outline: it can score 0.9 and look
  nothing like a claw setting. Turn it in the live bench and build the real parts.
- **Stone boxes, motifs and heads on a band**: `{shape: plate, on: band, points: its outline, thick_mm: how far it stands out}`.
  It is seated flat where the camera sees it, on an oval band or a ring's. For a bangle, ask the wearer's size (`inner_mm:`).
- **A flat or domed piece seen at a slant: read the lean, do not assume face-on.** A stone's girdle: `camera: {round: [..],
  nearer: [..], length: ..}`. A bail or jump ring: `camera: {loop: {outer: [rim], inner: [rim], seen_from: above}, length:
  {ends: [[x, y], [x, y]], mm: ..}}`. An oval outline alone says nothing about the lean.
- **A stud's basket** is assumed open: rails round the pavilion, the culet free, a cross bar under it that carries the post.
  `basket: deep` puts the rails under the culet.
- **A stud with one round stone**: `{shape: head, points: the girdle, claw_tips: [[x, y] of every tip]}` (their count and angle are read; `claws: n` alone
  leaves the angle to the library).
  `claw_px:` the width of a claw on the photo, else the bench rule's diameter. The basket's depth is the rule's: a
  front photo does not show it.
  On a view with the side showing (lean 40 degrees or more), `basket_low: [x, y]` (the foot's point furthest out) gives
  the depth; else start.md says `depth not seen`: ask the customer instead of a dome or plate: the library's claw
  head at that size, with its seat and the stone. Never draw such a stud as a slab.
- **A ring's head with one round stone** (with the `hoop`): the same `shape: head`, `points` the girdle, `claw_tips`
  or `claws`. It stands on the finger's middle line and reaches the band.
- **A bezel** (a rim all round the girdle, no claws): `setting: bezel` on the `head`, on a ring or an earring.
- **A bead-set cluster** (beads stand in front of the stones, so the finder cuts a stone into pieces): mark two lists on
  the element, `stones: [[x, y, width]]` (the big faceted fields, width in photo px) and `beads: [[x, y]]` (the small round
  metal spots between them). The marks are taken as they are and checked: 3 or more beads round every stone.
- **Stones**: each `shape: stones` field is seated in the front of the drafted body (beads up to 1.4 mm, the
  library's claw head above). start.md names, by their place on the photo, the ones off the body or not held.
  No claw or bead stands above a stone's table: the draft dresses them down to it.
- **A domed body with an open back** (from a photo of the back, or the customer): `back: hollow` on the dome, 0.8 mm wall.
- **A ring's band:** its width and thickness are yours to decide inside the range start.md prints for this view
  (never a question to the customer), and the sheet says `chosen, not read`. A thickness goes in `thickness_mm:`
  under `camera: ring:`. A second known length (a stone) goes in `scale:`: start.md says how far the camera misses it.
  What one view can give depends on the angle between the finger and the line of sight (drawn rings): at 15 to 30 deg
  the width reads short (down to 0.74) and the thickness within 7 %; at 45 the width within 4 %, the thickness within
  8 %; at 58 the width within 10 %, the thickness -21/+23 %; past 64 do not trust either. With a second angle, read the
  thickness from the view that shows it (finger along the line of sight) and the width from the one that shows the
  band's side.
- **Shoulders that swell towards the head:** box them in `camera: ring: ignore` with the head (they are not plain band),
  then `{shape: hoop, shoulders: {outside: [[x, y], ..], across: [[x, y], [x, y]]}}`. `outside`: points on the outline of
  both shoulders, where no head covers it (thickness). `across`: the two edges of the band at one swollen place, near the
  head (width; without it the plain band's width is kept and start.md says so). The two sides are read as one
  mirrored profile; `symmetric: false` where the shoulders differ.
- **A ring whose shank or top follows curves** (several wires, open ends, crossings, swirls, an outline as the top):
  `camera: {top: {centre: [x, y]}}` (seen from straight above, the finger running up the photo; or `camera: ring:`), then
  per curve `{shape: curve, points, width_px, thick_mm}` (`closed: true`; `smooth: false` for corners) and the plain band
  `{shape: shank, width_mm, thick_mm, ends: [[x, y], [x, y]]}` (where it meets the top, one point each side; a
  guessed `gap_deg` can run the band on across an opening). Parts that do not touch are refused by name. A shape the draft has no
  word for is refused (`no draft for this shape`): never give it the nearest wrong one.
