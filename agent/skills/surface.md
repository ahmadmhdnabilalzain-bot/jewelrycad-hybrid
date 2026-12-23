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
