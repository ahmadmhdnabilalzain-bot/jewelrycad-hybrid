# piece-4: link bracelet glbr0031, then parrot pendant rehearsal_r2

STATE_PLACEHOLDER

## Tool faults (file: what happened: what I did)
1. `bench/gem_fit`: hand-cut princess seats are "not read off the seat"; only seats tagged by `heads.seat_cutter` / `seats.tag_seat` are read, and no page says so. Used the library cutter.
2. HANDOVER says "state `Piece.joints`"; `cad/bracelets/model.Piece` has no such field. The gate measures a closed bracelet as an ellipse through bbox middles: it called a 173 mm joint line "180". Measured by pulling the solids (test_parts.py).
3. Pool: "length of a tennis bracelet, pulled straight" is NOT IN THE POOL. Decided from HANDOVER.
4. `look.outline` scored 0.970 while links were 0.6 mm too shallow and had no taper: an outline does not see depth. Fitted the camera on corners.
5. `tools/sign_record.py sign` overwrites the tracked sign_off.json on a failing or trial run too; the light version is not tried when the standard fails.
6. No check for: strain in a clasp's spring, a tongue striking stones on opening, pull going through the spring. Written in the piece's own test.
7. Detail gate: small edges rounded evenly at 22 degrees fail, 45 degree bevels pass; 39.7 degrees is "coarse curve", 41 is "edge". Terraces of 90 degree steps on a plate pass as designed edges (old parrot loop) and shade as flat.
8. `stone_plan` wants an open hole under the culet though a side window serves the investment.
9. Sign-off passes with knife edges of 0.05 mm and fins of 0.09 mm (only a RISKY note).
10. The narrow-gap note gives no place, and a 0.15 mm slit between moving faces in one casting, which fuses and locks a clasp, is only a note.
11. `seat_stones.detect_seats` counts link windows as empty seats (61 "seats", 31 stones, 14 "empty"): `render_job` refuses the pictures. Used `render_schedule.run_shots`; the gate is untouched.
12. No check that a mount cuts into a bought pearl, or that the pearl can be put in. The parrot's own `pearls()` now raises.
13. `checklist.sign_off` leaves about 400 MB of pickles per run in `*.checks`: they fill the disk.
14. Printers fell from 9 of 10 to 5 of 10 and the sign-off stayed green: the table's "no" is in the JSON only. `machines.too_fine` on one link found the crevice in 1 minute; no page points a designer there.
15. The heavy steps do not know of each other: two builds beside a sign-off (15 GB machine) and the kernel kills one without a message in its log.
16. `sign_off.json`, `STANDARD.md` and `files.csv` quote measures of single designer files: reported to the lead, not touched.
17. No check reads a bought chain that stands in a casting (parrot: 0.135 mm3 inside a ring). Own test `test_bought_parts.py`.
18. A slit of no width from two coincident faces shows only as "machines: detail 0.00 mm", without a cause. Moved the face.
19. A word outside the vocabulary in `reading.yaml` is refused only as a late note in the sign-off, after all the minutes.
20. A thin post where three enamel cells meet is found only by the full thickness check; no quick reading for the cell cutter.
21. Until tonight's `thin_walls` nothing named a closed enamel pocket: three stripes of the perch ran on inside the metal behind the tail, under 0.07 mm of gold, in every parrot signed before. `voids` does not call them, they open at the side. Which refusal a run gives also depends on the samples: the same wall was refused at 13.96 g not at all, at 14.12 g once.
22. A light version's bought pearl can lose its seat (only the peg left) and no check says so.
