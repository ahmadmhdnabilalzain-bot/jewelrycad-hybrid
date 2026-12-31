# Skill: pendants from a photo

Tools: `camera.facing`, `bench.straps`, `bench.wires`, `cad.chains.drape`, `pendant_hang.hang`, `checklist.Bail`. Worked example: `pieces/neck10010/build.py`.

1. **Cut the chain off first.** Crop the photo to the piece and clear everything above the bail. Shop pictures paint the
   background behind openings black: clear pure black too, or every opening counts as missing metal.
2. **Is it really flat on?** Look for side walls. A round rim's front circle gives the turn: its width over its height is
   the cosine, and wall seen = depth x sine. Which side of a HOLE shows its wall tells which side the lens is on. If the
   far end shows more wall than the middle, the lens is near: give `facing` a `dist`.
3. **Find the domes.** Compare the middles of the rim, of each star and of the stone. If they walk sideways, the piece rises
   towards the lens by (shift / sine of the turn). The outline alone never shows this.
4. **Scale** from a stone: try the calibrated sizes and keep the one whose bezel or prongs also come out normal. Say that it
   is an assumption.
5. **Fretwork: stars, lattices, Greek keys.** Enlarge one strap 7 times first. Shadow lines along both sides of a round
   highlight mean a narrower wire lying on a wider one: `wires.layered` on a `trace.Lifted`, one wire per side, so the corners
   stay. Fillet 0.04, or the shadow line fills up. A flat, sharp strap (`straps.strap` with a `bevelled` section, then
   `straps.lift`) is right only where the photo shows a flat top with one hard edge. Half-round rings: `straps.rounded`.
6. **Stems, finials, balusters:** `straps.read_profile` on the side that nothing covers, then `straps.turned`. Never type a
   turned profile in by eye.
7. **Sunk stars and octagons:** all sides stand equally far from the middle, so an extrusion with `scale_top` is an exact bevel.
8. **Hang last**, on the finished metal with the setting: `hang` finds the line through the centre of gravity. A bit or a
   charm on one side moves the loop off the middle (0.3 mm on the key). Pass `checklist.Bail` to the order: the sign-off
   measures on the written STL that the loop is closed, the chain passes and the piece hangs straight.
9. **The customer pictured a necklace: show one.** Read the chain's line in the photo through its flat links and its ends;
   `cad.chains.drape` lays the links on it. It starts with a flat link: cut the line so that a flat one lands over the jump
   ring. Give chain and jump ring as `Piece.findings`: on the 3DM and in the pictures, never in the STL.
10. **A second colour on one casting** is plating, or a separate part that is soldered. Say which. Plating is
   `Piece.plated` ([page](colour_and_finish.md)): the picture and the factory page then show it.
11. **Raised borders:** `straps.strap(outline, straps.rounded(...), closed=True)` over the edge of the sunk field.

Mistakes already made:
- Chain and white bezel were left to the notes: a judge sees the picture, and there they were missing.
- The rim's side was read as shallow panels. Enlarge the side strip 14 times and trace its openings like any other element.
- Black in an opening was decided without proof. Compare it with the black inside the chain's links: the same = background.
- The lattice was cut as flat bevelled strips: the outline agreed and the judge still named it the worst difference.
- A band round the loop with the loop's own radius gave a torn skin: two skins must cross or keep 0.03 mm apart.
- Turning the camera in the wrong order made the stem lean: the piece turns on its own upright (`facing` does this now).
- The radius of a turned part was read along X; its visible edge stands square to the view, 2 % off at 13 degrees.
- The photo's pixel stairs were turned into the metal as fine rings; `read_profile` takes them out.
- Bevels at 34 degrees count as a badly faceted curve in the quality gate. A designed edge turns more than 40: use 45.
- One pixel is not zero: pixel 0 has its middle at 0.5. A whole stem came out one pixel fat on both sides.
- The bit's plate began at its visible edge and left a slit beside the stem's waist. Run every part well into its neighbour,
  and read `rep['machines']['measures']['gap']`: it named the place.

Slide pendant loop and half-drilled pearl cup: `agent/skills/clasps.md`, "Catches and other worn parts".

## CB16: a paved figure with drops that move

