# Production detail: is the STL as detailed as a designer's file? (ledger #57, issue #280)

**Status: in progress.** Metrics, calibration, the end of the light STL, the CAD tessellation standard, launch-gate
part C's "detail" axis and the blind re-run (§6: all four blind STLs pass the designer floor and the printer's chord and
detail-edge bars) are done. The Tripo skin's turn is #312's finish wiring; the rebuilt-CAD tessellation waits on #194.

The founder's words: "4-5 MB files are not detailed". No designer or factory may call the STL a sketch or say it
won't print.

## 1. The metrics (`engine/detail_metrics.py`)

| Metric | What it measures | Better |
|---|---|---|
| `faces`, `stl_mb` | Size of the binary STL | — |
| `faces_per_mm2` | Tessellation density over the whole surface | higher |
| `chord_um` p95 / max | How far the facets sag from the smooth surface they approximate, per pair of adjacent facets: curvature across the shared edge × the facet's extent across it, squared, / 8. Designed creases (> 40°) are excluded. | lower |
| `turn_deg` p95 | Turning angle between smooth neighbours: the tessellation's angular tolerance | lower |
| `detail_edge_mm` p95 / max | Facet size across the curvature on fine detail (local radius ≤ 1 mm: beads, prong tips, milgrain, scroll ends). A long side along a straight ruling is not counted. | lower |
| `resolvable_mm` | Smallest feature the facets can carry: 3 edges across at the p95 detail edge | lower |
| `chord_error_vs(mesh, sdf)` | Exact distance to a known CAD surface, sampled on the faces. For tests and CAD parts. | lower |

**Validation against known answers** (`engine/test_detail_metrics.py`):
- On a faceted cylinder, the chord estimate is exact on the curve, and reads up to 1.5× on the triangulated sides.
- On a sphere it reads 0.6× the exact `chord_error_vs`. So the estimator stays within 2× of the truth, and it is the
  same estimator on both sides of every comparison.
- A box (creases only) reads 0 chord error and no fine detail.
- A coarse Ø0.45 bead fails the printer bar; a fine one passes.
- A 10× decimated copy of a file is "worse" than the file on density and chord error.

## 2. Calibration on the designer STLs (training-data-v1, all 11 files)

| File | Extent mm | Faces | MB | faces/mm² | chord p95 µm | turn p95 ° | detail edge p95 mm | resolvable mm |
|---|---|---|---|---|---|---|---|---|
| 1 KOCANLi | 24 × 45 × 8 | 192,000 | 9.16 | 142 | 20.4 | 25.16 | 0.2567 | 0.77 |
| 91 | 198 × 18 × 5 | 200,004 | 9.54 | 15 | 56.31 | 26.44 | 0.5566 | 1.67 |
| TAKIM 6 R | 24 × 31 × 24 | 314,884 | 15.01 | 108 | 30.62 | 35.84 | 0.326 | 0.978 |
| 51 | 126 × 90 × 7 | 647,176 | 30.86 | 132 | 16.41 | 25.77 | 0.3923 | 1.177 |
| 50 | 136 × 82 × 6 | 647,500 | 30.88 | 135 | 18.46 | 25.98 | 0.4052 | 1.215 |
| 20 | 54 × 18 × 9 | 966,830 | 46.1 | 255 | 10.83 | 31.14 | 0.1739 | 0.522 |
| TAKIM 6 | 63 × 40 × 52 | 1,536,484 | 73.27 | 142 | 28.41 | 36.26 | 0.2979 | 0.894 |
| 5 (7) | 26 × 17 × 28 | 1,629,982 | 77.72 | 457 | 2.29 | 13.57 | 0.0848 | 0.254 |
| EE2 | 74 × 11 × 34 | 1,636,788 | 78.05 | 200 | 7.67 | 26.15 | 0.1315 | 0.394 |
| EE1 | 74 × 11 × 34 | 1,650,130 | 78.68 | 200 | 7.72 | 26.06 | 0.1337 | 0.401 |
| 011 | 41 × 42 × 34 | 2,276,534 | 108.55 | 230 | 19.25 | 27.87 | 0.2622 | 0.786 |
| **median** | | 966,830 | 46.1 | **142.2** | **18.46** | 26.15 | **0.2622** | **0.786** |

What this shows:
- **Designers ship 9–109 MB, 0.19–2.28 M faces.** CONVENTIONS step 8 ("decimate to ≤ 300–500k faces") was wrong
  and is corrected. Export's caps (1 M faces, 50 MB) would have decimated 5 of these 11 designer files.
