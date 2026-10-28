# W1 full-CAD job: memory

W1 is a bypass ring with 5 spiral arm passes and 5 flowers, each flower 1 + 5×3 stones. Its full CAD job
(`tools/cad_samples.py --keys W1`: `run_job(cad=True)`, 0 Tripo credits, the cached sketch) ran out of memory in
castfix at about 13 GB on 5.2 M faces. It now runs end to end at 7.70 GB peak RSS, passes the quality gate and
renders.

## What carried the faces

| part (production tessellation, 0.005 mm / 5°) | 0a0a5bf (track A + E) | 15c233c (+ track C) | this branch |
|---|---|---|---|
| spiral arms (13 OCC pieces, then 5 tubes) | 1,639,136 | 195,122 | 550,560 |
| pavé beads (seat retainers, 10 parts) | 2,355,320 | 2,355,320 | 446,450 |
| seat cutters | 288,860 | 288,860 | 288,860 |
| flowers + turn bars | 109,780 | 109,780 | 109,780 |
| union | 4,472,886 | 2,885,708 | 1,409,318 |
| **delivered mesh (`to_mesh`)** | **5,117,122** | **3,868,800** | **2,072,598** |

Source: `faces_0a0a5bf.json`, `faces_before.json` (15c233c) and `faces_after.json`, all from the same script.

- **Beads.** `seat_stones` tessellated every bead (a sphere on a stem, Ø 0.45–0.65 mm) at 5°, about 5 k faces
  each. Each bead size is now tessellated once at the repo's own bead standard (`seats.bead_tess`, #280: facets at
  most 0.05 mm wide on the small radius, chord 0.005 mm) and placed as a manifold.
- **Arms.** Track C's pre-rounded sections had already cut OCC's sliver tessellation (1.64 M → 195 k faces). The
  OCC pieces still fail W1's quality-gate detail check, though: turn p95 7.52° > 5°. The wide facets turning 5–40°
  sit all round the bore, and there are seams where the 10° piece overlaps meet. Each spiral pass is now one
  manifold3d tube (`plan._tube_band`): the same spline path, the same sections (`shanks._profile_points`), the same
  frames (`shanks._frames`), a section ring every 0.1 mm. Detail now passes at turn p95 1.55°. Eye bypasses (H2),
  whose strand crosses itself, keep the OCC pieces.

## Peak RSS (`/usr/bin/time -v`, the whole job)

| run | peak RSS | result |
|---|---|---|
| before, 0a0a5bf (`time_before_0a0a5bf.txt`) | ≥ 13.0 GB | killed in castfix |
| before, 15c233c (`time_before_15c233c.txt`) | 11.52 GB | end to end; quality fails stones and detail; no render |
| **after, cc5caee** (`time_after.txt`) | **7.70 GB** | **end to end; quality passes; rendered (catalogue 8/8 with stones and 8/8 metal)** |

Peak RSS per step: the largest single process in the job's tree, sampled every second (`step_peak_rss_after.txt`):

| step | before, 15c233c | after, cc5caee | process |
|---|---|---|---|
| photo_gate | 7.68 GB | 6.63 GB | BiRefNet matte worker (subprocess) |
| cad_reference | 6.17 | 4.87 | job |
| cad_build | 5.77 | 3.00 | job |
| castfix | 10.98 | 6.33 | job |
| castability | 10.65 | 7.27 | job |
| quality | 6.15 | 3.10 | job |
| render | (skipped) | 3.01 | Blender |
| export | 9.72 | 5.25 | job |

- **photo_gate / cad_reference.** `preprocess.model_matte` runs the segmentation model in a subprocess: the image
  goes in and the matte comes back through temp .npy files. That runs with `MALLOC_TRIM_THRESHOLD_=0`, so glibc
  hands freed heap straight back. In process, BiRefNet ran at 7.4–8.1 GB from run to run and stayed under every
  later step; the worker now runs at 6.7 GB and exits. The matte is bit-identical to the in-process path, and the
  gate's verdict, report and mask are identical on W1, W2 and W3. `JEWELRY_MATTE_INPROC=1` runs it in process.
- **castability.** Run alone on the mesh it peaks at 5.8 GB, whether `max_points` is 3 M or 1.5 M. In the job it
  sits on the job's resident baseline. #368 / #379 (agent 11) bring it down further.

## Arms unchanged

- `arms_distance.json`: OCC's exact tessellation vertices lie on the tube surface, max 2.1 µm, p99 1.3 µm.
  Facet-to-facet differences, up to 0.04 mm, are OCC's own chord sag.
- Arm volume: 372.213 → 372.279 mm³. Whole piece: 399.091 → 399.067 mm³.
- `W1_sections_before_after.png`: sections through the finger axis at 6 angles overlap. At 180° the plane lies on
  the passes' end caps: OCC tilted its caps (a one-sided tangent), the tube's are square to the path.
- `W1_render_before_after.jpg`, `W1_render_crop_before_after.png`: metal-only preview renders, same cameras.

## Quality gate and render (`job_steps_after.json`, `W1_job_sheet.jpg`)

The verdict is **pass**: stones, gauges, surface, edges, detail and provenance all pass, so the job renders. Its
catalogue gate passes 8/8 views with stones and 8/8 metal-only, at the preview preset; the final catalogue render is
for the GPU. On the base the gate failed on stones (and detail):

- **143 stones placed vs 159.** `plan.clear_collisions` drops band pavé lying under a flower's stones, by design.
  `intent.clear_band_pave` now applies the same rule when designing, so the intent carries the 143 the piece sets.
- **Stone 38 not retained.** Its neighbours had given way to a flower, so it had no shared beads. `seat_stones` now
  gives any stone without a neighbour in reach four beads of its own on its row's diagonals, over the crown's edge.
- **Flower centres sunk 22.6 % (bar 8 %).** The beads shared by two petals' inner stones fell on the centre
  stone; the seat depth was not the cause. A bead may now lie no deeper over a third stone's girdle than over its
  own. The centre stone is 2.5 % inside metal.

Track C's wide-pitch bead pairs (754f7b5) are merged into the same loop. The delivered mesh is now 2,160,220 faces
(the extra own-pair beads) and 401.49 mm³.

The job's status reads "partial" only because compare_0 is a stub: the sketch has no recorded session answers.

Tests on cc5caee: `cad/test_plan.py`, `cad/test_intent.py`, `test_job_cad.py`, `test_preprocess.py`,
`test_photo_gate.py` and `test_job.py` all pass.
