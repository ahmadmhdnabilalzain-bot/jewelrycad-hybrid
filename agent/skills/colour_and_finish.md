# Skill: more than one colour (plated fields, enamel, stone inlays, coloured stones)

Tool: `bench.finish`. Tests with a worked piece: `engine/bench/test_looks.py`. Colour is part of the piece: a pavé field
that is white on the photo and rose in the build is judged a different piece.

1. **Read the colours on the photo first:** every stone's colour, every field whose metal differs, every flat coloured
   area. Decide for each: a stone, a plating, or something laid in. Grey dark lines in a groove are usually oxidised metal.
2. **Stones:** `export.Stone(..., material='emerald')`. Any name of `render/library.py`; `cubic_zirconia` when nobody said.
   Eyes of animals are stones with a seat too, however small.
3. **White field on yellow or rose** (pavé is rhodium plated so that the stones look white): `plated=(('rhodium', region),)`
   with `region` a closed mesh round the skin that is plated, one per casting. For a flat field: its outline extruded from
   under the plate to over the beads. Only the picture and the factory page use it; the casting stays one body, one alloy.
4. **Two golds side by side** (a yellow shank with a white head) is not plating when it is two alloys: that is two castings
   soldered together. Say which it is in the notes.
5. **Enamel, onyx, mother-of-pearl:** cut the cell into `metal` (flat floor, 0.5 to 0.7 deep, walls 0.45 or more between
   cells: `knowledge/expert/design_vocabulary/techniques.yaml`, enamel.champleve), then give what fills it as
   `fills=(('enamel_black', mesh),)`. It goes on the 3DM's Inlays layer and never into the STL. The sign-off fails a fill
   that lies in solid metal or touches none.
6. **Order at the bench:** cast, clean, polish, enamel (it is fired, before any stone is set), stones, plating last with
   the rest masked. Onyx and shell are glued in at the end.
