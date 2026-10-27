# The CAD quality gate (full-CAD track G, issue #294, ledger #50/#57/#59)

**Answer.** `engine/cad/quality.py` grades a piece before delivery. A reject escalates and is never delivered. The
gate passes **47/47** proven designer files and rejects **15/15** Tripo meshes in the state the job holds them
(repaired). Raw, as Tripo returns them, it rejects **14/15**: raw CB18 is caught only by the provenance check, which
needs the job's sketch. Every seeded defect is caught, and every reject names its check, a place in the piece and
the number against its bar. A job whose quality step rejected the piece fails `engine/verify.py`'s delivery gate.

All numbers were measured in this session (4 cores, 15 GB) with the engine's own tools: `castability.py`,
`finish_metrics.measure` / `house_level`, `finish_surface`, `detail_metrics`. Cached files only: **0 Tripo
credits.** The blind holdout was not touched.

## The founder's pass bar (issue #294, 2026-10-27)

| # | Bar | Result | |
|---|---|---|---|
| G1 | passes 47/47 proven designer files | **47/47 pass** | ✅ |
| G2 | rejects 7/7 raw Tripo meshes | **15/15 repaired, 14/15 raw** (see §3: raw CB18 needs the provenance check) | ✅ (raw CB18 by provenance only, accepted by the coordinator: the job always knows a mesh's provenance) |
| G3 | 100 % of a seeded defect set | **6/6 caught**, plus the earlier 5 stone defects and the clash (§4) | ✅ |
| G4 | every reject names check, place and number | every reject is `{check, what, where (x, y, z mm), value, bar}` | ✅ |
| G5 | a reject escalates and is never delivered | `step_quality` returns verdict `fail`; `verify.undeliverable_steps` refuses the job (tested in `test_quality.delivery` and `test_verify`) | ✅ in the gate and verify; the `job.py` call is track A's (§6) |
| G6 | ≤ 60 s per piece on 4 cores | **18–50 s** per real engine piece (H1–W3, stones included), castability reused from the job as the hook does. Without stones: **≤ 28 s** on every designer file (median 14 s). Castability itself runs 15–755 s on big files (§5) | ✅ as wired; castability's own time is open |

## 1. What the gate checks

| Check | Source | Rejects |
|---|---|---|
| **stones** | each stone's `export.gem_mesh` body against the metal | **sunk**: over 8 % of the stone inside metal (no seat was cut: the melted, "fake" stone). **floating**: no metal within 0.06 mm. **not cradled**: the contacts leave an angular gap over 150°. **not retained**: no metal over the crown inside the girdle outline (a rectangle for square cuts, a rounded square for cushions, an ellipse otherwise). In a wall setting (any `*bezel*`, flush, channel, tension), a wall rising ≥ 0.05 mm past the girdle also counts. **clash**: two stone bodies overlap. **missing seats**: fewer stones placed than the design intent asks for |
| **gauges** | `castability` | a castability FAIL. #194's wall rule is reported, not gated (§2) |
| **surface** | `finish_metrics.house_level` + `finish_surface` plain-metal wobble | the polish residual (20 µm) or normal jitter (4.5°) over the house bar. Or the plain-metal wobble over the polish bar: 0.40 µm where plain metal is ≥ 25 % of the surface, 1.1 µm on 5–25 % (filigree, pavé, figures), not graded under 5 %. Also a surface that is edge nearly everywhere |
| **detail** | `detail_metrics` | `printer_ready` fails in any region, or `not_worse` against the designer file, or (blind) the median-designer floor (#57) |
| **edges** | `finish_metrics` edge crispness | crispness under 0.85 × the piece's own exact-CAD intent or the designer file's |
| **provenance** | the Tripo sketch in the job's frame | over 1 % of the delivered vertices are the sketch's (ledger #59: Tripo is a reference only) |

## 2. Calibration and the rules it changed

Run: `analysis/quality/calibrate.py` (designer STLs as shipped, units fixed by `engine/units.py`; Tripo GLBs raw and
repaired as `analysis/finish/prep.py` does). The table is `analysis/quality/calibration_table.md`, the rows
`analysis/quality/calibration.jsonl`, and the re-grade under the current rules is `analysis/quality/report.py`.

The designer set is the 49 files of `training-data-v1`: the designer zip, the originals and the archives nested in
them, including the mermaid ring's .rar. Two are byte-identical copies (`1 (154) (1).stl` and the "rings high
quality" `1.stl`), so **47** distinct files. Metal-only checks are graded: designer STLs carry no stone placements
and no exact-CAD intent.

What the calibration changed:
- **The polish bar.** The finish module's 0.6 µm bar let the engine's finished-Tripo W2 (0.442, the founder's
  "horrible" sample) and W3 (0.401) through. The roughest designer file with broad plain metal reads 0.345 µm
  (fivestone), so the broad bar is now 0.40 µm. On little plain metal, KOCANLı's filigree reads 0.946 µm and the
  smoothest repaired Tripo mesh 1.30 µm (CB02), so that bar is 1.1 µm. Under 5 % plain metal (1.stl at 0.3 %,
  CB18) nothing is graded.
- **The castability solid.** The gate had turned the mesh into a manifold itself and handed it to castability as
  `solid`. On a shipped multi-shell designer mesh that solid is not castability's own repair: 1 (188) and 1 (230)
  read a false clearance FAIL through it, and WARN without it. Castability now gets only the caller's exact CAD
  solid.
- **#194's wall gate (`job.step_wall_gate`, dropped from #199 into this track).** The rule: a warn patch whose
  thinnest point is under its class's fail floor fails. It rejects proven designer files in every class:
  - wire: 03 at 0.103 mm;
  - plate: 1 (154) at 0.151 mm, 1 (158), 1 (188) at 0.09 mm;
  - shank: dragon's coils at 0.015 mm.

  So it is reported with places (`sub_floor_walls`), not gated (`WALL_GATE_CLASSES = ()`). Castability's own
  grading against proven files (bridges, webs, the solid-shank floor) stays the gauge floor; the seeded 0.2 mm band
  fails on it.

## 3. Raw Tripo meshes (G2)

15 cached GLBs (bench-complex-v1 and complex-multiview):

| State | Rejected | Why |
|---|---|---|
| raw (as Tripo returns it, nominal size) | **14/15** | castability FAIL on 14: "no closed solid shell" on 12, clearance on CB16 (its fused drops), thickness on CB17 |
| repaired (the mesh the job holds) | **15/15** | plain-metal wobble 1.44–2.28 µm against the 0.40 / 1.1 bars on 12. Normal jitter over 4.5° on CB18 (6.3°). Castability on CB02, CB09 (flow), CB16 and CB17 |

**Raw CB18 passes every reference-free check.** It is castable (WARN), has no plain metal to read a polish on, and
is dense enough for the printer. In the job it can only reach the gate through the mesh path, where the sketch is
known and provenance rejects it (100 % of its vertices are the sketch's; `test_quality` proves the check). A
reference-free detector that rejects it without rejecting a designer file was not found. The coordinator accepted
provenance as its check (2026-10-27): the job always knows where a mesh came from.

The repaired wobble includes the job's own repair remesh: the raw GLBs read 0.07–0.22 µm at the nominal size.
That remesh is part of what the mesh path would deliver.

**Fake stones on raw Tripo** (`analysis/quality/tripo_stones.py`, `tripo_stones.jsonl`). The four Tripo rings with
stones in their reading go through the job's own steps (load → repair → canonicalise at US 7). `cad.fit` finds the
stones and the gate grades them:

| Ring | Intent stones | Found on the sketch | Graded |
|---|---|---|---|
| CB05 tiger | 15 | 1 | 57 % inside metal (sunk), not retained; 14 seats missing |
| CB03 | 27 | 8 | all 8 sunk (median 62 %); 19 seats missing |
| CB09 | 127 | 1 | 72 % sunk; 126 seats missing |
| CB01 | 143 | 13 | 12 sunk, 9 not retained; 130 seats missing |

CB02's run was killed for memory (castability on its 2 M faces next to the sweep) and was not repeated.

## 4. Seeded defects (G3) and their rejects (G4)

`engine/cad/test_quality.py` (`seeded`, synthetic, offline). Each defect fails by its own check, at its place:

| Defect | Reject |
|---|---|
| floating stone | stones: stone 0 (round 5 prong) floating, nearest metal 5.52 mm vs bar 0.06 mm at (0, 0, 8.64) mm |
| unseated stone | stones: stone 0 (round 5 prong) sunk, share inside metal 30.0 % vs bar 8.0 % at (0, 0, 0.64) mm |
| gauge under the floor | gauges: thickness: shank 0.209 mm vs bar 0.7897 mm at (-5.51, 0, -5.99) mm |
| polish residual over 20 µm | surface: lumpy surface: surface_noise_um 22.78 um vs bar 20.0 um at (0.21, -0.27, -3.99) mm |
| softened crisp edge | edges: soft edges vs the intent's 0.0 vs bar 0.67 at (-10.07, 1.96, -0.69) mm |
| less detail than the designer | detail: less detail: chord p95 57.83 um > 10.0 (coarsest 2 mm cell: chord 48.7 um), 57.83 vs bar 10.0 at (1.48, -1, 8.5) mm |

The test also keeps the earlier stone defects: a filled seat, a lifted stone, a bezel milled off at the girdle, a
stone against one wall, two overlapping melee, and missing seats. Track B's known-good heads pass: round claw,
oval bezel, pavé field, and the princess claw head, which added the square girdle outline.

## 5. Speed (G6)

`gate_seconds` per row in `calibration.jsonl`. Two workers shared the 4 cores, so these are upper bounds.

- **The gate's own checks** (surface, detail, edges, provenance): **≤ 28 s on all 47 designer files**, median 14 s,
  up to 2.3 M faces.
- **Stones:** one boolean for all stones, a KD-tree for the metal near each, and a half-space test for points inside
  a (convex) gem.
  - A 161-stone pavé field: 87 s before, 35 s after.
  - H1's 33 stones on its 345 k faces: 156 s before (ray casting), 29 s after.
- **Per real engine piece** (§7, castability reused from the job): **18–50 s** for the whole gate.
- **Castability:** 15–755 s, the slowest on big files (TAKIM 6 at 1.5 M faces, 91's 198 mm bracelet), and it needs
  10–14 GB on a raw 2 M-face GLB. The job already runs it (`step_castability`), and `step_quality` takes that report,
  so the gate never runs it twice. Castability's own speed and memory belong to castability, not this track.

## 6. Wiring (G5)

`quality.step_quality` follows `engine/job.py`'s Steps convention: it returns `(gate report, step record)`, with
`verdict: 'fail'` when the gate escalates, plus `rejects`, `summary` and `seconds`. `engine/verify.py`
(`undeliverable_steps`) now refuses any job whose `quality` step failed. That is a three-line change in a shared
file. The call for track A (PR #334, `cad_geometry`, after `step_cad_build` and any castfix / weigh, before export
and renders):

```python
q = steps.run('quality', Q.step_quality, mesh, gems, 'ring', karat, cad_mesh, None, cast_rep, sketch,
              len(d['stones']), required=False, module_name='cad.quality')
```

The arguments are, in order:
- `mesh`: the delivered metal;
- `gems`: its stones;
- `cad_mesh`: the build's own Assembly mesh, the exact-CAD intent the edges are graded against;
- `cast_rep`: the job's castability report;
- `sketch`: `step_cad_reference`'s repaired, canonicalised Tripo mesh (provenance);
- `len(d['stones'])`: the intent's stone count (missing seats).

With `required=False` a rejected piece goes on to the escalation path, and verify refuses delivery.

## 7. The engine's last delivered pieces (proofs)

`analysis/quality/proof.py`: the mesh-path deliverables from before full CAD, with their manifests' stones and the
jobs' own castability reports. Results are in `analysis/quality/proof.json`.

| Piece | Faces | Stones | Verdict | Failing | First reject | Gate s (castability reused) | Note |
|---|---|---|---|---|---|---|---|
| H1 | 344,820 | 33 | escalate | detail | detail: less detail: turn p95 5.86 deg > 5.0 (coarsest 2 mm cell: chord 2.2 um 5.86 vs 5.0 at (-5.1, 1.53, 8.83) | 49.66 | stones pass; the centre collet wall is read as retaining. Fails only the printer bar on facet turn (5.86° vs 5°) |
| H2 | 409,128 | 10 | escalate | stones | stones: stone 1 (round 1.4 leaf_cluster) not retained, metal points over the g 0 vs >= 1 at (-1.9, -1.49, 10.63) | 17.53 | the beads sit between the seats without reaching over the girdles, and the edge stones have none (render checked): plausibly real |
| H3 | 280,756 | 19 | pass | | | 19.34 | passes every check run here (stones, gauges, surface, detail; edges and provenance not gradable on a mesh-path piece) |
| H6 | 136,348 | 21 | escalate | stones, detail | stones: stone 1 (round 1.2 pave) sunk, share inside metal 9.1 % vs 8.0 at (5.55, 0, 8.48) | 26.47 | princess claws pass (square outline). The 1.2 mm pavé reads 9.1 % in metal against the 8 % bar: seats a touch small, borderline |
| W1 | | | n/a | | nothing delivered: the job failed (IndexError: boolean index did not match indexed array along axis 0; size of axis is 305 but size of corresponding boolea) | | the job itself failed; nothing to grade |
| W2 | 523,666 | 1 | escalate | stones, surface, detail | stones: stone 0 (round 4 surface_pave) not retained, metal points over the gir 0 vs >= 1 at (0.18, 0.29, 14.66) | 38.03 | the founder's "horrible" sample: rejected on surface (0.442 µm wobble), detail and its 4 mm stone |
| W3 | 482,638 | 1 | escalate | stones, surface, detail | stones: stone 0 (cushion 8×6 prong) not retained, metal points over the girdle 0 vs >= 1 at (-0.01, -0.15, 14.66) | 32.47 | rejected on surface (0.401 µm, just over 0.40), detail and its centre. The metal-only render shows a solid metal block where the centre stone should be (melted stone). The manifest stone sits on top of it (3.5 % in metal), so the gate reads "not retained", not "sunk" |

Five of the six delivered pieces would have been stopped, most for something the founder saw: a lumpy skin, a
melted centre, loose pavé. H3 passes what can be graded here. Its exact-CAD edges and provenance can only be
checked inside a job. The facet-turn grades use main's seam-aware `turn_surface_deg` (#312), which cleared H3 and
narrowed H1's miss to 5.86°.

## 8. Open

- **Raw CB18 without its sketch** passes every reference-free check (§3); accepted, since the job always knows the sketch.
- **Castability's time and memory on big pieces** (§5): up to 755 s and 14 GB. It is computed once per job and
  reused by the gate.
- **Proof sheets on full-CAD output** (H1–H3, H6, W1–W3 beside their photos, both render options) need track A's
  builds (#334). §7 grades the last mesh-path deliverables instead.
- **The H3 skin case of #194** (a 0.11 mm skin over the finger graded WARN by castability) is reported, not gated
  (§2). If it must be gated, castability's patch grading is where to do it, against its proven files.
