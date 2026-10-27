# Launch gate (ledger #50, issue #57)

**Founder rule (ledger #50):** no launch until the app can design ANY design, however complex. The only allowed
reason to decline a photo is its quality (`engine/photo_gate.py`). Launch is decided by **this gate**, not the
calendar.

## 1. The rule

The app may launch only when **all three** parts pass, on the same engine commit (part C, ledger #54, is in §5):

| Part | Set | Pass condition |
|---|---|---|
| **A. Stratified hard benchmark** | `analysis/benchmark/benchmark.yaml`, 49 designs: `bench-complex` (21) + blind holdouts H1–H7 (7) + decoded training pairs (13) + new public designs N1–N8 (8). Every building block appears at least 3 times (asserted by `engine/test_synth.py`), all at mermaid level or harder (ledger #48) | **zero failures**: every design whose photo passes the photo gate ends `delivered` by `engine/retry.guarded_job`, with every `engine/verify.py` check passing on the delivered files |
| **C. At least as good as a top designer** (§5) | every photo whose designer STL we have: 29 training pairs + the 7 blind holdouts (designer side only through phase0 `score-c`) | **no axis worse** than the designer beyond its tolerance on any pair, every engine output at the **house bar**, the blind A/B judge prefers the designer on **≤ 50 %** of the pairs (factory and buyer), and our finish is **indistinguishable** from the high-jewelry reference. Not runnable = failure |
| **B. Fresh never-seen complex set** | ≥ **15** complex designs, assembled **after the engine freezes** (`analysis/launch_gate/fresh_set.yaml`, release `launch-gate-fresh`). Mermaid level or harder, at least 3 piece types, none of them seen by any earlier run, judgment, calibration or test | **zero failures**, same definition |

Definitions, so nothing can be read loosely:

- **Failure** = any design that ends in anything but `delivered`: `escalated` (the internal escalation, below),
  `crashed`, `not_runnable` (no cached mesh, missing photo, or an engine step that cannot run this piece type),
  or a delivered result whose re-verification fails. *Not runnable is a failure, never a skip.*
- **Quality-passing photo** = `engine/photo_gate.py` passes it. A photo that the gate declines is reported
  separately (`declined_photo`). It is not a failure of the engine, but each one is listed, and **a declined
  benchmark photo with no quality reason a human would agree with is a gate bug** (the gate must never be
  used to hide complexity: ledger #50).
- **Engine freeze** = the commit the gate runs on. Part B's set is assembled after that commit and is never
  used for development. A fix after a part-B failure unfreezes the engine, and a **new** fresh set is needed.
- **No human scoring.** Verification is `engine/verify.py` (calibrated judge, castability, ring ID, weight,
  stone seats, watertight, render quality). Ledger #31.
- **Recorded vs live judge.** During development the design-match check uses recorded judgments (ledger #35);
  a design without a recorded judgment fails `design_match` ("could not verify"). The final launch run uses
  the Anthropic vision judge (`--vision anthropic`).

## 2. The internal escalation (what `needs_attention` became)

`needs_attention` is **never a customer outcome** (ledger #50). `engine/retry.py` now runs two ladders:

1. **Base ladder** (unchanged, #59): re-preprocess, Tripo autofix flip, another seed, conservative walls,
   holder switch, re-render.
2. **Escalation ladder** (this issue), when the base ladder is spent:
   - **Tripo multiview** (`tools/tripo_generate.generate_multiview`, from #95): generated hidden sides.
   - **Region-by-region procedural rebuild** on the same mesh, one region per attempt: `surface_pave`
     (freeform pavé), `lattice` (openwork / filigree), `shank` (CadQuery shank, `shank_mode='rebuild'`),
     `findings` (bails, posts, hooks, jump rings, clasps). `engine/escalate.py`.
   - **Alternative construction recipes** from `knowledge/expert/cad_workflow/recipes.yaml`: the next recipe
     of the same piece type whose steps the engine can build (e.g. halo → cluster).
   - **Split into parts**: the mesh is split at its thin necks into parts, each part is repaired and checked
     on its own, and the parts are rejoined (`engine/escalate.py split_parts`).

If the escalation ladder is also spent, the job is **`escalated`**:

- The customer sees **"Your design is being finalized"** and an ETA (`callback_body` → `status: finalizing`,
  `eta_minutes`). Never a failure, never "we can't make this".
- **No charge until verified files are delivered** (`charge: false` until `delivered`).
- The job is saved as a **regression item** (`engine/regression.py`), and a **`follow-up` issue** is opened for
  the failing building block (`escalate.follow_up_issue`, posted by `launch-gate.yml` and `regression.yml`).
  When the building block is fixed, the regression run delivers the job and the customer gets the files.

## 3. The workflow

`.github/workflows/launch-gate.yml` (Ubicloud, every action pinned by commit SHA):

1. Downloads **only** cached Tripo meshes and photos (releases `tripo-cache`, `bench-complex-v1`,
   `phase0b-tripo-pre-autofix`) and the fresh set when it exists. It **never downloads `holdout_targets.zip`**:
   the gate verifies the holdouts like any customer job, without the designer STL.
2. Runs `tools/launch_gate.py run`: each design → photo gate → `guarded_job` with `max_tripo_calls=0`
   (cached meshes only, 0 credits).
3. Publishes `LAUNCH_GATE_REPORT.md` + `launch_gate.json` to the release `launch-gate` and to the job summary,
   with the verdict **PASS** or **FAIL**, per-part counts, per-design outcomes and per-building-block failures.
4. Opens a `follow-up` issue per failing building block (one per block; an open duplicate is never re-opened).

The workflow exits non-zero when the gate fails; it is not a required PR check (the gate is expected to fail
until launch).

## 3b. In-session procedure (ledger #63, #64): no GitHub Actions

Since ledger #63 agents never dispatch a workflow, so parts A and B run inside Claude cloud sessions (15 GB, 4 cores)
with `tools/launch_gate_local.py`. Each design runs the same `tools/launch_gate.py run` (photo gate →
`retry.guarded_job`, 0 Tripo calls, recorded judge) and the same `report`, so the numbers are the workflow's.

1. **One engine commit.** Every session checks out the same commit (the freeze; for development runs, current
   `main`), then `uv sync` and `bash render/setup.sh`, and the self-checks
   `cd tools && uv run python test_launch_gate.py && uv run python test_launch_gate_local.py`.
2. **Split.** `uv run python tools/launch_gate_local.py plan --shards 5` prints the split, deterministic, so every
   session computes the same one. The **pavé-heavy** designs (`heavy` in `analysis/launch_gate/local_timings.json`:
   CB03, CB04, CB05, CB08, CB09, CB11, mermaid, pavedome, about an hour or more of `step_seats` per attempt) go first,
   one per shard (so use ≥ 8 shards; with fewer, two share a shard); `--solo` gives each its own shard (e.g. `--shards 10 --solo`: 8 heavy shards + 2 for the other
   41). The rest is balanced greedy longest-first on the last measured wall time per design (refreshed from every
   merge's `timings.json`). Each session takes one shard; pass the same `--solo` to `fetch` and `run`.
3. **Run a shard.** `uv run python tools/launch_gate_local.py run --shard 2/5 --run r18` fetches each cached mesh and
   photo over REST (`gh api`, asset ids; `gh release download` and GraphQL are blocked by the session proxy) into
   `data/launch_gate/in/`, then runs each design in its own child process:
   - an address-space cap (`--mem-cap-gb`, default 13): a runaway step raises MemoryError inside its attempt and the
     ladder goes on, as the workflow's `ulimit -v`;
   - a watchdog on the child's whole process tree (`--kill-gb`, default 14) that kills it before the container runs
     out of memory; that design is `crashed` (a failure, never a skip), and the session goes on with the next one;
   - `MALLOC_ARENA_MAX=2`, 4 BLAS threads; `--max-seconds` (default 4.5 h) as in the workflow: no new attempt after
     it; a design is killed (`crashed`) at `--kill-after` (default `--max-seconds` + 3 h, an attempt can run 1.5 h).
   Job folders and logs go to `jobs/launch_gate/<run>/` (gitignored). The shard bundle
   `analysis/launch_gate/local/<run>/shard-<i>-of-<n>.json` (every result.json + wall time + peak memory) is
   rewritten after every design; an interrupted session re-runs the same command with `--resume`.
   A sub-set: `--only CB04,CB18` (writes `subset.json`). **`--cad`** runs every job on the full-CAD path
   (`run_job(cad=True)`, #334; refused on an engine without it; a merge never mixes CAD and mesh-path shards).
   **Known limit (mesh path):** a pavé-heavy ring's `step_seats` costs about 65 min per attempt on 4 cores (CB04
   3885 s, mostly the castability guard re-running `surface_pave` for the fields it closes), so about 3–4 attempts
   of its ladder fit in `--max-seconds` (4.5 h). Since #361 the surface fit is compiled (`engine/surface_fit.py`):
   before, CB04's first attempt did not leave `step_seats` in 86 min. Rings move to the full-CAD path with #334.
   **Time per piece (plan the run on this).** The catalogue render dominates in-session: two options (with stones,
   metal only) × 8 views = 16 Cycles renders at the `final` preset (4000 px, needed by the render check's 3000 px),
   about 1,040 s (about 17 min) each on 4 cores (rg154: 907–1,391 s per view): 16 × 17 min ≈ **4.6 h per rendered
   attempt**, plus its geometry. Only an
   attempt whose other checks all passed is rendered (`retry._verify_then_render`, #361; `job.attempt_failed`,
   #334), so a failing attempt costs its geometry only (rg154 about 17 min, CB04 about 1.5 h). Plan **5–5.5 h per
   piece** that passes, and up to `--max-seconds` + one attempt for one that never does: the 49 part-A pieces are
   about 250 session-hours, **about 50 h of wall time on 5 sessions, about 25 h on 10** (`plan --shards 10`).
4. **Hand in.** The session commits only its bundle and pushes it on its own branch (small JSON; the job folders stay
   in the container).
5. **Merge.** The coordinator gathers the bundles in one checkout (`git checkout <branch> -- analysis/launch_gate/local/<run>`
   per session) and runs `uv run python tools/launch_gate_local.py merge --out jobs/launch_gate/<run>/report
   analysis/launch_gate/local/<run>`. It refuses shards from different engine commits, counts a design without a
   result as `crashed`, and writes the workflow's `launch_gate.json`, `LAUNCH_GATE_REPORT.md`, `issues.json`, plus
   `RESULTS.md` in the format of `analysis/launch_gate/RESULTS.md` (verdict, part table, blockers largest first,
   per design with wall time and peak memory) and `timings.json` (copy it to `analysis/launch_gate/local_timings.json`
   to balance the next run). The coordinator copies RESULTS.md over `analysis/launch_gate/RESULTS.md`, writes the
   "what it means" column, and opens the follow-up issues from `issues.json` by hand.

**Part C in-session, with the real judge as one dispatched step.** Every part C judgment is applied at report time
(`launch_gate_c.refresh` re-reads `part_c/judgments.json`, `render_judgments.json`, `ab_judgments.json`), so only the
judging needs the secret:

1. Sessions: `launch_gate_local.py c-plan --shards n`, `c-run --shard i/n --run r18` (the training pairs' designer
   STLs are fetched once over REST from `training_originals.zip` and extracted with unzip + unar; holdouts run their
   engine side only, their designer side stays phase0 `score-c`), bundles `local/<run>/c-shard-i-of-n.json`.
2. The coordinator gathers the bundles **and** the part C folders (`jobs/launch_gate/<run>/c_out`; they hold the
   renders, so for several sessions each one runs `c-pack` on its own shard and the coordinator dispatches once per
   zip, or one session runs all pairs) and runs `launch_gate_local.py c-pack --run r18 --out c_judge_inputs.zip`:
   the photo, each side's metal-only views and the A/B sheet, sides named only x/y (blind).
3. The coordinator puts the zip on a release and dispatches **`launch-gate-judge`** (`release: <tag>`; 2 cores, no CAD,
   0 Tripo credits, about 6 Anthropic requests per compared pair: 2 fidelity, 2 render, 1 A/B, 1 house).
   `tools/launch_gate_judge.py` writes the three judgment files in the recorded format (`judge: anthropic:<model>`)
   to `c_judgments.zip` on the same release.
4. `launch_gate_local.py c-merge --judgments <unzipped c_judgments> --out jobs/launch_gate/r18/c_report
   analysis/launch_gate/local/r18` → `PART_C_REPORT.md`, `part_c.json`. Without `--judgments` the recorded
   (session) judgments apply.

The live judge of parts A/B is **not** separable this way: `design_match` runs inside every guarded-job attempt and
steers the retry ladder, so a part A/B launch run with `--vision anthropic` stays the dispatched `launch-gate` run.

Not covered in-session: publishing to the `launch-gate` and `regression-suite` releases (escalated jobs' regression
items stay in `jobs/launch_gate/<run>/regression_items`) and the follow-up issues (from the merged `issues.json`).

**Dry run** (3 pieces, one 15 GB / 4-core session, 27 Oct): `analysis/launch_gate/local/dry3/README.md` (CB04 one attempt 78 min, 9.8 GB; rg154 one attempt ≈ 5.1 h, 8.6 GB; CB18 crashes in `lighten`, issue #376).

## 4. Current numbers

See `analysis/launch_gate/RESULTS.md` (parts A and B) and `analysis/launch_gate/PART_C.md` (part C): the latest
runs, honest numbers, nothing excluded.

## 5. Part C: at least as good as a top designer, at high-jewelry house level (ledger #54, issue #196)

**Founder, 2026-10-21:** "I am expecting perfection from the engine. It should be better than the most senior jewelry
human designer ever existed", and "think of a designer working for Van Cleef". Part C makes that measurable.

**Pairs.** `analysis/launch_gate/part_c/pairs.yaml`: every photo with a designer STL. The 29 training pairs (release
`training-data-v1`) and the 7 blind holdouts. A pair whose photo has no cached Tripo mesh is `not_runnable` and counts
as a **failure**, like part A. Holdouts: the engine side runs in `launch-gate` from the photo only; the designer side
is measured only in the phase0 `score-c` stage, which refuses to open `holdout_targets.zip` until every holdout's
engine result is on the release (blind protocol).

**Run.** `tools/launch_gate_c.py` (via `tools/launch_gate.py c-*`, workflow `launch-gate`, input `parts` or a push of
`analysis/launch_gate/RUN_C`): the guarded customer job on the cached mesh (0 Tripo calls, base ladder), then the
engine output and the designer file are measured by the same code and rendered by the same Blender scene (karat gold;
the engine also with its stones, ledger #53; the A/B uses metal only because designer files carry no stones).

**Axes** (engine vs designer; "could not verify" is a fail, never a pass):

| Axis | Metric | Engine not worse when |
|---|---|---|
| fidelity | vision rubric vs the photo (`engine/judge.py`, weighted 0–4), both pieces judged | ≥ designer − 0.25 |
| surface | `finish_metrics` polish residual (µm) and edge crispness | noise ≤ 1.25 × designer + 1 µm; crispness ≥ designer − 0.05 |
| stone setting | seats found / stones read; seat Ø and depth CV | coverage ≥ designer − 0.10; CV ≤ designer + 0.05 |
| castability | `engine/castability.py` PASS 2 / WARN 1 / FAIL 0 | ≥ designer |
| weight | 18k grams, rings normalised to the order's ID; no thickness FAIL | ≤ 1.10 × designer |
| wearability | ID exact (±0.05 mm of the order); sharp convex edges | sharp share ≤ designer + 0.01 |
| render | render judge (recorded rubric mean 1–5) | ≥ designer − 0.25 |
| house finish | symmetry error (when the designer file is symmetric), bead/prong size and spacing CV, the absolute **house bar** | ≤ designer + 0.05 mm / + 0.05; house bar PASS |
| detail (ledger #57, #280) | `engine/detail_metrics.py` on the delivered STL: faces per mm², chord error p95, detail edge p95, smallest resolvable feature (analysis/DETAIL_RESULTS.md) | not worse than the designer file: density ≥ 0.9 × designer; chord ≤ 1.25 ×; detail edge and feature ≤ 1.15 × |

**House bar** (`engine/finish_metrics.HOUSE`): calibrated so that every designer file passes and every raw Tripo mesh
fails (`analysis/launch_gate/part_c/calibrate.py`, numbers in `PART_C.md` §2). `engine/finish.py` (#197) imports the
same metrics.

**Blind A/B judge** (`engine/ab_judge.py`): the two metal-only hero renders side by side, labelled only A and B, in an
order fixed by a hash of the pair id (the key never appears on the sheet). The judge picks the better piece for a
gold factory and for a buyer, and the better finish. During development the judgments are made in Claude sessions
and recorded (`analysis/launch_gate/part_c/ab_judgments.json`, ledger #35); the launch run uses the API.

**House reference** (`analysis/launch_gate/part_c/house_reference.yaml`): official product pages of 15 gold pieces
from Van Cleef & Arpels, Cartier, Graff and Bulgari. A quality reference for finish and render only, never a design
to copy. Only URLs are kept: the workflow resolves the images at run time into a workflow artifact, and never
publishes them.

**Report** (`c-report`): `PART_C_REPORT.md` + `part_c.json` on the release `launch-gate`. It re-judges every stored
result at report time, so recorded judgments and a recalibrated bar apply without re-running the pairs.
