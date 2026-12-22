# CB06: figurative ring, pave skull, snake, carved coral skull
Run: `build.py <photo> <out folder>`, photo to STL; every step says why it is so and what failed before.
Castable, 30.7 g, nothing failing, outline overlap 0.964; 250 stones with the 2 eyes (216 read off the photo, within the tolerance of 43).
Teeth: one barrel round the jaw, its edge the traced gum line, sunk along the traced bite line and gaps; the mouth is cut free first.
Face lines, half / nine tenths within: bite 0.05 / 0.28 mm, gum 0.15 / 0.43 (still marked off), the four gaps up to 0.10 / 0.20.
Chin: seven stones on a flat-fronted band, black cuts between them. Snake: stands 1 mm proud of the skull on a foot of its own width.
Pave: laid on the stones read one by one; the photo stone finder agrees on the forehead (42 of 42, 2.3 px apart).
Beads get small feet before the crevices are closed; without them slits stay under the beads.
Still differs: skull rows less even, small filler stones; snake flanks bare outside; simpler coral; no septum in the nose; shank too shiny.
Advice left by the check: 6 masses want their own feeder, 266 abrupt thick-to-thin steps.

## Next
State: round-three candidate, castable. The committed sign_off.json is still round two.
Last tally (round three, agent/JUDGE.md): 1 of 3 (round two 0 of 3). The one WRONG, main, in two readings: the snake's body down the right side (small pink stones at the outer edge, wide bare wall and gap on the inner side).
Also WEAK in readings: pave without clear rows, soft coral planes, flat teeth, bright eye collets, snake coil upper left with one row, bare rim round the jaw, shank too parallel and rounded.
Camera: 798 px photo, lens 30 deg above the finger's plane, centre (406, 545) px, focal 38000 px at 2000 mm; `judging.pack` refines it.
Sizes: US 7 (bore 17.35 mm); white stones 1.3 mm (read 1.25), pink 1.25 (read 1.2), rows down to 1.0, 0.9 and 0.8 only beside a rim.
Counts: 216 read off the photo (+-43), 248 pave built + 2 eyes, of them 203 laid as read and the rest fillers.
Tried, did not work: `clay.carve` for the teeth (cuts crossed as scratches, ridge sank); two layouts of 285 and 261 stones (over the count); pave.py alone on the slits under beads (needs feet under the beads first); `grains='round'` (crevices do not converge).
Next: turn the right-side body's stone face to the lens, one row of larger pink stones with small ones on both edges, no bare inner wall; then judge again. Open: feed `bench.stones_on_photo.find_stones` (claude/proof-02-figures) to `pave.Field(lay='centres')` for the skull rows (about 25 min a build), then the 266 thick-to-thin steps.
Running (20:37 UTC): a build with the reworked right-side body (started 20:31), not yet signed off or judged. A build takes about 25 min, peak about 11 GB of 15: one at a time.
