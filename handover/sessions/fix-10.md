# fix-10: read, judge, render (branch claude/audit-10-read-judge-render)

**Finished, green:** 1bf67f73 (photo check by part; warns only, not wired). Before it 8f4ff32f (the job closes its
remarks) and 91606f1e (a piece is held while any remark is open).

**WIP, not for merging:** b9cc6092, the merge of fix-28 23814dd1. Green on the merged tree: engine/test_jeweller.py (45 of 45,
run in two parts), test_jeweller_handover, test_jeweller_play, test_job (line 412 passes), test_contract,
test_bench_finished, bench/test_judging, test_photo_gate, tools/test_sign_record, test_proof_score, test_bench_exam.

**Not finished:** after those runs, one word in engine/jeweller/handbook.py (`changes` -> `remarks`) and one duplicate
import removed in engine/jeweller/handover.py (`_same_place`). The rerun of the two close tests gave no result.
**Not run:** engine/test_render.py (Blender), any live model.

**Reds:** none known. Ruff keeps I001, F401, ISC004, UP017, DTZ011, B008 lines in handover.py, workshop.py,
sign_record.py and others; no test fails on them.

**What is wrong or open**
- engine/bench/gem_fit.py (03's, at 5f8340af): a true rg173 gets 7 false faults "sits 0.16 mm above". `_recorded`
  holds every pave stone to bench.pave's depth, also on a seats.seat_only seat. Sent to 03.
- A remark back four times ends the job `not_finished`; engine/contract.py sends `cannot_be_made`, the app raises
  the urgent alert and the customer reads "being finalized". The job folder is in the saved work, but a new attempt
  does not start from it by itself. The alert's words say "cannot make a design". The lead asked that 30 be told: not done.
- The closing judge offers no ACCEPT in a job: nothing there measures the written files against the photo.
- Photo check (engine/photo_gate.py `unseen_parts`): not called; the reading gives no part size in mm and no
  "read / not readable here" per part, which the lead wants. CB10's photo is unclear to my eye: nobody should judge a
  build against it. The other 14 of the 15 asked about are clear.

**Next steps**
1. `PYTHONPATH=engine uv run --no-sync python engine/test_jeweller.py` (over 40 CPU-minutes) and test_render; then
   commit over the WIP.
2. engine/bench/reading.py: each part "read" or "not readable here"; a not readable part asks for another photo.
3. Ask 02 for the width-over-second-length reading (stone and seat both small; over 3 % off = open line).
4. A new 10-case judge set and a sheet with at least 1000 px on the piece in every view (engine/bench/judging.py or
   look.py, with their owner).
5. analysis findings file of this slice: set the statuses of RJ-04 and RJ-13.
