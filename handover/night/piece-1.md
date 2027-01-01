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
11. MENDED. `seat_stones.fill`: the oval end link of a bought chain was read as an empty seat and N5's with-stones set was
   refused whole. (The house route passes `seats=[]` and never met it: partly my own use.)
14. MENDED, own commit. `heads.seat_cutter`: 72 flat sides at every size. N5's own smooth cone is cut by it once more, so 99 %
   of the cone lay up to 1.6 degrees off; with the mended tool 0.8. Seven settings, 52 stones: all held before and after,
   at most 0.05 mm3 less metal, same time within the noise; more triangles only in bezels and pave over 2.3 mm.
15. `render_normals.corner_normals`: on the long thin triangles of a turned cone the shading lies further off than the metal
   (1.8 against 0.8 degrees). Not touched: every picture uses it.
21. NEW. `judge_pack.py --light`. `fillets.check` also refuses a fillet that ends in a V (`Joint.ends`).
22. MENDED (17e14b0a). Flat-backed stones (polki, table cut, flat pears) had no mesh, no seat record, no try in the setter and no
   label of their own; now `Stone('cabochon', extra={'outline','table','dome_mm'})` and `seats.flat_seat_cutter`. Moonstone has a density.
24. Mended: `sign_record.py` ends with 1 when a light weight was made and refused, whatever refused it.
25. Mended: `wall.hollow` sees a declared pocket under its stone; a stone rim is not held to the pocket's number. An undeclared one is a remark now (`bench.under_stone`)
26. MENDED. No uneven stone could be said: a flat-backed one took a named cut only. Now `extra['outline']` may be its own points and
   `extra['facets']` its slanting faces; seat, record, setter, 3DM, sheet and pictures all read the same points.
27. MENDED. `preprocess` took a clear stone for a hole (`fill_stones`); a piece's `photo.yaml` may carry its outline, so an empty folder signs it.
29. MENDED. `wall.hollow` counts a blind hole as a bore since be9c5d67, and refused the pendant's lip: it looked for a stone's collet up to 0.3 mm
   over the stone's place, which for a flat-backed one is its back. Limits unchanged: under 0.24, without a stone, or far over it stays refused.
30. Settled for N6 by its castings; open: `split.SPEAKS_OF_PARTS` refused N6 for "test every joint": that joint is the solder round a bought, declared post. The line now names the post.
28. MENDED. The stone plan sent the setter with a round setting bur to a flat-backed stone; now a flat seat and the lip (tr_rose_cut).
31. MENDED. `setter.room` took gold pressed onto a stone all round (`as_set`) for one claw and put the tool on the ribs; now every 15 degrees.
33. MENDED. Two studs declared 'as built' were told to hang moving parts, solder and fit posts after the stones; a pair's two castings are not joined (`split`).
32. Open: `flow` follows the skin only: the ring round a pocket reads as fed through the stone's lip (severe), though from outside it is fed.
## (b) Minutes (one sign-off for both weights: N6 25, met447021 35 to 45)
| UTC | Step | Minutes |
|---|---|---|
| 17:49 | baseline of the old builds, photos read, lens and poses fitted | 17 |
| 18:00 | N6 built, two sign-offs lost to coarse turns at the claws' risers, own open claws, thin floor mended, signed | 58 |
| 18:09 | N5 measured, built, five rounds on the claws, seat cone and seam mended, signed | 43 |
| 19:26 | four tool mends, each test seen red first; N5's resize check | 22 |
| 19:48 | judges' remarks: N6 and N5 rebuilt, three rounds of pictures; N5's feet, chain, claws, last round and new check | 185 |
| 06:10 | met447021 first form: read, built, flat-stone tools mended, joints and pocket measured, one light one refused, signed | 154 |
| 07:40 | N6: judges' five spots, beside the pendant | 200 |
| 11:00 | faults 24, 25, 27 mended, each with a planted fault | 150 |
| 14:40 | met447021 second form: fault 26, stones and collar traced, five looks, trial passed, signed; refused on the newer tip, fault 29, signed again | 330 |
| 06:30 | met447021 fourth form: two cards, stones, collar, backs, five looks, not signed | 75 |
| 08:30 | met447021: joined list (openings, collar, leaves, setter's room), three Turkish candidates | 90 |
| 22:10 | met447021 third form: hold, trays, ruby, setter's check, five looks, signed twice; N6's bench line, signed again | 230 |

## State
met447021: FIFTH look of the fourth form, drawn to the joined list of 37cbb163, NOT SIGNED; `data/proof` still holds the third (10.339 / 9.225 g). About 9.81 / 8.71 g. Pictures and the table
of 16 visible areas: `agent/pieces/met447021/before_signing.jpg`, `.._close.jpg`. Visible 95 to 106 % of each outline (was 72 to 96). Hold 100 % at all 16. Set state 1.2 mm3 under the
casting (whole piece; round petals 2, 3 and 10 up to 0.13 over). Pusher's room least 0.06. Gold beside each stone 0.5 or more.
Openings 117 / 111 % of the photo's (were 77 / 89), own opening check clean for both. Collar: 16 scoops; the smooth band at the stone is its mirror image (see the picture without stones). Light one severe mass, said on its sheet.
The "70.88 mm3" of the light one: the STANDARD set model held against the light metal gives 70.2; the light one's own passes. No tool drops the pocket.
N6 (1.697 / 1.653 g): three judges YES/YES, finished. Bench lines and `castings='as built'` (one file a stud, posts bought) added since; shape unchanged.
N5 is STOPPED by the lead: no form rounds, pictures, example or proof use. Only general rules live on.
Next: judges look at the fourth, then sign both weights; then three Turkish candidates. An undeclared pocket under a stone is told now (`bench.under_stone`, table in `piece-1-rooms.md`).
