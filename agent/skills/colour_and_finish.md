# Skill: more than one colour (plated fields, enamel, stone inlays, coloured stones)

Tool: `bench.finish`. Tests with a worked piece: `engine/bench/test_looks.py`. Colour is part of the piece: a pavé field
that is white on the photo and rose in the build is judged a different piece.

1. **Read the colours on the photo first:** every stone's colour, every field whose metal differs, every flat coloured
   area. Decide for each: a stone, a plating, or something laid in. Grey dark lines in a groove are usually oxidised metal.
2. **Stones:** `export.Stone(..., material='emerald_cz')`. Any name of `render/library.py`. A stone without a material is
   of the ordered kind (`Order.stone`, zirconia for now). While the order says zirconia, a green eye is
   `material='emerald_cz'`: zirconia in an emerald's colour, with zirconia's weight and rules ([stones](stones.md)).
   Eyes of animals are stones with a seat too, however small.
3. **White field on yellow or rose** (pavé is rhodium plated so that the stones look white): `plated=(('rhodium', region),)`
   with `region` a closed mesh round the skin that is plated, one per casting. For a flat field: its outline extruded from
   under the plate to over the beads. Only the picture and the factory page use it; the casting stays one body, one alloy.
4. **Two golds side by side** (a yellow shank with a white head) is not plating when it is two alloys: that is two castings
   soldered together. Say which it is in the notes.
5. **Enamel, onyx, mother-of-pearl:** cut the cell into `metal` (flat floor; depth by what fills it, so the fill sits flush: enamel 0.5 to
   0.7; a sawn stone or shell plate, its own thickness as supplied, 0.8 where none is named (our figure); inlay slabs cut
   to a channel are often 1.5 to 3 (UNCONFIRMED: [search preview](https://skyjems.ca/pages/encyclopedia-channel-inlay)), walls 0.45 or more between
   cells: `knowledge/expert/design_vocabulary/techniques.yaml`, enamel.champleve), then give what fills it as
   `fills=(('enamel_black', mesh),)`. It goes on the 3DM's Inlays layer and never into the STL. The sign-off fails a fill
   that lies in solid metal or touches none.
   A drilled pearl on a bought pin is a fill too: it is held by the pin, given in `findings`.
   - **Cells whose outline is on the photo** (stripes, spots, rosettes): `bench.photo_cells`. `stripe_mask` reads the
     black off the photo's cut-out, `signed_mm` leaves the metal walls, `cut_cells` sinks them along the camera's rays with
     a flat floor and returns the fill. Edit the mask by hand where it took an eye or the finger hole for enamel.
     `photo_cells.beads` sets a milled row along a traced line.
   - **Coloured enamel cells:** `photo_cells.colour_masks(rgb, photo_cells.ENAMEL_HUES, within=...)` gives one mask per
     colour (yellow enamel cannot be told from gold by hue: draw it).
   - **A tall cabochon:** `extra={'dome_mm': h}` on the stone, read off the photo; the default is 0.4 x its width.
   Enamel in many tones over a relief is one body whose vertices carry the colours, `enamel_painted`: [CB15](pendants.md).
6. **Order at the bench** (practice, low confidence; the workshop decides):
   - Enamel is fired in a kiln, so stones that do not stand that heat go in afterwards. Some makers fire a zirconia or
     diamond together with the enamel on purpose (ganoksin.com/article/setting-cz-enamel).
   - Two-tone rhodium: the parts that stay yellow are painted with stop-off, then the piece is dipped, or the field is pen
     plated (orchid.ganoksin.com/t/30351; stuller.com bench article "bath plating vs pen plating").
   - Diamond and zirconia usually stay in during plating; pearl, coral, shell, lapis, malachite and turquoise are at risk
     from the bath and are set or glued in after it (finishing.com/227/09, a workshop's answer, not a standard).

Cells cut in the clay grid have rounded borders and raised rims, and fail the sign-off's facet-turn check. Cut them last,
as exact solids, with `bench.photo_cells.exact_cells` (run `bench.even_skin.even` on the skin before any exact cut).
Run stripes past the piece's outline, or the wall leaves a flange on skin seen edge-on.

