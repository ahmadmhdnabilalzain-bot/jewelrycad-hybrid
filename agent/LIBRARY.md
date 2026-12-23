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
