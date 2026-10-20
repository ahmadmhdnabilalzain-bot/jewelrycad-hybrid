# Phase 1 exit test

**Result (2026-10-20, phase1 run on `ebc4b54`, 8 Ubicloud shards, 51 min): 33 of 46 files pass. Phase 1 is NOT
passed.** The 48 STLs in `training-data-v1` include 2 byte-identical duplicates, which are skipped, leaving 46 unique files.

| | Count | Files |
|---|---|---|
| Pass (watertight; castability PASS, or WARN with a reason; resize within limits) | 33 | — |
| Castability FAIL | 8 | 12#10010P, 20, GLBR-0013, EE1, EE2, 1.stl, dragon, 91 |
| Ring resize ID error > 0.05 mm | 4 of 27 rings | a1 (+1.146 at US 5, +0.13–0.15 at the other sizes), 011 (+0.092 / +0.086 at US 5 / 7), 122 (+0.092 / +0.070 at US 5 / 7), 1 (158) (+0.069 at US 5) |
| Crash | 1 | 03.stl: the child process died with SIGSEGV (exit −11) |

All 46 outputs that finished are watertight. The head stays rigid on every resized ring, with a deviation from a pure
translation of ≤ 1e-14 mm.

## Reading of the failures

1. **Castability FAILs are designer files that break written rules.** Seven of the eight are exactly the files that
   `analysis/CASTABILITY_CALIBRATION.md` §3 re-measured and confirmed: three clearance cases, the EE1/EE2 thin
   webs, 1.stl and dragon. The eighth, **91**, fails *flow* here; it did not fail in the calibration run on the raw
   file. This is the first behaviour difference between the raw file and the repaired, canonicalised mesh, and it
   needs a look (follow-up).
   As written, the exit criterion "every training STL passes castability" cannot hold for these files without
   moving thresholds. That is not done (CONVENTIONS: designer files are proven, but these particular gaps and webs
   are measured violations). This is a call for the founder: either accept these 7 as documented exceptions, or
   have the engine fix them (open the gaps to ≥ 0.3, thicken the webs to the floor) as part of repair.
2. **Resize ID errors are in `engine/shank.py` `resize_ring`, mostly when shrinking (US 5–7).** The head is rigid,
   so the error is the bore after the shank angles are spread. **a1** fails at every size, which points to a wrong
   head-sector or finger-hole detection on that ring. 23 of 27 rings pass all four sizes. Follow-up issue.
3. **03.stl crashes natively (SIGSEGV)**, in a C extension (manifold3d, CadQuery/OCC or rtree). The runner isolates
   it, so it costs only that row. Follow-up issue.

## Per-file table

Castability reasons are cut to 60 characters; the full rows are in `results.json` on release `phase1-exit`.