- **The designer floor is the median file** (`detail_metrics.DESIGNER`). The worst file, 91, is a 198 mm bracelet at
  15 faces/mm². Holding the engine only to that file would allow a sketch.
- **The printer bar is stricter than most designers** (`detail_metrics.PRINTER`: chord p95 ≤ 10 µm, detail edge p95
  ≤ 0.1 mm). Only 5 (7) meets it; EE1/EE2 come close. That is the founder's "better than the most senior designer".
- `turn_deg` stays a reported number, not part of the grade: designer files run 13–36° at p95, from their small
  fillets.

## 3. The engine's files before this change (phase3-jobs-v3, H1/H2/H3/H6)

| File | Faces | MB | faces/mm² | chord p95 µm | detail edge p95 mm | resolvable mm | Designer floor | Printer bar |
|---|---|---|---|---|---|---|---|---|
| H1 main | 830,578 | 39.61 | 689 | 0.72 | 0.0294 | 0.088 | pass | pass (turn 7.5°) |
| H1 **light** | 100,000 | 4.77 | **83** | 10.22 | 0.1296 | 0.389 | **FAIL** density | FAIL |
| H2 main | 566,054 | 26.99 | 1261 | 0.92 | 0.0478 | 0.143 | pass | pass (turn 7.5°) |
| H3 main | 868,286 | 41.40 | 1710 | 0.10 | 0.0090 | 0.027 | pass | pass |
| H3 light | 100,000 | 4.77 | 197 | 6.05 | 0.1017 | 0.305 | pass | FAIL |
| H6 main | **118,912** | 5.67 | 155 | 4.17 | **0.1212** | 0.363 | pass | **FAIL** detail edge |
| H6 light | 100,000 | 4.77 | 131 | 5.20 | 0.1334 | 0.400 | FAIL density | FAIL |

What this shows:
- **The 5 MB light STL is what the founder saw.** It is the only file below the designer floor, so it is dropped.
- **H6's main STL is a sketch-sized file** (119k faces, detail edge 0.12 mm). Its job report traces it to two
  reductions:
  - `symmetry` decimated the 1.0 M-face repaired mesh to 499,992 faces (its 500k budget);
  - `rebuild` replaced the head with CAD tessellated at 118,912 faces.
- The marching-cubes Tripo meshes (H1/H2/H3) are dense, so they pass on density. But density is not finish:
  `engine/finish_metrics.py` judges their noise.

## 4. What changed, and what is next

**Done (this PR)**
- `export.deliver` writes no light STL and never decimates. A mesh over `face_cap` (now 5 M) is refused, not
  reduced; `file_size_cap_mb` is 250.
- When a chosen printer's upload form is too small, the manifest says to send the full STL by link or zipped.
- Every manifest carries `detail`: these metrics, `printer_ready`, and `designer_floor`.
- Every deliverable face budget is now `detail_metrics.DELIVER_FACES` = 3 M, above the largest designer file. That
  covers `repair.repair`, `symmetry.mirror_average`, `seats.apply_settings`, and `parts` PAVED_FACES (1.5 M a
  part). Only `repair.decimate_clean`'s guarded reduction runs above it.
- CONVENTIONS step 8 is corrected.

**CAD tessellation standard (run 2)**
- `detail_metrics.CAD_CHORD_MM` 0.005 / `CAD_ANG_DEG` 5 / `CAD_MIN_EDGE_MM` 0.05, with `segments(r, sweep)` for any arc
  built in code. On small radii (beads, milgrain) the 5° bound may relax to facets ≤ 0.05 mm wide, half the printer's
  detail edge, while the sag stays ≤ 5 µm.
- `detail_metrics.cad_quality()` runs at import and sets manifold3d's implicit circles (a sphere, cylinder, revolve
  or round offset with no explicit count) to that standard. Its defaults (10°, 1 mm edges) made a Ø0.4 bead 4 facets
  round and a Ø1 sphere 8. Implicit circles stop at 72 facets, so an r 8.6 circle with no count sags 8 µm; the
  engine's bands pass explicit counts (channel band 360, bypass bore 256).
- Melee seats and bead pins (`seats.MELEE_TESS`): 0.3 rad → the standard. Findings (`findings.TESS_ANG`): 0.15 rad →
  5°. Channel-band milgrain: 12 facets → `segments` (24 at Ø0.35).
- Pavé tile dome (`pave_dome.tile_section`): the arch is sampled by tangent direction, not by its parameter. At 32
  even steps its 0.6 mm shoulders had 7–16° facets 0.13–0.21 mm wide.

Measured on the designer's pavé dome (a1 parameters, ID 16.56, 174 stones, 372 beads; local, 4 cores):

