# Benchmark policy: one small, fixed, hard benchmark, paid for once (ledger #49)

**Founder rule (ledger #49):** don't "learn" by testing thousands of designs on Tripo. The engine must generalise,
and be trusted, without that spend.

**How the testing is split:**

| What is tested | How | Tripo credits |
|---|---|---|
| Every engine step except Tripo (understand, recommend, build, repair, castability, render, judge) on every building block and every compatible pair | `engine/synth.py`: hundreds of synthetic pieces with known answers (`analysis/SYNTH_RESULTS.md`, `analysis/COVERAGE.md`) | **0** |
| Tripo + the whole engine on real, hard photos | **this benchmark**: 49 fixed designs | **one time only** (below) |
| Every customer job | per-job self-verification and retries (agent self-verify); hard real jobs become regression tests | paid by the job |

## 1. The benchmark (fixed)

The list is machine-readable in [`analysis/benchmark/benchmark.yaml`](benchmark/benchmark.yaml). Each entry has its
source, how it is scored, its status, and the building blocks it exercises. `engine/test_synth.py` asserts that
every block in `knowledge/coverage/building_blocks.yaml` appears **at least 3 times**.

| Group | Designs | Why they are in | Scored against |
|---|---|---|---|
| Blind holdouts (`blind-holdout-v1`) | **7**: H1–H7 | The sealed set; the founder's generate → reveal → compare procedure | The designer STL, revealed only by the `score` stage, after generation |
| Complex public designs (`bench-complex-v1`, PR #53) | **21** of the 23 candidates (CB06 and CB15 are left out: their blocks are covered 3+ times without them) | Ledger #48: figurative, freeform pavé, lattice, filigree, engraving, brand style | The calibrated judge (`engine/judge.py`), castability, size, weight (no STL exists) |
| Decoded training pairs (`training-data-v1`) | **13**: ring008, rg112, fivestone, rg154, rg168, rg173, rg193, rg230, scrollband, pavedome, mermaid, glbr0031, neck10010 | The designer STL is the known answer, so geometry is scored directly | The designer STL (chamfer, F-score, features) + judge |
| New public designs | **8**: N1–N8 | Blocks that no existing design covers 3 times: channel, tension, knife-edge/euro shanks, twisted shanks, studs | Judge + castability + size |
| **Total** | **49** | | |

Coverage, from `benchmark.yaml`: every one of the 36 blocks appears **3–31** times. The rarest blocks are at exactly 3:
channel, tension, knife edge/euro, twisted shank, halo, cylindrical and flat pavé, studs, ear posts and hooks, wide
and openwork shanks. The most common are sculpted organic forms (15) and freeform pavé (13): the hard core of
ledger #48.

Rules:

1. **Fixed.** The list changes only when the coverage check fails, i.e. when a new block is added to the vocabulary.
   It never changes to make a result look better. A design is never swapped out because the engine failed it.
2. **Generated once, through the cache.** Every generation goes through `tools/tripo_generate.py` →
   `engine/tripo_cache.py`. The key is `sha256(uploaded photo bytes + model + settings)`. A design that is in the
   cache is never paid for again: not by a re-run, a rerun after a crash, or another workflow.
3. **One Tripo setting.** `pre-autofix` (engine/preprocess.py + `enable_image_autofix`), model `v3.1-20260211`,
   detailed geometry, no texture: the Phase 0b winner. A new model or setting is a new cache key and a deliberate,
   budgeted decision (§3). It never happens silently.
4. **Reused for every engine change, at zero credits.** After the one-time generation, every run of the benchmark
   reads the GLBs from the cache. It then re-runs everything downstream: repair, construction, castability,
   renders and judge.
5. **The blind protocol is unchanged.** Holdout targets are downloaded only by the `score` stage, after every
   holdout design is generated. `holdout_targets.zip` is never opened otherwise. The cache stores only Tripo
   outputs, never targets.
6. **Exit tests** (PLAN.md) are measured on this benchmark plus the synthetic suite. A phase is not passed on simple
   pieces alone (ledger #48).

## 2. One-time credit budget

Price: **40 credits per design** (v3.1 detailed, measured in Phase 0 and 0b). 1 credit ≈ $0.01
(`analysis/VARIATIONS_RESULTS.md`).

| | Designs | Credits |
|---|---|---|
| Already paid and backfilled into the cache (pre-autofix H1, H2, H3, H6) | 4 | 0 more |
| Holdouts still to generate in the benchmark setting (H4, H5, H7) | 3 | 120 |
| Complex public designs (CB*) | 21 | 840 |
| Training pairs | 13 | 520 |
| New designs (N1–N8) | 8 | 320 |
| **Total, one time** | **45 new** | **1,800 credits ≈ $18** |
| Every later run of the benchmark | 49 | **0** |

Also in the cache, but not in the benchmark: the Phase 0 baseline (7 raw-photo GLBs) and Phase 0b `pre` (4 GLBs).
That is 11 more outputs (440 credits already spent), so they will never be paid for again either.

Compare: testing "thousands" of designs at 40 credits each would cost 40,000+ credits per thousand, and again for
every model or setting change. The benchmark is about 2 % of one such round, paid once.

**Spending discipline:**
- The `bench` workflow (PR #53) keeps its founder cap of 12 generations (480 credits) per run. The benchmark is
  generated in batches within that cap, highest-value designs first: the CB group, then training pairs, then N.
- Every generation probes the balance first. The cache makes re-runs free, so an interrupted batch never pays twice.
- The designs the launch gate cannot run yet (no cached mesh) are generated by `gate-generate`
  (`tools/gate_generate.py`, issue #177): the same setting and cache, holdouts first, at most 12 generations and
  480 credits per run and **1,300 credits in total**, outputs on the release `gate-meshes`. A design with no photo
  or no recorded reading is blocked there, never paid for.
- The budget above is the whole plan. Anything beyond it, such as multiview inputs, a new Tripo model, or more
  candidates, needs its own row here with a reason before any credit is spent.

## 3. When the benchmark is re-generated (and only then)

The cache key changes only when its inputs change. So Tripo is paid again only when one of these happens:

| Trigger | What is re-generated | Cost |
|---|---|---|
| A new Tripo model is adopted (e.g. v3.2) | the 49 designs, once, as a new cache generation, to compare old vs new | 1,960 credits |
| The preprocessing changes the uploaded bytes | only the designs whose input bytes changed | ≤ 1,960 credits |
| A block is added to the vocabulary | 3 designs that cover it | 120 credits |

An engine change (repair, shank, seats, castability, judge, renders) **never** re-generates anything.

## 4. How it runs

- **Synthetic** (free, every engine change): Actions → `synth`, or push a change to `analysis/synth/RUN` on a
  branch. 320 cases in 16 parallel shards on GitHub Actions → `analysis/SYNTH_RESULTS.md`, `analysis/COVERAGE.md`.
- **Benchmark generation** (once): the `bench` workflow (complex designs) and `phase0` (holdouts). Both call
  `tools/tripo_generate.py`, which looks the cache up before any paid task and stores every new result.
- **Benchmark evaluation** (free, every engine change): the `evaluate` stage reads the GLBs from the cache and
  re-runs everything downstream.
- **Cache backfill**: Actions → `tripo-cache` → `backfill`, or push `analysis/tripo_cache/RUN` = `backfill`.
  Results: `analysis/tripo_cache/index.json`.
