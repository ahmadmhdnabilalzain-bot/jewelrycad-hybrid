# fix-26 (inlays and the gate of the pictures), wrapped 2026-12-23 ~20:30 UTC

## Branch and hashes
`claude/fix-26-pictures`. No WIP. No pull request.
- **6c08abd3, last finished (safe to merge):** first tip (543759db) + 10's 305e0401 + this session's work.
- 68be5ed: the lead reports it taken for the third tip. It has no merge of the first tip or of 305e0401.
- In it: customer pictures show enamel and colour inlays (RJ-02); the gate refuses black, grey or pink stones (RJ-08);
  three Blender checks run in CI (RJ-10); render/setup.sh runs twice (RJ-11); every view with and without stones, hero
  4000 px, others 3000 px, 16 samples (RJ-01); graded front card; files checked and time-stamped before pictures.

## Tests
- On 1556fd71 (parent of 6c08abd3), green: engine/test_render, test_render_check, test_render_schedule, test_render_step,
  test_render_library, test_render_gems, test_render_inlays, test_render_judge.
- On the tree committed as 6c08abd3, green: test_contract, test_handed_over, test_job_cost, test_job, test_job_inlays,
  test_retry, test_jeweller (41), test_jeweller_play, tools/test_sign_record, tools/test_gate_rules.
- bench/test_judging and bench/test_judge_cases: green on the merge before 1556fd71 was committed.
- Not run: CI, the rest of the suite, web. f58dbb43 (second tip) is NOT merged into this branch.

## Done
16 pictures of a 240-stone pave ring: 20.4 min (load 22 s, rays 862, denoise 109, outside Cycles 230). 8 pictures of a
plain band: 8.5 min (6 / 353 / 64 / 89). 4 cores, idle, no GPU. Highest single picture 114 s (pave hero); a 3.1M-face
lattice: 85-322 s a picture while sharing cores, 8 pictures 26 min.

## Wrong or weak
- **A flat polished face square to the camera renders dark olive-brown in the customer light** (lead, 19:55 UTC). The
  graded front card only helps a face that mirrors its range; it did not mend this.
- The gate does not catch it: no check for a large flat metal area far darker than the metal.
- 16 against 32 samples, blind, 14 pairs at 1:1: stones 0 of 6 told apart; 1 of 8 dark crops picked rightly, low
  confidence (a one-pixel bright rim). The lead decided: it does not count, 16 samples stays.
- The 4000 px hero was not compared 16 against 32. First sample was not timed apart.
- Among many stones of one kind a single grey or wrong-coloured one still passes the gate.

## Pending, in order
1. **Dark flat faces.** `render/library.py`, `STUDIOS["tent"]["env"]` (the product photographer's answer: a large bright
   card with a small hole behind the camera). For all views, no per-piece switch. Base f58dbb43 or later.
   Look at the failing pictures: `git show 3f2428f3:analysis/lettering_2026-12-23/worn_1_straight.png` (against
   `worn_1_angled.png`), and rg230's flat band sides on the sheet of 13dc7721.
   First add the gate check, red on today's picture: `engine/render_judge.py` (MATRIX_LIMITS / `matrix_check`), a large
   flat metal area far darker than the metal's colour = no pass; test in `engine/test_render_check.py`.
   Done when: the check is red before and green after; flat faces read gold within the range of the angled view; dark
   accents still show the form; stones not washed out; before and after of those two, one curved ring, one with stones.
2. Run `engine/test_render*.py` again after merging the second tip.

## Decisions and numbers
- Load once for all shots was not built: loading is about 2 % of the time (measured above).
- rg154's front view failed before because of the light, not the piece (same mesh): its flat face mirrored the even
  front fill card. The fix is the entry `("grade", 30.0, 2.0, 30.0, 8.0, 12.0, 0.6)` in `render/library.py`
  `STUDIOS["tent"]["env"]`; the check is `metal_contrast` (limit 0.12, `render_judge.MATRIX_LIMITS`): 0.11 -> 0.24.
- A merge must watch three points: the first three under Traps.
- Pictures may start after the standard passes (agreed with session 30), large pieces only after the light sign-off.
  Picture memory peaks measured: 5.2 GB (311k faces, 240 stones), 6.7 GB (3.1M faces).

## Traps
- A conflict hunk in `jeweller/loop.py` held an import `Limits` needs; taking one side broke three test files.
- `judging.record` needs `finish` (from 305e0401), so `tools/sign_record.py card` now requires `--finish`.
- An unreadable judge answer is asked for twice (`model_answer.ask`): both calls are booked, then `NoAnswer` is raised.
- Blender drops `render_stats` handlers on factory reset unless they are `persistent`.
- Timings taken while tests run read far too high.

## Lost with this machine
Scratch scripts only (timing wrapper, synthetic pave ring and lattice, A/B crops, blind-pair maker). Nothing in the
repository depends on them. The real pieces rebuild from `agent/pieces/<id>/build.py` with a blank photo of its PHOTO_PX.
