# reds: the five known red test files

## State
- Cause 1, categories: `0c91125`. Anklet is `bracelet.anklet`; cufflinks and tie bar are bench kinds, which the older
  path refuses with "bench path". A test compares every vocabulary word with its builder (`engine/test_pieces.py`).
- Cause 2, faceting: `35748bd`. `coarse_faceting` leaves out a crease whose two faces lie on one declared stone's surface.
- Cause 3, crevices: the filler no longer stays 0.6 cells under its own closed form (`SINK_CELLS` removed). All five
  red files and the 46 other files that reach the three changes passed; rerun of the red five after the merge: green.

## Crevices: what the pictures and numbers showed
- A real pave (dome, honeycomb, snout, grains, rows) had NO crevice under 0.13 mm. A wall stood 0.06 mm off an outer
  bead of a real pave made one: a thin wedge along the wall's foot, beside the bead. It closed in one round and nothing
  else moved.
- Two posts: the reading was right and the test was right. The first filling stopped short at its ends and left walls
  0.119 mm apart; the second, wider ball then ran past the test's window at the foot.
- 27 cases (9 gaps, 3 rotations), old -> new: all closed, nothing left, both. Second round 5 -> 2. Past the window of
  the test (x 0.1) 7 -> 5 cases.

## Not done / open
- The window is met for the test's geometry, not for every gap and rotation (5 of 27 reach x 0.102 to 0.125).
- Exact wall coverage at the filler's tip is under the grid's resolution (0.017 mm): widths there scatter 0.11 to 0.14
  whatever the setting, so what proves a filling is the printer reading (`too_fine`), not geometry.
- The new filler is about 12 % more volume (the closed form itself); no metal is lost.
- web/: no cufflinks or tie bar in its list; routing them to the agent needs `PIECE_TYPES` and `AGENT_KINDS` (not touched).
- `bench/start.py` `ASSUMED_MM` lacks cufflinks and tie_bar (merge-a's file).
- The sentence added to the reader's rubric was not tried on a live reader.
- A detail judgment from an STL alone has no stones, so a flat seat notch still reads as coarse there.
- `finish.py` and `lighten.py` measure without stones (before/after comparison only).

## Traps
- Do not put `engine/cad` on `sys.path`: numba then takes `cad/coverage.py` for `coverage`.
- `too_fine` samples the skin: a short sliver right under the limit is found on one mesh and missed on the next.

## Next
- If a filled crevice comes back as `left` on a real piece, look at `ROUND_MM` (0.02): the margin over the limit at a
  meniscus tip is only a few thousandths of a millimetre.
