# Skill: relief with real depth (letters, crossed strokes, rim, trench, medallion)

Tool: `bench.relief` (its first page shows a whole run). Tests with a worked signet: `engine/test_bench_relief.py`. Two
signets were judged "not the same piece" because their relief was flat: letters like soft slabs, a trench that was only a
ring drawn on a face. The outline was right; the depth was missing. So depth is asked for, built and measured as a number.

1. **List the levels on the enlarged photo**, from the outside in: rim, trench, medallion, letters, grooves. For each one:
   higher or lower than its neighbour, sharp or soft edge, bright or black. Then list which stroke runs over which.
2. **Read each depth, or decide it.** One photo from straight above holds no depth of its own. In this order:
   - The wall is seen: the camera looks at the face at a slant, so the mouth of the trench and the edge of its floor are
     both visible. Read both with `trace.to_chart` on the face's own height: the floor's edge comes out shifted, and depth =
     shift / tan(angle between the line of sight and the face's normal). A side view of the ring is better than any of this.
   - The shadow is seen: `depth_from_shadow(shadow_mm, light_deg)`. Take the light's angle from a wall whose height is
     known (a bezel, the rim read from the side); the same light falls on all of them. With several lamps or a light tent
     the shadow has no hard end: then it only says which wall is deeper than which.
   - Neither: it is a decision. Start from the trade (letters 0.4 to 0.5 high, trench 0.5 to 0.6 deep;
     `knowledge/expert/design_vocabulary/techniques.yaml`, relief.repousse_style and engraving.relief_cast) and write in
     NOTES "depth 0.6 mm: decided, the photo does not show it".
3. **Choose each stroke's section by its light.** Two flat tones that meet in a line: `chisel`. A soft highlight along the
   middle: `round`. One even tone with two thin bright edges: `flat`, with `crown` when the tone runs. Thick and thin: one
   `width` per point. A sharp corner (A, M, N, T) is two strokes; one stroke through it rounds the corner.
4. **Say what crosses over what:** `over=('stem',)` on the upper stroke. It climbs 0.15 mm over the lower one (`step`).
   Without it two strokes of one height melt into a slab; `floors` names such a pair.
   **Heavy, solid letters** (cast full, shoulders round) are not strokes: laid side by side they read as separate rods.
   Raise each letter's whole filled outline as one body, its openings cut in it. Here: one `Level` for the outer outline,
   one inside it per opening at the ground's height; letters that touch share one outline.
5. **Build the letters large and alone first.** `plaque(Flat(), Motif((Level('field', ..., 0),), letters))` takes seconds.
   Look at it, and only then set it on the ring:

   ```python
   look.raking(plate, cam, out, views=('top',), box=[lo, hi], clock=10.5, above_deg=15)    # one low light, matt metal
   look.render(plate, [], cam, out, views=('front',), box=[lo, hi])                        # polished, from the side
   ```

   Every wall must throw a shadow, and the letters must be readable at the size of a thumbnail. Under a light 15 degrees
   over the face a shadow is 3.7 times as wide as its wall is high. Set `clock` and `above_deg` as the photo's light, then
   hold the picture beside the photo: where the photo's shadow is wider, the build is too flat.
6. **Set it in the piece:** `laid(metal, chart, motif)` on the chart that is the metal's own face (`Flat`, `Finger`,
   `Lifted`, `patterns.Dome`). A first level at height 0 is flush with the metal; one that is higher stands on it with a
   rounded edge. A soft rim is a level with a large `edge` and a trench in it with a large `edge` too. Cut the finger hole
   and any hollow back after it. On a dome, lines near its edge come out narrower than traced.
7. **Measure the written file:** `report(depths('ring.stl', chart, motif))` gives asked and measured for each level, wall,
   stroke and crossing. Put the table in NOTES. `OFF` is a mistake to find. `no free place to measure` means the strokes
   stand too close there: measure that stroke in the plaque alone.
   **A refusal lists every fault it could see before building** (chart, field, levels, strokes; dish sizes in `dished`):
   fix all the lines, then rebuild. A further one may still follow, where a fault hid it or only the built solid shows it
   (bodies cut apart or standing clear).
