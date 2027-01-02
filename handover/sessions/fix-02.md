# fix-02: bench.start per jewelry kind and the ring camera (audit session 02)

## Branch and hashes

Branch `claude/bench-start-kinds`, no PR. Audit findings BF-01..BF-08 are on `claude/audit-02-bench-form`.

- **Finished, safe to merge:** the commit that adds this text (the one below the `WIP:` tip). Code is that
  of 54d1ce0c: the second tip f58dbb43 merged with the draft branch (ring camera scale c4284aa3, second
  length 8e281b52/1f3b0d48/8ae8ee6d, ring heads 160a0713, bezel e26e0fe6, builder decides width and
  thickness 405a5d36). After it, text only: readings, agent page, this note.
- **WIP, not to merge:** the branch tip, subject `WIP:`. `engine/bench/camera.py` only: `_polish` also
  weighs the clicks. No effect on the 20 jitter cases.

## Tests

From the repo root: `PYTHONPATH=engine timeout 590 uv run --no-sync python engine/<file>`

| test | on 54d1ce0c |
|---|---|
| bench/test_pair.py, test_bench_brief.py, bench/test_ring_curves.py, bench/test_start.py | green |
| bench/test_camera.py (about 400 s), test_bench.py, bench/test_live.py (needs Blender) | not run (green at 405a5d36 + 6116f128) |
| cad/test_earrings.py | not run (red 1 of 2 on 405a5d36 and before) |
| anything on the WIP tip | not run |

## Done

- Ring camera scale and comfort fit; a second known length; ring `shape: head` and `setting: bezel`.
- Width and thickness are the builder's decision inside a printed range (`BAND_ERROR`, engine/bench/start.py).
- Agent page `agent/skills/start.md`: what one view gives at each viewing angle.
- Blind readings of the five pictures of be8765fe: `analysis/blind_readings_02/be8765fe.md` (d23ddce2),
  method frozen at 405a5d36, one picture and one stated inner diameter each. They were read and committed
  before the wrap-up order arrived.

## Wrong or weak

- `camera.fit_ring` flips on sub-pixel changes: a fit with `inner_px`/`outer_px` uses only `_search`
  (Nelder-Mead), which stops short; `_polish` ran only without clicks.
- Band thickness is weak from one view (58 deg: -21/+23 %; past 64 deg not to be trusted).
- The angle limits come from drawn rings, not from photos.
- Readings: p1's claw count (3 or 4) is not certain; p2's swell is +-20 % at best; head form and height
  were not read. The draft of each was not rerun with `thickness_mm` set to the decided value.
- The readings file holds estimated sizes of five pictured designs in a public repo. Lead: drop it if
  that counts as dimensions of single designs.

## Pending, in order

1. Jitter mend, `engine/bench/camera.py`, `_polish` / `fit_ring`. Next step: print `f`, `got` and the head
   angle around the polish for jitter seeds 11, 18 (1.14, 1.15 deg) and 2, 12 (0.47, 0.49). If the polish
   cannot help, start the fine `_search` from all four coarse results. Where two answers fit equally well
   and differ by over 0.5 deg, report "not readable from this photo". Done when: a new
   `engine/bench/test_camera_jitter.py` (20 jitters, spread 0.5 deg at most) fails on the old code and
   passes, all of test_camera.py is green with no limit changed, and
   `test_hole_not_cut_out` is green with d6ab7668 (claude/master-b-sculpting-surface) applied.
2. Say whether the real photo fits of rg154, rg193, rg230 (agent/pieces) move. Done when: fit before and
   after, per piece.
3. Compare the five readings. By whom: the lead or session 24, who hold the truth; session 02 never saw it.
   How (proposal): per ring and value, is the truth inside the stated range, and the reading's error in per
   cent; stones against the stated +-8 %.
4. Full test_camera.py, test_bench.py, bench/test_live.py on the merged tip.

## Decisions and numbers

- Jitter case: `test_camera.shot(54, 2.0)`, the clicked fit of `test_hole_not_cut_out`, camera centre
  `cx, cy` moved by `np.random.default_rng(100 + i).uniform(-.5, .5, 2)`, i = 0..19, mask redrawn and
  holes filled. Old code: head error 0.47 to 1.15 deg (spread 0.68), axis 0.05 to 0.17 deg, scale -0.71
  to -0.37 %.
- At d6ab7668 `test_hole_not_cut_out` reads head_deg 2.8, limit 2.5 (that session's report, not rerun).
- Why the polish is rejected: not looked at. Assumption: `soft_l1`, `f_scale=.3` flattens the large click
  residuals.
- Weight class of the readings: standard, because there is no order field for it yet (assumption).

## Traps

- One clicked fit takes minutes when several run at once; 20 jitters on 4 cores took about 20 minutes.
  Capture `_polish`'s arguments once and try changes on them.
- The foreground limit is 600 s: run long jobs in the background.
- Do not write two test runs into the same output file.

## Lost with this machine

Only scratch scripts: the jitter runner (rebuild from "Decisions and numbers"), the captured `_polish`
states (rerun) and the marks of the five pictures (mark again; the drafts need the frozen 405a5d36).
