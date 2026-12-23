# Skill: engraving on a face, hammered and bark surfaces

Surface comes last: build the form, the seats and the finger hole first, then cut the surface into the finished metal.

## Engraving on a face (signet table, plate, tag)

| What the photo shows | Tool |
|---|---|
| A name or a word, any script | `bench.words` ([relief](relief.md), "A name or a word") |
| A crest, scroll or emblem, lines darker (or lighter) than the metal | `bench.detail`: reads them off the photo (below) |
| The same, where the light makes false lines, or every line must be exact | `bench.rectify` to trace it flat, `bench.relief` grooves ([relief](relief.md)) |
| Many short dark cuts on a sculpted form (mane, feathers) | `bench.chase` ([sculpting](sculpting.md)) |
| A whole motif that stands up from the face | `bench.relief` levels and strokes |

A groove is 0.3 mm wide or more, 0.2 to 0.5 deep, never deeper than wide, with 0.3 mm of metal between two (the table in
[relief](relief.md), step 8). A line finer than that in the photo is cast at the floor: say so in NOTES.

## Read the detail off the photo first: `bench.detail`

For engraved lines, hatching, hand lettering, small flat motifs and bead rows that no other page's tool sets.

```python
from bench import detail
crop = detail.crop(photo, (-4, 4), (-3, 3), cam=cam, chart=Flat(9.8), metal='flat')   # or face=rectify.from_corners(..); Finger(r)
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

- **Say what metal it is**: `metal='flat'` (lines cut in a plain face), `'relief'`, `'pierced'` or `'unclear'` (the
  default). Only `'flat'` gives strokes ready to cut. On the rest most traces are false: they come back as `check`,
  `strokes()` and `levels()` refuse, and you name the real cuts off the overlay with `reading.checked('l2', 'l5')`.
- **Who checks: you**, the one building, with `read.png` beside the photo. Nobody else does it for you. Always pass
  `reading.remarks()` to `Piece`: marks left unchecked then stand on the spec sheet as NOT CHECKED, not in the file.
- **A word on a curved table or a rim** is never cut from traces. Read it yourself off the enlarged crop and declare it
  (`bench.words`); the sign-off reads it back off the metal, and fails when the order's `ordered_text` is not declared.
  With no ordered text **nothing catches a word you leave out**: if you cannot read it, say so in `Piece.remarks`.
- **A reading is a proposal.** The tracer sees dark, not engraving. Hold `read.png` beside the photo and keep only what
  is a cut. On flat cuts it is exact; beside relief, scales and pierced work most of what it offers is form or shadow.
- Give `detail.crop(.., field=area)`: (s, v) mm ring or shapely area just inside the form's rim, openings as holes.
  Nothing outside it is read. Draw it off `crop.ruled()`.
- A crest or emblem as filled marks on a face: `read_shapes`, then `relief.Motif((field_level, *reading.levels(-0.35)))`.
- Letters are not recognised: read them off the enlarged crop yourself, set them with `bench.words` (it checks the
  spelling on the built solid). Hatching and bead rows are not told apart from lines: `read_beads` on a row you see.
- This replaces the web path's `engine/detail_reading.py` for the agent: nothing on the agent's path needs it.
- `build`: casts, 0.3 mm or wider. `hand`: seen but finer, never modelled, on the spec sheet. `unresolved`: under 2.5
  photo pixels, counted only. `doubtful`: soft, faint or too wide, neither built nor listed.
- The report's px/mm is the photo's own. Under about 25 px/mm most engraving is not readable: take a closer view, or
  write it as hand work. Never draw from your memory what the photo does not show.
- Depth is not in one photo: decide it and say so. A name or word whose text is known: `bench.words`, not a trace.

## A signet ring from a photo or from a text

```python
from bench import signet, words

metal, table = signet.ring(inner_d, (12.0, 10.0), shape='oval', band=(3.0, 1.6))   # table: round the finger x along it
said = words.Words(order.ordered_text, 'engraved', 5.0, table, mirror=order.seal)   # a crest: bench.detail, above
metal = words.lay(metal, said)                                                      # Piece(..., words=(said,))
```

- Read off the photo: `shape` (oval, round, cushion, hexagon, rectangle, octagon, shield: flat top edge, pointed below;
  marquise: pointed at both ends of the longer side). Every table is the drawn outline to 0.05 mm (a marquise from
  4 mm a side); for hexagon, rectangle, octagon, shield and marquise give the corner radius (`corner`, default 0.2 mm: sharp), the table's size (8 to 18 mm a side), `shoulder` (`soft`
  rounded, `flat` square-edged, `ridge` rising to a line) and `shoulder_w`, their width at the head (default, and the
  most: 1.2 mm past the table along the finger). Finger holes US 5 to 13. Outside this, or with other shoulders, build by hand (shanks.md).
- The lighter version: `hollow=True, height=3.4` opens the head from the finger side up to 1.6 under the table.
- A seal for wax: `mirror=True`, only when the order asks. The sign-off refuses a mirrored word nobody asked for, and
  the spec sheet says it reads mirrored. Never guess it from the photo.
- Initials: pick the letter height that leaves 0.5 mm of table round the letters (two letters: 5 mm on a 12 x 10 table);
  nothing checks the margin for you, so look. A letter too small to cast is refused with the height that works.
- Cut lines: 0.4 wide or more, 0.5 deep, never deeper than wide, 0.35 to 0.4 of metal between two
  (`knowledge/expert/design_vocabulary/techniques.yaml`, engraving.relief_cast; its sources: the casting houses' design
  rules and the designer's Rg112, measured 0.45 to 0.5 deep).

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