| Build | Faces | MB | faces/mm² | chord p95 µm | turn p95 ° | detail edge p95 mm | resolvable mm | Peak RSS | Time |
|---|---|---|---|---|---|---|---|---|---|
| dome body, before | 63,760 | 3.0 | 45 | 3.25 | 6.95 | 0.164 | 0.49 | | 0.4 s |
| dome body, arch by tangent | 66,986 | 3.2 | 47 | 4.37 | 5.10 | 0.146 | 0.44 | | 0.4 s |
| paved, melee 0.3 rad (before) | 399,084 | 19.0 | 225 | 3.09 | 9.71 | 0.056 | 0.17 | 1.0 GB | 4 s |
| **paved, CAD standard** | 1,098,316 | 52.4 | 620 | **1.00** | 8.04 | **0.026** | **0.08** | 2.3 GB | 19 s |

What this shows:
- With the standard, the delivered dome is over 4× the designer median's density, and its chord error is 18× lower.
  Its smallest resolvable feature is 0.08 mm against the designer median's 0.79 mm.
- The bare dome body is never delivered without its pavé. Its remaining detail-edge reading (0.146) comes from two
  places, and neither is a tessellation tolerance. One is the diagonals of 0.3 mm extrusion quads. Refining to 0.1 mm
  triples the faces and leaves the reading at 0.144. The other is boolean slivers where the slits and cavities cut it.
- `turn_deg` p95 stays near 8° on the paved dome. The seat cutter alone reads 3.2° and a bead 3.4°, so the remainder
  is the seams where the seat cones and pins meet the curved dome. Those are real intersection edges, not facets of a
  curve. The printer bar's turn limit therefore needs to leave out boolean seams before it can grade a whole job; it
  grades single CAD parts today.
- Cost: 2.7× the faces and 2.3× the memory of the 0.3 rad melee. That is well inside `DELIVER_FACES` (3 M) for a
  174-stone field. A field of more than ~450 melee would reach the budget, where `repair.decimate_clean`'s guarded
  reduction takes over.
- Whole-suite cost: all 84 test files pass. `test_nonring` runs every non-ring job end to end, and is the heaviest:
  6.8 GB peak and 655 s on main, 10.3 GB and 1012 s on the standard. That is 1.5×, still inside CI's 16 GB runner,
  which runs tests one at a time. `trimesh.contains` is not usable on the dense meshes: 174 points on the 1.1 M-face
  dome took ~14 GB. `test_pave_dome` now tests inside-ness by manifold3d ray parity, at 2.7 GB. The engine itself
  only uses shapely's 2-D `contains`.

**Next (resume here)**
1. Rebuilt-CAD tessellation on #194's `engine/rebuild.py` (branch `claude/rebuild-194`, not merged). H6's whole
   ring is rebuilt there at 118,912 faces, with explicit coarse counts: spheres 32, cylinders 48, `_revolve` 192.
   Once it merges, those counts move to `detail_metrics.segments`. The main-path builders are done (above).
2. ~~`parts.PAVE_FACES`~~ done: measured and raised to 500k (§5). Left from it:
   - `multipart_bench.sculpted_part` caps the whole Tripo copy at 500k before it trims the head out, so CB17's head is
     109k faces and reads over the printer bar (§5). Its 500k cap should follow `DELIVER_FACES`, then the head gets a
     measured run.
   - `detail_metrics` should grade the Tripo-kept sculpt apart from the CAD parts, so dense beads cannot hide a coarse
     sculpt.
3. ~~Re-run H1/H2/H3/H6~~: done, §6. The skin's turn is #312.
4. Launch-gate part C axis `detail` is in (`tools/launch_gate_c.py`): `measure_piece` records `detail_metrics.measure`
   on both sides and `compare` grades `not_worse`, with the engine's `printer_ready` alongside. Results stored before
   the axis fail it as "could not verify", so the next part C run re-measures. Still to do: blind designs graded with
   `floor_check`, and 100 % zoom renders of the finest details on the job sheet.
5. Mesh-based STEP/IGES (on request) is still reduced to 20k faces (`printers.STEP_FACES`), at 2.5 kB a triangle.
   A full-detail STEP needs real B-rep CAD (FULL-CAD track A).

## 5. Bead pins at the standard's small-radius relaxation, and the sculpted pavé budget (#280 item 2)

**Found.** The CAD standard lets small radii relax the 5° bound to 0.05 mm facets (`segments`), but bead pins went
through CadQuery's angular deflection alone (`seats.MELEE_TESS`, 5°). A Ø0.4 bead came out 72 facets round, at
5,770 faces. On CB16's paved panther head (320 stones, 496 beads), the beads alone were 2.84 M faces. That is 9× the
sculpt they sit on. The pavé booleans then needed 6 GB at a 200k sculpt, and 13.9 GB at the undecimated 324k sculpt,
where the cloud session's cgroup OOM-killed them.

