# merge-a: three merges, the camera mend, the pulled-straight ruler

Branch `claude/night-merge-a`.

## In the lead branch
- Merge 1 `bench-start-kinds`, merge 2 `fix-24-general-body`, the camera mend, merge 3 `gaps-c` (628d0b28).
- Camera: `engine/bench/test_camera_jitter.py` was red before the mend (head angle spread 0.68 deg, limit 0.5),
  green after (0.33 over 12 shifts, head 1.03 to 1.36 deg).
- Merge 3 on 6d44bd07: 33 of 34 test files green. Red: `test_handed_over` (camera not proven, outline 1.3 %);
  the lead has it as known and is curing it.

## The ruler (8296ab05)
- `checklist.worn_length` = pulled straight with the clasp, plus play; the sheet says both.
- Ground truth: glbr0031 from `claude/night-piece-4`. With its 30 joints stated on `Piece.joints` (clasp joint on
  the clasp's chord) the ruler reads 180.90 mm; the builder says 180.9, its solids pulled apart 180.76; play per
  joint 0.321 mm, the builder's 0.32. Stated in a scratch script only: the builder itself declares no joints.
- Without joints the piece is refused, not passed: `castable False`, failing
  `size: not measured: no closed loop to measure the length on` (run on the glbr0031 build in this branch).

## Not done
- piece-4's glbr0031 builder should state `Piece.joints`; its file, not changed here.
- Straight runs of tennis, line and station still read "not measured" (they are refused). `Piece.joints` does not
  serve them: it wants a closed loop. `straight_length` pulls cast part against cast part, and these are held by
  bought pins, so it needs the play measured along `Piece.links`, pins included. Test first.
- A bracelet ordered without `length_mm` gets no length line at all (as before; not changed).
- `test_jeweller` was not run on the ruler commit: the lead runs it on GitHub.
- A near-lens photo still passes silently; `ASSUMED_MM` has no cufflinks or tie_bar.

## Traps
- A test worktree needs `cp -al` copies of `.venv` and `render/.venv`; symlinks break the sandbox.
- A line added to `agent/brief_map.yaml` can push a page out of a brief (`test_bench_brief`).
- `test_jeweller` takes over an hour here; `test_camera_jitter` about 12 minutes.
