# Launch gate (ledger #50, issue #57)

**Founder rule (ledger #50):** no launch until the app can design ANY design, however complex. The only allowed
reason to decline a photo is its quality (`engine/photo_gate.py`). Launch is decided by **this gate**, not the
calendar.

## 1. The rule

The app may launch only when **both** parts pass, on the same engine commit:

| Part | Set | Pass condition |
|---|---|---|
| **A. Stratified hard benchmark** | `analysis/benchmark/benchmark.yaml`, 49 designs: `bench-complex` (21) + blind holdouts H1–H7 (7) + decoded training pairs (13) + new public designs N1–N8 (8). Every building block appears at least 3 times (asserted by `engine/test_synth.py`), all at mermaid level or harder (ledger #48) | **zero failures**: every design whose photo passes the photo gate ends `delivered` by `engine/retry.guarded_job`, with every `engine/verify.py` check passing on the delivered files |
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

## 4. Current numbers

See `analysis/launch_gate/RESULTS.md` (the latest run, honest numbers, nothing excluded).
