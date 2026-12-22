# Skill: overlapping scales and faceted heads (serpents, fish, feathers, tiled bands)

Tool: `bench.scales` (with `bench.coil` when the band coils). Tests: `engine/test_bench_scales.py`.

1. **A scale is a form, not a flat tile.** Ridge down its middle (a roof, `ridge` mm over the side edges), a thick
   rounded polished frame, and a front edge that stands `lift` mm over the neighbour and reaches `overlap` mm onto it
   (`point` makes it a chevron). Without the step the eye reads a smooth band and the piece is judged a different one.
2. **Size and peak change along the body**: width, ridge, lift, overlap and stone all shrink towards the tail.
3. **One scale first, then three, then the whole run**, each looked at large beside the photo before the next.
4. **Pavé afterwards, on the scale's own slopes** (`Scale.sites`): rows follow the side frames from frame to frame and
   close up as the scale narrows; the gaps left over take smaller stones; `under=` keeps stones out from below the
   next front; `clear(seats, forms)` drops a seat that other metal stands over. Never a flat rectangle of seats in the
   middle with bare metal at the sides.
5. **The head is its own form** (`head`, `top_facets`, `arrises`, `facet_sites`): flat facets that meet in a point,
   raised polished edges, each facet paved to its own outline. Keep the facet rim wider than the edge bar's radius.
6. **Set after casting**: `setting` leaves the beads upright past the girdle and relieves them to just inside the stone
   (the setter's bur takes the rest), so `bench.stone_plan` and the quality gate both pass.
7. **Castability**: open the side walls (`Scale.opening`, ceiling following the roof); keep the end walls between two
   openings short (0.25 and 0.1 mm): the joint column, not the skin, is what becomes a hot spot.
8. Count the stones against the photo by their size on the photo. Too many small stones reads as grain, not pavé.
