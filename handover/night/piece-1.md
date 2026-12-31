# piece-1: N6 (studs) and N5 (solitaire necklace)
State and next steps are at the end. Times UTC, 30 Dec 2026, 4 cores.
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
7. No builder for flat-faced rails with `rods` (did: a distance-field class as `base=`), no tool that fits one lens and two bodies.
8. `camera.facing` stands 2000 mm away unless told: near-lens photos come out wrong and nothing says so.
9. `agent/skills/necklaces.md` 4 asks for eyes with 0.6 mm hole and 0.55 mm wire; a bought link 0.86 mm wide cannot go round
   that. Did: 0.5 mm wire and a longer end link.
11. MENDED. `seat_stones.fill`: the oval end link of a bought chain was read as an empty seat and N5's with-stones set was
   refused whole. (The house route passes `seats=[]` and never met it: partly my own use.)
12. MENDED. `render_job(conventional=True)` drew a flat CAD piece on its back (`job.py` does so for its compare sheets too).
13. MENDED. "RISKY" of the casting check gave no place; it now names the thinnest ones.
14. MENDED, own commit. `heads.seat_cutter`: 72 flat sides at every size. N5's own smooth cone is cut by it once more, so 99 %
   of the cone lay up to 1.6 degrees off; with the mended tool 0.8. Seven settings, 52 stones: all held before and after,
   at most 0.05 mm3 less metal, same time within the noise; more triangles only in bezels and pave over 2.3 mm.
15. `render_normals.corner_normals`: on the long thin triangles of a turned cone the shading lies further off than the metal
   (1.8 against 0.8 degrees). Not touched: every picture uses it.
17. `bench/look.py::_draw` returns nothing and says nothing when Blender is not found (a fresh worktree: set `JEWELRY_BPY_PYTHON`);
   tests skip their pictures quietly. `test_handed_over.py` is red on 6f018e7 without my commits: light plain ring, turn p95 7.04 > 5.0.
18. `rods.threaded_post`: eight steps a turn show as a weave, not rings. N6 draws its own post (`screw_post`).
19. My slip: 9491c6f went out with N5 lacking the `own_photo` guard, so `test_own_photo` failed there; mended.
20. `facets.thin` rebuilds the solid and drops the seat's record: thin before the seat is cut. A grid's skin on rounds of 0.25 mm
   reads as nicks (`nicks.find`, up to 0.5 mm "deep") until `facets.even` has slid its points over the true form.
21. NEW. `judge_pack.py --light`. `fillets.check` also refuses a fillet that ends in a V (`Joint.ends`).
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

One sign-off: N5 about 3 minutes for both weights, N6 10 to 15 (0.9 million triangles). One 3000 to 4000 px picture: 3 to 7.

## State
N6 (1.571 / 1.520 g): three judges, same piece and luxury level YES, standard unchanged since. Stone touches its seat all round (largest
gap 0.1 degrees), claws hold it (widest free arc 65.7 degrees). The post is bought: 0.72 mm deep in its button, soldered; the dark line
is that joint. The 0.37 mm place is an 83 degree corner of a solid claw, no blade. Light: a shallow groove in each claw, 3 % (deeper: ridges of 0.21 mm; right across: `shown_loss` sees it).
Cut at seat height through every claw, both weights: thinnest claw 0.71 mm (N6), 1.13 mm (N5), no feather edge.
N5 (1.187 / 1.130 g): last round done, nothing failing. The light one's feet are back at full height, and its rails their place, so it saves 5 %, not 11. Rings at the head: drawn wire, soldered in. Edges 0.893. Its pictures stay out of git.
N5 was reported with filleted feet when most were sharp: mended, `bench/fillets.py` cuts through every joint. Full chain with clasp: in no
file; tried at 420 mm, `cad.necklaces` refuses drawn rings of 0.4 mm. Judge-1: YES, luxury, both weights. Next: when all have read it, `git apply handover/night/piece-1-n5-next.patch` (light neck 0.35 to 0.50, parts list for a wearable necklace), sign, delete the patch.
