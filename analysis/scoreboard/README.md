# Scoreboard v1: where the full-CAD engine stands against the launch gate

Phase 0, step 0.3 (ledger #66, rule R1: one scoreboard decides). The founder approves Phase 1's order from these
numbers (R6). Everything below the "generated" marker is written by one command from the run folders:

    uv run python tools/scoreboard.py --run sb2 --sheets --measure

## What was run

- **Part A, all 49 designs** of `analysis/benchmark/benchmark.yaml`, each through the customer job as the launch gate
  runs it (`tools/launch_gate.py run` → photo gate → `retry.guarded_job`, cached sketches only: **0 Tripo calls,
  0 Replicate calls**, the recorded readings), on the **full-CAD path only**:
  `tools/launch_gate_local.py run --no-render --cad-judge none`.
  - The default job is `run_job(cad=True, cad_only=True)`: the Tripo mesh is only the sketch, every element is built
    by its CAD builder, and a CAD failure (a `PlanGap`, a CAD step error, a piece type with no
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
  - Time per design: the launch gate's own limit (`tools/gate_rules.py`): no new attempt after 50 minutes, a hard kill
    just after 60. A design that runs out of time ends `escalated` or `over_time`: both are failures.
- **Resumable.** A bundle (`analysis/launch_gate/local/<run>/`) is rewritten after every design; `run ... --resume`
  skips the designs that it already holds and refuses a different engine. Bundles of one run may be made in several
  sessions (`--shard i/n`, or `--only` with `--bundle`). The unfinished bundle of run `sb2` was made before results
  carried the identity of their run, so the scoreboard refuses it: run it again under a new name.
- **Which result counts.** The gate's rules: the worst result of a design, one engine for all bundles, and a
  designer-file measurement only of exactly the STL that this run built (its sha256).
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