- **Clay gives the volume, once.** Take only the plain skin of the clay (leave out ears, nose, eyes, mouth, loops) and turn
  it into about a hundred numbers: `Form.fit(points, centre, degree)`. Degree 12 followed a head to 0.06 mm in the middle of
  its points. The build then needs no mesh file, is exactly mirrored, and has none of the clay's melted stones.
- **Every line of the face is its own shape**, read on the photo and laid on that skin: a bar for the nose bridge, a tube for
  the brow, `carved` for the mouth, `raised` for the lip, a hollowed leaf for the ear. `join(a, b, soft)` rounds the seam.
- **Lower the skin before setting.** The photo's outline runs over the stones. Put the metal about 0.3 mm under it.
- **Pavé of mixed sizes:** `pack(...)` places the stones that can be recognised on the photo first, then fills every hole
  with the largest size that fits. The lattice bead placer (`surface_pave.bead_sites`) drops stones on such a layout;
  `grains(...)` puts each bead where it holds the most stones and tells the open arc of every stone. A stone that cannot
  be held gets 0.1 mm smaller and is tried again. It is never left out in silence.
- A grain holds only when it stands over the crown: 0.12 mm over the edge, top 0.2 mm or more above the girdle. With 0.08 mm
  the sign-off found one stone in ten not retained.
- **No plain metal between the stones.** After the holding grains, `fillers(...)` raises smaller ones shoulder to shoulder in
  what is still bare, 0.9 of a diameter apart so that they fuse. Hundreds of them add fine crevices: ask
  `machines.too_fine` and the full machine table again, because a printer can drop out.
- **Stones level:** seat plane at `girdle_level('round', d) + 0.02` under the skin, beads of `pave_bead_height(d)`.
- **Keep-out distances are not the shapes.** Give the stones their own distance for "stay out of this cup or groove"; when it
  shares a name with the shape's field, the cup is filled with metal.
- **Hollow** by the same smooth skin moved in by the wall, thicker behind a deep groove or a set stone, open downwards
  through the neck. The standard and the lightweight version differ in that wall and nothing else.
- **Drops move.** Closed eye through closed staple, 0.6 mm wire, 1.24 mm inside, so 0.32 mm free all round. On a ring of drops
  check the inner corners of the neighbours' bezels too: they meet long before the fronts do. Give `sign_off` an
  `assembly` (parts, bought pin, links): it proves that nothing touches and nothing comes away.
- **Look at the links again in the lightweight version.** A wider bore behind the collar cut the inner leg of every staple
  open. The front looked the same and only `holds:` in the sign-off said it. Give the whole staples back after the hollow is
  cut. `cad.bracelets.check.link_failures(piece.assembly)` tells it in minutes, before the long sign-off.
- **Show the drops' faces.** Readers call a deep bezel a drum: a cup of 1.05 mm was enough for a 3 mm stone. Turn the side
  drops towards the eye as they hang in the photo; their staples stay square to the collar.
- **Hanging:** the loop goes over the centre of mass in depth, or the face nods. Check it with `pendant_hang`.
- **Clip bail:** body and gate with three knuckles, 0.3 mm free everywhere, a bought pin. Its spring or snap is not cast.
  Seen from the front it shows only a thin seam and two pin heads: put the pivot behind the front face, the tongue on the
  gate, the cheeks on the body. A gate that folds inwards ends UNDER the body, on a slant its own swing clears. A lap the
  other way round looks the same closed and does not open: sweep the gate over its angles after every change.
- **Spikes:** long ones are cones of their own, laid in as `Piece.fills`. A round stone set upside down is too stubby.
- **A height field with a hard edge tears the skin** into saw teeth. Smooth the drawn field by about one marching step first.
- **Behind a deep bed (an eye, a nose) the wall gets thin** where the hollow does not know the bed: thicken it there.
- Inlaid stones (a nose, a tile) are `Piece.fills`, coloured stones `Stone(material='ruby_cz')` ([page](colour_and_finish.md)).
- **Mixed pavé that readers accept:** click the large stones one by one, carry the same large sizes round the turned side,
  and let `bench.pave` fill only what stays open, with two or three small sizes. Even small stones were named wrong by two
  readers of three; the mixed coat passed all three with fewer stones (190 against 225). `pave.SQUEEZE_MM` at half its 0.30
  keeps the fillers from pushing the large ones apart; at 0 the rows get holes. A field's least size decides how many come.
