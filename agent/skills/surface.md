# Skill: engraving on a face, hammered and bark surfaces

Surface comes last: build the form, the seats and the finger hole first, then cut the surface into the finished metal.

## Engraving on a face (signet table, plate, tag)

| What the photo shows | Tool |
|---|---|
| A name or a word, any script | `bench.words` ([relief](relief.md), "A name or a word") |
| A crest, scroll or emblem, lines darker (or lighter) than the metal | `bench.photo_strokes`: reads them off the photo (below) |
| The same, where the light makes false lines, or every line must be exact | `bench.rectify` to trace it flat, `bench.relief` grooves ([relief](relief.md)) |
| Many short dark cuts on a sculpted form (mane, feathers) | `bench.chase` ([sculpting](sculpting.md)) |
| A whole motif that stands up from the face | `bench.relief` levels and strokes |

A groove is 0.3 mm wide or more, 0.2 to 0.5 deep, never deeper than wide, with 0.3 mm of metal between two (the table in
[relief](relief.md), step 8). A line finer than that in the photo is cast at the floor: say so in NOTES.

## A signet ring from a photo or from a text

```python
from bench import signet, words

metal, table = signet.ring(inner_d, (12.0, 10.0), shape='oval', band=(3.0, 1.6))   # table: round the finger x along it
said = words.Words(order.ordered_text, 'engraved', 5.0, table, mirror=order.seal)   # or a crest: photo_strokes, above
metal = words.lay(metal, said)                                                      # Piece(..., words=(said,))
```

- Read off the photo: `shape` (oval, round, cushion, hexagon), the table's size (8 to 18 mm a side), `shoulder` (`soft`
  rounded, `flat` square-edged, `ridge` rising to a line) and `shoulder_w`, their width at the head (default 0.85 of the
  table along the finger). Finger holes US 5 to 13. Outside this, or with other shoulders, build by hand (shanks.md).
- The lighter version: `hollow=True, height=3.4` opens the head from the finger side up to 1.6 under the table.
- A seal for wax: `mirror=True`, only when the order asks. The sign-off refuses a mirrored word nobody asked for, and
  the spec sheet says it reads mirrored. Never guess it from the photo.
- Initials: pick the letter height that leaves 0.5 mm of table round the letters (two letters: 5 mm on a 12 x 10 table);
  nothing checks the margin for you, so look. A letter too small to cast is refused with the height that works.
- Cut lines: 0.4 wide or more, 0.5 deep, never deeper than wide, 0.35 to 0.4 of metal between two
  (`knowledge/expert/design_vocabulary/techniques.yaml`, engraving.relief_cast; its sources: the casting houses' design
  rules and the designer's Rg112, measured 0.45 to 0.5 deep).

## Reading the lines off the photo: `bench.photo_strokes`

```python
from bench import photo_strokes, rectify, relief
from bench.trace import Flat

face = rectify.from_corners(rectify.corners(top, right, bottom, left), s=(-6, 6), v=(-5, 5))   # photo pixels, then mm
flat = rectify.flatten(photo, face)
motif = photo_strokes.read(flat, field, depth=0.35)        # field: (s, v) mm ring just round the detail; dark=False: raised
photo_strokes.overlay(flat, motif).save('read.png')        # LOOK: every line read, over the photo
metal = relief.laid(metal, Flat(z_of_the_face), motif)
```

It reads contrast, so a shadow, a stone or a reflection inside the field is read as a line: draw the field tightly and
check the overlay against the photo. Lines can break where they fork; add the missing piece as a `relief.Stroke`. Letters
come out as shapes: for text use `bench.words`. About 6 s for a signet face.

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
