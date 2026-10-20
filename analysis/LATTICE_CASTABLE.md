# Lattice, filigree and repeated segments made castable (issue #73)

Ledger #48–50: complex openwork is the normal customer photo, and no customer may ever see a failure. Tripo keeps
an openwork piece's topology (cells open, pattern right), but not its gauges: H7's filigree came back at
0.06–0.25 mm, CB11's lattice bars at p5 0.20, and CB02's scale tiles hung on necks that each need their own feeder.
This work makes every lattice, filigree and repeated-segment piece of the benchmark castable at the designers'
gauges (CONVENTIONS §4: infill 0.25–0.30, outlines 0.6–0.65, frames 1.2–1.7), with the judge still matching the
photo.

All of it ran in a cloud session on cached meshes only: no Tripo credits were spent, and the blind-holdout targets
(`holdout_targets.zip`) were never downloaded.

## Result

**Exit met.** All 6 lattice/filigree/repeated-segment pieces end castable (PASS or WARN), with thickness PASS on
every one, and the judge verdict unchanged on all 5 judged pieces.

| Piece | Castability before | Castability after | Wire peaks before → after (mm, share) | Bodies / genus | 18k g | Form: Chamfer mean / p99 (mm) | Judge before → after |
|---|---|---|---|---|---|---|---|
| CB11 | **WARN** (thickness warn, flow warn); p5 0.20; < 0.18: 4.58 mm²; feeders 3 | **WARN** (thickness pass, flow warn); p5 0.28; < 0.18: 0.00 mm²; feeders 2 | 0.46 (41%), 0.96 (12%), 1.11 (14%) → 0.61 (44%), 0.96 (13%), 1.09 (16%) | 1/110 → 1/119 | 4.11 → 4.46 | 0.049 / 0.14 | PARTIAL (2.70) → PARTIAL (2.70) |
| H7 | **WARN** (thickness warn, flow pass); p5 0.11; < 0.18: 79.81 mm²; feeders 1 | **WARN** (thickness pass, flow warn); p5 0.27; < 0.18: 0.00 mm²; feeders 2 | 0.14 (17%), 0.44 (34%), 0.66 (31%) → 0.29 (40%), 0.41 (21%), 0.64 (36%) | 2/100 → 1/107 | 0.96 → 1.16 | 0.043 / 0.14 | – → – |
| CB02 | **FAIL** (thickness pass, flow fail); p5 0.65; < 0.18: 0.00 mm²; feeders 22 | **WARN** (thickness pass, flow warn); p5 0.64; < 0.18: 0.00 mm²; feeders 16 | 0.69 (18%), 1.21 (13%), 1.29 (14%) → 0.69 (20%), 0.84 (15%), 1.01 (13%) | 1/31 → 1/29 | 9.78 → 9.94 | 0.047 / 0.17 | MATCH (3.50) → MATCH (3.50) |
| CB18 | **PASS** (thickness pass, flow pass); p5 0.57; < 0.18: 0.00 mm²; feeders 1 | **PASS** (thickness pass, flow pass); p5 0.60; < 0.18: 0.00 mm²; feeders 1 | 0.61 (96%) → 0.61 (96%) | 2/99 → 2/92 | 2.54 → 2.63 | 0.037 / 0.09 | MATCH (3.40) → MATCH (3.40) |
| CB03 | **WARN** (thickness pass, flow warn); p5 0.88; < 0.18: 0.00 mm²; feeders 2 | **WARN** (thickness pass, flow warn); p5 0.90; < 0.18: 0.00 mm²; feeders 2 | 0.99 (23%), 1.09 (32%), 1.36 (17%) → 1.09 (30%), 1.34 (20%), 1.41 (20%) | 1/1 → 1/1 | 8.9 → 8.9 | 0.038 / 0.09 | MATCH (3.50) → MATCH (3.50) |
| CB09 | **WARN** (thickness pass, flow warn); p5 0.35; < 0.18: 0.00 mm²; feeders 11 | **WARN** (thickness pass, flow warn); p5 0.36; < 0.18: 0.00 mm²; feeders 12 | 1.21 (8%), 1.41 (22%), 1.94 (35%) → 1.44 (21%), 1.79 (17%), 1.91 (38%) | 1/23 → 1/24 | 11.57 → 11.58 | 0.044 / 0.11 | PARTIAL (2.70) → PARTIAL (2.70) |

