# fix-30: state at the lead's hard stop (2026-12-23)

Branch `claude/fix-30-examples-and-gates`. No pull request.

## Finished and green
`b6ee6c88` (#114 point 1): the agent's job has no total time; every call has its own limit.
Green: test_jeweller 45/45 (in three parts), test_jeweller_play 6/6, test_contract.
`0b0913af` fixes a play-harness break of mine from `17cc038d`.

## The WIP commit on top: #114 point 2, not for merging
Total time removed from: tools/gate_rules.py (LIMIT/NEW_ATTEMPT/KILL_SECONDS, `over_time`), engine/deadline.py,
retry.py, contract.py, handed_over.py, estimate.py, tools launch gates, bench_exam, proof_run, proof_score,
proof_jobs, head_to_head. New per-picture guard: render.PICTURE_SECONDS = 30 min (engine/render.py run_scene).

Green: test_deadline, test_job_flow, test_contract, test_retry, test_job_cost, test_handed_over,
test_render_library (its new hang test; Blender lines seen ok), tools: test_gate_rules, test_launch_gate_local,
test_proof_run, test_proof_score, test_proof_jobs.
Not finished (stopped by the hard stop, no assertion failure seen):
- tools/test_head_to_head.py, last line `{"faces": 80, "stones": 0, "photo_stones": 0}`
- tools/test_launch_gate_c.py, last line a `[scene]` render time (real renders, over 1 h on 4 shared cores)
Not run after this change: test_jeweller, test_jeweller_play, test_jeweller_handover, tools/test_launch_gate.py,
tools/test_bench_exam.py, tools/test_scoreboard.py, web tests.

## The hour-cut test
`test_a_hand_over_that_runs_past_the_hour_is_cut_there` (engine/test_handed_over.py) is deleted in the WIP: the
rule it tested is gone (#114). In its place: per-call limits (test_jeweller: a hung answer, a hung rebuild).

## What is wrong or open
- .github/workflows/engine.yml still has `timeout-minutes` 250/210 and no continuation: a long job is now cut by
  GitHub with nothing to take it up. **Do not merge point 2 without point 4 of #114 (the second run).**
- No guard for a hang outside a step, a sandbox program, a model call or Blender: handed_over.render no longer runs
  in a watched child, retry.pictures passes `float('inf')`, and the launch-gate tools have no total kill.
- A hung picture is tried twice (run_shots ATTEMPTS) and named, but raises no urgent alert yet.
- deadline.UPLOAD_SECONDS is now used by nothing.
- Pre-existing red, not mine, not rechecked: engine/bench/test_quick_check.py:98 (session 04).

## Next steps
1. Finish the two unfinished tools tests and the not-run ones; squash or follow the WIP with a real commit.
2. No progress: 3 hand-overs in a row with no fault fewer -> urgent alert, the agent told what did not improve
   (engine/jeweller/loop.py, handover.py, web/lib/alerts.ts KINDS).
3. 6-hour machine limit: engine.yml to 360, ask "does it still fit" before a step, status "continue", second run
   (contract.py, web/lib/engine.ts, web/ENV.md, web/ENGINE_CONTRACT.md; drop ENGINE_MAX_SECONDS). Test: a cut
   mid-job buys nothing twice and the minutes add up.
4. Minutes by kind and which are sold as one setting, "founder decides with the price" (#111):
   engine/job_cost.py, estimate.py.
5. launch-gate.yml and regression.yml job timeouts.
