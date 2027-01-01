# rehearsal_r3: clock starts 20:27 UTC (photo on the bench); minute = minutes since then

| Minute | Step / stop | What I needed, what I did instead |
|---|---|---|
| 0 | start | read agent/README, METHOD, CHECKLIST, KNOWLEDGE, JUDGE, skills |
| 3 | read (METHOD 1) done | pair of hoops: domes in rows, two dome collars, granulated bulb, end disc with wire and beaded rim |
| 4 | guess: wearing | original has no post (museum back and gap unseen). Decided: bought friction post on the back face near the top |
| 5 | guess: depth | only height x width given; section depth solved from the two views |
| 6 | wrote code a tool should do | `views.fit_views` needs named fixed places; dome rows round a hoop have none. Wrote own least-squares fit of hoop + both cameras in scratch |
| 8 | camera (METHOD 2) done | both earrings as two views of one shape, mean miss 3 px |
| 8 | built (METHOD 5), first full look | hoop, domes, granules, disc: reads as the piece |
| 9 | wrong first choice | a back post showed in the photo view as EXTRA. Changed to a hinged post across a gap hidden behind the disc; hinge and pin modelled in scratch code: the bench has no hinged-hoop closure for a sculpted tube (`cad/earring_hoop` is for flat bands) |
| 9 | photo not cut out | no tool cuts a plain dark background; thresholded on colour strength in scratch |
| 10 | trap | `forms.mesh` refuses a coarse step over 0.098 mm: a sizing build cannot be quick |
| 15 | first sign-off: one FAIL | detail "turn p95 16 deg > 5": manifold spheres of the disc's beads at 20 segments. No page says how many segments a ball or capsule needs; measured with `detail_metrics` by hand |
| 23 | FIRST FULL RESULT: standard and light both castable | pair 17.86 g / 11.20 g (18k, volume x density) |
| 25 | packed for the judges (round 1), three fresh readers | |
| 29 | judges round 1: 0 of 3 | WRONG: see-through opening (3 readers), granules too big (3), front domes small (2), domes beside disc (1); EXTRA: hinge slot (3). The outline fit never used the inner opening, and no tool compares the holes of a build with the photo's |
| 34 | root fix | `bench/openings.py` + test + a line in METHOD: see-through openings of the build against the photo's; `cut_plain` for a plain ground |
| 44 | round 2 build signed off, both weights | standard 13.65 g, light 9.08 g the pair; `bench.crevices.close` took about 8 minutes a casting of 1.4 M faces |
| 47 | tool's own trap | first cut-out closed the narrow opening of the far earring and the size floor hid it; fixed, with a test |
| 51 | packed for the judges (round 2), three fresh readers | |
| 55 | judges round 2: 0 of 3 | one main WRONG, the same from all three: dome rows of the lower right pack into one cluster instead of single files. WEAK: granules irregular, disc beads far apart. Outline, opening, disc: SAME/WEAK |
| 55 | round 3 edit | rows apart with smooth gold between, granules in even rows, closer ridged disc beads; preview shows the single files |
| 73 | judges round 3: 2 of 3, PASS | reader 8 alone: WRONG neck (no crosswise dome row above the granules). WEAK: granules in too regular a grid, domes a bit small. Built with slits under 0.10 mm filled |
| 75 | trap | closer disc beads left a 0.07 mm V cut: castable, but 5 of 10 printers. Raised the slit limit to 0.13 mm (another 13 min a casting) |
| 90 | trap, tool | `crevices.close` left one zero-area face (STL gate FAIL). It drops the `simplify_mm` that `close_solid` has; calling `close_solid` |
| 107 | root fix | the needle forms at the STL's weld grid and `flip_needles` must skip it when the new edge exists. New `engine/needles.py` (collapse its very short edge) + test, one call line in `export.clean_for_stl`; on the failing file: 1 flat face to 0, volume unchanged. Lightweight had passed |
| 120 | final build signed off, both weights | castable; 13.46 g / 8.90 g the pair; 635 to 703 s and up to 6.2 GB a weight; 5 of 10 printers (a 0.07 mm V cut, see NOTES Next), 10 of 10 casters |
| 140 | bench.hoop_closure tried | passes its swing check with the disc relieved; knuckles show in the photo's view, other end falls apart. Kept the hand-drawn post, unproven. My first sweep solid had 9.6 M faces and was killed for memory |
| 155 | delivered files read again | 1 of 3, not passed (round 3's 2 of 3 was the build with 0.10 mm slits). Recorded in sign_off.json by bench.judging.record |
| 185 | bench/repeats.py built and run on rounds 1-3 | names the missing neck row on every build; round 3 is flagged at the neck only. Its limits were set on these builds, so it is not proven on another piece |
| 225 | round 4: hoop closed, ear post, neck row placed from rows.json, no slit filling | castable both weights first time (under 9 minutes, both in parallel); three readers 2 of 3 on the delivered files |
| 300 | bench.repeats measures the visible bump; checked on met238030's ear grains | delivered build flagged at the neck row (0.73); met238030 grains 1.2x, borderline at the 1.25 limit |
| (31 Dec) | round 5: refit on the museum's 3255 px photo, signed in both weights | 12.07 g / 10.51 g the pair; lost time: a stale delivery folder refuses a new signature, the delivered frame had its free side wrong, 1.2 mm vents do not drain (2 mm asked), a post hole in a dome leaves paper walls; see NOTES |