- *Castability before* is the current engine (with the proven-file floors of #80) on the benchmark's own repaired
  mesh. Under the benchmark's castability of the time, CB11 was a **FAIL** (4.6 mm² below 0.18). Today it is a WARN
  only because a proven file (the dragon) ships 0.135. After the fix it no longer leans on that: nothing is under
  0.18, and its thickness check passes outright.
- *Wire peaks* are the gauge census of `analysis/complex/gauges.py` (castability's thickness field, wire-class
  samples, area-weighted peaks).
- *Form*: the symmetric Chamfer distance between the mesh before and after the fix. The mean is 0.04–0.05 mm, and
  99 % of the fixed surface stays within 0.17 mm of the AI's.
- *Judge*: rubric v2 scores recorded as data (`analysis/lattice_castable/judgments.json`), on the calibrated judge
  sheet: the photo vs the fixed mesh. *Before* is `analysis/bench_complex/judgments.json`.
- H7's photo is in the sealed blind-holdout release, which this session did not open, so it has no photo verdict
  here. Its form check is the Chamfer column and the before/after sheet below.

### What changed, per piece

- **H7, flower filigree drop** (the Phase 4 blind piece, release `phase4-nonring` `H7_cast.stl`, one drop of the
  mirrored pair).
  - 79.8 mm² of wire was under the 0.18 fail floor, and the wire p5 was 0.11.
  - Now there is none: p5 is 0.27, and the infill peaks at **0.29** and the outlines at **0.64**, exactly the §4
    hierarchy.
  - The inner flower, which had lost its 0.1 mm links to the outer lattice (two bodies), is re-joined by three
    infill links: **one body**.
  - The piece is 0.96 → 1.16 g in 18k.
- **CB11, openwork lattice bombé.**
  - The bars were a spread of 0.2–0.5 with a peak at 0.46. They now sit on the **0.61** outline class, every cell
    still open (genus 110 → 119).
  - Nothing is under 0.18, and thickness and print pass.
  - Weight goes from 4.11 to 4.46 g.
  - The judge stays PARTIAL for the reasons the benchmark gave: the dome is flatter than the photo's bombé, and the
    bright-cut facets are not modelled. Neither is a gauge problem.
- **CB02, Serpenti scale tiles.**
  - Before: flow **FAIL**, 22 hot-spot feeders (more than any proven file) and 23 porosity risks.
  - After: **16 feeders** (the issue's limit, MAX_FEEDERS) and 14 risks, flow WARN.
  - The widening runs along the skeleton inside the tiles, so only the necks between tiles grow: the thinnest
    necks go from 0.76 to at least 0.85. The tiles still read as separate (judge MATCH, unchanged).
- **CB18, interlocking circles.** It was already PASS. The circles moved from p5 0.57 to 0.60, the bottom of the
  outline class, and the result is still PASS and MATCH. Genus went 99 → 92, where circles that already touched now
  meet; clearance still passes.
- **CB03, hedgehog pyramids.** Already castable; 8 short outline wires added, otherwise untouched.
- **CB09, layered lotus.** Already castable (thickness pass, no area under 0.18); 89 short outline wires on petal rims and shank seams, a mean surface change of 0.044 mm, judge PARTIAL as before (the stacked petal layers are item 4 of the issue, not a gauge fix).

![H7: before (top) and after (bottom)](lattice_castable/img/H7_compare.jpg)
*H7 drop, front, 3/4 and top: before (top row), after (bottom row). Same filigree, now at gauge, one body.*

![CB11 judge sheet after the fix](lattice_castable/img/CB11_sheet.jpg)
*CB11 after the fix: the photo vs the fixed mesh (photo-matched view, then 3/4, front, top, side).*

![CB02 judge sheet after the fix](lattice_castable/img/CB02_sheet.jpg)
*CB02 after the fix: the tiles are still separate; the spine is inside them.*

## Calibration on the designers' own filigree (training references)

The engine's answer has to be the designers' own gauges, so the fix was run on what the designers ship
(`training-data-v1`, production-proven). Each file is cropped to a 12 mm cube around its finest filigree (for
memory), then put through three tests:

1. **Idempotence.** The designer file goes through `enforce_gauges` as it is. Its bars are on gauge, so almost
   nothing should be added.
2. **Thinned proxy.** The designer's metal is eroded by 0.08 mm a side, which takes the 0.28 strips to about 0.12
   (H7's failure, made on a file whose answer is known).
3. **Restored.** The full fix chain runs on the thinned proxy. Its wire peaks must come back to the designer's own,
   and castability back to PASS/WARN.

| Designer file (12 mm crop) | Designer | Thinned 0.08/side | Restored | Wire peaks designer / thinned / restored | Volume mm³ d / t / r | Idempotence (vol. added) |
|---|---|---|---|---|---|---|
| takim6r | **WARN** (thickness warn, flow warn); p5 0.24; < 0.18: 3.10 mm²; feeders 1 | **FAIL** (thickness fail, flow pass); p5 0.10; < 0.18: 357.90 mm²; feeders 1 | **PASS** (thickness pass, flow pass); p5 0.27; < 0.18: 0.00 mm²; feeders 1 | 0.29 (93%) / 0.16 (99%) / 0.29 (100%) | 61.63 / 22.19 / 58.95 | 6.24 % |
| 5_7 | **WARN** (thickness warn, flow warn); p5 0.22; < 0.18: 4.22 mm²; feeders 4 | **WARN** (thickness warn, flow pass); p5 0.12; < 0.18: 88.76 mm²; feeders 1 | **PASS** (thickness pass, flow pass); p5 0.27; < 0.18: 0.00 mm²; feeders 1 | 0.29 (53%), 0.36 (56%), 0.49 (35%) / 0.14 (45%), 0.21 (59%), 0.34 (42%) / 0.29 (94%) | 76.67 / 31.14 / 49.32 | 2.1 % |
| takim6 | **WARN** (thickness warn, flow warn); p5 0.24; < 0.18: 1.33 mm²; feeders 2 | **WARN** (thickness warn, flow pass); p5 0.11; < 0.18: 119.05 mm²; feeders 1 | **PASS** (thickness pass, flow pass); p5 0.27; < 0.18: 0.00 mm²; feeders 1 | 0.14 (9%), 0.26 (38%), 0.56 (54%) / 0.14 (28%), 0.41 (67%) / 0.29 (54%), 0.41 (49%) | 49.79 / 24.87 / 38.64 | 2.02 % |
| 011 | **WARN** (thickness warn, flow warn); p5 0.24; < 0.18: 9.55 mm²; feeders 6 | **FAIL** (thickness fail, flow warn); p5 0.09; < 0.18: 537.33 mm²; feeders 2 | **PASS** (thickness pass, flow pass); p5 0.27; < 0.18: 0.00 mm²; feeders 1 | 0.24 (49%), 0.49 (37%), 0.59 (22%) / 0.34 (56%), 0.44 (34%) / 0.29 (90%), 0.44 (16%) | 134.71 / 53.68 / 123.13 | 9.71 % |

Reading:

- **Castability.** Every thinned proxy loses its castability: 89–537 mm² goes under 0.18, and TAKIM 6 R and 011
  FAIL. The fix brings all **4/4 back to PASS** (thickness, flow and print), with p5 0.27 and nothing under the
  engine floor.
- **The infill gauge comes back exactly.**
  - The restored infill peaks at **0.287**, the designers' own infill peak (TAKIM 6 R 0.287, 5 (7) 0.287), and
    inside the 0.25–0.30 rule.
  - On TAKIM 6 R, the most filigree-heavy file, the designer has one peak at 0.29 (93 % of wire area), the thinned
    proxy 0.16, and the restored crop 0.29 (100 %). Its volume comes back to 96 % of the designer's (61.6 → 22.2 →
    59.0 mm³).
- **Heavier designer bars come back at the infill floor, not at their own gauge.**
  - 5 (7)'s 0.36–0.49 bars and 011's 0.49–0.59 outlines were eroded to 0.21–0.44. Enforcement can only see the
    thinned bar, so it raises it to its class floor: below 0.42 that is 0.28, while 0.44 stays (011).
  - So restored volume is 64–91 % of the designer's.
  - That is castable but lighter than the designer. An AI bar that should be an outline but came back thin cannot
    be told from the mesh alone; the photo has to say so (the outline/frame reading of #73 item 3).
- **Idempotence.** On the designer's own files the fix adds 2–10 % volume. That is where the designers ship
  0.20–0.25, between castability's fail floor and the 0.25 engine floor: 1.3–9.6 mm² of each crop. Those are raised
  to 0.28.
  - Per CONVENTIONS §4, the engine floor is what designers ship, and these files are production-proven. So the
    engine does not need to raise them: it runs the fix on AI meshes, not on designer files.
- **The centre flower's petals** on TAKIM 6 R are thin plates, not wires. They come back with a slightly bumpy
  surface from the pad pass (the compare sheet below). A plate-aware pad, offsetting along the normal instead of
  placing balls, is a refinement for later.

![TAKIM 6 R: designer crop (top), thinned then restored (bottom)](lattice_castable/img/takim6r_compare.jpg)
*TAKIM 6 R, 12 mm crop around the flower: the designer (top row) vs the same crop thinned 0.08 a side, then
restored by the fix chain (bottom row). The ribbed petals come back at the designer's 0.29 strip gauge.*

## How it works (`engine/lattice.py`, merged module extended)

The existing `lattice()` regenerates a *melted* region from a pattern (flower of life, hex, diamond, scales, hatch,
rope, milgrain) on a conformal chart; that is #95's work and stays as it was. What the benchmark pieces needed was
the other case: the AI kept the pattern, but not the gauge. Four functions handle it, all reusing castability's
numbers.

1. **`enforce_gauges`**
   - The piece is voxelised slice by slice at 0.03–0.05 mm, in tiles for large pieces.
   - The curve skeleton (Lee 1994, scikit-image) becomes a graph and is split into branches at its junctions.
   - Every skeleton node's gauge is measured against the true surface:
     - dense surface samples are taken;
     - the node climbs the distance field to the medial axis, sub-voxel.
   - This reads a 0.48 wire as 0.464, the inscribed Ø of its 12-gon section, and a 0.14 wire as 0.135. The raw voxel
     distance transform read them as 0.39 and 0.12.
   - Each branch is classed on its median gauge, with class edges at the geometric means between the §4 ranges:
     infill < 0.42 ≤ outline < 0.88 ≤ frame.
   - A branch below its class gets a round wire of the class gauge (inscribed Ø) along its smoothed centre line,
     added to the metal. A branch already within 5 % of its class is untouched.
   - The cells, the pattern and the silhouette stay the AI's: only metal is added, and the change is a mean of
     0.04–0.05 mm.
2. **`pad_thin`**
   - Fins, tips and rims are too thin for the voxel skeleton to see, so a second pass runs on castability's own
     thickness field.
   - Each sample still under 0.25 gets a 0.28 ball on its medial centre.
   - Balls whose shrinking ball did not converge (centre far off the piece) are skipped, so the pad never throws
     metal off the piece.
3. **`bridge_bodies`** re-joins parts of one design that the AI or a coarse repair cut apart (H7's inner flower).
   It adds infill wires across gaps under 1 mm, at well-spread closest points. Pairs and separate parts farther
   apart stay separate.
4. **`widen_necks`** handles repeated masses on thin necks (CB02).
   - On the skeleton's widest-path tree, rooted at the thickest node, each node is widened to the thickest mass
     beyond it ÷ FEED_RATIO (1.3) × 1.05. That is castability's own feeding rule.
   - The widening is capsules along the skeleton, inside the masses, so only the necks grow: a continuous inner
     spine.
   - It runs only when castability's flow check fails or asks for more than 16 feeders.

The runner `analysis/lattice_castable/run.py` chains them per piece and re-checks castability between steps. The
self-check `engine/test_lattice_gauge.py` (20 s, offline) covers six cases:
- a planted 0.14 lattice comes back at p5 0.280 / p50 0.281, with genus and cells unchanged and thickness PASS;
- the same result in tiles;
- a 0.48 bar goes to the outline class, 0.621;
- two tiles on a 0.5 neck: feeders 3 → 1, porosity risks 2 → 0;
- a cut-off part is bridged;
- a 0.1 fin is padded.

### What did not work, and was dropped

A generic **infill regeneration** cut every infill-class bar out and re-laid it as clean wire along the pruned
skeleton, with the AI's dead-end spurs dropped. On H7 it could not tell the inner flower's 0.25 mm *plates* from
filigree *bars* well enough: it cut the plates and the flower lost its identity. A sheet-vs-line test on skeleton
density did not separate them cleanly. It was removed rather than shipped.

Crisp *pattern* regeneration of a melted region stays `lattice()`'s job, which needs the region and its pattern
from the photo (issue #73 items 3–4).

## Known limits and next steps

- **CB11 MATCH needs the envelope, not the gauge.**
  - The dome is flatter than the photo's bombé, and the bright-cut facets are absent.
  - Fitting the envelope (an ellipsoid cap) and regenerating the lattice on it with `lattice(..., 'diamond')`, plus
    a bright-cut bar profile, is issue #73 item 3 and #76.
- **H7's infill pattern is the AI's.**
  - It is now at gauge and castable, but it keeps the AI's irregular coral-like look inside the petals.
  - A designer pattern (scroll or hex filigree, from the photo) in each petal cell needs a region per cell and the
    photo's pattern reading. That is the `lattice()` path, not done here.
- **CB09's petal layers** (issue #73 item 4: stacked petal blades with a ≥ 0.3 gap) are not built here.
  - CB09 is castable as it stands.
  - The flattened layers are a form problem for the parametric petal builder.
- **Flow WARN** remains on 5 of the 6 pieces: castability asks for their own feeders on 1–14 masses. That is a
  WARN by design (castable with feeders, as the designers' own files are), not a failure. CB18's flow passes.
- **Weight:** the fixed pieces are 0–21 % heavier (H7 +0.20 g, CB11 +0.35 g; CB03 and CB09 unchanged), the price
  of the floors. The lightest
  version (#41) works on top of this and must keep the floors.
- **Runtime:** 20 s to 6 min per piece on 4 vCPU (CB09, the largest, 6 min). The infill skeleton at 0.03 mm dominates; memory is bounded by
  tiling (30 M voxels per tile).

## Reproduce

```
uv run python engine/test_lattice_gauge.py                       # offline self-check
# data (no credits): release bench-complex-v1 CBxx.glb + CBxx.input.png → tools/bench_complex.py evaluate;
# release phase4-nonring H7_cast.stl; release training-data-v1 designer STLs
uv run python tools/bench_complex.py evaluate --work <work>      # repaired meshes + baseline castability
uv run python analysis/lattice_castable/run.py <work> <out> CB11 H7 CB02 CB18 CB03 CB09
uv run python analysis/lattice_castable/run.py <work> <out_train> takim6r 5_7 takim6 011
uv run python analysis/lattice_castable/table.py <out> <out_train> <work>
```

Per-piece results: `analysis/lattice_castable/results/*.json`.
