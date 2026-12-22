# cb02: two-turn serpent ring, overlapping pavé scales, US 7, 18k white
1. Third version: standard, castable, no failing check: 185 round pavé stones (photo reading about 160), 11.45 g of gold as cast, stones 0.39 g as zirconia.
2. Estimates (low confidence): about 11.2 g polished, 22.9 to 25.2 g to melt. Lightweight: not delivered, the engine found no lighter safe option.
3. The head is one solid faceted peak with polished edges and pavé on its faces; scales carry rows of pavé with beads and grains. Set by hand after casting.
4. Hidden sides decided: smooth finger side, tail end, far-side scales like their front neighbours, same side openings all round.
5. Machines: resin and wax patterns and all listed casters yes; five of ten printers no (bead gaps and fine detail under their pixel).
6. Open: the pavé check still finds 7 crevices under 0.13 mm between bead, seat and frame. Flow and thickness are warnings; feeders are the caster's to place.
7. Differs most: pavé is clearly less dense than on the photo (stones cover about half the field), with polished floor between clusters and bare strips at panel ends.
8. Also differs: head edges read as bars and the peak's crown face is smaller; frames are straighter and more even; side openings are blocked in places.
9. The camera was not refitted: a refit fits the outline better but turns the head away from the view the form was built to; a next round should rebuild under it.
10. Build script and pictures are kept out of the public repository. Judged by the card (3 fresh readers): 0 of 3, pave and head wrong. Resizing: a coiled stone-set band is rebuilt, not stretched.

## Next (2026-12-22 20:05 UTC)

- **Last tally** (round 3, `agent/JUDGE.md`): 0 of 3. Signed castable, US 7, 18k white, 11.45 g, 23.8 x 13.9 x 26.4 mm, 187 stones on the merged `pave.py`.
- **Named wrong:** pavé (fewer, larger stones in loose clusters, wide bare margins, lone beads; cover 53 %); head (hard faceted pyramid, wide frames, diagonal ribs, instead of a compact blunt domed head with a full pavé face); scales (straight flat plates, instead of waisted concave sides, domed, with raised rounded lips); small paved jaw panels under the head missing.
- **Tried, did not work:** flat open-frame scales (round 1); two-facet head (cluttered); other pavé layouts and smaller stones on this form (cover stayed about 53 %); `camera.refine` on the old form (outline overlap 0.83 to 0.89 but turns the head about 20 degrees: rebuild under the refitted camera); stepped crevice fills (failed the detail gate, turn p95 17 deg).
- **Stones now** (size mm x count): 0.9x9, 1.0x26, 1.1x53, 1.15x15, 1.2x21, 1.25x10, 1.3x30, 1.4x10, 1.5x7, 1.6x4. Photo count reading: about 160 (+-32).
- **Next step, in order:** blunt domed head (check with `bench.face`), then waisted scales, then dense small-stone pavé. Set numbers from the photo first (stones per scale, seen diameter mm, cover %, widest bare margin); stone finder `bench.stones_on_photo` (about 15 px per stone, sizes read up to 29 % high on tilted fields). Judge only when the numbers and castable hold.
- **Running:** round 4 build, by a helper of session 16. Its build script is outside git by rule; without it, round 4 starts again from the photo and `bench/scales.py`.