8. **Casting:** `plaque` and `laid` print every `relief, may not cast:` line (`floors(motif)`). The photo decides; what stays
   goes into NOTES.

   | | Raised stroke | Groove |
   |---|---|---|
   | Width | 0.3 or more (CD-042) | 0.3 or more (CD-040) |
   | Height, depth | 0.6 at most (CD-041) | 0.5 at most (CD-040) |
   | Shape | no higher than wide (CD-043) | no deeper than wide (CD-039) |
   | Must be seen | 0.2 or more: polishing takes about 0.1 (CD-050) | the same |
   | Between two | 0.3 or more (CD-040) | the same |

   0.6 mm of metal stays under the deepest place (`laid` does this itself unless `below` is given). Walls lean 6 degrees:
   nothing is undercut.

   A narrow, high `chisel` (0.45 wide, 0.4 high) stands on solid metal, so `bench.machines` does not count its ridge as a
   thin wall. It still polishes away first: a `crown` of about a third of its width keeps it.
9. **Black recesses:** `Piece(..., plated=(('oxidised', recess(chart, motif, 'trench')),))`. Only the floor and the lower
   part of the walls turn black; the edges stay bright, as after rubbing back. A dark trench on the photo can also be only
   shadow: it is oxidised when it is dark on the side that faces the light too. Say it in NOTES, for it is work after
   casting: "trench oxidised (soft black), rim and medallion rubbed bright". Gold of 14k and more hardly blackens in the
   solution used for silver; the workshop chooses its own (practice, low confidence): write what must look black, not how.
   On a ground that carries ruling or lettering, blacken only the narrow grooves, never the whole floor: it then reads as a
   smooth black panel and the lines on it are lost.

## A name or a word: `bench.words`

Letters of a language are never traced by hand: the font sets them (joined Arabic, accents), at castable strokes.

```python
word = words.Words('Sara', 'engraved', height=3.0, chart=Flat(9.8), at=(0, 0))    # or 'raised'; font 'naskh' or 'script'
metal = words.lay(metal, word)           # refuses a letter too small to cast, or metal too thin to hold it
words.problems(metal, (word,), ordered='Sara')                                    # [] : read back from the solid
```

`height` is that of a capital H: read it off the enlarged photo. `chart` is the metal's own face (`Flat`, or `Finger` for a
word round a band). Cut the finger hole after it. A monogram or a drawn emblem is not a word: build it as strokes, above.

## Engraved signs from a photo: `bench.rectify`

Signs clicked on a slanted crop failed five judge rounds (rehearsal_r1): the slant was squeezed out by eye, and nobody
measured a built sign against its trace. Trace on the face pulled flat, and measure every sign. Test on drawn pictures:
`engine/test_bench_rectify.py`.

1. **Find the face.** With a fitted camera: `from_camera(cam, Flat(z), s, v)`. Without one: click three or more pixels along
   each edge of the face on `trace.zoom`, `corners(top, right, bottom, left)` crosses the four lines (a cast corner is
   round: clicked by eye it lies too far in), then `from_corners(px, s, v)`. s and v are the face's own mm on the chart that
   `relief.laid` will use. **They are your reading, not the tool's:** four corners do not tell the face's width against its
   length. Take both from a camera, a second view or an ordered size, and write a guess as a decision in NOTES.
2. **Pull it flat and look.** `flat = flatten(photo, face)` (0.01 mm per pixel), `flat.ruled(1.0)` for the picture to trace on. Straight borders must
   come out straight and square; where they bow, the face is domed or worn or the lens bends, and places there are off by as
   much: write how much. `face.photo_px_per_mm` is the photo's real detail; the enlargement adds none.
3. **Trace every sign on it,** in pixels: `flat.sign('jar', outlines=[..], strokes=[(line, width)], openings=[..])`. Follow the
   mouth of the cut (where the light face ends), not the dark middle. Trace all signs, the borders too.
