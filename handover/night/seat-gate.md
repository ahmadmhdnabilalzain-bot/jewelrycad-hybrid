# seat-gate: a seat without a stone is noticed in the pictures

Branch `claude/night-seat-gate`: from `claude/night-piece-2` 79371733, with the project branch f3ea5cc,
`claude/night-freeform` 184d83e0 and piece-2's `scallop.py` (a3a86a94) merged.

## State
- One mechanism. `seat_stones.fill` reads the mesh by shape **and** asks the seat record (`bench.gem_fit.bare_seats`,
  also the sign-off's). freeform's record-only reading is gone: it ignored a seat that no record names.
- Every library cutter records its seat now (added: cast in place, tension, channel head, domed cabochon, flush).
- The pictures also refuse a recorded seat the sign-off's rule passes over (claws in open air, beads over a pave
  seat): new, looser `gem_fit._seat_left`. The sign-off itself is unchanged.
- A stone in no recorded seat on a mesh that records others is refused and named ("record is only partial").
- A stone count outside the sign-off's tolerance of the photo's is refused (`photo_stones`; `handed_over` passes it).
- `handed_over.py` keeps `seats=[]` on purpose (a search on the STL finds false seats; it draws only signed pieces).
- Each stone left out in turn is refused: rg154 and rg173 in both weights, and every case of the two tests below.

## For the lead to know
- Lead's decision: a count inside the tolerance is not refused; the sheet, the sign-off notes the judges read and
  `render_report.json` say "N stones built, M read off the photo" (`test_stone_count_line`). Still refused: an empty
  seat, a missing centre stone or element named by the reading, a count outside the tolerance.
- A mesh that mixes recorded seats with hand-made claws is refused as partial.
- rg154's `build.py` is piece-2's: the project branch's one-thread hull fix (1d0fcbf) for it is not here.
- freeform's test "a pit no record names is no seat" now expects the opposite.

## Three false refusals, mended (`test_seat_false_reads`)
- Flush holes seen from behind and the floor of a tube: the search no longer reports a "seat" where nothing is cut (all
  round it lies on one plane). Only on pieces with a seat record; a file from outside is read as before.
- The end of a channel: a read beside a seated stone with no room for a stone is let go.
- Each true piece reads no empty seat; each with a bare seat no record names is still refused; `planted` unchanged.
- No stone is set from behind in these cases: the flush reads were the far mouths of the light holes.
- Limit, as before: an unrecorded seat far wider than every stone is taken as an opening.

## Not done
- Three true pieces are refused by the search by shape, the same on the untouched base: a collet on a flat block
  (1 seat), a channel's room past its last stone (1), three flush stones seen from behind (4). Held in
  `test_seat_record_library.py` (`FALSE_SEATS`).
- A mesh reloaded from a file has no record: designer files and uploads keep the old limits of the search.
- The other stored pieces were not rebuilt: their photos are not in git.

## Tests
`test_seat_record.py`, `test_seat_record_library.py`, `test_seat_record_pieces.py`, `test_seat_stones.py`.
