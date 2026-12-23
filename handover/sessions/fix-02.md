# fix-02: bench.start per jewelry kind, ring camera (session 02)

Branch `claude/bench-start-kinds`, no PR. Audit findings (BF-..) are on `claude/audit-02-bench-form`.
State: stopped on the lead's order; the jitter mend is NOT finished.

## Finished hash: 54d1ce0c (second tip f58dbb43 merged)

The tip commit of the branch is "WIP, not for merging": leave it out. The commits between 54d1ce0c and
it are text only (readings, agent page, this note).

Tests from the repo root: `PYTHONPATH=engine timeout 590 uv run --no-sync python engine/<file>`

- Green on 54d1ce0c: bench/test_pair.py, test_bench_brief.py, bench/test_ring_curves.py, bench/test_start.py.
- Not run on 54d1ce0c (green at 405a5d36 with 6116f128): bench/test_camera.py (about 400 s), test_bench.py,
  bench/test_live.py (needs Blender).
- Red, also on 405a5d36, not rerun on 54d1ce0c: cad/test_earrings.py, 1 of 2.

## Blind readings

`analysis/blind_readings_02/be8765fe.md` (commit d23ddce2): the five pictures of be8765fe, one picture and
one stated inner diameter each. Method: `bench.start` frozen at 405a5d36; the builder decides width and
thickness inside the range for the viewing angle (`BAND_ERROR` in `engine/bench/start.py`).

## The jitter in `camera.fit_ring` (`engine/bench/camera.py`)

A fit with clicks (`inner_px`, `outer_px`) uses only `_search` (Nelder-Mead), which stops short of the
best fit; `_polish` runs only without clicks. So a sub-pixel change of the outline moves the answer.
Case: `test_camera.shot(54, 2.0)`, the clicked fit of `test_hole_not_cut_out`, the camera centre moved by
uniform(-0.5, 0.5) px, seeds 100 to 119.

- Old code: head angle error 0.47 to 1.15 deg, spread 0.68 (wanted: 0.5 at most). Axis error 0.05 to
  0.17 deg, scale -0.71 to -0.37 %. So the wanted test would fail on the old code.
- At d6ab7668 (claude/master-b-sculpting-surface) `test_hole_not_cut_out` reads head_deg 2.8, limit 2.5
  (reported by that session, not rerun here).
- WIP: `_polish` also weighs the clicks, and clicked fits are polished. All 20 numbers came out identical
  to the old ones, so the polish was rejected every time (`got < f + .001`) and the change does nothing.
  Cause not looked at. Untested guess: `soft_l1` with `f_scale=.3` flattens the heavy click residuals.
  test_camera.py not run on it.

## Next steps

1. `_polish`: print `f`, `got` and the head angle for seeds 11, 18 (1.14, 1.15 deg) and 2, 12 (0.47,
   0.49). Capture `_polish`'s arguments once: one search takes minutes.
2. If it cannot be made to help: start the fine `_search` from all four coarse results in `fit_ring`, not
   only the best of each flip.
3. Where two answers fit equally well but differ by over 0.5 deg, say "not readable from this photo".
4. New test `engine/bench/test_camera_jitter.py` (20 jitters, spread 0.5 deg at most); limit of
   `test_hole_not_cut_out` unchanged. Then all of test_camera.py.
5. Not checked: whether the real photo fits of rg154, rg193, rg230 move.
