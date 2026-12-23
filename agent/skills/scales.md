# Skill: overlapping scales and faceted heads (serpents, fish, feathers, tiled bands)

Tool: `bench.scales` (with `bench.coil` when the band coils). Tests: `engine/test_bench_scales.py`.

1. **A scale is a form, not a flat tile.** Ridge down its middle (a roof, `ridge` mm over the side edges), a thick
   rounded polished frame, and a front edge that stands `lift` mm over the neighbour and reaches `overlap` mm onto it
   (`point` makes it a chevron). Without the step the eye reads a smooth band and the piece is judged a different one.
2. **Size and peak change along the body**: width, ridge, lift, overlap and stone all shrink towards the tail.
3. **One scale first, then three, then the whole run**, each looked at large beside the photo before the next.
4. **Pavé with `bench.pave`, through `scales.pave_faces`**, one field per scale and per head face. Rows that follow the
   side frames (`Scale.stone_rows`: as many as fit, frame to frame) lay denser and tidier than a honeycomb. Field points
   come from `Scale.field_points(under=next_scale)`.
5. **A raised frame needs room for beads beside it**: 0.2 mm of flat from girdle to the frame's foot, or the frame takes
   a bead's place and the stone is left out (bare patches). So keep the frame itself thin (0.2 to 0.3 mm): frame plus
   bead room is the polished border the eye sees.
6. **The head is one solid peak** (`head`): a convex hull with flat faces, a slotted jaw wall under them, and a low lip
   and ridge half sunk in the metal. Pave the faces (`face_points`, border 0.1 to 0.4 mm). Never draw the head with
   round bars over open faces: it reads as a wire cage. Make the faces planar (check each corner against its plane).
7. **Castability and sight**: open the side walls (`Scale.opening`, ceiling following the roof); end walls short (0.25
   and 0.1 mm). The roof over an opening is about 0.2 + 0.35 x stone mm (0.35 mm of metal behind each seat). A middle
   wall (`web`) stops the two sides looking through but made every scale its own hot spot (casting flow failed), as did
   a thicker roof: use it only where the photo shows solid and re-run the casting check.
8. Count the stones against the photo by their size on the photo. Too many small stones reads as grain, not pavé.
- Curved edges in equal turns (4 degrees) and fine steps along the length: unequal flats fail the quality gate's detail line.
9. **Serpent scales**: `waist` (curved-in flanks), `flare` (front corners out), `dome=2` (a round back, no ridge line)
   and `lip` (a half-round bead on the front edge) on `Scale`; a blunt domed head is `scales.Snout` (its own outline and
   height curve). Keep the edge rounding small (0.3 mm) on the head: field points lie on the face, and a wide round edge
   drops them off the skin and their stones with them.
10. **Even rows**: give `pave.Field(lay='centres')` the places in rows and call `pave.pave(..., fill=False)`: nothing is
    set in the places left open. A seat needs metal beside it: keep rows off a ridge or crease by half a stone, and lay
    on flat faces (a hull face that bulges half a millimetre loses the stones on its folds).
