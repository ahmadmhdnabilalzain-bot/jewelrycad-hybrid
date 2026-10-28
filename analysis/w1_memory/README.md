# W1 full-CAD job: memory

W1 is a bypass ring with 5 spiral arm passes and 5 flowers, each flower 1 + 5×3 stones. Its full CAD job
(`tools/cad_samples.py --keys W1`: `run_job(cad=True)`, 0 Tripo credits, the cached sketch) ran out of memory in
castfix at about 13 GB on 5.2 M faces.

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
| before, 15c233c (`time_before_15c233c.txt`) | 11.52 GB | end to end; quality fails stones + detail |
| after (`time_after.txt`) | 8.38 GB | end to end; quality fails stones only |

Per step, the job's process tree was sampled every second:

| step | before, 15c233c | after |
|---|---|---|
| photo_gate | 7.68 GB | 7.72 GB |
| cad_reference | 6.17 | 6.13 |
| cad_build | 5.77 | 4.29 |
| castfix | 10.98 | 7.30 |
| castability | 10.65 | 7.96 |
| quality | 6.15 | 4.29 |
| export | 9.72 | 6.06 |

(`step_peak_rss_before_15c233c.txt`, `step_peak_rss_after.txt`.)

- **photo_gate.** This is BiRefNet background removal. It peaks at 7.4–7.8 GB on any photo, whatever session
  options are set (default 7.74, basic graph optimisation 7.79, none 7.42), and RSS falls back to 1.2 GB once it
  finishes.
- **castability.** Run alone on the final mesh it peaks at 5.8 GB, whether `max_points` is 3 M or 1.5 M. Inside the
  job it sits on the job's 2–2.6 GB resident baseline, and across four runs on near-identical meshes it measured
  6.7–8.0 GB. Castability memory is #368 (agent 11).

## Arms unchanged

- `arms_distance.json`: OCC's exact tessellation vertices lie on the tube surface, max 2.1 µm, p99 1.3 µm.
  Facet-to-facet differences, up to 0.04 mm, are OCC's own chord sag.
- Arm volume: 372.213 → 372.279 mm³. Whole piece: 399.091 → 399.067 mm³.
- `W1_sections_before_after.png`: sections through the finger axis at 6 angles overlap. At 180° the plane lies on
  the passes' end caps: OCC tilted its caps (a one-sided tangent), the tube's are square to the path.
- `W1_render_before_after.jpg`, `W1_render_crop_before_after.png`: metal-only preview renders, same cameras.

## Quality gate (`job_steps_after.json`)

The verdict is **fail, on `stones` only**. Gauges, surface, edges, detail and provenance pass; detail fails on the
base. The stones rejects are the same on the base build of the job's intent:

- 143 stones placed vs a bar of 159;
- stone 38 is not retained;
- the five flower-centre stones are sunk 22.8 % (base) / 22.6 % (after) against a bar of 8 %.

So they come from the intent and flowers, not from this change. Because the attempt is doomed, the job skips its
catalogue render.

Tests: `cad/test_plan.py` PASS, `cad/test_intent.py` PASS, `test_job_cad.py` PASS.
