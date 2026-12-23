# From a photo to a build (PC-05): ideas from reading the 26 build.py

Status: `bench.start` (f2337b3, after the audit) now writes a first `build.py` from a photo, an order and `elements.yaml`,
its parts on the photo's outline. Still open: not measured on an unseen photo, depth is not read from any photo, and the
hand-written builds are unchanged.

Not measured. This is what the builds have in common, and what follows from it.

## Every build does the same five steps

1. **Camera**: photo pixels to millimetres. Either a flat scale (facing camera) or a ring camera fitted to two rims.
2. **Readings**: points, outlines and stone places clicked on the photo, written into the code as constants.
3. **Depths**: everything the photo does not show (thickness, relief height, back), decided by the builder.
4. **Solids**: plates from outlines, wires and bars along lines, lofts through sections, rings, stone seats, then holes.
5. **Sign-off**: order, stones counted on the photo, bought parts, the lighter version.

Steps 1, 4 and 5 are code that can be shared. Steps 2 and 3 are data. Today both are mixed into Python, which is why
each new piece is a new program of 100 to 1450 lines and 15 builds never open their photo.

## A data file per piece instead

```yaml
photo: {file: x.png, camera: {kind: facing, mm_per_px: 0.05}}   # or kind: ring, rims: [...], bore_mm: 17.3
parts:
  - {type: plate, outline_px: [...], thickness_mm: 1.2, edge: {width_mm: 0.45, up_mm: 0.35}}
  - {type: wire, path_px: [...], diameter_mm: 0.9, height_mm: 1.4, closed: false}
  - {type: loft, along_px: [...], sections: [{at: 0, width_mm: 2.0, height_mm: 1.6}]}
  - {type: ring, centre_px: [..], radius_mm: 2.0, wire_mm: 0.8, axis: X}
  - {type: stone, shape: round, size_mm: 3.0, at_px: [..], setting: bezel}
repeat: {mirror: x}        # or around an axis, n copies
order: {kind: earrings, karat: 18, colour: white, bought: [...]}
light: {plate.thickness_mm: 0.9}
```

One builder reads it, using `bench.solids`, the seats and the sign-off. A model only has to fill the file, which can
be checked before anything is built (every stone on a part, every depth given, pixel points inside the photo), and the
build's outline can be laid over the photo for a first fit check in seconds.

## Where this covers and where it does not

- Likely covered: flat, mirrored or repeated pieces with stones (earrings like rehearsal_r7, hoops, plaques, plain and
  stone rings, chains from bought parts).
- Not covered: sculpted or chased forms and layered relief (panther, rehearsal_r4 and r6, met450957). These need
  their own element types, and those are the rehearsals that failed.

## How to find out cheaply

Write the data file for two pieces that are already done (one flat, one ring), build them with one builder, and compare
digest or card verdict with the records. Then time one unseen photo of the same kind. If filling the file takes most of
the hour, the readings (step 2) need their own tool next.
