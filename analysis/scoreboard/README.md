# Scoreboard v1: where the full-CAD engine stands against the launch gate

Phase 0, step 0.3 (ledger #66, rule R1: one scoreboard decides). The founder approves Phase 1's order from these
numbers (R6). Everything below the "generated" marker is written by one command from the run folders:

    uv run python tools/scoreboard.py --run sb2 --sheets --measure

## What was run

- **Part A, all 49 designs** of `analysis/benchmark/benchmark.yaml`, each through the customer job as the launch gate
  runs it (`tools/launch_gate.py run` → photo gate → `retry.guarded_job`, cached sketches only: **0 Tripo calls,
  0 Replicate calls**, the recorded readings), on the **full-CAD path only**:
  `tools/launch_gate_local.py run --cad --cad-only --no-render --cad-judge none --max-seconds 2700 --kill-after 3600`.
  - `--cad`: `run_job(cad=True)`: the Tripo mesh is only the sketch; every element is built by its CAD builder.
  - `--cad-only` (new, `run_job(cad_only=True)`): a CAD failure (a `PlanGap`, a CAD step error, a piece type with no
    CAD path) fails the attempt instead of falling back to the mesh path. CAD-only delivery (#59, #66): a mesh-path
    delivery would not count, and it would hide the missing builder.
  - `--no-render` (new, `guarded_job(final_render=False)`): no catalogue render. GPU renders come after step 0.2, so
    an attempt that passes every other check ends **`pending_gpu`**: the render check and the design match are
    recorded as pending, never as passed, and the design is not counted as delivered.
  - `--cad-judge none`: no photo-vs-CAD compare loop inside the job. In the job, an unanswered compare sheet is a
    `stub`, which verify counts as a `job` failure, so every CAD build would fail for want of a judge. The sheets
    are made afterwards (`tools/scoreboard.py --sheets`) from each design's best CAD attempt and listed as **judge
    pending** for the independent judging path (R2, agent 22; the coordinator runs it). No agent judged any build.
  - The retry ladder stays gate-faithful, except that a rung which leaves the CAD inputs unchanged (it moves only
    mesh-path knobs: regions, holder, walls, cut_seats, the render) is recorded **"skipped: identical CAD inputs"**
    instead of building the identical ring again (`retry.cad_inputs_key`). Rungs that change a CAD input (an
    alternative recipe, a new sketch) still run.
  - `verify.stone_seats` on a full-CAD ring reads the CAD quality gate's grading of every placed stone (seated,
    cradled, retained, no clash, as many as the intent holds). Before this fix, the check could only read the
    mesh path's `seats` step, so every CAD ring with stones failed "could not verify" (found in this step's timing
    runs; fixed first, on the coordinator's decision, so that the scoreboard measures capability rather than that bug).
  - Time budget per design: no new attempt after 45 min (`--max-seconds 2700`), hard kill at 60 min (`crashed`). A
    design that runs out of time ends `escalated` (its failing checks are those of its closest attempt) or
    `crashed`: both are failures.
- **Resumable.** Each lane's bundle (`analysis/launch_gate/local/sb2/lane-<n>.json`) is rewritten after every
  design. After a pause, `tools/scoreboard_lanes/sb2_lane.sh 1 "H2 H4 H6 CB01 CB03 CB05 CB07 CB09
  CB12 CB14 CB17 CB19 CB21 CB23 fivestone rg154 rg173 rg230 scrollband mermaid neck10010 N1 N3 N5 N7"` and
  `... sb2_lane.sh 2 "H1 H3 H5 H7 CB02 CB04 CB08 CB10 CB11 CB13 CB16 CB18 CB20 CB22 ring008 rg112 rg168 rg193 pavedome
  glbr0031 N2 N4 N6 N8"` (one each, `nohup setsid`) run `launch_gate_local.py run ... --resume`, which skips
  the designs that the bundle already holds (it refuses a different engine) and re-fetches the cached inputs if
  the container is new.
- **Part C / designer-file comparison**: agent 15's `analysis/designer_vs_ours/scripts/measure.py` (the same calls on
  both sides) on every runnable training pair (13; all are part A designs): the designer STL from
  `training_originals.zip`, and our best full-CAD attempt's exported STL. The blind holdouts' designer files
  (`holdout_targets`) were never fetched or opened.
- **Hybrid engine, once, for comparison (D2)**: launch-gate run 5's per-design results (workflow run 39500670191,
  engine `8c96046`, 20–21 Oct; `result-39500670191-<id>.json` on the release `launch-gate`), not re-run. The
  `launch_gate.json` dated 22 Oct on that release is a lost run (49/49 `crashed`, "no result: the design job
  died"), so it is not used. Inputs changed since run 5 (`analysis/launch_gate/sources.yaml` then vs now): pavedome
  (new one-copy mesh `pavedome_1c.glb` + photo), mermaid (recorded judgment added); CB12, CB19, CB20 and N1–N8 had no
  cached input at run 5 (not runnable then). Their hybrid numbers are therefore stale or missing (see the table).

<!-- scoreboard:begin (tools/scoreboard.py writes this section) -->
<!-- scoreboard:end -->
