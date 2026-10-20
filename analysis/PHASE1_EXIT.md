# Phase 1 exit test

**Result (2026-10-20, phase1 run 39427169618 on `febd489`, 8 Ubicloud shards): 38 of 46 files pass. Every
remaining failure is a castability FAIL on a production-proven designer file (#66, PR #80); Phase 1 is passed
once that lands and a re-run shows 46/46.** The 48 STLs in `training-data-v1` include 2 byte-identical
duplicates, which are skipped, leaving 46 unique files.

| | Count | Files |
|---|---|---|
| Pass (watertight; castability PASS, or WARN with a reason; resize within limits) | 38 | — |
| Castability FAIL | 8 | 1.stl, 12#10010P, 20, 91, dragon, EE1, EE2, GLBR-0013 |
| Ring resize ID error > 0.05 mm | 0 of 27 rings | max \|ID error\| over 108 resizes: **0.014 mm**; head deviation from a rigid translation ≤ 2e-15 mm |
| Crash | 0 | — |

All 46 outputs are watertight.

## What changed since the first full run (run 39409030432 on `ebc4b54`: 33/46)

1. **Resize precision → #92.**
   - `shank.resize_exact` resizes, measures, and corrects the aim (secant) until the measured ID is within
     0.005 mm. A rigid head's bore is not on the new circle; shrinking leaves its corners outside it, so the
     inscribed circle grew: 1 (158) at US 5 was +0.069 mm, 011 at US 5/7 +0.09.
   - **All-around rings:** a "head" sector wider than 90° per side is ornament around the band (a1: 126°,
     which needed an 8.7–13 mm rigid lift and missed by up to +1.15 mm). Those rings bend radially, r → r + dr at
     unchanged angles; sections are kept and features along the band stretch by (r + dr)/r (reported as
     `stretch`). 03, 1.stl and a1 use this mode.
   - **Non-rings are never resized.** The runner reads the decoded pair categories in `analysis/pairs`; 122 is
     the drop earring whose 14 mm hoop looked like a finger hole. In the product, the category comes from
     photo understanding.
2. **03.stl crash → #93.** manifold3d 3.5.4 segfaulted while rejecting a 61-face open debris shell in
   `repair.drop_debris` (only with trimesh loaded in the same process). `repair.to_manifold` now applies
   manifold3d's own halfedge-pairing rule in numpy first, and input that fails it never reaches manifold3d.
   03 now passes: watertight, castability WARN, resize ≤ 0.004 mm.
3. **Castability FAILs → #66, PR #80 (builder-b), unchanged here.** Founder rule #23: the designer files are
   production-proven, so a check that FAILs one is a wrong check. Seven of the eight are the files that
   `analysis/CASTABILITY_CALIBRATION.md` §3 listed; the eighth, **91**, fails *flow* on the repaired,
   canonicalised mesh. #80 must take all eight to 0 FAIL; then re-run `phase1` and update this file.

## Per-file table

Castability reasons are cut to 60 characters; the full rows are in `results.json` on release `phase1-exit`.

| File | Watertight | Castability | Ring ID (mm) | US 5 ID err / head dev | US 7 ID err / head dev | US 9 ID err / head dev | US 12 ID err / head dev | Pass |
|---|---|---|---|---|---|---|---|---|
| 01.stl | True | WARN: flow: warn | 18.00 | +0.000 / 9.1e-16 | +0.000 / 1.9e-16 | -0.001 / 1.7e-16 | -0.002 / 1.5e-16 | ✅ |
| 011.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | 17.93 | +0.007 / 9.4e-16 | -0.007 / 1.7e-15 | -0.003 / 1.1e-15 | +0.004 / 9.2e-16 | ✅ |
| 02.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 03.stl | True | WARN: flow: warn | 18.94 | +0.000 / 0.0e+00 | -0.000 / 0.0e+00 | +0.002 / 0.0e+00 | -0.000 / 0.0e+00 | ✅ |
| 1 (154) (1).stl | True | PASS | 17.27 | +0.002 / 4.9e-16 | -0.000 / 7.2e-16 | +0.002 / 4.5e-16 | +0.002 / 4.6e-16 | ✅ |
| 1 (158).stl | True | WARN: thickness: warn | 16.67 | -0.000 / 3.8e-16 | -0.000 / 8.9e-16 | +0.003 / 7.0e-16 | +0.002 / 4.5e-16 | ✅ |
| 1 (168).stl | True | WARN: flow: warn | 17.29 | +0.001 / 9.1e-16 | -0.000 / 1.9e-16 | -0.003 / 4.8e-18 | -0.004 / 1.4e-16 | ✅ |
| 1 (173).stl | True | PASS | 17.28 | -0.000 / 2.8e-16 | -0.001 / 1.4e-16 | +0.004 / 5.0e-16 | +0.002 / 2.2e-16 | ✅ |
| 1 (180).stl | True | WARN: flow: warn | 17.25 | +0.000 / 3.1e-16 | -0.001 / 3.0e-16 | -0.000 / 2.5e-16 | -0.000 / 4.5e-16 | ✅ |
| 1 (188).stl | True | WARN: thickness: warn; flow: warn | 17.23 | -0.000 / 1.2e-16 | -0.004 / 6.5e-16 | +0.004 / 6.7e-16 | -0.000 / 9.1e-16 | ✅ |
| 1 (190).stl | True | WARN: flow: warn | 16.54 | +0.003 / 4.8e-16 | +0.000 / 6.2e-16 | -0.000 / 8.0e-16 | -0.001 / 1.8e-15 | ✅ |
| 1 (193).stl | True | WARN: clearance: warn | 17.22 | +0.002 / 5.7e-16 | +0.004 / 7.5e-16 | +0.004 / 8.1e-16 | +0.001 / 9.2e-16 | ✅ |
| 1 (230).stl | True | PASS | 17.23 | +0.002 / 4.1e-16 | +0.003 / 8.2e-16 | -0.000 / 8.1e-16 | +0.003 / 9.0e-16 | ✅ |
| 1 KOCANLi.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 1.stl | True | FAIL: thickness: fail; flow: warn; print: warn (features below 0.2 | 18.98 | -0.000 / 0.0e+00 | -0.000 / 0.0e+00 | -0.002 / 0.0e+00 | -0.001 / 0.0e+00 | ❌  |
| 12#10010P.stl | True | FAIL: flow: warn; clearance: fail | not a ring | — | — | — | — | ❌  |
| 122 with casting supports, printing supports.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 122.stl | True | PASS | not a ring | — | — | — | — | ✅ |
| 20.stl | True | FAIL: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| 3alola-earning1-without.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 3alola-earning1.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| 5 (7).stl | True | WARN: thickness: warn; flow: warn | not a ring | — | — | — | — | ✅ |
| 50.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| 51.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| 91.stl | True | FAIL: thickness: warn; flow: fail; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| a1.stl | True | WARN: flow: warn | 16.83 | +0.001 / 0.0e+00 | +0.001 / 0.0e+00 | +0.001 / 0.0e+00 | -0.000 / 0.0e+00 | ✅ |
| ADCAD-323.stl | True | WARN: thickness: warn; flow: warn | 18.16 | +0.001 / 9.5e-16 | +0.001 / 9.4e-16 | -0.002 / 9.5e-16 | -0.003 / 1.1e-15 | ✅ |
| dragon.stl | True | FAIL: thickness: fail; flow: fail; print: warn (features below 0.2 | 15.64 | +0.002 / 5.6e-16 | -0.004 / 8.0e-16 | -0.014 / 9.4e-16 | +0.004 / 1.0e-15 | ❌  |
| drnGNf.stl | True | WARN: thickness: warn; print: warn (4 debris triangles/fragments d | 18.98 | +0.001 / 6.7e-16 | +0.000 / 4.4e-16 | -0.000 / 7.1e-16 | -0.000 / 2.2e-16 | ✅ |
| EE1.stl | True | FAIL: thickness: fail; flow: warn; print: fail (features below 0.2 | not a ring | — | — | — | — | ❌  |
| EE2.stl | True | FAIL: thickness: fail; flow: warn; print: fail (features below 0.2 | not a ring | — | — | — | — | ❌  |
| Five-Stone Bar Ring - Ready for printable - 3D Model.stl | True | WARN: flow: warn | 17.33 | +0.000 / 2.4e-16 | +0.000 / 9.9e-17 | -0.000 / 5.6e-16 | -0.001 / 4.4e-16 | ✅ |
| GLBR-0013.stl | True | FAIL: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| GLBR-0020.stl | True | PASS | not a ring | — | — | — | — | ✅ |
| GLBR-0031.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| GPD-0006.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| Rg112Nf.stl | True | WARN: flow: warn | 18.18 | +0.004 / 4.4e-16 | +0.003 / 3.7e-16 | -0.001 / 6.3e-16 | -0.002 / 9.4e-16 | ✅ |
| Ring008A1.stl | True | WARN: thickness: warn; flow: warn | 18.53 | +0.001 / 2.2e-16 | +0.000 / 7.8e-16 | -0.000 / 3.1e-16 | +0.000 / 4.4e-16 | ✅ |
| Ring021.stl | True | WARN: print: warn (1 closed shells nested inside the solid (even-o | 19.81 | -0.000 / 1.8e-15 | -0.000 / 1.1e-15 | +0.000 / 1.4e-15 | +0.001 / 1.7e-15 | ✅ |
| Ring_StarkHouse_175.stl | True | WARN: thickness: warn; flow: warn | 17.50 | +0.001 / 8.1e-16 | +0.001 / 2.0e-16 | -0.001 / 1.1e-15 | -0.001 / 4.6e-16 | ✅ |
| Ring_StarkHouse_185.stl | True | WARN: thickness: warn; flow: warn | 18.50 | +0.001 / 3.8e-16 | +0.001 / 8.5e-16 | +0.000 / 8.5e-16 | -0.001 / 9.2e-16 | ✅ |
| Ring_StarkHouse_195.stl | True | WARN: flow: warn | 19.48 | +0.001 / 6.7e-16 | +0.001 / 8.8e-16 | +0.001 / 5.9e-16 | -0.001 / 4.4e-16 | ✅ |
| Ring_StarkHouse_205.stl | True | WARN: flow: warn | 20.48 | +0.001 / 4.9e-16 | +0.001 / 4.6e-16 | +0.001 / 2.3e-16 | -0.001 / 7.0e-16 | ✅ |
| Ring_StarkHouse_215.stl | True | WARN: flow: warn | 21.48 | +0.001 / 5.3e-16 | +0.001 / 6.2e-16 | +0.001 / 4.3e-16 | +0.001 / 8.9e-16 | ✅ |
| TAKIM 6 R.stl | True | WARN: thickness: warn; flow: warn | 18.48 | -0.001 / 9.7e-16 | -0.003 / 4.1e-16 | -0.003 / 1.1e-15 | +0.000 / 1.3e-15 | ✅ |
| TAKIM 6.stl | True | WARN: thickness: warn; flow: warn | not a ring | — | — | — | — | ✅ |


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
| Ring ID error at US 5, 7, 9, 12 | ≤ 0.05 mm | rings (finger hole 13–24 mm, not a decoded non-ring pair) |
| Head unchanged outside the blend zone | ≤ 0.01 mm deviation from a rigid translation | rings |

## How to run

Run it on Ubicloud: Actions → `phase1` → *Run workflow*. The workflow does three things:
- downloads the training STLs, checking them against `training.sha256`
- runs `tools/phase1_exit.py`
- uploads `phase1_results_<run id>.json`, `PHASE1_EXIT_TABLE_<run id>.md` and the job reports to the release
  `phase1-exit`. Every asset carries the run id, so two runs at once (say, two PR branches) never mix rows.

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