**Changed**
- `detail_metrics.cad_tess(r)` and `seats.bead_tess(bead_d)` give chord 5 µm, with 5° relaxed to `CAD_MIN_EDGE_MM / r`.
  Every bead pin of a pavé field uses it: `seats.pave_field`, `surface_pave`, `parts` and `pave_dome`.
- Seat cutters stay at 5°. Their cone is r ≈ 0.5, and the relaxation there would give 0.11 mm facets, over the
  printer's 0.1 mm detail edge.
- `detail_metrics.measure` adds `turn_wide_deg`: the turn over facets wider than the printer's detail edge.
  `printer_ready` grades that one, since a turn between facets narrower than the printer resolves cannot print.
  Measurements stored without it are graded on `turn_deg`, the stricter number.
- `parts.PAVE_FACES` goes from 200k to 500k, the engine's mesh budget that `multipart_bench.sculpted_part` already
  applies. The kept sculpt (its back, the face, the unpaved band) is delivered, so it is no longer decimated below
  that budget.

| Bead | Faces | chord p95 µm | detail edge max mm |
|---|---|---|---|
| Ø0.40 at 5° (before) | 5,770 | 0.14 | 0.013 |
| Ø0.40 at `bead_tess` | 794 | 1.3 | 0.038 |
| Ø0.35 at `bead_tess` | 746 | 1.0 | 0.032 |
| Ø0.50 at `bead_tess` | 1,260 | 0.8 | 0.035 |

**Measured.** Cached bench meshes, 0 credits, one process at a time, 4 cores. The paved head is from
`multipart_bench.sculpted_part`, which runs pavé, face features and castability on the head. The measurement script
is in the issue comment.

| Run | Sculpt faces into the pavé | Stones | Head faces | Pavé s | Pavé peak GB | Whole peak GB | faces/mm² | chord p95 µm | detail edge p95 mm | resolvable mm | Castability |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CB16, 5° beads, budget 200k | 199,950 (decimated) | 320 | 1,420,346 | 396 | 6.0 | 8.1 | 360 | 2.84 | 0.057 | 0.17 | warn |
| CB16, 5° beads, budget 500k | 324,136 | — | — | — | **OOM at 13.9** | — | — | — | — | — | — |
| CB16, `bead_tess`, budget 200k | 199,950 (decimated) | 320 | 856,550 | 157 | 2.5 | 5.1 | 217 | 6.94 | 0.091 | 0.27 | warn |
| **CB16, `bead_tess`, budget 500k** | **324,136** | 317 | 987,228 | 207 | **3.6** | **6.2** | 251 | **5.09** | 0.091 | 0.27 | warn (same checks) |
| CB17, 5° beads (sculpt 109k: no budget applies) | 109,018 | 89 | 512,920 | 59 | 2.1 | 2.4 | 442 | 4.20 | 0.087 | 0.26 | warn |
| CB17, `bead_tess` | 109,018 | 89 | 339,560 | 57 | 2.2 | 2.2 | 293 | **11.5** | **0.124** | 0.37 | warn (same checks) |
| Designer pavé dome (§4), 5° beads | — | 174 | 1,098,316 | 19 | 2.3 | | 620 | 1.00 | 0.026 | 0.08 | |
| Designer pavé dome, `bead_tess` | — | 174 | 560,946 | 4.3 | 1.2 | | 317 | 3.15 | 0.035 | 0.11 | |

What this shows:
- Beads at the standard's relaxation cut the paved head's peak memory 2.4× and the pavé time 2.5×. That makes the
  undecimated sculpt affordable, at 6.2 GB on CI's 16 GB runner, where before the same run was OOM-killed.
- The CAD parts stay far inside the printer's bar: every bead has chord ≤ 1.3 µm and facets ≤ 0.038 mm, and the dome
  reads 3.15 µm / 0.035 mm. CB16 does too, at 5.09 µm / 0.091 mm. Every piece stays inside the designer median
  (0.26 mm detail edge, 18.5 µm chord).
- **CB17 now reads over the printer bar**: chord p95 11.5 µm, detail edge p95 0.124 mm. Its beads did not get coarser.
  The whole-mesh p95 is a mixture, and the 5,770-face beads had been outvoting a coarse sculpt. CB17's head is
  109k faces, because `multipart_bench.sculpted_part` caps the whole Tripo copy at 500k before it trims the head out
  (keep_y) and segments it. A p95 over every edge can be bought with dense beads, so the gate should also grade the
  kept sculpt on its own (next, below).
