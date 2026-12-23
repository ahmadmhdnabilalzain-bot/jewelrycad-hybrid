# Launch gate (ledger #50, issue #57)

**Founder rule (ledger #50):** no launch until the app can design ANY design, however complex. The only allowed
reason to decline a photo is its quality (`engine/photo_gate.py`). Launch is decided by **this gate**, not the
calendar.

## 1. The rule

The app may launch only when **all three** parts pass, on the same engine commit (part C, ledger #54, is in §5):

| Part | Set | Pass condition |
|---|---|---|
| **A. Stratified hard benchmark** | `analysis/benchmark/benchmark.yaml`, 49 designs: `bench-complex` (21) + H1–H7 (7, spent holdouts: `BLIND_HOLDOUT.md`) + decoded training pairs (13) + new public designs N1–N8 (8). Every building block appears at least 3 times (asserted by `engine/test_synth.py`), all at mermaid level or harder (ledger #48) | **zero failures**: every design whose photo passes the photo gate ends `delivered` by `engine/retry.guarded_job`, with every `engine/verify.py` check passing on the delivered files, **within 60 minutes** (verification included, `tools/gate_rules.py LIMIT_SECONDS`) |
| **C. At least as good as a top designer** (§5) | every photo whose designer STL we have: 29 training pairs + H1–H7 (their designer files are opened only by the workflow's `c_score` job) | **no axis worse** than the designer beyond its tolerance on any pair, every engine output at the **house bar**, the blind A/B judge prefers the designer on **≤ 50 %** of the pairs (factory and buyer), and our finish is **indistinguishable** from the high-jewelry reference. Not runnable = failure |
| **B. Fresh never-seen complex set** | ≥ **15** complex designs, assembled **after the engine freezes** (`analysis/launch_gate/fresh_set.yaml`, release `launch-gate-fresh`). Mermaid level or harder, at least one of every piece the app sells (ring, bracelet, bangle, necklace, pendant, earrings), none of them seen by any earlier run, judgment, calibration or test | **zero failures**, same definition |

Definitions, so nothing can be read loosely:

- **Failure** = any design that ends in anything but `delivered`: `escalated` (the internal escalation, below),
  `crashed`, `not_runnable` (no cached mesh, missing photo, or an engine step that cannot run this piece type),
  or a delivered result whose re-verification fails. *Not runnable is a failure, never a skip.*
- **Quality-passing photo** = `engine/photo_gate.py` passes it. A declined photo is a **failure** too, unless
  `analysis/launch_gate/justified_declines.yaml` holds its reason and the name of the person who agreed: the photo gate
  must never hide complexity (ledger #50).
- **Engine freeze** = the commit the gate runs on. Part B's set is assembled after that commit and is never
  used for development. A fix after a part-B failure unfreezes the engine, and a **new** fresh set is needed.
- **No human scoring.** Verification is `engine/verify.py` (calibrated judge, castability, ring ID, weight,
  stone seats, watertight, render quality). Ledger #31.
- **Recorded vs live judge.** During development the design-match check uses recorded judgments (ledger #35);
  a design without a recorded judgment fails `design_match` ("could not verify"). The final launch run uses
  the Anthropic vision judge and the live photo reader (`mode: launch`).
- **Nothing unproven passes.** A stale, unknown, missing or repeated result is a failure. A report that is not a complete
  launch run says **INCOMPLETE** and lists why. The words and rules live in one place, `tools/gate_rules.py`.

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

`.github/workflows/launch-gate.yml`, dispatched by hand (ledger #63), GitHub's own runners, 0 Tripo calls. One run is
the whole gate:

| Job | What |
|---|---|
| `plan` | the designs and pairs; the name of the run, written into every result; stops when a mesh or photo of a release is missing from `known_inputs.json` |
| `mark_fresh_set` | launch mode: marks the fresh set as used, it can never be a fresh set again |
| `design` | one runner per design of parts A and B: photo gate → `guarded_job` on the cached mesh |
| `c_pair`, `c_score` | part C: the engine side of each pair, then the designer side. The designer files of H1–H7 are opened only in `c_score` (one runner each), after every engine side is finished |
| `c_judge` | part C's live judges, on the outputs of this run only (launch mode) |
| `report` | both reports, always published as artifacts of the run |
| `publish` | full runs only: the release `launch-gate`, regression items, one `follow-up` issue per failing building block |

- **`mode: development`** (default): recorded judges, no API cost, parts A and C only (a fresh set can be built once).
  It can say FAIL or INCOMPLETE, never PASS.
- **`mode: launch`**: live reader and judges.
- **`only: CB01,rg154`**: a partial run. Never PASS.

**The decision** is one command, on a checkout of the engine that was tested:

    uv run python tools/launch_gate.py final --run <run id>

It reads the two reports from the artifacts of that run and says PASS only when the run was the first attempt, on
`main`, and ended well, both reports say PASS for this engine, and **no other run of the same engine failed, was
re-run or left no report**. So a failure is never erased by trying again: fix the engine, commit, run once more. Of a
development run only the failures that no judge decides count (crashed, over time, a broken delivery, no output). A
green run only means that the gate ran.

**Before a launch run**

1. The benchmark and part C pairs have meshes: `gate_generate.py plan --set benchmark|pairs`; missing ones are paid for
   once with the workflow `tripo` (each set has an approved credit total, `gate_generate.py SETS`).
2. Freeze the engine. `known_inputs.py update`, commit.
3. Collect ≥ 15 new photos on the release `launch-gate-fresh`, run `tripo` with `set: fresh`, commit the lines it prints
   into `fresh_set.yaml` with `frozen_at`.
4. Dispatch `launch-gate` on `main` with `mode: launch`; then `final --run`.

## 3b. In a cloud session (development only)

`tools/launch_gate_local.py` runs the same jobs in 15 GB / 4-core sessions. **Its reports can never say PASS**: only a run
of the workflow decides. Each design runs the same `tools/launch_gate.py run` (photo gate →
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
   - `MALLOC_ARENA_MAX=2`, 4 BLAS threads; a design is stopped (a failure) at the 60-minute limit.
   Job folders and logs go to `jobs/launch_gate/<run>/` (gitignored). The shard bundle
   `analysis/launch_gate/local/<run>/shard-<i>-of-<n>.json` (every result.json + wall time + peak memory) is
   rewritten after every design; an interrupted session re-runs the same command with `--resume`.
   A sub-set: `--only CB04,CB18` (writes `subset.json`). Jobs run on the full-CAD path;
   `--mesh-path` is for comparison only, and a merge never mixes the two.
   Older runs (October) had no 60-minute limit; their times are in `analysis/launch_gate/local/dry3/README.md`.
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

**Part C** runs the same way: `c-plan`, `c-run --shard i/n --run r18` (the training pairs' designer STLs are fetched once
over REST; H1–H7 run their engine side only) and `c-merge`, with the recorded judgments: a judgment counts only for the
exact images it was made on.

Not covered in a session: the releases `launch-gate` and `regression-suite` and the follow-up issues.

**Dry run** (3 pieces, one 15 GB / 4-core session, 27 Oct): `analysis/launch_gate/local/dry3/README.md` (CB04 one attempt 78 min, 9.8 GB; rg154 one attempt ≈ 5.1 h, 8.6 GB; CB18 crashes in `lighten`, issue #376).

## 4. Current numbers

See `analysis/launch_gate/RESULTS.md` (parts A and B) and `analysis/launch_gate/PART_C.md` (part C): the latest
runs, honest numbers, nothing excluded.

## 5. Part C: at least as good as a top designer, at high-jewelry house level (ledger #54, issue #196)

**Founder, 2026-10-21:** "I am expecting perfection from the engine. It should be better than the most senior jewelry
human designer ever existed", and "think of a designer working for Van Cleef". Part C makes that measurable.

**Pairs.** `analysis/launch_gate/part_c/pairs.yaml`: every photo with a designer STL. The 29 training pairs (release
`training-data-v1`) and H1–H7. A pair whose photo has no cached Tripo mesh is `not_runnable` and counts
as a **failure**, like part A. Of the training pairs, 15 have a mesh today and 14 do not
(`gate_generate.py plan --set pairs`). H1–H7: the engine side sees the photo only; the job `c_score` opens the designer
files after every engine side of the run is finished, and refuses when one is missing.

**Run.** `tools/launch_gate_c.py` (via `tools/launch_gate.py c-*`, workflow `launch-gate`): the guarded customer job on the cached mesh (0 Tripo calls, base ladder), then the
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

**Report** (`c-report`): `PART_C_REPORT.md` + `part_c.json` on the release `launch-gate`. A launch run
applies only the judgments that its own judge job made on the images of that run; a development run applies recorded
judgments of exactly the same images.
