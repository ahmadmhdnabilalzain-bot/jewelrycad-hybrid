# piece-2: rg154, then rg173 in place of rehearsal_r1

## State
- **rg154**: three judges YES / YES in both weights on b273dfa8. Since then only the hidden seam (pegs, tongue and notch, `seam.jpg`, NOTES 19) and the sheet's text; the finished ring is point for point the judged one. 1.637 and 1.543 g, nothing failing, joined ring and both parts printers and casters 10/10. Judge-3 closed note 18 and the seam on cbab8f78; after it one bench line more. Recorded as finished by the lead.
- **rehearsal_r1**: not touched; another session has it.
- **rg173**: judges 1 and 4 YES / YES in both weights on 1ef27a11. Since then the band 1.00 high for 0.87 (the lead's word: it stays; shape 199e26265705953d, frozen) and lines on the bench sheet. 1.286 and 1.226 g, nothing failing, printers and casters 10/10. Judges 1 and 4 said yes to it again, every remark closed. Reasons in NOTES 4, 5, 7, 13 to 16.

## Tool, check and pool faults
1. `thumb.wikimedia.org` refused (403) by the network policy; r1's photo is in no release and not in git. Told the lead, did not go round it.
2. `engine/bench/nicks.py`: calls the top of a standing 0.36 mm bead a nick 1.1 mm deep "in a plain face" (4 of 28 beads, sign-off refused). Its dome facets turn over 8 degrees, so the top is a sharp spot, and the quadric through the bead's shank falls away over it. A spot that stands OUT should never count. Went round it with finer beads (6 degrees a facet), limit untouched.
3. `engine/seats.py` `pave_field`: no way to give the bead's size; always 0.45 at 0.9 mm stones, where the photo has 0.32. This made "pave beads heavy". Beads are put again in the build at `meta['bead_frames']`.
4. No check sees a wrong slope: petals nearly flat instead of rising 1.15 mm passed the outline (0.966) and 3 of 3 readers. What finds it: shine against the round prong heads, and the corners of equal parts.
5. `bench.know "minimum wall 18k lightweight ring shank"`: NOT IN THE POOL, though METHOD section 6 tells the agent to ask it. The shank floor (1.0) is there under other words.
6. Smallest bead: three answers, 0.35 (VS-22), 0.40 (min.bead.18k), 0.43 to 0.65 (settings#pave_bead). Used 0.36 for the photo's 0.32.
7. `settings#pave_gap`: "a single row with beads between the stones: 0.35 gap". This photo's single row stands at 0.05. The photo won.
8. "how is a three prong head supported under petals": only sculpting pages. The brief has no kind for a flower ring and no page for metal petals; for a new round it quotes the piece's own old notes as the most similar piece.
9. `versions` found nothing lighter for a thin ring ("open_back takes out 0.0 %"): it needs its own `light=True`.
10. `stones_compare`: MY fault, not the tool's. An outline drawn 35 px too high round rg154's row gave FAIL (11 stones of 0.73 mm); round the row it passes (10 of 0.86). Its text says so; its answer does not say that the outline cuts stones.
11. `look.outline` counts the stones' light holes and the photo's painted triangle as missing metal (about 0.01).
12. `engine/seat_stones.py`: took the openings of rg154's petals for empty seats, so `render_job` refused the pictures WITH stones, said only in `render_report.json`. Why: the read rim is longer than the opening and off its middle, so the rays of `_window` met the plate and called it a ledge. MENDED in a commit of its own (`_falls_through`): the opening is as wide as the stone all the way down. rg154 passes with all stones, is refused with one missing. Left open, older: a missing stone goes unnoticed for 3 of rg154's 14 and 3 of rg173's 8, BOTH CENTRE STONES among them. rg154's centre seat is read (claw, 1.77) but `bead_gap` calls it a gap between pave beads (limit 2 x 0.9 = 1.8); rg173's (cut, 1.94) is dropped by `match` as part of its neighbours' seats; the other four are never read.
13. `quality gate, detail`: "turn p95 5.75 over 5.0 at (4.66, -0.43, -8.39)" names a smooth place at the back of the band (3.9 there). The facets of 12 beads made it. Same fault as in a lesson of rehearsal_r1.
14. `band.width` reads a round wire at half its depth in steps of 0.1: 0.9 for 1.02 mm. A note only.
15. `sign_record.py sign`: a wrong word in reading.yaml ("role: detail") is told only in the notes, after four minutes. It could be read first.
16. `seats.seat_only`: cuts straight down to the seat plane, so neighbouring stones in a cluster show black gaps. The build adds a bed up to the girdles.
17. No check sees that a setter cannot get in: rg154 passed every check while one stone could not go into its seat and two beads could not be reached. Found with rays against the metal: a disc for the stone, a 0.5 mm beading tool for the bead, 469 directions each (45 s). Worth a check of its own, and it must give the room in mm: my first version counted free directions and called 0.02 mm "reachable".
18. `seats.pave_field` mills the whole row down to the seats, over the full width: with sunk stones this cuts a channel with a step at both ends. The build puts a pocket per stone in its place (`cutters[0]`).
19. `bench/gem_fit.py` `_seat_cut`: when a stone is sunk in metal, the sign-off takes over 10 minutes of silence before it says so (`_on_metal`, closest points one stone after another). `standard.checks/quality-*.pkl` held the answer after one minute.
20. `bench/cuts.find`: the same nook beside a bead reads 0.11 mm, 0.2 mm or not at all when a pocket changes by 0.03 mm. One reading of it proves little.
21. No check names a wire end standing proud on a flank, a lump beside a plate, or a splinter: rg154's leg broke through the petal's edge as a thin splinter and passed the sign-off with 10/10 printers. Found by eye; measured as `leg minus plate`, more than one body left. A check of its own would catch the judge's points 1 and 3.
22. No check sees a cutter that nicks a hidden wall (rg173's half-moons). Found by a section: the bore's radius was 1.55 to 1.588.
23. The machines' answers (printers 5/10, 6/10) stand only in `standard.json`; `sign` prints "castable True" and nothing about them.
24. `checklist.Order` / `assembly_failures`: no way to declare castings that are soldered together. `bodies=2` asks for a moving assembly, `swivel=True` would be a false statement, and with two bodies no stone's seat is read off any more (fails 14 stones that pass as one body). rg154 is therefore signed joined, and its two castings are written and checked beside it. Wanted: `joint='soldered'`, both parts checked, both in the package. Mended by the checks session (Order.joint).
25. Two equal cone rims in a pave pocket leave a pinch of 0.024 mm; `export.seal_pinches` closes it with rods, and one of them filled a stone's seat: "stone 1 sunk 8.9 %", though the build's metal was right (5.2 %). The message does not name the rod. Cured in the build (the cutters overlap by 0.004).
26. `render/bench_look.py` smooths creases under 28 degrees: shallow joints show as hairs or waves on flat faces that measure flat within 0.0015 mm.
27. `bench/setter.py`: the least room depends on the order of the mesh's faces: same surface 0.08 to 0.30 mm, warning at 0.1, refusal at 0. Fixed on the lead's tip; both pieces signed on it.
28. r5: a film of 0.02 mm across a hollow makes castability's flow check report lumps of 3.6 mm that are not there, while the thickness check passes the mesh; `cad/bracelets/check._holder` cannot express a pin kept by two loose nuts, nor `closures` a clasp delivered open; rehearsal pieces carry no photo link. (Before: `test_bench_brief.py` line 272 failed on tip ba7f85c itself.)
29. Heights from one photo: unroll it round the head's axis on level planes; an edge lies straight only at its own height. This gave rg173's rim in 0.03 mm, by hand; no bench tool does it yet.
30. `seats.manifold_to_trimesh` puts the seats' record in the mesh's metadata; a mesh made anew without it fails the sign-off with "not read off the seat" for all stones, and nothing says why (20 min lost). `trimesh.util.concatenate` drops the record too (r5: 55 stones); `seats.join` keeps it. `seats.cabochon_seat` cuts the stone's exact size but records a seat with 0.04 room: `gem_fit` then says "not read off the seat" for every stone (29 on r5) and not why; cut with `flat_seat_cutter`. The vocabulary has no word for a clasp, so a clasp's lesson cannot go to the pool.
31. The delivery check refuses STL files of an EARLIER signing in the same folder (rightly), but `sign` does not clear them and does not say they are old: after the new file names came, `rg154_ring.stl` of the evening before failed the piece. Deleted by hand.
32. The way into a seat was called free ("0.04 to spare") while the beads leaned 0.09 over the stones: the check reads the room round the stone, not the lean that the setter must cut. My notes repeated it. And `bar 0.17 at (-0.85, 2.58, 11.11)` in b273dfa8's light record lies inside a stone: a false alarm. And a part's own printer answers stand only in `part_machines`: rg154's ring part was refused by up to 5 of 10 while the sign-off said 10 of 10 and nothing failing. `test_bench_brief`: the brief of a band with four elements has 52 characters left under its 30,000 on 9f953ea2; each new piece of a kind adds about 250 to 500, so the next one breaks it (`brief_page.py` cannot shorten its pointers). Commit 4d5d9dfa's message lost the words `field.bed` to the shell. `final_check.check_wall`, once `Order.wall_mm` is set: a ray that crosses an open groove outside a rim counts as a hollow, so a true declaration is refused (rg173 NOTES 15).
33. `sign_record.py`: a run killed for memory says only "exit -9" and an empty or short log. r5 alone needs over 9.4 GB: nothing heavy may run beside it (my fault, twice).

## Minutes (UTC)
| step | from | to |
|---|---|---|
| rg154: photo, baseline, slope, petals, beads, posts, arm; nick fault, sign-offs, likeness, sheet, notes | 17:50 | 18:31 |
| rg173: readings, wire, rim, lip, bed, joints; measures on the written STL, sheet, notes, pictures (4 builds, 4 sign-offs) | 18:27 | 18:59 |
| rg154: five remarks and the setter's room (9 builds, 5 sign-offs; 10 of it lost to fault 19) | 18:51 | 19:36 |
| rg154 and rg173: the judge's 14 points (12 builds, 7 sign-offs) | 20:14 | 21:25 |
| rg154: legs without feet, the ripple, the setter's room, two castings (7 builds, 3 sign-offs) | 21:39 | 22:17 |
| rg173: beads, slope, link, arms; 6 of 7 stones bare 166 degrees on the new tip, limit 150, caught there (7 builds, 6 sign-offs) | 22:17 | 23:15 |
| rg154: finishing round, two castings declared (11 builds, 9 sign-offs; about 25 min of it on fault 25) | 23:20 | 00:37 |
| rg173 (soft roll, rule for shanks, dish, webs, rolled edges; 11 builds), rg154 (judge-3, light version, bending; 9), rg173 (three cards; 7); 21 sign-offs | 00:37 | 06:05 |
| rg154: the judges' last three remarks, then the lead's (black frame, nick): 13 builds, 6 row shapes measured, 7 sign-offs | 06:08 | 08:20 |
| rg173: step inside the lip (3 sign-offs); rg154: last build (3 row shapes, 4 sign-offs); merges, both signed | 08:31 | 10:33 |
| seat gate for the pictures; `scallop.carve` with tests; rg173 on top of it (about 14 builds, 7 sign-offs), rg154's text, both signed | 10:33 | 13:14 |
| rg154: the seam (8 builds, 7 sign-offs); `scallop.carve`: 21k disc, 1.6 mm row, brief | 13:35 | 14:45 |
| rg173: cards of judges 1 and 4: field, rim, bridge, sleeve (8 builds, 4 sign-offs); then rg154 bench line, scallop check back, stouter band, back, and in again (3 trials, 7 sign-offs; about 1 h lost because messages crossed) | 15:17 | 17:56 |
| r5: heads (two looks), hinge, clasp, hollow, facets; trial sign-offs 20:18 and 21:44, both failed (standard); r4 read anew; from 22:22 mending what the second named (5 builds) | 18:32 | 23:35 |
| r4 built anew (form, pair, hinge, clasp, walls); r5's sign-off beside it, killed twice for memory by my r4 builds: 45 min lost | 00:45 | 02:05 |
