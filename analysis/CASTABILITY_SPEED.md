# Castability: memory, time and a seed-stable verdict (issues #376, #368)

`engine/castability.py` crashed CB18 (a 4.2 M-face textured chandelier earring) inside `lighten` on a 15 GB
session (#376). It took up to 755 s and 14 GB on big designer files (#368). Its verdict on H1's CAD build also
changed with the sample seed. This note covers what was changed and the measurements that show the results stayed
the same.

All runs: one 4-core / 15 GB Claude session, one file at a time, cached meshes, 0 Tripo credits, no workflow.
The "before" times come from the committed calibration reports (`castability/out`). Those were run 2 files in
parallel, so the speed-ups below are partly overstated.

## 1. Where the memory and the time went

| Stage (main's engine) | What it cost |
|---|---|
| Repair-lite on a caller's valid solid | 94 s and 6.7 GB on a closed 4.4 M-face mesh: weld + split + one manifold3d solid per shell, rebuilt from triangles the caller already held as a valid `Manifold` (lighten, `job.step_castability`). |
| Memory left after `analyse` returned | 3.5 GB on CB18. The per-body trimesh copies (cached triangles, normals, centres of every face) and the union mesh hold reference cycles, so they stayed alive until the next garbage collection. |
| Flow, 9 shifted cell grids | Each grid ran `np.unique(axis=0)` on 2.8–3 M sample rows and ~15 M sample-graph edges. This was ~60 % of the main thread on TAKIM 6 R and 327 s on 91.stl under contention. |
| Fine shrinking ball | Every ball started at the 3 mm cap. On a 0.25 mm sheet the first k-NN query was made from 2.75 mm past the far face (21 of 27 s on TAKIM 6 R). |
| Single-threaded numpy | Shrinking-ball steps (19 of EE1's 31 s), the sample graph's edge filter (11 s on 33 M edges). |
| Sealed-cavity search | A trimesh split of the whole union mesh: 12 of 011.stl's 14 s print check, plus another full-size copy of the mesh. |
| `lighten.versions` | Built every lightest candidate (each a full 4.2 M-face solid on CB18) and held them all while castability ran on each one. |

## 2. What changed

| Change | Output |
|---|---|
| `prepare_solid`: a caller's valid solid is the union itself. Its shells come from manifold3d's `decompose`; the same nested-shell, cavity and stone-placeholder rules apply (`_assemble`, shared with repair-lite); no boolean runs on it. An invalid caller solid still goes through repair-lite and `_solid_fallback`. | Same report as repair-lite (test: ball, sealed cavity) |
| Fine shrinking balls start at `min(3, 3 × nearest coarse ball + 0.5)`. The sparser coarse balls are never smaller. | Every radius equal on TAKIM 6 R (1.16 M samples) |
| Shrinking-ball steps, the sample graph's edge filter and the 8 extra flow grids run on every core. A sample's step reads only its own radius, and each grid is independent. | Bit-identical |
| Row-wise uniques replaced by one mixed-radix int64 key. Cell-graph edges deduplicated by CSR's counting sort. The sample graph's edges computed once for the 9 grids. | Bit-identical (cell graph compared field by field against main's) |
| The per-body meshes are dropped after sampling and their cycles collected. Sealed cavities come from the union's `decompose` (shells below −1e-15 mm³; a flat sliver reads ±1e-18). | Cavity lists as before: 20: 126 = 126, drnGNf 6 = 6, 50: 29 → 28 slivers of 0.0 mm³ |
| `lighten.versions` keeps a candidate only if it passes and is lighter, and drops each one as castability rejects it. | Same candidates, same order (test_lighten unchanged) |
| **Stratified samples** (`_sample_mesh`): systematic sampling along the cumulative face weights (every face gets the floor or ceiling of its expected count) and R2 low-discrepancy points inside each face. The seed only shifts both patterns. | Intended change: see §4 |

## 3. Results

### CB18 through lighten and castability (`tools/launch_gate`'s run of the guarded job, cached mesh)

| | main | this branch |
|---|---|---|
| lighten | SIGSEGV under a 13 GB cap / OOM-killed above 13.3 GB (#376); in this session OOM-killed at 13.9 GB in the lightest candidates | passes, 183 s (`versions` 115 s, process peak 8.5 GB) |
| castability in lighten (4.2 M faces, 1.5 M samples) | 43.6 s, process peak 11.4 GB | 17–20 s, 8.3–8.5 GB |
| job castability step (4.2 M faces, 3 M samples) | not reached | 19 s, process peak 5.7 GB, verdict WARN |
| process tree peak, the job through lighten and castability | > 13.9 GB, killed | **10.9 GiB (11.7 GB)** |

The job's peak is now set in lighten's `printer_guard` (`detail_metrics.measure` of the input and of both
versions), outside castability. CB18 was stopped at its render step; the brief covers lighten and castability.

### Big designer files (one file at a time, `max_points` 3 M)

| File | Faces | before (s) | after (s) | after peak |
|---|---|---|---|---|
| TAKIM 6 | 1,536,484 | 451 | 89 | 3.9 GB |
| EE2 | 1,636,788 | 343 | 97 | 3.9 GB |
| 011 | 2,276,534 | 334 | 107 | 4.2 GB |
| EE1 | 1,650,130 | 320 | 99 | 3.9 GB |
| 91 (198 mm bracelet) | 200,004 | 277 | 100 | 3.4 GB |
| TAKIM 6 R | 314,884 | 208 | 40 | – |
| 5 (7) | 1,629,982 | 99 | 44 | 2.3 GB |
| CB13 raw GLB | 1,965,364 | ~14 GB OOM (#368) | 93 | 6.4 GB (repair-lite on the open GLB; no closed solid → FAIL) |
| H4 raw GLB | 1,997,078 | 98 (main, this session) | 89 | 5.8 GB (main: 5.7) |

Every designer file is now ≤ 108 s and ≤ 4.3 GB. A raw Tripo GLB spends almost all of its time in repair-lite,
welding and capping open shells (85 of H4's 89 s, at most 6.4 GB); this work does not change that path. The
committed reports' 26.5 s for H4 predates later repair-lite changes: main's engine takes 98 s on it here.

### Calibration (`analysis/castability/calibrate.py`, all 47 proven designer files + 7 raw Tripo GLBs)

| | PASS | WARN | FAIL |
|---|---|---|---|
| Designer files, before → after | 4 → 3 | 43 → 44 | **0 → 0** |
| Raw Tripo GLBs, before → after | 0 → 0 | 0 → 0 | **7 → 7** |

Per-file rows: `castability/speed_376/calibration.json` (`castability/speed_376/compare.py <dir>` rebuilds the
table). One verdict changed: **1 (173)**, PASS → WARN, flow (a starved mass of 0.47 mm³, just under the 0.5 mm³
porosity line, became 1.96 + 1.22 mm³). On main's engine that file is PASS at seed 0 and WARN at seeds 1–4, so the
committed PASS was the seed-0 draw. Four designer files changed one check between pass and warn: STL... (mermaid)
thickness, ADCAD-323 print, 1 (188) and Ring008A1 thickness. On both engines those checks sit on a threshold and
flip with the seed (§4).

## 4. The verdict no longer depends on the seed

H1's knife-edge ring under the bezel bearing (track C, before `edb16b2`) is a 0.04–0.08 mm rim of about 5 mm² that
broke into thin patches. With random samples, how the ring broke up changed with the seed. At seed 0 one fragment
measured 2.017 mm², over `LARGE_WEB_MM2` = 2.0, so it was a web → FAIL. At seeds 1–4 every fragment stayed under
2 mm², so they were tips → WARN. With stratified samples the same ring reads as two webs of 2.67–2.76 mm² at every
seed, 0.7 mm² clear of the line.

| Build | seeds 0 1 2 3 4, main | seeds 0 1 2 3 4, this branch |
|---|---|---|
| H1 CAD, bezel knife edge (track C `edb16b2~1`) | fail warn warn warn warn | **fail fail fail fail fail** |
| H1 CAD, bezel fixed (track C `c2d0152`) | warn × 5 | warn × 5 |
| 1 (173) | pass warn warn warn warn | warn × 5 |
| 1 (158), 12#10010P, GLBR-0031, 03 | – | warn × 5 each |
| STL... (mermaid), ADCAD-323, 1 (188), Ring008A1 | warn × 5 each | warn × 5 each |

Data: `castability/speed_376/seeds.json`. `analyse(..., seed=k)` runs a seed directly.

**Accepted as is (coordinator, 28 Oct):** a single check can still move between pass and warn with the seed on a
feature that sits on its threshold. Main's engine already does this on 1 (188) and Ring008A1. On this branch the mermaid's thickness and
ADCAD-323's print check flip at seeds 0–1. No check moved to or from FAIL in any of these runs.
