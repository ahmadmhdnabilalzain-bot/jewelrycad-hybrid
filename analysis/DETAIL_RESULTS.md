# Production detail: is the STL as detailed as a designer's file? (ledger #57, issue #280)

**Status: in progress.** Metrics, calibration, and the end of the light STL are done. The re-run of H1/H2/H3/H6 with
the raised face budgets, the rebuilt-CAD tessellation and launch-gate part C's "detail" axis are next (§4).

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
2. `parts.PAVE_FACES` (200k, the sculpted part before its pavé is rebuilt) still reduces a Tripo-kept region. It was
   set after a 32 GB out-of-memory (#68), so raising it needs a measured run.
3. Re-run H1/H2/H3/H6 (cached meshes, 0 credits) and record the numbers here.
4. Launch-gate part C axis `detail` is in (`tools/launch_gate_c.py`): `measure_piece` records `detail_metrics.measure`
   on both sides and `compare` grades `not_worse`, with the engine's `printer_ready` alongside. Results stored before
   the axis fail it as "could not verify", so the next part C run re-measures. Still to do: blind designs graded with
   `floor_check`, and 100 % zoom renders of the finest details on the job sheet.
5. Mesh-based STEP/IGES (on request) is still reduced to 20k faces (`printers.STEP_FACES`), at 2.5 kB a triangle.
   A full-detail STEP needs real B-rep CAD (FULL-CAD track A).
