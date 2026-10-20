# Phase 1 exit test

**Result (2026-10-20, phase1 run [39416741440](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39416741440)
on `fc6e486`, 8 Ubicloud shards, 61 min): 38 of 46 files pass. Every ring resize passes, no file crashes, and every
output is watertight. The 8 failures are all castability FAILs on production-proven designer files, which is #66 /
PR #80's job (founder rule #23).** The 48 STLs in `training-data-v1` include 2 byte-identical duplicates, which are
skipped, leaving 46 unique files.

| | Count | Files |
|---|---|---|
| Pass (watertight; castability PASS, or WARN with a reason; resize within limits) | 38 | — |
| Castability FAIL (→ #66 / PR #80) | 8 | 011, 12#10010P, 20, 91, dragon, EE1, EE2, GLBR-0013 |
| Ring resize ID error > 0.05 mm | 0 of 27 rings (108 resizes) | worst: 0.0048 mm (dragon at US 5) |
| Crash | 0 | 03.stl now runs (WARN, resizes within 0.004 mm) |

The head stays rigid on every resized ring, with a deviation from a pure translation of ≤ 2e-15 mm.

## Changes since the first full run (run 39409030432 on `ebc4b54`: 33 of 46)

- **#92 resize:** `shank.resize_exact` corrects the aim from the measured ID until the error is ≤ 0.005 mm;
  rings whose ornament runs all around the band (a "head" wider than 90° per side, e.g. a1) bend radially;
  decoded non-ring pairs (122, a drop earring) are never resized. a1 went from +1.146 mm to ≤ 0.001 mm, 011
  from +0.092 to ≤ 0.003, 1 (158) from +0.069 to ≤ 0.003.
- **#93 crash:** `repair.to_manifold` checks the halfedge pairing in numpy and never hands open or non-manifold
  shells to manifold3d 3.5.4, which segfaulted on one 61-face debris shell of 03.stl.

## Reading of the remaining failures

All 8 are castability FAILs on designer files, which by founder rule #23 means a check is wrong, not the file.
Seven are the `CASTABILITY_CALIBRATION.md` §3 set and the repaired-mesh 91 case already listed on #66
(clearance: 12#10010P, 20, GLBR-0013; thickness: EE1, EE2; dragon; flow: 91). **1.stl now WARNs** instead of
failing. **011** is new on the list: it fails *clearance* only (thickness, flow and print WARN), after repair drops
565 debris triangles, so it joins the clearance group #80 must fix. Phase 1 exits when #80 takes these 8 rows to
0 FAIL; re-run `phase1` after #80 merges to confirm.

## Per-file table

Castability reasons are cut to 60 characters; the full rows are in `results.json` on release `phase1-exit`.

| File | Watertight | Castability | Ring ID (mm) | US 5 ID err / head dev | US 7 ID err / head dev | US 9 ID err / head dev | US 12 ID err / head dev | Pass |
|---|---|---|---|---|---|---|---|---|
| 01.stl | True | WARN: flow: warn | 18.00 | +0.000 / 9.1e-16 | +0.000 / 1.9e-16 | -0.001 / 1.7e-16 | -0.002 / 1.5e-16 | ✅ |
| 011.stl | True | FAIL: thickness: warn; flow: warn; print: warn (features below 0.2 | 17.87 | -0.003 / 1.9e-15 | -0.001 / 1.6e-15 | -0.003 / 2.0e-15 | +0.001 / 1.4e-15 | ❌  |
| 02.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 03.stl | True | WARN: flow: warn | 18.95 | +0.001 / 0.0e+00 | -0.002 / 0.0e+00 | -0.002 / 0.0e+00 | +0.004 / 0.0e+00 | ✅ |
| 1 (154) (1).stl | True | PASS | 17.27 | +0.002 / 4.9e-16 | -0.000 / 7.2e-16 | +0.002 / 4.5e-16 | +0.002 / 4.6e-16 | ✅ |
| 1 (158).stl | True | WARN: thickness: warn | 16.67 | -0.000 / 3.8e-16 | -0.000 / 8.9e-16 | +0.003 / 7.0e-16 | +0.002 / 4.5e-16 | ✅ |
| 1 (168).stl | True | WARN: flow: warn | 17.29 | +0.001 / 9.1e-16 | -0.000 / 1.9e-16 | -0.003 / 4.8e-18 | -0.004 / 1.4e-16 | ✅ |
| 1 (173).stl | True | WARN: flow: warn | 17.28 | +0.000 / 1.1e-16 | +0.000 / 2.4e-16 | +0.003 / 4.5e-16 | +0.002 / 9.1e-16 | ✅ |
| 1 (180).stl | True | WARN: flow: warn | 17.25 | +0.000 / 3.5e-16 | -0.001 / 2.2e-16 | -0.000 / 5.6e-16 | -0.000 / 4.5e-16 | ✅ |
| 1 (188).stl | True | WARN: thickness: warn; flow: warn | 17.23 | -0.000 / 1.2e-16 | -0.004 / 6.5e-16 | +0.004 / 6.7e-16 | -0.000 / 9.1e-16 | ✅ |
| 1 (190).stl | True | WARN: flow: warn | 16.54 | +0.003 / 4.8e-16 | +0.000 / 6.2e-16 | -0.000 / 8.0e-16 | -0.001 / 1.8e-15 | ✅ |
| 1 (193).stl | True | WARN: clearance: warn | 17.22 | +0.002 / 5.7e-16 | +0.004 / 7.5e-16 | +0.004 / 8.1e-16 | +0.001 / 9.2e-16 | ✅ |
| 1 (230).stl | True | PASS | 17.23 | +0.002 / 4.1e-16 | +0.003 / 8.2e-16 | -0.000 / 8.1e-16 | +0.003 / 9.0e-16 | ✅ |
| 1 KOCANLi.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 1.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | 18.93 | -0.000 / 0.0e+00 | +0.000 / 0.0e+00 | -0.000 / 0.0e+00 | -0.000 / 0.0e+00 | ✅ |
| 12#10010P.stl | True | FAIL: flow: warn; clearance: fail | not a ring | — | — | — | — | ❌  |
| 122 with casting supports, printing supports.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 122.stl | True | PASS | not a ring | — | — | — | — | ✅ |
| 20.stl | True | FAIL: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| 3alola-earning1-without.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 3alola-earning1.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 5 (7).stl | True | WARN: thickness: warn; flow: warn | not a ring | — | — | — | — | ✅ |
| 50.stl | True | WARN: thickness: warn; flow: warn | not a ring | — | — | — | — | ✅ |
| 51.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 91.stl | True | FAIL: thickness: warn; flow: fail; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| a1.stl | True | WARN: flow: warn | 16.83 | +0.001 / 0.0e+00 | +0.001 / 0.0e+00 | +0.001 / 0.0e+00 | -0.000 / 0.0e+00 | ✅ |
| ADCAD-323.stl | True | WARN: thickness: warn; flow: warn | 18.16 | +0.001 / 9.5e-16 | +0.001 / 9.4e-16 | -0.002 / 9.5e-16 | -0.003 / 1.1e-15 | ✅ |
| dragon.stl | True | FAIL: thickness: fail; flow: fail; print: fail (features below 0.2 | 15.66 | -0.005 / 1.0e-15 | +0.003 / 7.6e-16 | -0.004 / 9.0e-16 | +0.005 / 9.0e-16 | ❌  |
| drnGNf.stl | True | WARN: thickness: warn; print: warn (4 debris triangles/fragments d | 18.98 | +0.001 / 6.7e-16 | +0.000 / 4.4e-16 | -0.000 / 7.1e-16 | -0.000 / 2.2e-16 | ✅ |
| EE1.stl | True | FAIL: thickness: fail; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| EE2.stl | True | FAIL: thickness: fail; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| Five-Stone Bar Ring - Ready for printable - 3D Model.stl | True | WARN: flow: warn | 17.33 | +0.000 / 2.4e-16 | +0.000 / 9.9e-17 | -0.000 / 5.6e-16 | -0.001 / 4.4e-16 | ✅ |
| GLBR-0013.stl | True | FAIL: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| GLBR-0020.stl | True | PASS | not a ring | — | — | — | — | ✅ |
| GLBR-0031.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| GPD-0006.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| Rg112Nf.stl | True | WARN: flow: warn | 18.18 | +0.003 / 6.4e-16 | +0.003 / 9.3e-16 | -0.002 / 7.7e-16 | -0.003 / 9.0e-16 | ✅ |
| Ring008A1.stl | True | WARN: thickness: warn; flow: warn | 18.53 | +0.001 / 2.2e-16 | +0.000 / 7.8e-16 | -0.000 / 3.1e-16 | +0.000 / 4.4e-16 | ✅ |
| Ring021.stl | True | WARN: print: warn (1 closed shells nested inside the solid (even-o | 19.81 | -0.000 / 1.8e-15 | -0.000 / 1.1e-15 | +0.000 / 1.4e-15 | +0.001 / 1.7e-15 | ✅ |
| Ring_StarkHouse_175.stl | True | WARN: thickness: warn; flow: warn | 17.50 | +0.001 / 8.1e-16 | +0.001 / 2.0e-16 | -0.001 / 1.1e-15 | -0.001 / 4.6e-16 | ✅ |
| Ring_StarkHouse_185.stl | True | WARN: thickness: warn; flow: warn | 18.50 | +0.001 / 3.8e-16 | +0.001 / 8.5e-16 | +0.000 / 8.5e-16 | -0.001 / 9.2e-16 | ✅ |
| Ring_StarkHouse_195.stl | True | WARN: flow: warn | 19.48 | +0.001 / 6.7e-16 | +0.001 / 8.8e-16 | +0.001 / 5.9e-16 | -0.001 / 4.4e-16 | ✅ |
| Ring_StarkHouse_205.stl | True | WARN: flow: warn | 20.48 | +0.001 / 4.9e-16 | +0.001 / 4.6e-16 | +0.001 / 2.3e-16 | -0.001 / 7.0e-16 | ✅ |
| Ring_StarkHouse_215.stl | True | WARN: flow: warn | 21.48 | +0.001 / 5.3e-16 | +0.001 / 6.2e-16 | +0.001 / 4.3e-16 | +0.001 / 8.9e-16 | ✅ |
| TAKIM 6 R.stl | True | WARN: thickness: warn; flow: warn | 18.48 | -0.001 / 9.7e-16 | -0.003 / 4.1e-16 | -0.003 / 1.1e-15 | +0.000 / 1.3e-15 | ✅ |
| TAKIM 6.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |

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
