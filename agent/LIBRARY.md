# Parts library

Parts with handles for a photo: positions traced on it, sizes in mm, counts. Each casts at its stated range and refuses
outside it with words. Code: `engine/bench/part_library/`. What is still missing:
[library_gaps.md](../analysis/audit_2026-12-23/library_gaps.md). To look at a part without Blender:
`bench.part_library.show.show(metal, 'part.png')`.

## Filigree petal or plate (`filigree.petal`)

Fine wire fill inside rails, on a flat, cupped or curled face; inner rails (midrib, veins) by their lines. For petals,
leaves, plates and pendants filled with lattice. Scrolls inside a frame are not this part (`bench.wires`).

- Patterns: diamond, grid, hex, scales, flower_of_life (cell from 3 mm) and star (hemp-leaf stars, cell = the
  triangle's side, from 2.6 mm at a 0.25 wire: the densest star the 0.4 mm opening rule allows). The star is for framed shapes, not round a
  whole band.
- A small ball closes the frame at the base and the tip, unless that end is a straight edge over three rails wide.
- Wires of different directions lie a little over and under each other. Where a cell is cut too small at a rail, the
  short wire is left out, not webbed over.
- On request: `cord` (twisted second rail, from 0.6), `grain` (a granule on each crossing, from 0.4).
- Range: 4 to 30 mm long, rail 0.6 to 1.4, fill from 0.25 up to the rail, cup up to half the half width, curl up to
  half the length; openings at least 0.4 mm, checked on the metal. A 0.25 wire passes castability with a warning.

```python
mm = trace.to_chart(cam, trace.Flat(z), petal_px)        # round the petal, base and tip traced the same way
metal = filigree.petal(mm, base, tip, cup=1.2, curl=2.0, pattern='star', cell=2.8, wire=.25, rail=.6)
metal = filigree.petal(mm, base, tip, cell=.9, wire=.25, ribs=[[base, tip]], cord=.6, grain=.5)
```

Measured on a 15 x 9 mm cupped petal (109 mm² of face), thickness weighted by area:

| fill | metal surface per mm² of face | p10 / p50 mm |
|---|---|---|
| diamond 1.6, wire .28 | 1.32 | 0.277 / 0.701 |
| diamond 0.9, wire .25 | 1.65 | 0.247 / 0.375 |
| star 2.8, wire .25, rail .7, midrib | 1.85 | 0.246 / 0.701 |
| the same with cord and grain | 2.01 | 0.247 / 0.701 |
| star 2.8, wire .25, rail .6 | 1.80 | 0.246 / 0.285 |
| designer's 011, whole piece | not known per petal | 0.244 / 0.247 |

The designer's flower carries 9,914 mm² of surface in all ([designer_vs_ours](../analysis/designer_vs_ours/README.md)).
At 1.8 to 2.0 per mm² that is about 5,000 mm² of petal face. This is not a petal-to-petal comparison.

## Granulation (`granules.dome`, `granules.field`)

A thin carrier covered with packed grain: a granulated dome (open below), or a field inside a rail round a traced shape,
flat or on a cupped face. The part packs the grain; read off the photo only the size, the outline and the granule.
Range: dome 4 to 30 mm across over the grain, rise 0.5 mm to a hemisphere, granules 0.4 mm to a sixth of the dome;
plate at least 0.5 mm, rail at least the plate. Grain at places of its own (a row, a flower): `strands.granules`.

```python
metal, centres = granules.dome(across=12, rise=5, granule=.6)
metal, centres = granules.field(mm, granule=.6, rail=.7)              # mm: the outline traced on the photo
metal, centres = granules.field(mm, face=filigree.surface(mm, base, tip, cup=1.0))
grain = granules.packed('grain', chart, places, plate, .5)            # places of your own: wires.solid(chart, [*grain], base, fillet=granules.neck(.5))
```

## Rope-wire petal, leaf and petal ring (`rope.petal`, `rope.ring`)

A petal or leaf drawn in twisted wire (2 or 3 strands), with ribs in the same rope and, if wanted, a lattice inside.
`ring` turns one traced petal round the flower's middle and joins the petals by a rope ring through their bases.
Range: rope 0.6 to 1.6 mm, 3 to 12 petals, base at least 1 mm from the middle; length, cup and curl as
`filigree.petal`. Petals that leave slivers under 0.4 mm (too wide for their count) are refused. No bend is tighter than
1.5 ropes (a sharper one bunches the strands): a traced corner comes out round, and a petal narrower than that is
refused. `border.rope` rounds its line the same way.

```python
metal = rope.petal(mm, base, tip, rope=.9, cup=1.0, ribs=[[base, tip]])   # mm: round the petal on the photo
metal = rope.petal(mm, base, tip, rope=.8, fill='diamond', cell=1.6)
metal = rope.ring(mm, base, tip, 5, centre=middle, rope=.8, cup=1.0)      # one petal traced, five built
```

## Lattice shank (`shank.lattice`)

**Draft, not for a finished piece:** cells are whole and equal, edges crisp; the measures reach the standard at
cell 0.9, not yet looked at beside a real one.

An openwork ring shank: two rails, a lattice between them flush with the outside, and a solid sizing plate at the back.
It goes once round the finger; fuse the head on top. Read off the photo: width, cell, pattern, rail.
Range: bore 14 to 23 mm, width 4 to 14, thickness 1.0 to 2.2, rail 0.8 to 1.6, at least 1.5 mm between the rails,
plate 6 mm up to half the ring. The finger hole is cut exactly. The plate ends on a
straight rail and runs out 2.5 mm further along each rail. A whole number of equal cells lies between its two ends,
so the pattern is stretched a little along the shank, and a diamond's cell is changed so its crossings fall on the
rails.

```python
metal = shank.lattice(bore=17.3, width=7.0, cell=2.0, pattern='diamond')
metal = shank.lattice(bore=18.0, width=8.0, pattern='hex', cell=2.2, plate=14.0)
```

## Pierced dome (`lace_dome.dome`)

**Draft, not for a finished piece:** with 17 sectors of five graded openings, edged, it passes on openings and crisp
edges and is 0.007 short on detail; not yet looked at beside a real one. Grading and bar width come from the trace.

A shell with openings traced on the photo, seen from the top, each cut towards the sphere's middle so its walls stand
square to the surface. Trace one sector and `repeat` it. Range: 5 to 40 mm across, rise 1 mm to 0.4 of the width,
shell 0.5 to 1.2; openings at least 0.4 mm, webs at least 0.25, rim at least 0.6. `edge` (0.4 to 0.8, 0 for none): a
raised round wire just outside each opening, where the photo shows one. Honeycomb lace: `bench.pierced`.

```python
holes = [trace.to_chart(cam, trace.Flat(), px) for px in traced]       # each opening's edge on the photo
metal = lace_dome.dome(across=16, rise=6, holes=holes, repeat=10, edge=0.45)
metal = lace_dome.dome(across=30, rise=5, holes=holes, thickness=1.0)
```

## Looped, arcaded, trellis or scroll gallery (`gallery.ring`)

The open wire work under a head: a foot rail, a top rail, and loops, round arches, a crossed-bar
trellis or mirrored pairs of curls (`scroll`, a bay from 6 wires wide) between them, on a plan that
narrows to 0.8 at the foot. Union it with the head; z = 0 is the foot rail. Range: top 3 to 25 mm, oval up to 1.8,
wire 0.6 to 1.4, rail 0.7 to 2.0, at least 5 bays, height from half the two diameters plus wire plus 0.4. Small loops
close their corners solid. A loop swells at its sides and blends into the rails. A trellis refuses a count that would
close its diamonds. Windows cut in a wall: `seats.open_gallery`.

`s_scroll` is one S-shaped wire a bay, a curl on the foot rail and its mirror under the top one. It builds on low and
small walls that `scroll` refuses: rail plus two wires plus 0.4 high. Under about 5 wires of height its curls read as
beads. It has fewer openings per cm2 than the designers' openwork (7.6 against 9.85 at 9 x 7 x 3.6); where `scroll`
builds, `scroll` has two to three times as many as `s_scroll`.

```python
metal = gallery.ring((9, 7), height=3, count=10, style='arches')
metal = gallery.ring((5, 5), height=1.6, count=8, style='loops', wire=.7, rail=.8)
metal = gallery.ring((11, 9), height=3.5, count=6, style='scroll', wire=.6)
metal = gallery.ring((9, 7), height=3.6, count=10, style='s_scroll')
```

## Channel along a curved line (`channel.along`)

Two walls, grooves for the girdles and a hole under every round stone, following any line on a flat face (z = 0). Union
it with the piece. Range: stones 1.2 to 3.5 mm, walls 0.55 to 1.2 (default by stone size), the line bending on a radius
of 3 stones or more and never coming back beside itself. Seats are cut for setting after casting; culets stay above
z = 0, and over solid metal the holes are blind until cut on through it (blind is allowed; cut them through where the
metal behind is under about 3 mm, for cleaning and light). Straight or round a band: `seats.channel_head`.

```python
metal, stones = channel.along(line_mm, 1.8)          # line: (x, y) traced down the middle of the row
```

## Flush (gypsy) set stones (`flush.set`)

Round stones sunk into metal that is already there: table level with the face, a ledge, a hole through. Range: stones 1
to 5 mm, 0.45 mm of metal between seats and to the edge, and metal under each as deep as the stone (0.62 x its size).

```python
metal, stones = flush.set(band, points, 2.0, normals=ways_out)        # points on the face
```

## Milgrain or rope border (`border.milgrain`, `border.rope`)

**Draft, not for a finished piece:** `border.rope` only; not yet looked at again. Its lay is even round bends when the
whole rope is on the face: trace the line at least half a rope inside the edge, or it hangs over and reads broken.
`border.milgrain` is ready.

Along any line traced on a face, open or closed, sunk into the metal and fused: one body, or it raises.
Range: bead 0.4 to 1.2, rope 0.5 to 1.8 over all. `normal` is the way out of the face (default +Z).
Do not use `cad.ornaments.rope` for long lines (227 s for 33 mm): `border.rope` is built on `lattice.rope`.

```python
line = np.column_stack([pierced.closed_curve(traced_mm), np.full(n, top)])
metal = border.milgrain(metal, line, bead=.5, closed=True)
metal = border.rope(metal, line, diameter=.8, closed=True)
```

## Texture inside a traced outline (`region.textured`)

Hammered, florentine, rigato, bark, diamond_cut, scale, brushed or fur inside the outline, seen from the top (+Z);
the rest stays polished. Gauges as in `texture.TEXTURES`. Outline at least 3 mm², wall behind the cut as
`texture.apply_layers` keeps it. For a band, use `texture.apply_layers` with a region name.

```python
traced = trace.to_chart(cam, trace.Flat(), px)
metal = region.textured(metal, traced, 'hammered')
metal = region.textured(metal, traced, 'florentine', angle_deg=30)
```

## Petal rosette (`star_rosette.rosette`)

**Draft, not for a finished piece:** pointed tips and a thin rim are mended; not yet looked at again.

Cupped petals with a midrib crease, a groove each side and a turned lip (`bench.wrapped_leaf`) round a beaded dome, by
size and petal count. The petals end in points and thin from 0.7 mm under the face at the root to 0.5 at the tip,
rising as they go. Range: 9 to 25 mm over the tips, 6 to 16 petals. The caged ribbed rosette of a dome ring:
`cad.rosette.ribbed_rosette`. Flat star and quatrefoil outlines: `bench.straps.star`.

```python
metal = star_rosette.rosette(14, 8)
metal = star_rosette.rosette(9, 6)
metal = star_rosette.rosette(25, 16)
```

## Rimmed enamel or inlay cells (`cells.field`)

A flat plate with flat-floored cells traced on the photo, and the fills, level with the rim. The fills are laid in
after casting and never go in the STL. Range: depth 0.3 to 0.8, floor 0.6, rim from 0.4, wall from 0.3, cells from
0.6 wide. On a curved form, or from the photo's pixels: `bench.photo_cells`.

```python
metal, fills = cells.field(outline_mm, [cell_mm, other_mm], depth=.5, fill='enamel_blue')
problems = finish.fill_problems(metal, fills)          # empty
table = finish.fill_table(fills)                       # as export.deliver takes them
```

## Not ring styles: `cad.shank_star`, `cad.shank_wire`, `cad.shank_loop`

Each was traced on one training photo (rg154, rg190/rg230, rg158) and finds no other ring. Do not pick them for a new
ring.

## Scalloped halo (`halo.scalloped`)

`cad.heads.halo_head`'s plate, melee seats and shared beads, with a round lobe about every stone; the seats are cut.
Range: centre 3 to 14 mm (any shape halo_head takes), melee 0.9 to 2.0. The centre's own head is not here.

```python
metal, stones = halo.scalloped('round', 5, 5, melee=1.0, karat=18)
metal, stones = halo.scalloped('oval', 8, 6, melee=1.3, karat=18)
metal, stones = halo.scalloped('cushion', 7, 7, melee=1.6, karat=18)
```

## Carved field round small stones (`scallop.carve`)

For bead-set stones in a cup, a disc or a ribbon that would otherwise stand in a flat plate as balls on posts: a sunk
floor, a soft raised rim round every stone that joins the border as scallops, an arm of metal from every bead into the
border (or to its neighbour), a border with a soft roll. It carves only; stones, seats and beads are yours, on the same
chart (`trace.Flat`, `trace.Finger`, `chart.Face`). Range: round stones 0.9 to 2.0 mm; at least 0.40 mm of metal under the sunk
floor; an arm no thinner than the karat's smallest bead (0.40, 21k 0.50, 22k 0.55).
`field.cores`: what the setter's bur leaves of each bead.

```python
field = scallop.carve(trace.Finger(9.9), stones, beads, outline, karat=18, under=-1.25, edge='free')   # (s, v, diameter) rows
field = scallop.carve(trace.Flat(z), stones, beads, circle, karat=18, under=-0.7, lip=0.25)       # inside a cup's lip
metal = seats.apply_settings(metal - field.cut + field.add, [setting]) + field.bed
```

`slope=` (a function: the border's inner side): one smooth surface with a ditch, no cuts; better inside a cup (rg173).

## Woven claws (`woven.claws`)

Claws for a round stone whose bars cross on the way up, closed over the stone, seat cut. Range: stone 3 to 10 mm,
4 or 6 claws, wire 0.6 to 1.2. The casting form with open claws: `bench.claws.open_claws`.

```python
metal, stones = woven.claws(4, 4, wire=.7)
metal, stones = woven.claws(6.5, 6)
metal, stones = woven.claws(9, 6, wire=1.0)
```

## Against the designers' files (`bench.standard`, ac4d37bb)

One example of each part, graded as the work named. Below a designer range is a shortfall to weigh, not a casting
failure. A bare plate under a border or texture counts against "detail". "Passes" is inside on every measure read
(openings, detail, edges, walls, polish, as the work has them); "from" is the low end of the designers' range.

Draft parts (marked above) are not for a finished piece, whatever this table says.

| Part | As | Result |
|---|---|---|
| filigree.petal | filigree | passes |
| granules.dome | filigree | short: no openings, detail 0.79 (from 0.90) |
| rope.ring | filigree | short: openings 2.6 per cm2 (from 23), depth 0.44 (from 0.73) |
| shank.lattice | openwork | passes at cell 0.9: openings 23 (from 9.9), detail 0.75 (from 0.73), edges 0.34 (from 0.23); larger cells fall short |
| lace_dome.dome | openwork | 17 x 5 edged openings: openings 11.6 (from 9.9), edges 0.67; short: detail 0.723 (from 0.73) |
| gallery.ring, loops | openwork | short: openings 5.4 (from 9.9) |
| gallery.ring, trellis | openwork | short: edges 0.11 (from 0.23) |
| gallery.ring, scroll | openwork | short: openings 6.4 (from 9.9), edges 0.12 (from 0.23) |
| gallery.ring, s_scroll | openwork | short: openings 7.6 (from 9.9) |
| halo.scalloped, stones not counted | pave | short: detail 0.61 (from 0.66) |
| woven.claws | openwork | short: openings 7.7 (from 9.9) |
| border.milgrain | pave | short: detail 0.23 (from 0.66) |
| border.rope | plain | passes |
| region.textured | plain | passes |
| cells.field | plain | passes |
| star_rosette.rosette | filigree | short: no openings, fine detail 0.22 (from 0.62), detail 0.61 (from 0.90) |

What would bring a short part into range (not tried; no range is changed):

- granules.dome, border.milgrain, woven.claws: short by nature. A small part is held against a whole piece's range: a
  grain dome has no openings, a bare plate under the milgrain has no detail, and a claw head has few openings.
- rope.ring: fill the petals (`fill=`), which adds openings and depth.
- shank.lattice, lace_dome.dome: more and smaller openings, thinner bars, a crisp edge round each.
- gallery.ring: loops, more bays; trellis, flat bars with a crisp edge; scroll, more turns per gallery.
- halo.scalloped: finer beads and cut-downs.
- star_rosette.rosette: graded as filigree it has no openings by design; sharper creases and grain would add detail.
