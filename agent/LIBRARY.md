# Parts library

Parts with handles for a photo: positions traced on it, sizes in mm, counts. Each casts at its stated range and refuses
outside it with words. Code: `engine/bench/part_library/`. What is still missing:
[library_gaps.md](../analysis/audit_2026-12-23/library_gaps.md). To look at a part without Blender:
`bench.part_library.show.show(metal, 'part.png')`.

## Filigree petal or plate (`filigree.petal`)

Fine wire fill inside rails, on a flat, cupped or curled face; inner rails (midrib, veins) by their lines. For petals,
leaves, plates and pendants filled with lattice. Range: 4 to 30 mm long, rail 0.55 to 1.4, fill from 0.25 up to the
rail, cup up to half the half width, curl up to half the length; openings at least 0.4 mm, checked on the metal.
`cup` above 0 lifts the edges, below 0 domes the petal. Scrolls inside a frame are not this part (`bench.wires`).

```python
mm = trace.to_chart(cam, trace.Flat(z), petal_px)        # round the petal, base and tip traced the same way
metal = filigree.petal(mm, base, tip, cup=1.2, curl=2.0, cell=1.6, pattern='diamond', rail=.7, wire=.28)
metal = filigree.petal(mm, base, tip, ribs=[[base, tip]], pattern='flower_of_life', cell=3.6)
```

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

## Not ring styles: `cad.shank_star`, `cad.shank_wire`, `cad.shank_loop`

Each was traced on one training photo (rg154, rg190/rg230, rg158) and finds no other ring. Do not pick them for a new
ring.
