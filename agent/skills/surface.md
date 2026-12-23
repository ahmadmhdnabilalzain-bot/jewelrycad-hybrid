# Skill: engraving on a face, hammered and bark surfaces

Surface comes last: build the form, the seats and the finger hole first, then cut the surface into the finished metal.

## Engraving on a face (signet table, plate, tag)

| What the photo shows | Tool |
|---|---|
| A name or a word, any script | `bench.words` ([relief](relief.md), "A name or a word") |
| A crest, monogram, scroll or symbol with clean lines | `bench.rectify` to trace it flat, `bench.relief` grooves to cut it ([relief](relief.md)) |
| Many short dark cuts on a sculpted form (mane, feathers) | `bench.chase` ([sculpting](sculpting.md)) |
| A whole motif that stands up from the face | `bench.relief` levels and strokes |

A groove is 0.3 mm wide or more, 0.2 to 0.5 deep, never deeper than wide, with 0.3 mm of metal between two (the table in
[relief](relief.md), step 8). A line finer than that in the photo is cast at the floor: say so in NOTES.

## Read the detail off the photo first: `bench.detail`

For engraved lines, hatching, hand lettering, small flat motifs and bead rows that no other page's tool sets.

```python
from bench import detail
crop = detail.crop(photo, (-4, 4), (-3, 3), cam=cam, chart=Flat(9.8))   # or face=rectify.from_corners(..); Finger(r) on a band
crop.ruled(1.0).save('face.png')                       # look: flat, enlarged, in mm
reading = detail.read_lines(crop)                      # read_shapes(crop): filled marks; dark=False: bright ones
reading.overlay(crop).save('read.png'); print(reading.report())
reading = reading.keep('l2', 'l3', 'l8')               # or drop(..)
reading.save('face.json')                              # build.py: reading = detail.load('face.json')
metal = relief.laid(metal, Flat(9.8), relief.Motif(strokes=tuple(reading.strokes(0.25))))     # or reading.levels(0.3)
Piece(..., remarks=reading.remarks())                  # hand engraving, on the spec sheet
row = detail.read_beads(crop, [(-3, 2), (3, 2)])       # then cad.ornaments.milgrain(chart.place(*row.path.T),
                                                       #   row.diameter, closed=False, pitch=row.pitch)
```

- **A reading is a proposal.** The tracer sees dark, not engraving: shadows beside relief, dirt and the edges of openings
  come out as lines. Hold `read.png` beside the photo and keep only what is a cut. Raised forms are not read this way.
- `build`: casts, 0.3 mm or wider. `hand`: seen but finer, never modelled, on the spec sheet. `unresolved`: under 2.5
  photo pixels, counted only. `doubtful`: soft, faint or too wide, neither built nor listed.
- The report's px/mm is the photo's own. Under about 25 px/mm most engraving is not readable: take a closer view, or
  write it as hand work. Never draw from your memory what the photo does not show.
- Depth is not in one photo: decide it and say so. A name or word whose text is known: `bench.words`, not a trace.

## Hammered, bark and other repeating textures: `texture.apply_layers`

Never sculpt or trace these: an exact field is cut into the surface, and the solid stays closed.

```python
import texture

# a ring: finger axis Y, its middle at the origin, head +Z. bore_r keeps the inside smooth.
metal, rep = texture.apply_layers(metal, [{'kind': 'hammered', 'region': 'outer'}], ring=True, bore_r=inner_d / 2,
                                  protect=near_stones)          # (N, 3) vertices -> True where nothing may be cut
# a pendant or an earring: the face toward +Z
metal, rep = texture.apply_layers(metal, [{'kind': 'bark', 'region': 'front'}], ring=False)
```

- Kinds: `hammered` (dimples), `bark` (wavy cracks), `florentine`, `rigato`, `diamond_cut`, `brushed`, `scale`, `fur`.
  `satin` and `sandblast` are a finish, not geometry: they go on the spec sheet (`rep['notes']`).
- Size it from the photo: count the dimples or cracks across a known width, then `'pitch': mm` and `'depth': mm` in the
  layer. The defaults are the trade's (hammered: pitch 2.5, depth 0.15).
- `protect` covers every seat, claw and bead. Without it the texture runs over them.
- About 20 s on a band or a small plate; the faces grow to 0.5 to 0.7 million, so do it once, at the end.
- Look at it under one low light (`look.raking`) beside the photo: polished renders hide a shallow texture.