- With 7× fewer bead faces, the sculpt's own facets weigh more in every whole-mesh p95. Against the decimated sculpt,
  CB16's undecimated one improves chord p95 from 6.94 to 5.09 µm.
- `turn_wide_deg` reads 34–40° on every paved piece, at both budgets and on the CAD dome. Those wide facets are the
  boolean seams and the Tripo sculpt's own marching-cubes facets, not a tessellation tolerance. So the printer bar's
  turn grade still applies only to single CAD parts (§4). For the sculpt, finish is `engine/finish_metrics.py`'s
  job.
- The castability verdict and its failing checks (thickness, flow and print warnings) are the same at both budgets.


## 6. The blind jobs on this branch (H1/H2/H3/H6, #280 item 3)

The four Phase 3 blind jobs were run locally in a cloud session (4 cores, 15 GB), one at a time. Each used its three
cached Phase 0/0b GLBs, the recorded reading and `--budget 0` (0 Tripo credits). The delivered STL is graded by its
manifest's `detail` block. Renders are the offline stub, and the STL path is the one CI runs. `faces` per step is now
in every job report (`job.Steps`, `[job] … N faces`), so a reduction of the deliverable can be traced.

| Job | Faces | MB | faces/mm² | chord p95 µm | turn p95 ° | detail edge p95 mm | resolvable mm | Designer floor | Printer bar | Peak RSS | Time |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H1, phase3-jobs-v3 (#194's rebuild overlay) | 830,578 | 39.6 | 689 | 0.72 | 7.5 | 0.029 | 0.088 | pass | pass | | |
| H1, this branch, finish at 5 µm | 382,840 | 18.3 | 263 | 9.08 | 28.4 | **0.128** | 0.383 | pass | **fail** edge | 10.2 GB | 17 min |
| **H1, this branch, finish at 1 µm** | **663,640** | 31.6 | 455 | **6.15** | 25.0 (wide 16.8) | **0.079** | 0.238 | pass | edge ✓ chord ✓ | 10.3 GB | 16 min |
| H2, this branch | 747,836 | 35.7 | 1596 | 4.53 | 25.1 | 0.052 | 0.157 | pass | edge ✓ chord ✓ | 6.2 GB | 15 min |
| H3, this branch | 837,554 | 39.9 | 1770 | 4.27 | 25.1 | 0.046 | 0.138 | pass | edge ✓ chord ✓ | 6.4 GB | 9 min |
| H6, phase3-jobs-v3 (#194's rebuild overlay) | 118,912 | 5.7 | 155 | 4.17 | | 0.121 | 0.363 | pass | fail edge | | |
| H6, this branch, finish at 5 µm | 366,858 | 17.5 | 416 | 8.74 | 28.4 | **0.116** | 0.348 | pass | **fail** edge | 8.5 GB | 18 min |
| **H6, this branch, finish at 1 µm** | **609,850** | 29.1 | 692 | **6.02** | 25.3 (wide 18.6) | **0.071** | 0.212 | pass | edge ✓ chord ✓ | 8.1 GB | 17 min |

The phase3-jobs-v3 rows ran the unmerged #194 `rebuild` step, which replaces the ring with CAD. On main the ring
keeps the Tripo form (`shank` mode `fit`), so H1's v3 row is a different construction, not a regression.

**Found: a hidden 69 % reduction of every job with detected pavé fields.** The per-step face counts showed H1 going
repair 1,688,264 → symmetry 1,217,096 → shank 1,176,506 → **seats 370,942**. `complex_seats.finish` runs on every
job whose `seat_detect` finds pavé fields (H1 and H6, not H2/H3). It merged the boolean slivers with a manifold3d
`simplify(0.005)` over the whole mesh. On a dense marching-cubes skin, 5 µm collapses most of the facets:

| `simplify` on H1's shank-step mesh (1,176,506 faces) | Faces | Volume change | chord p95 µm | detail edge p95 mm |
|---|---|---|---|---|
| 1 µm | 746,232 | −2e-6 | 5.36 | 0.077 |
| 2 µm | 625,828 | −8e-6 | 6.10 | 0.090 |
| 5 µm (before) | 405,568 | −8e-5 | 8.77 | 0.129 |

**Changed.** `complex_seats.FINISH_EPS = (0.001, 0.005, 0.01)`. It takes the finest tolerance whose result
castability reads as a closed solid. 1 µm is the engine's own sliver convention (lighten `simplify_mm`,
`parts.SLIVER_MM`). `test_seat_detect` checks that the melted-cap field welds closed at 1 µm. On H1 and H6 the
1 µm merge welded closed. The castability verdict and its failing checks (thickness and flow warnings) are the same as
at 5 µm, and peak memory is unchanged.

What this shows:
- **All four blind STLs are inside the designer median, and all four pass the printer bar on surface accuracy
  (chord ≤ 10 µm) and detail edge (≤ 0.1 mm).** They are 29–40 MB at 0.61–0.84 M faces, against the 5 MB light STL
  the founder saw.
- **The one printer grade they fail is turn.** It reads 25–28° at p95 (16.8–18.6° over printer-wide facets), and it is
  uniform over head, shoulders, shank and bore. On H6, by region: head 26.3°, shoulders 32.3°, shank 27.7°, bore 24.1°.
  That is the Tripo skin's marching-cubes terracing, because in `fit` mode the shank is the AI mesh too. No
  tessellation tolerance can remove it. The house polish is `engine/finish.py`, which no step of `job.py` calls on
  main. Applied to H6's 5 µm STL as a test, it gave chord 8.7 → 2.5 µm, detail edge 0.116 → 0.053 mm and turn
  28 → 22°, at 1.47 M faces, 23 min and 5.4 GB. Wiring it into the job, with a turn bar that leaves out designed
  features and boolean seams, is #312.

## 7. 100 % zoom crops of the finest detail on the job sheet (#280 item 4)

The issue asks for 100 % zoom renders of the finest details on the job sheet, so a factory can see what the printer
gets before it prints.

**Built**
- `detail_metrics.measure(mesh, spots=n)` adds `finest`, which locates the finest detail:
  - It takes every fine pair (curvature radius ≤ 1 mm and ≥ 0.1 mm; below 0.1 mm the radius is a boolean sliver or a
    seam, not a feature) and groups them in 2 mm cells.
  - Cells are ranked by Σ 1/r, so many small radii come first: beads, prong tips, milgrain, scroll ends.
  - Neighbours of a chosen cell are skipped, so the crops show different places.
  - Each spot records its centre, its viewing normal (the mean face normal, or the direction from the centroid where
    the normals cancel round a bead), the median radius, the number of pairs and the detail edge p95 there.
  - It costs no second pass: the curvature arrays are the ones `measure` already builds.
- `export.detail_crops` renders each spot orthographically along its normal at a **fixed 100 % scale: 1 px = 10 µm**
  (the printer bar's surface accuracy), 400 px = 4 mm across.
  - Flat shading, so every facet the STL carries is visible. A 0.05 mm facet is 5 px.
  - Each crop has a 0.5 mm scale bar and the local radius and facet size.
  - The scale is the same on every job, so two crops compare by eye.
- `export.deliver` measures the cast STL with `spots=3` and writes `previews/detail_1..3.png`. They go onto the spec
  sheet PDF under **"Finest detail at 100 %"**, and into the manifest (`files.detail_crops`, `detail.finest`).
  A piece without curved detail under 1 mm radius (a plain band) gets none.

**Measured on the designer pavé dome** (§4–5, `bead_tess`, 560,946 faces; `analysis/detail_crops/pave_dome.py`):
- `measure(spots=3)` takes 2.3 s; the three crops take 0.7 s.
- All three spots land on pavé clusters: r 0.23 mm (the Ø0.46 bead pins), 8.5–9.2k fine pairs each, detail edge p95
  0.034–0.035 mm.
- The crops are `analysis/detail_crops/pave_dome_{1,2,3}.png`. At 100 % they show round bead domes, seat cones and
  light holes, and the facets read as smooth shading, with no visible polygon on any bead.

**Tests**
- `test_detail_metrics` §9: on a band with two clusters of Ø0.4 beads, the spots are the two clusters, in different
  cells, with r ≈ 0.2 and the outward normal. A box has none.
- `test_export`: a Ø0.4 bead is 40 ± 2 px across in its crop. A delivered band with a bead cluster gets its crop on the
  beads, in `previews/` and in the manifest. The bar ring gets none.
- `test_printers`: the manifest's file list now includes `detail_crops`.

## 8. The kept sculpt graded on its own, and the bench at the deliverable budget (#280, residuals of §5)

**Changed**
- `detail_metrics.measure(mesh, regions={name: face mask})` reports the same numbers for each region, over the facet
  pairs with both faces in it. `printer_ready` grades the whole mesh and every region, and names the region in each
  fail. Dense CAD beads can no longer buy a coarse sculpt a passing whole-mesh p95.
- `detail_metrics.kept_mask(mesh, reference)` marks the faces a paved sculpt kept unchanged from its Tripo reference:
  all three vertices sit on a reference vertex, within 0.1 µm. The rest, `changed`, is the beads, the seats and the
  sculpt triangles the cuts re-triangulated.
- `multipart_bench.sculpted_part` has two changes:
  - The Tripo GLB, where cached, is repaired again at `DELIVER_FACES`. Before, it read `bench_repaired_stl.zip`,
    whose meshes were repaired at the old 500k budget.
  - The pre-trim cap is `DELIVER_FACES`. CB17's head is the top 42 % of one of two copies, so a 500k mesh left it at
    109k faces.
  - The log records `detail` with both regions, `printer_ready` and the sculpt's `floor_check`.
  - `multipart.yml` fetches `${ID}.glb` from `bench-complex-v1` for CB16, CB17 and CB18.

**Measured: CB17's paved panther head**, cached mesh, 0 credits, `sculpted_part` alone
(`analysis/sculpt_detail/run_head.py`, results `CB17_old.json` and `CB17_new.json`). The same 89 + 3 stones are set,
and the open back takes the same volume (676.8 → 396.1 mm³), so the form is unchanged.

| Run | Sculpt into the pavé | Head faces | Region | faces/mm² | chord p95 µm | detail edge p95 mm | turn_wide p95 ° | Printer bar | Designer floor | Time / peak |
|---|---|---|---|---|---|---|---|---|---|---|
| cached STL (500k) | 109,018 | 339,560 | whole | 293 | 11.5 | 0.124 | 39.9 | fail | | 154 s / 2.1 GB |
| | | | **sculpt** | **128** | 5.84 | **0.137** | **10.2** | **fail** (edge, turn) | **fail** (density 128 < 142) | |
| | | | changed | 450 | 14.2 | 0.070 | 39.9 | fail (chord, turn) | | |
| GLB at `DELIVER_FACES` (1.93 M) | 296,616 | 467,178 | whole | 402 | 2.28 | 0.067 | 39.9 | fail (turn) | | 359 s / 4.5 GB |
| | | | **sculpt** | **328** | **1.64** | **0.067** | **4.77** | **pass** | **pass** | |
| | | | changed | 470 | 14.6 | 0.063 | 39.9 | fail (chord, turn) | | |

What this shows:
- The bench's cached STL, not the job, made CB17's head a sketch. The sculpt failed the designer's median density
  (128 against 142 faces/mm²) and the printer's 0.1 mm detail edge. Repaired from the GLB at the deliverable budget,
  the kept sculpt passes every printer bar and the designer floor: chord 1.64 µm, detail edge 0.067 mm, turn 4.8°.
  The cost is 2.3× the time and 2.2× the peak memory, inside CI's 16 GB.
- **What still fails is the `changed` region**: 14–15 µm chord and 40° turn. These are the boolean seams where seat
  cones and beads meet the sculpt, and the sculpt triangles the cuts split (§5 found the same 34–40° on the CAD dome).
  The beads themselves pass (§5). Seam quality is a finish problem (`engine/finish.py`, #312), not a tessellation
  budget.
- Graded as one mesh, the old head's chord p95 (11.5 µm) blamed neither region clearly. Graded apart, the sculpt's
  failure and the seams' failure are separate findings with separate owners.

**Tests:** `test_detail_metrics` §10. About 145 Ø0.4 beads are unioned onto a coarse Ø12 sphere. The whole mesh reads
a chord p95 of 2.8 µm and passes. The kept sculpt alone reads 15.2 µm and fails, and `printer_ready` names
`sculpt: chord`. The whole-mesh numbers are unchanged by `regions`.

## 9. A turn bar that leaves out designed edges and boolean seams (#312 item 3)

**Changed**
- `detail_metrics.measure` reports `turn_surface_deg`: `turn_wide_deg` over the facet pairs off the piece's
  **feature lines**. `printer_ready` grades it. Measurements stored before it are still graded on `turn_wide_deg`,
  or on `turn_deg` if that is all they have.
- A feature line is a chain of edges with four properties:
  - each edge turns more than `SEAM_DEG` (8°);
  - each edge turns at least `SEAM_RATIO` (2.5×) as much as the lower other edge of each face beside it, so it is a
    ridge with smooth surface on both sides;
  - the chain is at least `SEAM_MIN_MM` (0.3 mm) long, with at most `SEAM_BRANCH` (15 %) branch points;
  - it runs on through at least one vertex, and 80 % of its vertices bend it less than `SEAM_BEND_DEG` (30°). It is a
    curve, not a zigzag.
- Pairs that touch a feature line are left out. Seat rims, a bead's foot and the seam of a boolean all qualify.
- There is no upper angle limit. The pavé seat rims turn 39.5–40.5°: the pavilion angle, split by the 40° crease
  threshold.
- `features` records the count, the total length, and the share of smooth pairs left out. When the lines touch more
  than half the smooth pairs (`SEAM_MAX_SHARE`), they are a regular tessellation's rows, not features. The bar then
  falls back to `turn_wide_deg` (`used: false`).

**Calibrated against known answers** (`test_detail_metrics` §11; real meshes in `detail_turn/calibration.json`,
`detail_turn/calibrate.py`; 0 credits):

| Mesh | Faces | turn p95 ° | turn_wide ° | **turn_surface °** | Lines | Share left out | Printer turn |
|---|---|---|---|---|---|---|---|
| two unioned Ø10 spheres (seam ⌀ known) | 3,512 | 4.95 | 4.91 | 4.91 | 1, 30.75 mm (true 30.78) | 7 % | pass |
| sphere, vertex jitter 0.01 / 0.02 / 0.04 mm | 2,592 | 8.1 / 12.3 / 21.3 | same | within 0.5° | | < 10 % | fail, as it should |
| marching-cubes skin (0.1 mm voxels) | 107,544 | 13.3 | 13.9 | within 0.5° | | | fail |
| **designer pavé dome**, CAD standard (§4) | 831,688 | 7.83 | **39.8** | **5.00** | 581, 3,592 mm | 25 % | **pass** |
| **H6 raw Tripo skin** (phase3-jobs-v2) | 336,106 | 28.8 | 24.0 | **24.05** | 708 | 4.5 % | fail |
| designer 011.stl | 2,276,534 | 27.9 | 34.8 | 35.0 | | 1.8 % | fail |
| designer 1 KOCANLi | 192,000 | 25.2 | 33.6 | 33.9 | | 2.4 % | fail |
| designer 20 | 966,830 | 31.1 | 29.0 | 29.9 | | 15 % | fail |
| designer 5 (7) | 1,629,982 | 13.6 | 24.4 | 24.4 (fallback) | 2,822 | 85 %, rows | fail |
| designer 50 / 51 | 647,500 / 647,176 | 26.0 / 25.8 | 27.8 / 27.8 | 27.8 / 27.8 | | 14 / 15 % | fail |
| designer 91 | 200,004 | 26.4 | 28.2 | 28.7 | | 16 % | fail |
| designer EE1 / EE2 | 1,650,130 / 1,636,788 | 26.1 / 26.2 | 23.7 / 23.5 | 25.4 / 25.3 | | 11 % | fail |
| designer TAKIM 6 R / TAKIM 6 | 314,884 / 1,536,484 | 35.8 / 36.3 | 36.0 / 36.3 | 36.0 / 36.3 | | < 1 % | fail |

`measure` takes 0.4–12 s on these meshes, at a 5.4 GB peak over the 2.28 M-face 011.stl.

What this shows:
1. **The seams were the whole of the CAD dome's turn failure.** Off its feature lines the paved dome is at the CAD
   standard: 5.0°, with the printer bar now passing on every axis. The wide 40° pairs were long dome facets meeting
   the seat rims at the pavilion angle, which is a designed edge.
2. **Noise is never hidden.** On H6's raw skin, the jittered spheres and the marching-cubes skin, `turn_surface` is
   within 0.5° of `turn_wide`. Terracing has no smooth sides and zigzags, so it forms no feature lines. A Tripo skin
   cannot pass by being called seams.
3. **No designer file comes near a 5° turn, seams or not.** The 11 designer STLs read 24–36° at p95. Their Rhino or
   Matrix meshes use a coarse angle tolerance on small radii, and those facets are wider than 0.1 mm. Their median is
   28.7°, and H6's raw skin (24°) is already under it. So turn measures how finely a mesh is tessellated, not how
   clean the surface is. The skin's quality, terracing against a fair surface, is graded by
   `engine/finish_metrics.py`. The 5° turn bar stays as the engine's own CAD standard: the CAD parts meet it, and so
   does the paved dome now. It is not a designer floor, so `floor_check` does not grade turn.
4. **Consequence for #312:** a finished Tripo skin (H6 20°, H1 19.6°, `FINISH_RESULTS.md` §7) will keep failing the
   5° turn bar, as every designer file does. The done-criteria in #312 are that finish is applied, the guards pass
   and the metrics are recorded, so this is not a blocker. Delivered manifests now carry `turn_surface_deg` and
   `features` in their `detail` block, so the job re-runs (H2/H3, the CB subset) record it with no extra step.
