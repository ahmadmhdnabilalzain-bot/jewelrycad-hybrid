# piece-1: met447021 (gold flower pendant), N6 (studs), N5 (stopped)
State and next steps are at the end. Times UTC, 30 and 31 Dec 2026, 4 cores.
## (a) Where tools, checks or the pool stopped me or were wrong
1. `bench/claws.py::open_piece`: its risers join coarsely at the stone's level and end in ragged domes. N5: `nicks.find`
   refused it (6 marks) though the drawn claws have none. N6: turn 5.9 degrees against 5.0, 985 of 991 bad turns at the
   claws. Did: both pieces draw their open claws themselves (`build_head`, `stud`, `as_set=`).
2. `bench/quick_check.py` passed N5 (0 refused) and the full sign-off refused it for nicks. The nick check takes seconds; it
   belongs in the quick check. Did: ran `nicks.find` by hand.
3. Quality gate, `turn p95`: the place it names is the coarsest cell by chord, not where the bad turns are. On N6 that sent
   me to the rails first (they had a share of it), one sign-off lost. Did: read `detail_metrics.graded_pairs` myself.
4. `bench/gem_fit.py`: `trimesh.util.concatenate` drops the seat record without a word; the message then asks for a judge and a
   section picture in place of saying "the seat record is lost". Did: joined the two studs as manifolds.
5. `tools/sign_record.py` shows nothing until both weights are done, starts the light one only after the standard one passed,
   and overwrites the piece's `sign_off.json` also when it fails. (That it passed no photo on is mended on the tip.)
6. `bench.brief`: `technique: prong` is refused, the vocabulary wants `head.prong_4`; the piece nearest to N6 is N6 itself.
11. MENDED. `seat_stones.fill`: the oval end link of a bought chain was read as an empty seat and N5's with-stones set was
   refused whole. (The house route passes `seats=[]` and never met it: partly my own use.)
14. MENDED, own commit. `heads.seat_cutter`: 72 flat sides at every size. N5's own smooth cone is cut by it once more, so 99 %
   of the cone lay up to 1.6 degrees off; with the mended tool 0.8. Seven settings, 52 stones: all held before and after,
   at most 0.05 mm3 less metal, same time within the noise; more triangles only in bezels and pave over 2.3 mm.
15. `render_normals.corner_normals`: on the long thin triangles of a turned cone the shading lies further off than the metal
   (1.8 against 0.8 degrees). Not touched: every picture uses it.
18. `rods.threaded_post`: eight steps a turn show as a weave, not rings. N6 draws its own post (`screw_post`).
21. NEW. `judge_pack.py --light`. `fillets.check` also refuses a fillet that ends in a V (`Joint.ends`).
22. MENDED (17e14b0a). Flat-backed stones (polki, table cut, flat pears) had no mesh, no seat record, no try in the setter and no
   label of their own; now `Stone('cabochon', extra={'outline','table','dome_mm'})` and `seats.flat_seat_cutter`. Moonstone has a density.
23. MENDED by another session: the setter tries every cut by its true outline; flat-backed stones now go the same way.
24. Mended: `sign_record.py` ends with 1 when a light weight was made and refused, whatever refused it.
25. Mended: `wall.hollow` sees a declared pocket under its stone; a stone rim is not held to the pocket's number. Open: an undeclared pocket
   (its samples read no bore there). Did: the piece measures its own pocket (`gold_behind`) and joints (`bench/neck.py`) at every build.
26. MENDED. No uneven stone could be said: a flat-backed one took a named cut only. Now `extra['outline']` may be its own points and
   `extra['facets']` its slanting faces; seat, record, setter, 3DM, sheet and pictures all read the same points.
27. MENDED. `preprocess` took a clear stone for a hole (`fill_stones`); a piece's `photo.yaml` may carry its outline, so an empty folder signs it.
28. Open: the stone plan tells the setter "setting bur of the stone size" also for a flat-backed stone on a ledge; there is nothing to bur.
## (b) Minutes
| UTC | Step | Minutes |
|---|---|---|
| 17:49 | pages, old builds signed for a baseline (both refused); photos read, N6's lens and poses fitted | 17 |
| 18:00 | N6 built, corner tests, first sign-off (refused: coarse turns) | 25 |
| 18:09 | N5 measured and built, five rounds on the claws, signed twice | 29 |
| 18:27 | N6: rails eased, button thicker, two sign-offs lost, cause found at the claws' risers | 15 |
| 18:42 | N6: own open claws, signed; thin floor under the post hole found and mended | 18 |
| 19:03 | N5: claws on the photo's diagonal, sheets, scores (15); newest tip merged, both signed on it; N5's seat cone and seam mended after seeing the picture without its stone | 14 |
| 19:26 | four tool mends, each test seen red first; N5's resize check | 22 |
| 19:48 | the judges' remarks read on the photo, N6 and N5 rebuilt, three rounds of pictures, both signed | 60 |
| 21:05 | N5: feet really filleted and a check for it; chain, claws, rings after the third judge; signed three times | 50 |
| 23:00 | N5's last round: one distance field, new check, `--light`; one sign-off refused (coarse skin, seat record lost) | 75 |
| 06:10 | met447021: photo cut out and read, built, flat-stone tools mended, first trial passed 07:14 | 64 |
| 07:20 | met447021: joints and light pocket measured, one light one refused, both signed 08:50 | 90 |
| 07:40 | N6: judges' five spots, beside the pendant | 200 |
| 11:00 | faults 24, 25, 27 mended, each with a planted fault | 150 |
| 14:40 | met447021 second form: fault 26, stones and collar traced, five looks, trial passed, signed | 200 |

One sign-off for both weights: N6 25 minutes, met447021 35 to 45 beside other work.
## State
met447021 (10.659 / 9.545 g, 18k yellow, shape f7d5891f515e406f): second form after the three cards (SAME PIECE, LUXURY NOT YET), signed in both
weights from an empty folder, nothing failing. `change.jpg` shows photo, before, now. All 15 small stones in their own traced outlines, seven clear
ones and two red ones with slanting facets; collar with its own crest and 16 folds; 0.35 mm lips, 0.58 mm over the ledge (middle 0.65); three arches; bud's
frame open at its foot; loose ring's wire 1.6 (measured 62 to 66 px).
Not done or not proven: likeness is for the judges; no side view exists, heights are ours; where a tray wall stands beside a stone that wall is the lip,
thicker than 0.35; 30 thin patches named RISKY (0.31 to 0.38 mm), mostly the lips; a 0.5 mm pusher has only 0.01 to 0.04 mm to spare at petal 12 and the bud;
the light one has 1 severe thick mass to feed. The bead is still crisper than the worn one.
N6 (1.697 / 1.653 g): three judges YES/YES, finished. Bench lines added since; the shape is unchanged.
N5 is STOPPED by the lead: no form rounds, pictures, example or proof use. Only general rules live on.
## Next
The three judges look at met447021's second form. Nothing else is open here.
