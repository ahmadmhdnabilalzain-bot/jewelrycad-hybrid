# Phase 1 exit test

**Status: modules merged (repair #25, shank #18, castability #36); full run pending.**
Expectation from `analysis/CASTABILITY_CALIBRATION.md`: 7 of the 47 designer files FAIL castability on real,
re-measured rule violations. The exit criterion "every training STL passes castability" therefore cannot be
met by those files as shipped; they are listed here, not hidden by moving a threshold.

## What is tested (PLAN.md Phase 1, issue #27)

Designer STLs from release `training-data-v1` stand in for the AI mesh. Every STL goes through
`engine/pipeline.py` (`build_ring`):

1. repair
2. canonicalise
3. resize
4. seats
5. repair on the union
6. castability
7. export

Each step's report is written to the job's `job_report.json`.

| Check | Limit | Applies to |
|---|---|---|
| Output watertight | yes | every STL |
| Castability | PASS, or WARN with a documented reason | every STL |
| Ring ID error at US 5, 7, 9, 12 | ≤ 0.05 mm | rings (finger hole 13–24 mm) |
| Head unchanged outside the blend zone | ≤ 0.01 mm deviation from a rigid translation | rings |

## How to run

Run it on Ubicloud: Actions → `phase1` → *Run workflow*. The workflow does three things:
- downloads the training STLs, checking them against `training.sha256`
- runs `tools/phase1_exit.py`
- uploads `results.json`, the per-file table and the job reports to the release `phase1-exit`

The per-file table goes below once the run is done.

## Pre-merge integration check (synthetic ring)

This check ran in a cloud session, using `repair.py` and `shank.py` from their PR branches. The synthetic
US 7 ring was given an arbitrary turn first.

| Target | ID error | Head deviation |
|---|---|---|
| US 5 | +0.0001 mm | 9e-16 mm |
| US 12 | −0.0012 mm | 1e-16 mm |

`find_finger_hole` (shank.py) was very slow on rings that are not aligned to a world axis, so `canonicalise`
first aligns the ring with a cheap bounding-box and circle-fit frame, then lets shank refine it.
