# fix-10: read, judge, render (branch claude/audit-10-read-judge-render)

## Branch and hashes
- **Last finished, safe to merge: 1bf67f73.** Contains 91606f1e (a piece is held while any reader's remark is open),
  8f4ff32f (the job closes its remarks), 176e980f + 1bf67f73 (photo check by part; warns only, not wired),
  analysis/judge_card/.
- **WIP, not to merge: b9cc6092**, the merge of fix-28 23814dd1. Later commits on the branch are this page only.

## Tests
- On the b9cc6092 tree **before its last two edits**, green: engine/test_jeweller.py (45/45, run in two parts),
  test_jeweller_handover, test_jeweller_play, test_job (line 412 passes), test_contract, test_bench_finished,
  bench/test_judging, test_photo_gate, tools/test_sign_record, test_proof_score, test_bench_exam.
- Not retested: `changes` -> `remarks` in engine/jeweller/handbook.py; a duplicate import removed in handover.py
  `_same_place`. The rerun of the two close tests gave no result (not finished).
- Not run: engine/test_render.py (Blender). Nothing here ran on a live model.
- Commands: `PYTHONPATH=engine uv run --no-sync python <file>`; test_jeweller needs over 40 CPU-minutes.

## Done
- The verdict rule, `bench.judging`: two readers or more, each with 6 elements or more, and no open remark.
  `settle(sign_off, id, reply, build=, shown=, measurement=)`: GONE (changed build and the enlarged picture shown),
  ACCEPT (a measurement), STILL (stays, "disputed"), NEW (closes it, opens `<id>+`). A closing holds for its build
  only. `record` keeps every earlier remark. 29 stored passes are held under this rule (the lead accepts that).
- In a job: `hand_over(remarks=[{remark, box, before, after}])`, one `jeweller.judge.close` per remark, fresh readers
  only when none is open; twice STILL = build the part another way; four times = `not_finished`.
- `photo_gate.unseen_parts(photo, size_mm, {part: mm})`: parts under 8 resolved px or 3 edge widths.
- Merge: `changes` is the customer's wishes (fix-28), `remarks` the builder's answers. A verdict is tied to the signed
  `shape` and still names its `finish`. Re-signing a changed shape keeps open remarks and never a yes.

## Wrong or weak
- **How far the verdict can be trusted:** fine set (30 cases, retired, analysis/judge_card/fine_results.md): two
  readers named the planted fault 16/20 and 14/20 (18/20 together), the verdict refused only 9 and 11; no true case
  refused, 3 drew a remark. Both missed both "stone 8 % small" cases on r5wqzg and sjt5me. Stand-in photos were
  our own renders: the false-refusal rate on real photos is unmeasured, and no false-pass rate is proven for the
  new rule on real photos.
- The closing judge offers no ACCEPT in a job: nothing there measures the written files against the photo.
- A held job: contract.py sends `cannot_be_made`, the app raises the urgent alert (its words say "cannot make a
  design"), the customer reads "being finalized". The job folder is saved; a new attempt does not start from it by
  itself. The lead asked that session 30 be told: not done.
- Photo check: no whole-photo refusal by sharpness is possible on the measure tried (below). CB10's photo is unclear
  to my eye; nobody should judge a build against it. The other 14 of the 15 asked about are clear (not a blind
  sort: I had seen the old measure's results).
- Ruff: I001, F401, ISC004, UP017, DTZ011, B008 lines remain in touched files.

## Pending, in order
1. Retest b9cc6092: the commands above, plus test_render. Done: all green; commit over the WIP.
2. Merge f58dbb43 (claude/eloquent-mccarthy-i5h0l3: pair.py, test_pair, test_clay, test_launch_gate_c). Done:
   test_job green, hash sent to the lead.
3. Merge 03's setting record across the hand-over (9537cc2b and later, once 03 confirms; it changes
   engine/jeweller/handover.py, so merge it before touching that file). 03 says the rg173 false fault is mended
   (pave height only for bench.pave's own cutters), a record from another process is an open line, collets are
   recorded. Then rebuild and run `bench.gem_fit.check(piece.metal, stones, piece.as_set)` in the building process on
   rg173, rg230, neck10010, rg154, rg158, rg193, true and with sizes x0.97/.95/.92. Done: no fault on a true piece;
   false faults sent to 03 by stone.
4. rg230 and neck10010 (bezel): 3 % is not seen, 5 % is. Lead's rule: say how many px 3 % is at that photo; if the
   picture cannot show it, the sheet states the limit per stone ("proven to about 5 %"), else mend gem_fit.
   rg154's 13 open stones stay open lines, never a pass.
5. engine/bench/reading.py: each part "read" or "not readable here"; the latter asks for another photo before payment.
6. Ask 02 for one function reading stone width over a second length in the same picture (band, bezel, neighbour);
   over 3 % off = open line. analysis/judge_card/seat_small.py shows the rim reading (needs 03's bench.stones_rim).
7. New 10-case set: from training_originals.zip only, sharp studio renders at 3000 px as the customer photo, faults
   planted in the mesh (one claw of many, one stone gone, gem and seat 5 % small, relief 30 % shallow, a line gone,
   a gap closed, one leaf turned 8 degrees), 4 true. First mend the sheet so every view fills its field with at
   least 1000 px on the piece (engine/bench/look.py, with its owner). Look at each fault enlarged before sending.
   Make with analysis/judge_card/fine2.py (`OUT --key KEY.json --seed N`; key outside git, to the lead by message).
8. analysis/audit_2026-12-23/findings/10_read_judge_render.yaml: set RJ-04 and RJ-13 statuses.

## Decisions and numbers
- Edge width (dark to light, sharpest third of edges), 36 photos, classical mask: 1.2-2.6 px as taken; Gaussian blur
  σ 2 px reads 3.8. In mm: Met 15.95.33 0.057 and 0.092, CB14 0.068, met451447 0.102. So it cannot part them, and
  by the lead's rule it only warns. 2x enlargement reads about 30 % sharper in mm: count resolved px.
- Rim reading against our own renders (best case): 3 % small caught from about 30 px stones on; table in
  fine_results.md. No real photo tried.
- Lead: a fixed px/mm is the wrong measure; photo quality is the only reason to decline a photo, and refusing a good
  one is a fault. Customer words: "take it again, closer, in daylight without flash".
- Set keys: the fine set's is published (set retired). fine_cases and fine2_cases keys are never in git; make a new
  set rather than looking for an old key. The fine2 set was rejected by the lead before any reader (flat soft
  photos, thumbnail side views, too easy).

## Traps
- `seats.CUTS` lives in one process: run gem_fit where the piece was built; pickles built earlier carry no record.
- test_jeweller under `timeout 2400` is killed. Run heavy builds one at a time (rg158 takes about 7 minutes).
- `ruff ... | tail && git commit` commits failing lint: the pipe hides ruff's exit code.
- Wikimedia is refused by the proxy; images.metmuseum.org and collectionapi.metmuseum.org work.

## Lost with this machine
All in my scratchpad, none needed to merge:
- Built pieces and the build / gem_fit scripts: load agent/pieces/<id>/build.py, call build(photo), then step 3.
- Piece photos: `tools/proof_run.fetch_file` on the photo rows of analysis/proof_plan/sets/known.yaml.
- Met photos: the Met collection API, objects 446732 (15.95.33), 547771, 324171, 450957, 451447, and accession
  1989.281.98; images from images.metmuseum.org.
- The edge-width script: it is now `photo_gate.edge_width`.
- The key of the rejected fine2 round: remade by fine2.py with a new seed.
