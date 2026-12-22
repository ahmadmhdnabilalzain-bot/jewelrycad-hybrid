# CB04: double lion bypass ring

A benchmark copy of a named designer's ring, kept for judging the engine. Only this note and `sign_off.json` are in git;
the builder, traces, meshes and renders are not (public repo, someone else's design).

## Decisions
- **Start form:** the generated form for CB04 in release `gate-meshes` (no new paid call). The camera is solved on its
  silhouette (overlap 0.957 raw, 0.91 after the finger hole was made exact).
- **Scale:** at its own scale the head rose 1.48 x the inner diameter (about 25 mm). Scaled to 0.82 of that: rise about
  1.2 x ID, head about 13 mm, diamonds 1.3-1.9 mm. One photo cannot fix hidden depth; this is a judgement, not a measure.
- **Finger hole:** exact 17.35 mm.
- **Hidden shank:** the form's twisted bypass shank is kept and moved radially out to the exact bore, fading out under the
  heads. Behind the finger nothing in the photo constrains it; it is our invention.
- **Hidden second eye** of the lower lion: not in the photo, so three eyes are set, not four.
- **Weight:** the heads are opened from the finger side down to a 0.95 mm wall (about 1060 mm3 removed).
- **Stones:** cz-grade by order default for the benchmark; eyes as round emerald-colour stones. Set after casting: beads
  are cast with the piece and pushed over by the setter.
- **Plaques:** white rhodium on the two forehead plates (`Piece.plated`); the plates have a raised gold-alloy rim.

## Method
Iron the two plaque fields, unsharp-mask the clay, iron the smooth cheek and brow zones, raise rims round the plaques,
carve cut lines read from the photo (`bench.chase`, with stones, plaques and smooth zones masked out), open the back over
a smoothed distance field, `clay.finish` (0.06 mm grid), pave the plaques (`bench.pave`, clicked centres plus fillers,
grains), set the eyes as domed cabochons in collars, simplify by 0.6 um, `bench.crevices.close(.17)`, thicken one thin
web by 0.08 mm.

## State
Standard version: **castable**, no failing check, 27.4 g cast in 18k, printers and casting machines say yes
(`sign_off.json`). Three fresh blind judges answered "same piece" (3 of 3). The mesh they judged lacks the 0.08 mm
web thickening that the signed mesh has. Worst difference, all three: the upper lion's plaque is narrower than the photo's, with smaller stones.
Lightweight: not delivered. `bench.versions.lightweight` answers "no lighter safe option than
recommended" (40 min on 2.3M faces, nearly all in `lighten.classify_faces`): the heads are already opened to 0.95 mm.

## Traps met
- Cut lines read from the photo run across stones and split an eye into slivers. Mask eyes and plaques first.
- A plaque outline that reaches the silhouette makes `clay.pick`/`trace_line` fail. Lay rings with `chase.on_clay`,
  which splits them where they leave the part.
- V lines cut into the finished solid (`clay.engrave`) failed the facet-turn bar; carved in the clay they pass.
- A 0.08 mm grid facets the relief past the facet-turn bar (16 deg against 5); 0.06 mm passes (3.3 deg).
- Simplifying the finished mesh at 6 um failed the facet-size bar. A raw voxel distance for the hollow failed the
  plain-metal wobble bar.
- A plating prism extruded along the view ray also whitens the shank behind it. Clip it to a slab about the plate.
