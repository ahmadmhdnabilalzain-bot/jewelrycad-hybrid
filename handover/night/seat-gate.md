# seat-gate: a seat without a stone is noticed in the pictures

Branch `claude/night-seat-gate` (from `claude/night-piece-2` 79371733, with the project branch merged).

## State
- `seat_stones.fill` asks the metal's record of cut seats first (`bench.gem_fit.bare_seats`, the sign-off's own
  spare-seat rule, now one function). The reading of the mesh stays for seats nobody recorded. No limit changed.
- Every single stone left out in turn is refused: rg154 and rg173 in both weights (44 of 44; before the mend 14 went
  unnoticed, both centre stones among them) and 16 library cases. No false alarm with all stones in.
- `channel.along`, `halo.scalloped`, `woven.claws` and `bench.pave` dropped the record; they keep it now.
- Mended: a true `bench.pave` dome was refused (14 open far ends of light holes read as seats behind 19 stones). A read
  "seat" is let go only on a recorded piece, facing away from a stone in its recorded seat, narrower than it, on its
  axis, with no metal between. Planted traps in `test_seat_record.py`.
- Tests: `engine/test_seat_record.py` (398 s), `engine/test_seat_record_pieces.py` (246 s). With `test_seat_stones` green,
  and 49 of 50 other test files that reach the changed files. The one red, `bench/test_check_cache.py` (a stale STL of the
  other karat in the folder), fails the same way without this change. `test_jeweller*.py` not run except `_handover`.

## Not done
- `engine/handed_over.py:137` draws the customer pictures with `render_job(seats=[])` from the reloaded STL: no reading
  and no record, so the picture check refuses nothing there. Only the sign-off's spare-seat rule guards that path.
- A mesh reloaded from a file has no record: designer files and uploads are read as before, with the old blind spots
  and the 0.8 limit of `_falls_through`.
- `flush.set` records nothing, and a true flush plate is refused (3 stones, the backs of its 3 light holes read empty).
  It was so before. Its cut is its own shape: it needs a seat kind of its own in the record.
- The other stored pieces were not rebuilt: their photos are not in git. They signed under the same spare-seat rule.
