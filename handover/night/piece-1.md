# piece-1: N6 (studs) and N5 (solitaire necklace)

State, numbers and next steps are at the end. Times UTC, 30 Dec 2026, one container with 4 cores.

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
6. `bench.brief`: `technique: prong` is refused, the vocabulary wants `head.prong_4`; several headings come out empty; the
   piece nearest to N6 is N6 itself. Its claw (0.85 to 1.08 mm for a 6.5 mm stone) is far from the photo's 1.46.
7. `agent/skills/prongs_and_studs.md` teaches round-wire rails and a flat scale. No builder for flat-faced rails with `rods`
   (did: a small distance-field class as `base=`); no tool that fits one lens and two bodies (did: my own fit, 1.3 px).
8. `camera.facing` stands 2000 mm away unless told: near-lens photos come out wrong and nothing says so.
9. `agent/skills/necklaces.md` 4 asks for eyes with 0.6 mm hole and 0.55 mm wire; a bought link 0.86 mm wide cannot go round
   that. Did: 0.5 mm wire and a longer end link.
10. `sizes.yaml` is a list of rows; the page I wrote from did not say so, the error did, well.
11. `engine/render.py::render_job` / `seat_stones.detect_seats`: the oval end link of the bought chain was read as an empty stone
   seat, so the with-stones set of N5 was refused whole, after ten minutes, and the metal set delivered alone. Did: gave the
   finder the casting without its bought parts (`seats=`). It should do so itself.
12. `render_job(conventional=True)` on a bench piece built stone-up draws a necklace lying on its back; nothing refuses it. Did:
   stood the piece up first (`as_photographed` with a quarter turn as pose).
13. "RISKY" of the casting check gives a count and a thickness, no place. N6's was the floor under the post hole (0.38 mm);
   finding it took a script. It has the places (`thin_patches`) and should print them.

## (b) Minutes
| UTC | Step | Minutes |
|---|---|---|
| 17:49 | pages, old builds signed for a baseline (both refused) | 8 |
| 17:51 | photos read, briefs, N6's lens and poses fitted | 9 |
| 18:00 | N6 built, corner tests, first sign-off (refused: coarse turns) | 25 |
| 18:09 | N5 measured and built, five rounds on the claws | 20 |
| 18:23 | N5 signed twice (first refused: nicks from `open_piece`) | 9 |
| 18:27 | N6: rails eased, button thicker, two sign-offs lost, cause found at the claws' risers | 15 |
| 18:42 | N6: own open claws, signed; thin floor under the post hole found and mended | 18 |
| 18:48 | N5: claws on the photo's diagonal; sheets, scores | 15 |
| 19:03 | newest tip merged, both signed on it; N5's seat cone and seam mended after seeing the picture without its stone | 14 |

One sign-off: N5 about 2.5 minutes for both weights, N6 10 to 15 (0.9 million triangles). One 3000 to 4000 px picture: 3 to 7.
