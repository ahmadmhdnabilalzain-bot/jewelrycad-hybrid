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
```

## Rope-wire petal, leaf and petal ring (`rope.petal`, `rope.ring`)

A petal or leaf drawn in twisted wire (2 or 3 strands), with ribs in the same rope and, if wanted, a lattice inside.
`ring` turns one traced petal round the flower's middle and joins the petals by a rope ring through their bases.
Range: rope 0.6 to 1.6 mm, 3 to 12 petals, base at least 1 mm from the middle; length, cup and curl as
`filigree.petal`. Petals that leave slivers under 0.4 mm (too wide for their count) are refused. The outline is followed
point to point, so trace enough points for a smooth curve.

```python
metal = rope.petal(mm, base, tip, rope=.9, cup=1.0, ribs=[[base, tip]])   # mm: round the petal on the photo
metal = rope.petal(mm, base, tip, rope=.8, fill='diamond', cell=1.6)
metal = rope.ring(mm, base, tip, 5, centre=middle, rope=.8, cup=1.0)      # one petal traced, five built
```

## Lattice shank (`shank.lattice`)

An openwork ring shank: two rails, a lattice between them flush with the outside, and a solid sizing plate at the back.
It goes once round the finger; fuse the head on top. Read off the photo: width, cell, pattern, rail.
Range: bore 14 to 23 mm, width 4 to 14, thickness 1.0 to 2.2, rail 0.8 to 1.6, at least 1.5 mm between the rails,
plate 6 mm up to half the ring. The finger hole is cut exactly.

```python
metal = shank.lattice(bore=17.3, width=7.0, cell=2.0, pattern='diamond')
metal = shank.lattice(bore=18.0, width=8.0, pattern='hex', cell=2.2, plate=14.0)
```

## Pierced dome (`lace_dome.dome`)

A shell with openings traced on the photo, seen from the top, each cut towards the sphere's middle so its walls stand
square to the surface. Trace one sector and `repeat` it. Range: 5 to 40 mm across, rise 1 mm to 0.4 of the width,
shell 0.5 to 1.2; openings at least 0.4 mm, webs at least 0.25, rim at least 0.6. Honeycomb lace: `bench.pierced`.

```python
holes = [trace.to_chart(cam, trace.Flat(), px) for px in traced]       # each opening's edge on the photo
metal = lace_dome.dome(across=16, rise=6, holes=holes, repeat=10)
metal = lace_dome.dome(across=30, rise=5, holes=holes, thickness=1.0)
```

## Gallery: loops, arches, scrolls or trellis (`gallery.ring`)

The open wire work under a head: a foot rail, a top rail and the pattern between them, on a plan that narrows to 0.8 at
the foot. Union it with the head; z = 0 is the foot rail. Range: top 3 to 25 mm, oval up to 1.8, wire 0.6 to 1.4, rail
0.7 to 2.0, at least 5 bays, height from half the two diameters plus wire plus 0.4 up to the narrower of the top. Scrolls
need a height of rail plus two wires plus 0.4, and their curls read as curls only well above that (under about 5 wires
they look like beads). A trellis refuses a count that would close its diamonds. The scroll has fewer openings per cm2
than the designers' openwork (7.6 against 9.85 at 9 x 7 x 3.6). Windows cut in a wall: `seats.open_gallery`.

```python
metal = gallery.ring((9, 7), height=3, count=10, style='arches')
metal = gallery.ring((9, 7), height=3.6, count=10, style='scroll')     # or 'trellis', 'loops'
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

## Ribbed rosette (`star_rosette.rosette`)

Ribbed petals round a folded star with a bead, by size and petal count; one star tip under each petal. Range: 9 to
25 mm over the tips, 6 to 16 petals. Smaller or with fewer petals they come off the star. A stone seat in the middle:
`cad.rosette.ribbed_rosette(centre='seat')`. Flat star and quatrefoil outlines: `bench.straps.star`.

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
