# Skill: chased and engraved ornament (scrolls, vine leaves, fur lines on a tube, bangle or band)

Tool: `bench.chasing` (strokes, `chase`, `seen`) on lines from `bench.skin` or `bench.clay`. Tests with the worked example:
`engine/test_bench_chasing.py`. Earlier builds were judged "too simple": every line had one depth, and shallow. A graver goes
in deep at the stem and lifts out at the tip; a chaser also drives the ground down, so that the motif stands up.

![A running scroll on a bangle, polished and under one low light](pictures/chasing.png)

*Above: polished. Below: the same metal, matt, light 24 degrees over it. Stem cut 0.75 wide, 0.48 deep at the start and
nothing at the tip, on a body 0.5 high; leaves 0.5 wide, 0.4 deep, cut with a round punch.*

1. **Read each stroke's weight on the enlarged photo.** For every line write: where its stem is, where its tip is, the dark
   width at both and in the middle. Wide and black at one end, a hair at the other: `along='stem'`. Thick in the middle:
   `'swell'` (fur, hatching). The same all along: `'even'` (a border). Anything else: a list of mm.
2. **Read the depth, or decide it.** A V cut is black on the wall away from the light and bright on the other; a punch mark
   shades softly (`section='round'`). Shadow width gives depth when the light's angle is known (`relief.depth_from_shadow`).
   Otherwise start from the table and write "decided, the photo does not show it" in NOTES.
3. **Does the motif stand off the ground?** Look at its outer edge: a shadow outside the outline means yes, so give the stroke
   a `rise`. `rise_side='under'`: a rib with a cut along it. `'left'` or `'right'`: a swelling with the cut as its edge.
   Depth is counted from the raised metal, so the cut stays as deep as asked.
4. **Draw the lines from stem to tip.** `skin.traced(cam, pixels)` on the photo; `skin.line([(s, v), ...])` for what the photo
   hides. The first point is the stem: a line traced from the tip is deep at the wrong end.
5. **Cut, measure, look:**

   ```python
   metal = chase(skin.section(-17, 17), strokes)          # a short length first: seconds
   seen(metal, strokes[0])                                # mm at stem, middle and tip
   look.raking(repair.from_manifold(metal), cam, out, views=('photo',), clock=10, above_deg=20)
   ```

   In the low light the stem must hold a black shadow, the middle a grey one, and the tip must run out. If all lines look
   alike, spread the depths; do not only deepen them all. Then the whole piece. The clock is the photo's light.

| | Stem or main line | Leaf, vein | Fur, hatching |
|---|---|---|---|
| Width | 0.6 to 0.8 | 0.45 to 0.6 | 0.3 to 0.4 |
| Depth at its deepest | 0.4 to 0.5 | 0.3 to 0.4 | 0.2 to 0.3 |
| Rise and its width | 0.4 to 0.5 on 1.3 to 1.8 | 0.3 to 0.45 on 1.0 to 1.3 | none |

These are starting values that read in our own pictures, not measured on antique pieces. The limits are the ones of
`agent/skills/relief.md` step 8, and `chase` refuses what breaks them: a cut 0.3 wide or more at its widest, 0.2 to 0.5 deep, no
deeper than wide; a rise of 0.2 to 0.6; 0.6 mm of metal under and beside each cut (`leave`).

## Traps
- **`bench.chase` is another tool**: it reads grooves off the photo as pixel lines. `chase.on_clay` gives lines this one takes.
- **Strokes that start on another stroke** notch it. Start a leaf beside the stem's cut (about 0.8 mm from its middle), or
  mean the notch.
- **A curl tighter than half its cut's width is refused.** Open it, or let the cut fade before the eye. The raised body may be
  tighter: it fills the eye into a boss, which is what a scroll's end looks like. Keep its `rise_along` up (`[1, 1, .9, .75, .7]`)
  while the cut fades; both fading leaves a hair-thin spiral.
- **Two cuts closer than 0.3 mm** leave a wall that does not cast (CD-040). The tool does not check this between strokes: look.
- **Do the finger hole or hollow first.** The wall under a cut is checked on the body you give; hollowed later, it is not.
- `seen` on a raised rib reads less than the depth asked for: the shoulders lie lower than the crest. Near a crossing it reads the
  other cut too.
- Lines of one depth finer than 0.2 mm: `clay.engrave`. Flat faces, letters, trenches: `bench.relief`.
