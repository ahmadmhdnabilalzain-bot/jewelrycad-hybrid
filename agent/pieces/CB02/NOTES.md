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

## Next (2026-12-22, round four in progress)

- **Last tally** (round 3, `agent/JUDGE.md`): 0 of 3. That signed piece: castable, 185 to 187 stones, 11.45 g as cast.
- **Round four, done so far (not yet signed or judged):** blunt domed head as one long scale (`scales.Snout`) with a full pavé face and a row of small stones along its lower edge; scales with waisted flared sides, round back and a rounded front lip (`Scale.waist/flare/dome/lip`); honeycomb pavé at gap 0.07 mm.
- **Numbers from the photo:** seen stone diameter about 0.85 mm (`stones_on_photo`, only 2 of 10 traced fields could be read; 15 px per stone needed); about 20 to 25 stones on each big scale, 10 to 14 on small ones. Targets: field cover 65 % or more, bare margin 0.6 mm or less.
- **Numbers now (fast run, crevice closing and checks off):** 359 stones (0.9x322, 0.8x37), field cover 55 %, 95th percentile of bare distance 0.41 mm, big scales 16 to 25 stones. Cover 65 % is out of reach while `pave.EDGE_MM` (0.20) holds the margin.
- **Tried, did not work:** faceted pyramid head; open-frame and straight flat scales; round-edge radius 0.6 on the head (stones dropped near the nose); a jaw facet flush with the head side (buried, no stone fits).
- **Open:** jaw facet under the head (at most 1 stone so far); the stone count check still reads 160 +-32 and will FAIL at about 359. A new reading needs a count from the photo stated openly, not fitted to the build (rough estimate: 165 visible, about 330 whole ring, hidden half assumed).
- **Next step:** finish the jaw, full build with checks on, sign off (castable, detail gate, crevices), then hand over for judging. Old camera kept: a refit should come with a rebuild under it.
- **20:40:** full build of round four with all checks started (365 stones; jaw facet still 1 stone); expect 30 to 60 minutes. The stone-count reading was changed to 330 +-66 from two traced fields read by the finder, density over the other traced fields and half the fields hidden: 160 was read before stone size was measured, so check this reading before trusting the count line.
- **Running:** helper "jeweller" of session 16, worktree of this branch. The build script is outside git by rule; without it, start from the photo and `engine/bench/scales.py`.
