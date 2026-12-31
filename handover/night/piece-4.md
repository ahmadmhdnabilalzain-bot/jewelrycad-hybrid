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
23. `check_pendant_size` measures the castings alone. The parrot's 73 mm run to the end of a bought pearl, so it reads 63.9 and would refuse the true piece. Stated the gold's own 63.9 as `length_mm` and measured the 73 over every part in the piece's test.
24. `assembly_failures` knows only joints that hold by shape. Pearls and eyes are cemented, so it calls them loose. Drew the cement: a groove in each peg and drilling, as the bench cuts them (`rehearsal_r2/holding.py`). It then found a true fault, a chain link 0.02 mm3 inside the head pearl, that my own test missed.
25. `_holder` gives a bought body only cast helpers: pearl and cement together cannot hold a bought pin. Declared pearl to cement and cement to pin.
26. No tool measures a safety catch: a strap that nothing holds shut passed every check on 256be95. Own test in glbr0031/test_parts.py.
27. The sign-off refuses for a missing size or parts list only at the end, after 25 minutes. Both can be read from the Order in a second.
28. Detail gate: 72 facets a turn give exactly 5.00, and any bend after the rounding lifts it to 5.02, refused. Drew the roundings 5 % shorter along the bend.
29. One missing hole under a culet gives two refusals: the plan then writes no casting schedule and `casting.sheet` blames the manifest. Mended the hole; both went.
30. The chord grade reads the big flat face beside a rounding as the curve's facet, so softly rounded boxes fail (10.4 of 10.0) and no page says why. A finer rounding (5 degrees on the corners too) cures it: 6.2.
31. `bench/nicks` called two convex 10.9 degree lines on a claw's rounding a pit 0.07 mm deep: wrong word, true flaw. My clean-up had dropped a strip of the rounding on some claws. The coarser build before it passed.
32. `bench/cutout` reads two big pearls of the parrot as ground (their grey is within 0.1 of the backdrop's), and `break_through` then refuses the true piece: "the photo sees through here" in the middle of a pearl. The check is right, the cut-out is wrong. Signed with a cut-out that keeps them (`rehearsal_r2/cut_photo.py`). `look.outline` and the likeness scores use the same cut-out.
33. `castability` thickness names other thin places after every small change of a feathered body: 0.017 mm at the belly, then 0.020 and 0.077 at the shoulder, none before midnight. A designer mends one and meets the next 40 minutes later. Wanted: all places under the floor in one list.
34. `rays.first_hit` takes many minutes for all faces of a 2 million face body: too slow for that list.
35. `shown_loss` refuses inner walls 0.14 mm thinner, seen through a window; 0.05 passes. So a box link with open windows can save 2 % at most. No page says so to who plans a light version.
36. No path for a linked piece cast in several files: `Order.joint` wants every part soldered to the first, and `parts` without it is refused. The bracelet's strap is its own casting and the line must be cast with the clasp open; a script of mine wrote and checks both.
37. The records call stones in place in rose gold high risk and still pass them; `before_casting=True` was my choice from skills/stones.md. `claws.open_piece` cured it in one line: no page of the bracelet path names it.
38. The pool has no row for a snap's bite, only `MIN_ENGAGE` 0.3 in `engine/joints`; polishing 0.1 is under bench_setting CD-050. My first catch bit 0.077 mm: green in its own test, gone after polishing.
39. The sign-off allows 0.1 mm between two bodies (`bracelets/check.MIN_GAP`) and does not ask whether they are cast in each other, where the pool wants 0.3.
40. `claws.check_as_set` subtracts whole pieces: the written file is rounded, so its walls cross the drawn ones everywhere, and the bracelet (1.72 M faces) broke 13 GB; two sign-offs killed. Body by body it takes 38 s. Mended with the lead's leave.
41. `stone_plan._overhang` forgives metal over a stone's edge when metal stands under it, so a claw that rises straight from a ledge through the stone's corner counts 0.0 mm3; `setter.room` passes it too. At 1da75aef claws stood 0.12 mm3 each inside three stones of the clasp and both said nothing. Own test in glbr0031/test_parts.py.
42. A slit of 0.02 mm under the clasp's claws showed only as "detail 0.08 mm" in the printers' answers; seven said no and the castings check stayed green, for three said yes.
43. A knife edge of 0.07 mm along every stone was only a RISKY note; the castings check of the link passed it. Found by reading the notes of a refused run.
44. bench.shown_loss names the view and the area but not the place (on purpose, the report may be public): one hairline 0.03 mm wide, seen by the photo alone, refused the light version after 33 minutes of signing, and it took a script and 20 minutes to find it. A line on stderr with the points would do. For 31 stones its seven views take 12 minutes.
45. edge.feather's place on rehearsal_r2 (-1.40, -23.14, -0.48) is the December version on the tip; on this branch's build that spot is solid. It passes there, but four films of 0.02 to 0.08 mm, 0.4 to 0.8 mm long, stood between feather cells: under its 1 mm limit, so only its raw list shows them. Mended in the piece.
46. glbr0031's claws are 0.40 to 0.43 mm thick as cast and signed. castability.classify_regions knows only round claws; flat ones are judged as sheet (0.18). And 0.50 only warns, 0.33 refuses; the sheet's "claws from 0.5" is fixed text (export.CASTING_TEXT). Reported.
47. The spec sheet prints the printers' answer for the joined file, not for casting (5 of 10), and never the castings' (10 of 10). Reported.

**Decided, goes into glbr0031 at its next change (the judges have 535b58aa):** the springs' state is *cast, then age hardened* (18k rose, limit 0.42 %; tongue 0.243, catch 0.248; as cast, 0.11 %, both would stay bent). The tongue is one casting with the short half, so cold rolling is out. Only two castings are aged, the clasp tongue and the safety, alone and before joining: then the claws of the 30 other stones stay soft for the setter. After that nothing but laser welds, far from the springs; no torch. The pool (decisions/bracelet) hardens after all heat: the laser is why we may do it earlier; the workshop confirms it. Then `Spring`'s state field, once closures has it.

**Card 1 of 3 (judge-4), both weights not yet.** Main: the side rail must be a rung of its own, ending well short of the claws, front face about 0.6 of a claw face's height, a deep step to the legs; windows roomier with round inner corners; claw pads square and cushioned. Minor: a window into a deep hollow behind the short half, spring block's end at lower right; curled round loops; even U spring; bold shell lobes; safety bar less flat; softer edges. Lead: claws 0.6 after polishing, tab catches more than 0.28, nib works as cast. Build once, after cards 2 and 3.
Lead, 12:18: the claw starts over the stone's edge, the setter cuts its bearing into it, the link keeps the photo's width. First numbers, before any build: claw 2.33 to 3.20 from the middle line = 0.87 as cast; the 5.5 stone's side at 2.75 plus 0.02 play cuts 0.44 of it (50 %, the pool's most: PR-002 40 to 50, JCK leaves 50 or more); 0.43 stays behind the girdle, about 0.33 to 0.38 after polishing. Over and under the notch it keeps 0.87. More behind the girdle needs a narrower stone or a wider link.

## Minutes of each step (UTC, 30 to 31 December)
Bracelet: 20:14 rules and old piece; 20:16 photo, camera, measures; 20:28 new build; 20:43 detail fixes, taper; 21:10 both
weights, thin metal; 21:35 key pads, sheet; 22:03 printers fell, traced, fixed; 22:30 light clasp's steps; 23:08 done.
Pictures 14 shots, 50 min of machine time beside other work.
Parrot: 21:11 old build drawn, photo read; 21:42 head, eyes, chains, top, plumage, light version; 22:26 first quick check, 4
refusals; 22:29 rim, pearl, mount; 22:52 bore, tail slit; 23:10 feather rows, pearl dents, chain fault; 23:18 to 23:26 lost to
memory; 23:28 merge; 23:32 chain rooms; 23:41 shelf for the light pearl; 23:51 collar rows and colours, thigh feathers;
00:13 merge, hollow declared; 00:21 slits of the hollow; 00:33 closed pockets on the perch; 00:56 signing starts.

## Traps
- One heavy job at a time (about 7 GB each). Both pieces sign with one command, in each NOTES.md or `tools/sign_record.py sign <id>`.
- Parrot: a new row pitch or leaf size changes which leaf gets which colour; look at the collar again.