4. **Build from the trace.** Its mm are the chart's: `Level(name, sign.outlines[0], -deep)`, `Stroke(name, *sign.strokes[0],
   -deep)`. When you draw a shape cleaner than the trace, keep the trace as it is: it is what the build is measured with.
5. **Measure the built mesh.** `fits, untraced = compare(signs, cut_region(mesh, chart, face))`, then `report` and `over`
   (green traced, red built, a ring at the worst place, magenta built without a trace). `cut_region` reads the metal 0.05 mm under the
   face (`at`; raised signs: `at=0.05`; `rim` keeps off the face's rounded edge). Overlap alone hides a lost leg and distance
   alone a wrong width: read both, and look. `RUNS INTO` names two signs that became one; `NOT BUILT` one that is gone. The numbers know
   outlines only: relief inside a sign needs the next step and `relief.depths`.
6. **Ask one fresh reader about each sign** before a full judge round. `sign_pack(flat, sign, mesh, chart, 'check/07')` writes
   the crop and the built sign at one size and returns the text. Give a reader that text and nothing else, never the sign's
   name. `record_sign('signs.json', ..)` keeps the answer. WRONG, MISSING, or a reading that is not what the photo's sign
   shows: back to step 3 for that sign. UNSEEN: the photo does not hold it; look for a better photo or decide and say so.
7. **Then the whole piece** by `agent/JUDGE.md`. The sign check is not calibrated and is never the verdict; only
   `judging.record` writes that.

## Dished hollows: `relief.dished`

A disc that is deepest in its middle (a sun sign, a dimple) is not a sunk `Level`: that has a flat floor, and with a wide
round edge readers see a ring. `dished(metal, chart, [Dish('sun', centre, half, deep)])` after `laid`.

## Relief as a height picture (`bench.heights`)

Take the relief from a clay (`bench.forms`, `bench.clay`) when the form is truly round: undercuts, steep sides, a head that
turns. Use `bench.relief` for flat levels and crisp strokes. Draw a height picture when the relief is low and seen from one
side, and its forms grow into each other: cushions, bars that ride over them, bosses and hollows, rows of scales, ribbed
channels, ruled ground.

- Trace outlines and lines as (s, v) mm, give every form a height in mm, and write which heights the photo does not show.
- `shade(sheet)` takes seconds. Hold it beside the photo after each form, with `clock` as the photo's light; it casts no
  shadows, so judge the depth on the built piece (`bench.look`, step 5 above).
- `solid(sheet, chart, outline, ground=...)` makes one closed body to union with the metal; `ground` is at least the
  deepest groove. Cut the finger hole after that. Check heights on the written file with `relief.skin_height`;
  `relief.depths` and `floors` know only a `Motif`, so measure widths and gaps yourself (the table in step 8).
- A worked or ruled ground runs level **under** lettering and figures: draw them on the ground, never into a sunk panel
  cleared for them (readers named such a panel wrong). Draw the forms, then `ruling` (`bare_only`) fills what is left.
- `plump` takes one outline and no holes. For a heavy letter with openings, make the same cushion from a filled mask with
  its holes (distance to the mask's edge, so the openings get shoulders too) and lay it with `sheet.over`.
- A picture is as sharp as its `cell` (0.05 mm): a ridge or wall that must stay crisp belongs to `bench.relief`.

## Carved scroll foliage (acanthus)

- A pointed leaf is two slightly hollow facets that meet in a sharp midrib, its edge a step over what lies under it. Round
  tubes read as cords and pods.
- A curl is the leaf's own tip wound on: carry its middle line round, winding inwards, and end it in one filled, rounded
  end. Not a ball set on the leaf, not a hair-thin spiral, not a hook that stays open.
- Lobes that are too narrow read as wire. Judge every scroll by itself: one wrong curl failed an otherwise good panel.
- Engraved lines only 0.16 mm deep read to readers as rows of dashes: give a line that carries the drawing 0.2 or more.
