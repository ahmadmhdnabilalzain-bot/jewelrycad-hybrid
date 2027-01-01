# piece-8: ring008 (done), scrollband, rehearsal_r3
Times UTC, 31 Dec 2026, 4 cores. r6 and r7 left: their photos are lost.
## (a) Where tools, checks or the pool stopped me or were wrong
1. MENDED. `bench/break_through.py::read` took every pure black pixel for an opening, because some cut-outs (rg230) paint theirs
   black. On ring008 and scrollband the black is a mirror reflection on closed metal, and the sign-off asked for two holes in
   ring008's rails. Now the first ring of pixels round a patch tells: 36 painted openings of the 33 known photos 0.75 to 0.95
   bright, 8 reflections 0.00 to 0.14, limit 0.45. A large patch taken for a reflection is named in a note, never silent.
   Test: `test_painted_black_is_an_opening_and_a_black_reflection_is_metal_and_is_said`. LEAD: please look at this one, it is shared.
2. `camera.fit_ring` on ring008: rails 4 px off (outline 0.75). Did: own camera from rims and prong tops (0.86; the rest is the wider band).
3. `bench/wires.solid` (distance grid) leaves ragged rail edges at 0.04 mm. Did: the rails are swept exactly; 1.7 s in place of 30 s.
4. `CLAUDE.md` is named in the order and is not in the repository.
## (b) Pieces
| Piece | Standard | Light | State |
|---|---|---|---|
| ring008 | 2.007 g | 1.955 g (-0.05 g, 2.6 %) | both signed; not judged |