| File | Watertight | Castability | Ring ID (mm) | US 5 ID err / head dev | US 7 ID err / head dev | US 9 ID err / head dev | US 12 ID err / head dev | Pass |
|---|---|---|---|---|---|---|---|---|
| 01.stl | True | WARN: flow: warn | 18.00 | +0.000 / 9.1e-16 | +0.000 / 1.9e-16 | -0.001 / 1.7e-16 | -0.002 / 1.5e-16 | ✅ |
| 011.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | 17.93 | +0.091 / 1.8e-15 | +0.086 / 6.4e-17 | -0.005 / 1.6e-15 | +0.031 / 2.2e-15 | ❌  |
| 02.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 03.stl | — | — | not a ring | — | — | — | — | ❌ child exited -11:  |
| 1 (154) (1).stl | True | PASS | 17.27 | +0.002 / 4.9e-16 | -0.000 / 7.2e-16 | +0.002 / 4.5e-16 | +0.002 / 4.6e-16 | ✅ |
| 1 (158).stl | True | WARN: thickness: warn | 16.67 | +0.069 / 7.9e-16 | -0.000 / 8.9e-16 | -0.005 / 4.4e-16 | +0.002 / 4.5e-16 | ❌  |
| 1 (168).stl | True | WARN: flow: warn | 17.29 | +0.001 / 9.1e-16 | -0.000 / 1.9e-16 | -0.003 / 4.8e-18 | -0.004 / 1.4e-16 | ✅ |
| 1 (173).stl | True | PASS | 17.28 | +0.005 / 4.6e-16 | -0.001 / 1.4e-16 | +0.004 / 5.0e-16 | +0.002 / 2.2e-16 | ✅ |
| 1 (180).stl | True | WARN: flow: warn | 17.25 | +0.005 / 2.7e-16 | -0.001 / 3.0e-16 | -0.000 / 2.5e-16 | -0.000 / 4.5e-16 | ✅ |
| 1 (188).stl | True | WARN: thickness: warn; flow: warn | 17.23 | +0.007 / 3.2e-16 | -0.004 / 6.5e-16 | -0.006 / 4.5e-16 | -0.000 / 9.1e-16 | ✅ |
| 1 (190).stl | True | WARN: flow: warn | 16.54 | +0.003 / 4.8e-16 | +0.000 / 6.2e-16 | -0.000 / 8.0e-16 | -0.001 / 1.8e-15 | ✅ |
| 1 (193).stl | True | WARN: clearance: warn | 17.22 | +0.035 / 1.2e-16 | +0.004 / 7.5e-16 | +0.005 / 7.3e-16 | +0.009 / 5.3e-16 | ✅ |
| 1 (230).stl | True | PASS | 17.23 | +0.007 / 5.6e-16 | +0.003 / 8.2e-16 | -0.000 / 8.1e-16 | +0.003 / 9.0e-16 | ✅ |
| 1 KOCANLi.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 1.stl | True | FAIL: thickness: fail; flow: warn; print: warn (features below 0.2 | 18.98 | +0.004 / 1.1e-15 | +0.003 / 1.7e-15 | -0.009 / 1.8e-15 | -0.016 / 1.8e-15 | ❌  |
| 12#10010P.stl | True | FAIL: flow: warn; clearance: fail | not a ring | — | — | — | — | ❌  |
| 122 with casting supports, printing supports.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 122.stl | True | PASS | 14.14 | +0.092 / 1.8e-15 | +0.070 / 1.9e-15 | +0.046 / 1.9e-15 | +0.007 / 3.6e-15 | ❌  |
| 20.stl | True | FAIL: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| 3alola-earning1-without.stl | True | WARN: flow: warn | not a ring | — | — | — | — | ✅ |
| 3alola-earning1.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| 5 (7).stl | True | WARN: thickness: warn; flow: warn | not a ring | — | — | — | — | ✅ |
| 50.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| 51.stl | True | WARN: thickness: warn; flow: warn; print: warn (features below 0.2 | not a ring | — | — | — | — | ✅ |
| 91.stl | True | FAIL: thickness: warn; flow: fail; print: warn (features below 0.2 | not a ring | — | — | — | — | ❌  |
| a1.stl | True | WARN: flow: warn | 16.83 | +1.146 / 1.8e-15 | +0.152 / 2.0e-15 | +0.143 / 1.8e-15 | +0.132 / 1.8e-15 | ❌  |
| ADCAD-323.stl | True | WARN: thickness: warn; flow: warn | 18.16 | +0.001 / 9.5e-16 | +0.001 / 9.4e-16 | -0.002 / 9.5e-16 | -0.003 / 1.1e-15 | ✅ |
| dragon.stl | True | FAIL: thickness: fail; flow: fail; print: warn (features below 0.2 | 15.64 | +0.002 / 5.6e-16 | +0.024 / 5.2e-16 | +0.023 / 1.1e-15 | +0.022 / 2.0e-15 | ❌  |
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
| TAKIM 6 R.stl | True | WARN: thickness: warn; flow: warn | 18.48 | +0.020 / 8.9e-16 | +0.017 / 6.9e-16 | -0.015 / 8.3e-16 | -0.037 / 1.4e-15 | ✅ |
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