- **Girdles too close are only a line in `report['problems']`** ("two girdles are 0.031 mm apart"); the sign-off does not
  refuse them. Take the smaller stone of every pair under 0.05 mm out before the beads are set; grains fill its place.
- **Hundreds of coarse grains fail the whole piece.** The detail check looks at the 95th percentile, and grains are most of the
  curved skin. Turn each pin as one profile: 24 sides, 9 degrees a step over the dome, no seam between pin and dome.
- Merge facets at 0.0005 mm: at 0.002 mm the skin's facets grew past the printer's 0.1 mm.
- Size: a piece over a million facets takes its sign-off a quarter of an hour and several GB. Check stones, links and
  `quality.gate` on their own first.

## CB15: a flat figure, one enamelled relief over a hollow back

- **Tool:** `bench.heightmap`. One front height map and one back height map on the photo's own pixels, closed into one skin.
  Good for a cameo, a plaque, a profile. Not for undercuts: rings, pins and loose parts are exact CAD, added afterwards.
- **Outline and openings come from the photo's black cloth**, then every opening is confirmed on the back photo. Dark shadows
  inside the gold look the same as cloth.
- **`belly` gives each lock its own roundness.** Heights at the seams decide which lock lies over which; one photo does not
  tell them, so write them down as decisions.
- **Petals and flowers: `bench.petal_field`, each one placed as a form.** Reading them off the photo's light and dark
  (`scales`) gave loose round pebbles, and three of three readers refused the piece for that alone. What reads as a flower:
  pointed ovals (half width .30 of the length) round a small sunk heart, clicked on the photo with the way each petal
  points. A few whole flowers lie a layer higher than the rest. Curls: `rows` along the traced middle, half width .235.
- **Judge relief on the matt view, not on the coloured one.** A painted flower can look right while its form is a pebble.
- **A face in a height map:** few height points for the broad form, a formula for a plane (the cheek), then only the
  features with an edge. A hundred points set on the photo's highlights gave a rippled cheek and a crumpled eye, and readers
  failed the piece for the eye alone: a highlight is a slope, not a height. Trace on a pixel grid over the enlarged photo.
- **A face in profile has a profile eye.** From the side it is a small wedge: the lid hangs from the brow, slants down to one low
  point and ends there, close by the bridge of the nose. An almond with a line all round it is an eye seen from the front;
  two readers failed the piece for it. Build masses that meet (forehead over the lid, nose, hollow beside it, cheek), and only
  then the few edges: lid, wing, lips. Brow, wing and lips laid on as strokes look like bars stuck on a mask.
- **Shadow:** the matt view's lamp stands 15 degrees high, so a step hides 3.7 times its height; a brow 0.2 mm proud darkens
  the first 0.7 mm under it. The photo's black socket is mostly patina: paint it. Preview the height map with cast shadows from
  both sides, enlarged beside the same crop of the photo, before meshing.
- **Check the face with `bench.face`** (mesh the face's part of the map, `figure.see`, traced creases and the cheek's
  plane; landmarks say nothing when the build stands on the photo's own pixels). A brow found 93 % beside a chance of 85 %
  proves little: folds lie close together there, so look at the overlay. `bench.warp` is for clay, not for height maps.
- **Straps that meet:** take the highest of all their fillets first, then lay the straps. One after another, each fillet
  lifts the strap before it into a lump at the joint. A strap has a flat top and a changing width; a tube reads as wire.
- **A pool of clear enamel** lies level and sunk, with a scalloped edge where petals reach in; its bank carries the petals'
  colour. Rippled, or following the slope of the lock, or swelling, it mirrors a lamp and turns grey in the picture.
- **Enamel that runs:** one body with a colour at every vertex, named `enamel_painted`. Nine tones in nine bodies show steps.
- **Even wall:** `under` measures it square to the skin. A back that is only "front minus 0.6" is too thin on slopes.
- **Ring beside the centre of mass:** let the wall grow towards the ring's side, late and steep (thin for most of the way,
  thick at the far end): that moves the centre further per gram than an even slope. `pendant.tilt` turns the whole casting
  about the ring's crest; a ring that is loose in a hook lets the body turn about the hook instead, which hangs further off.
  Work that angle out yourself (the wire rests at the highest place its centre can reach in the opening) and report it.
