# Skill: many small repeated shapes (spikes, pyramids, granules, leaves) rebuilt exactly on a rough form

Tool: `bench.units` (its first page shows the run). Use it where a rough form carries dozens of small shapes and has them
melted. `clay.crisp` sharpens what is already there; `units` throws the melted relief away and sets exact shapes in its
place, so their number, rows and sizes are yours. Test: `python engine/test_bench_units.py`.

1. **Fit the clay and mirror it** ([sculpting](sculpting.md)). Model at a step of 1/20 of the smallest unit or finer.
2. **The skin they stand on**: `units.skin(clay, part, radius, sink)`. radius: about half a unit's width, so that the melted
   relief is gone and the body's own curve is left. sink: down to the valley floors, 0.1 to 0.3 mm. part: a `Ball` or
   `Box` round the whole field.
3. **The units the photo shows**: click every tip, `units.from_photo(base, cam, tip_px, aspect=.6)`. Each tip is built
   under its pixel. Give `height` (mm) where the photo lets you read it; without it, height is `aspect` x width.
4. **The units it does not show**: `units.row(base, path_mm, first, last, fade=2)` along a path over the skin; widths
   shrink evenly from `first` to `last`, the last `fade` sink away into the plain skin. Neighbouring rows: `shift=.5`.
5. **Mirror**: `units.mirrored(base, units, plane)`. A unit on the plane is moved on to it, not doubled.
6. **Cells**: `units.cells(base, units, sides=4)`: valley lines half way to the neighbours, shared by size. Where the photo
   shows the valleys, click their corner points (`clay.pick`) and give `valleys_mm`.
7. **Build**: `clay2, report = units.build(clay, base, cells)`, then `clay.finish(clay2, bore_mm)` as always. `edge`, `tip`:
   rounding as polished (0.08). `hollow`: faces dished in, 0.03 to 0.08. `valley`: fillet between units (0.13, not less for
   casting). It raises where the wall under the field is thinner than `leave`.

**A whole ring shoulder or band in rows that shrink towards the back**: `bench.studded.StuddedBand` (its first page shows
the run) builds band, rows and the scooped inside from numbers: per row the degrees from the top, the tip's radius, the
height and the pitch. Read them off the photo with `clay.pick` on every tip. Rows alternate by half a pitch by themselves;
Look at the inside in the photo: where the
limb seen from within is narrower than from outside, the flanks lean in (`at_finger`, a share of 0.6 to 0.8) and the hollow
(`inside`) is only as wide as that. Follow the last spikes on the near limb: do they run to the finger's edge
(`edge_mm=(-.3, .3)`) or stop at a plain rim (the default)? `tip_on_middle=False` when the first row has a valley on the middle line (one wrong step here loses a spike at the join).

Look at it (`clay.picture` or `look.render` from the photo's camera) before anything else, then `bench.crevices.close` and
the sign-off. Numbers that hold: height 0.5 to 0.8 x width (steeper than 0.87 makes the valley between two faces a groove
under 60 degrees, which the printers judge; over 1.2 is refused); a unit under 0.4 mm high is all rounding.

## Profiles: `build(..., profile=...)`

- `'pyramid'` (default): flat faces from the cell's edges to the tip. Fills its cell, so neighbours share valley lines.
- `'dome'`: granules, beads, pegs' heads. Half an ellipsoid, the largest round the foot that the cell holds, standing at
  least 0.17 mm from the next. Height 0.4 to 0.6 x width reads as a granule. No `sides` needed.
- `'leaf'`: scales of foliage, petals in rows. A pointed blade with a standing rim and a raised midrib, along the unit's
  `along`: rows point the way their path runs; for others `units.pointing(units, way)` before `cells`. Its length and
  width come from the cell, so set rows closer sideways than along for slim leaves. The clicked tip is the midrib's
  height over the foot, not the leaf's point.

Domes and leaves leave skin between them, at the level of `sink`; `hollow` and `tip` are for pyramids. A cell that would
hold one under 0.3 mm wide is refused.