- **Bail of a leaning ring:** give the point under the ring's crest, not its middle, or the chain is tested against its flank.
- **A loose ring cast in place:** scan its clearance to every body (0.3 mm or more) before the long run. A squarer oval clears
  more than an ellipse of the same size.
- **Enamel over relief:** lower the gold by the cell depth, divided by the slope, and let `tiles` fill between the two maps,
  one body. Cells of 0.25 mm are encrusted enamel, not champleve: say that a test firing comes first.
- **Lightweight version** is the same build with a thinner wall: `versions.two_versions(piece, out, lighter=...)`.
  It is refused where a view sees the difference, also through an opening (`bench.shown_loss`: 0.05 mm deep over 0.10 mm2):
  keep the full wall behind every opening.
- **No switch in a height map.** A rim that was turned off inside a circle round an opening left a 0.14 mm fin on the circle;
  the machines table refused the light version. Measure the distance with that opening filled instead.
- Round the edge between side and back (0.16 mm): the sharp one failed the detail gate.
- Run one heavy job at a time: a render beside other builds of this size ran the machine out of memory.

## A hanging figure on baroque pearls (rehearsal_r2)

- **Split by part.** One frame file (origin, scale from the ordered height, `Parts`: metal, cuts, fills, findings), one module
  per part, one `build.py`. The parts can then be built side by side.
- **A baroque pearl** is a domed slab over its traced outline (`Pillow` in `pieces/rehearsal_r2/body.py`): the pearl is a
  fill, its seat a cut 0.06 mm larger, a cast peg holds it. A drop pearl on a bought pin is a fill held by the finding.
- **Lay the plumage with `bench.feathering` from the start.** Cells cut by colour read as blobs: three of three readers named it.
- **A head made of one pearl still needs its beak and brow** as forms of their own; a smooth ball with a knob reads as a button.
- **Plumage that reads as feathers** (rehearsal_r2; short upright leaves read as polka dots to every reader): leaves at least
  twice the row pitch long and a little wider than the column pitch (24 x 56 px on 22 x 27), `rows(flow=flow_along(strokes))` with
  strokes drawn root to tip down the photo, `lift` about 0.35 mm, `rim_mm` 0.18, colours read at each leaf's open part,
  `None` for the gold fringe, `back=` for the far side. The bird's step takes about 150 s and 5 GB: run no other heavy job beside it.
- A spare block over the perch also swallowed the tail behind it: spare the parts themselves, then look at the front.

## A flat plate with openings (`bench.flat_plate`)
`flat_plate(outline, thickness, holes=(...), round=.2)`: traced (x, y) loops in mm, both faces' edges rounded. It refuses
a sheet or web under 0.5 mm (filigree sheet: `floor=.25`) and an opening under 0.4 mm. Domed or blended into other metal:
use `bench.prism.Prism` with `bench.forms`. Test: `engine/bench/test_flat_plate.py`.

## The pin of a brooch (`bench.pin_catch`)

Its first page shows the run and names the source of every number. Test: `engine/bench/test_pin_catch.py`.

1. **Finish the back first**, then `closure(host)`, `fit(host)`, and `failures(metal)` on the finished casting. It swings the
   stem to 90 degrees and names the part and the angle where something is in the way.
2. **Only the two pads are cast.** Joint, rivet, stem and catch are bought: `findings=c.findings()` puts them in the 3DM,
   `c.bought` is the order. Say in the remarks: solder joint and catch in line, rivet the stem in last, away from the heat.
3. **Place.** Joint and catch go in the **top third** of the brooch, or a heavy one tips forward
   ([Ganoksin, pinback placement](https://www.ganoksin.com/article/pinback-placement-hints/)); without `at` the pin lies
   there, and never under 1 mm over the centre of weight. The back must be
   26.4 mm long along the pin (shortest pin back 25.4, 0.5 at each end); a shorter one is refused with the missing number.
4. **Measure the bought joint and catch** before casting: no source gives their sizes, the drawn ones are stand-ins.
5. **On a hollow back the pads become posts** (`dims['pad_tallest']`): 5 mm posts in a 0.6 mm dome gave two masses that need
   their own feeder. Move the pin nearer the rim or a rib, or give the feeders' places in the remarks.
