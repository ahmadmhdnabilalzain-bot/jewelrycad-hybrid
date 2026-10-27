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

**Items 3–4** (a later PR):
- **CB11** is rebuilt on a fitted, photo-sized envelope with the photo's net and bright-cut bars. The judge goes
  **PARTIAL (2.70) → MATCH (3.20)**, with castability WARN (thickness and print pass, nothing under 0.18); see
  [Regeneration](#regeneration-when-the-ai-got-the-form-wrong-item-3-cb11--match).
- **Stacked petal rings** with a ≥ 0.3 gap have a builder (`engine/petals.py`). On CB09 it is applied with a flower
  fit, pavé per blade and the centre (#190): PARTIAL → **MATCH**.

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

## Regeneration when the AI got the form wrong (item 3: CB11 → MATCH)

Gauge enforcement keeps the AI's form. On CB11 that form was wrong: Tripo kept the cells open, but in the bore's own
frame the bombé came back as a **flat plate, 4.3 mm above its widest section, leaning 12° along the finger**. The
photo shows a domed oval on a level rim. `engine/envelope.py` rebuilds such a head instead of repairing it. The
shank stays the AI's; the exact engine shank replaces it later in the job.

| | AI head, gauges enforced (#115) | Regenerated dome + the same gauge chain |
|---|---|---|
| Castability | WARN (thickness warn); p5 0.20; < 0.18: 4.58 mm² (before the chain) | **WARN (thickness pass, print pass, flow warn: 1 feeder)**; p5 0.31; < 0.18: **0** |
| Head | flat plate, 12° tilt, irregular cells | half-ellipsoid cap 8.70 × 12.47 × 6.0 mm, level, its ends cut by the band's cylinder |
| Net | the AI's | grid, 13 holes across × 11 along (cells 1.79 × 2.72 mm on the surface), bright-cut bars 0.62 × 0.62, rim Ø1.2 |
| Bodies / genus | 1 / 119 | 1 / 108 |
| 18k weight | 4.46 g | 5.49 g |
| Photo silhouette IoU | 0.697 | 0.713 (sweep best 0.729 at 6 mm) |
| Overhang (AI head left outside the new cap) | – | 0 mm² |
| **Judge** | **PARTIAL (2.70)** | **MATCH (3.20)**: silhouette 3, motif 3, proportions 3, details 3 |

![CB11 regenerated: judge sheet](lattice_castable/img/CB11_regen_sheet.jpg)
*CB11 regenerated: the photo vs the rebuilt ring (photo-matched view, then 3/4, front, top, side).*

![CB11: AI (top) vs regenerated (bottom)](lattice_castable/img/CB11_regen_compare.jpg)
*CB11, AI head with its gauges enforced (top) vs the regenerated dome (bottom): front, 3/4, top.*

**How it works** (`engine/envelope.py`, runner `analysis/lattice_castable/regen.py`):

1. **`bore_frame`: a frame from the bore itself.**
   - `judge.find_bore` reads the axis off the whole outline, so a big head pulls it over: CB11's seed was **12.4°**
     off. A "level" dome built in that frame came out tilted, just like the AI's.
   - The axis is refined on the bore's own surface. Every normal of a cylinder lies ⟂ its axis, so the axis is the
     least eigenvector of Σ n nᵀ over the inner samples. The centre is an algebraic circle fit.
   - Result: bore radius 9.28 mm (the seed said 6.81) and band outer radius 10.60.
2. **`fit_footprint`: the head's footprint on the AI mesh**, at its widest section (y0 = 8.0), centred on the band
   for a mirror-symmetric design.
3. **The height comes from the photo.** `choose_height` builds the ring at a cap height of 5, 6, 7 and 8 mm and
   scores each against the photo's mask (`judge.silhouette_match`): IoU 0.697 / **0.729** / 0.707 / 0.688. The best
   is 6 mm; on a tie, the lighter one wins.
4. **`CapEnvelope.clip_r`: the cap rides over the finger.**
   - A level half-ellipsoid standing at y0 would dip about 2 mm into the finger at its ends: the bore runs along
     under the dome.
   - So the cap is cut by the band's outer cylinder. Its rim follows the finger like a saddle, and the rim wire
     runs along that curve.
5. **The net from a photo reading** (vision by this session, recorded in `regen.py` `READINGS`).
   - Zoomed on the dome's centre, the holes sit in aligned rows and columns: about 13 per row and 11 rows. The
     first reading ("diamond cells") was wrong. The diamond look is the bright-cut twist of each bar, not a
     staggered net.
   - Counts survive a 3/4 view; a period read off pixels does not: the photo's autocorrelation gave 54 × 74 px,
     foreshortened toward the rim.
   - `cell_sizes` turns the counts and the cap's two principal arc lengths into cell sizes on the surface:
     1.79 mm across × 2.72 mm along.
6. **`lattice_dome`.**
   - The cap is made as a 0.8 shell. `lattice.lattice(..., 'grid', mode='openwork', profile='brightcut')` cuts it
     through and lays the bars as 0.62 × 0.62 strips, the outline class, with a Ø1.2 rim.
   - The chart is turned so that "along" in the reading is along the finger (`_chart_turn`: the gradient of z in
     the conformal chart).
   - New in `lattice.py`:
     - the `grid` net: two wire families, each with its own spacing and an optional skew;
     - the `brightcut` profile: the strip's face rolls ±30° once per cell, so its faces alternate like cut
       facets;
     - `diamond`'s crossing angle is now `cross_deg`. Before, `lattice()`'s own `angle_deg` (the pattern rotation)
       shadowed it, so a diamond net always crossed at 60°.
7. **`replace_head`: the AI head out, the dome in.**
   - The AI head is cut away over the footprint's **box**. An ellipse is not enough: AI heads are squarer than
     their oval, and the elliptic cut left CB11's skirt corners as a 7.7 mm² spur.
   - The cut also takes the AI's rim where it sags below the base outside the shank bands. The band width is
     measured on the ring's sides, where there is nothing but shank.
   - `band_under=False`: the reading says CB11's split shank ends on the dome's rim, so nothing the AI left on top
     of the finger is kept.
   - The dome is fused, and only the main body stays. If more than a quarter of the metal would go, the head did
     not fuse, and `replace_head` raises instead of dropping it.
8. **#115's gauge chain** (`enforce_gauges`, `pad_thin`) then runs as on every lattice piece.
   - It raises the AI shank's thin spots and the slivers where a bar meets the rim at a shallow angle.
   - Regeneration alone was thickness FAIL: the AI's own shank is 0.64 mm thick (proven 0.93), plus 1.31 mm² under
     0.18. The chain brings it to PASS.

The self-check `engine/test_envelope.py` (offline, about 30 s) works on a synthetic band with a flat, tilted plate
head. It checks:
- the rhombus and cell arithmetic round-trip;
- the footprint is recovered within 3 %;
- both nets and the bright-cut bars give one watertight body with open cells;
- the apex sits at the envelope height;
- with fewer holes counted along, the holes come out longer along the finger;
- the plate is gone, including its low tilted end. With the end cut disabled, the same check finds the remnant;
- `bore_frame` recovers a ring turned 14° off every axis (axis error < 0.5°, radius within 0.05 mm);
- a clipped cap keeps clear of the bore.

## Stacked petal layers (item 4: `engine/petals.py`)

Tripo merges overlapping petals into one lump. On CB09 the lotus's two rings came back as flat, thick slabs. A
petal is a small, regular part, so it is built:

- **`petal_blade`** builds one petal:
  - a pointed lens outline, `W/2 · sin(πx/L)^0.75`;
  - the pavé field as a **0.6 skin**, the thinnest pavé skin the designers ship. The skin alone is the open
    underside: light, and lit from below;
  - a polished **rim 0.5 wide, standing 0.35** above the field;
  - cupped across the width and curled toward the tip.
- **`flower`** stacks `Ring`s of blades on a hub, each ring with its own count, size, tilt, phase and height.
  `stack_layers` lifts each upper ring until it clears every ring below it by **≥ 0.3 outside the hub**
  (`GAP_MIN`: closer petals fuse in the investment). Every blade runs into the hub, so the flower is one body.
- **The pavé** on each field is `surface_pave`'s job; nothing here re-implements a seat.
- **The self-check** `engine/test_petals.py` (offline, about 30 s):
  - A blade is watertight, its outline at the asked size, the rim proud by 0.35, and its volume that of a skin,
    not a solid.
  - Two rings of 8 (CB09's reading: 8 + 8, the upper turned 22.5°) collide when built at the same height
    (gap 0.0). The stack lifts the upper ring 1.05 mm, to a gap of 0.335 measured with manifold's `min_gap`.
  - The upper ring's tips fall between the lower ring's, and the flower is one body.

**First application to CB09** (`regen.py` `head_petals`, Ubicloud workflow `lattice-regen` run 39516377541, cached
mesh, 0 credits):
- What it does: the flower stands on the band's top, sized from the AI footprint (two rings of 8, the upper turned
  22.5°). The AI's petal slabs are cut away outside the band, and the upper ring's rise is swept against the photo.
- What works:
  - one watertight body, genus 11;
  - both leaves and the between-the-finger shank are kept;
  - castability WARN, with thickness and print pass and nothing under 0.18;
  - flow improves to 5 feeders (from 11);
  - the weight goes from 11.57 to 9.86 g in 18k (open undersides).
- What does not: **judge PARTIAL**, worse than the AI on the photo (silhouette IoU 0.826 → 0.734).
  - The rebuilt fields are smooth, where the photo and the AI carry pavé.
  - The centre has no brilliant and no ring of bezels.
  - The upper ring stands at 40°, where the photo's lies nearly flat. The silhouette sweep picked 40° on
    0.730–0.736, which barely separates the candidates, so the rise must come from a reading.
  - The flower is small against the leaves.
- Sheets: `lattice_castable/regen_out/CB09_regen_sheet.jpg` and `CB09_ai_sheet.jpg`; judgment `CB09_regen` in
  `judgments.json`.
- **So the AI's CB09 stays the delivered form for now.** Follow-up work:
  - fit the flower's axis and size on the AI flower;
  - lay `surface_pave` on each blade's field;
  - add a centre seat with its bezel ring;
  - read the upper ring's rise from the photo.
  - All of it is tracked in issue #190.

### CB09 rebuilt: flower fit, pavé per blade, centre (issue #190): PARTIAL → MATCH

The first application above was PARTIAL because it read the flower wrong and left it bare. #190 re-read it and
finished it (Ubicloud `lattice-regen` runs 39540829384 and 39542493158, the second confirming with castability on the manifold; cached `bench-complex-v1` mesh, 0 Tripo credits):

- **The reading** (by the building session, on the photo zoomed on the flower): **five** upper petals over **five**
  back petals turned half a petal (36°), not 8 + 8. Both rings lie nearly flat (10° and 12°). A petal is 0.38 × the
  flower's radius wide, with a thin rim (0.3). It is pavé to the rim, about 3 stones across. The centre is a round
  brilliant, 0.12 × the flower's diameter, in six claws. Five bezel-set melee sit between the upper petals.
- **Flower fit** (`petals.fit_flower`, `flower_frame`):
  - a plane is fitted by SVD to the samples off the band, re-selected each round, so the leaves and the stem drop
    out;
  - on CB09 the flower stands **20° off the band's up**, centred 2.4 mm along the finger, as in the photo;
  - only the flower's cylinder is cut from the AI mesh: 1.1 × the AI's radius, so its petal tips go too, and the
    band is spared. **Both leaves and the shank stay**;
  - a stem from the hub runs into the band.
- **Pavé per blade** (`petals.pave_blades`): each blade's field is a `surface_pave.SurfaceRegion`:
  - the skin's top inside the rim;
  - minus what a higher ring covers in the top view: no stone is set where nobody sees it, and a cutter under an
    upper blade would bite it across the 0.3 gap;
  - minus the centre's keep-out circles.
  The existing generator sets the stones, beads and seats (seat depth 0 on clean metal, open back through the 0.6
  skin, clearance 0.2 under the ring gap). There is no new seat code.
- **Centre** (`petals.centre_settings`):
  - a `seats.prong_head` with six claws;
  - a ring of `seats.collet_setting` bezels, clear of the claws by 0.3, sunk 1.0 so their lips sit just above the
    petals;
  - the hub top is level with the top ring (`flower(flush=True)`).
- **Sweep, on the photo silhouette:** the phase first, then the flower's scale as a tie-break.
  - The sheets are drawn in the known bore frame (`judge_sheet(frame=)`). The judge's own canonical frame tilts
    on this wide flat head, and with it the photo-matched view.
  - Phase 18°, scale 1.0.

| | AI (bench) | First pass (#73) | **Rebuilt (#190)** |
|---|---|---|---|
| Judge (rubric v3) | PARTIAL 2.70 | PARTIAL 2.70 | **MATCH 3.30** |
| Silhouette IoU, same bore frame | 0.779 | – | **0.805** |
| Stones / seat pits measured | melted bumps, no seats | 0 | **77 / 54–67** (two runs; pavé floor: ≥ 42 of the 126 read) |
| Castability | WARN (flow), thickness pass | WARN (flow), thickness pass | **WARN (flow), thickness pass**, nothing under the warn floor |
| Bodies / ring gap | 1 / – | 1 / 0.34 | **1 / 0.32** |
| 18k weight | 11.57 g | 9.86 g | **10.11 g** |

**Found on the way** (each is now a rule in the code):
- A lens outline with true points casts its tips as 0.38 "prongs". `TIP_R` clamps the half-width at 0.3.
- At 0.8 melee, the figurative bead rule (0.4 × D) gives 0.35 beads. These left 0.35 webs between bead and seat,
  which castability reads as thin prongs. The petals use 0.45, the top of the designer range (`FIELD['bead_d']`).
- A dense, high-genus result (genus 112) can come back from castability's 10 µm weld as a false "no closed solid".
  The runner now passes the manifold (`cast(..., solid=)`, as in #185).
- Cutting at the new flower's radius when it is smaller than the AI's left the AI's petal tips as slivers under the
  fail floor.

**Still short of the photo:**
- the centre stone reads a little small;
- the pavé is one size, where the photo's is graduated;
- the leaves keep the AI's bump pavé. They are outside this issue; `surface_pave` on the leaf blades is the next
  step.

Judgment: `CB09_lotus190` in `lattice_castable/judgments.json`. Sheets: `lattice_castable/regen_out/CB09_regen_sheet.jpg`
and `CB09_ai_sheet.jpg`.

### CB09 residuals: graded pavé, centre from the photo, leaf pavé (issue #223)

Ubicloud `lattice-regen` runs 39553096787 → 39557138207 → 39559642297 → 39561964016 → 39564148814 → 39571122571 → 39573962061 → 39585914189 → 39596221955 → **39598968548 = 39600939116** (seeded) on branch
`claude/builder-b-cb09-residuals` (cached `bench-complex-v1` mesh, 0 Tripo credits).

- **Graded pavé per blade** (`surface_pave(size_at=)`, `graded_pack`, `petals.graded_size`):
  - each calibrated size is hex-packed on its own zone, largest first, so the sizes keep the pavé gap and share
    beads;
  - a stone takes the largest of 0.8 / 1.0 / 1.2 that is ≤ 0.46 × the field's local width;
  - this gives two staggered stones across mid-petal, as the photo re-read found (pixel-measured, `regen.py`
    `READINGS`).
- **Centre from the photo's ratios:**
  - centre Ø = 0.116 × the flower's Ø (97 px over a 418 px tip radius), bezels 0.066 ×, both sized at the built
    radius;
  - at R 8.82 this gives a **2.0 mm** centre. The photo does not support "a larger centre": the old 2.3 mm was
    0.13 ×.
- **Leaf pavé** (`petals.leaf_fields`, `pave_leaves`):
  - a leaf is a connected patch of up-facing surface outside the flower's cut and the band;
  - its midrib (the long axis, fitted on the blade only, so a joined stalk does not turn it) stays stone-free;
  - `surface_pave` sets the stones on the AI surface: seats 0.33 D under the melted tops, bumps cleared, border
    0.15, 0.45 beads.
  - Found on the way:
    - the band must be a slab of its own width, not an endless cylinder, or the leaf beside the band along the
      finger is missed;
    - the 0.4 × D beads (0.35) left 0.349 webs read as thin prongs (run 39559642297), so the leaves use the
      petals' 0.45 beads;
    - a zero-volume flap from the pavé booleans read as a "nested shell". The fused flower is simplified at
      0.1 µm (b4a460f).
- **Seat pits with the leaves counted** (`judge.pave_seat_count_along`):
  - `pave_seat_layout` reads a ring's pavé in one radial field, and the leaves' seats face the flower's way, so it
    saw 76 of 122 cut seats;
  - the runner counts each leaf along the flower's axis on the samples within 1 mm of its seats, and the ring field
    on the rest, so no seat counts twice. The calibrated one-field judge is unchanged, and its count is kept beside.
- **Lattice row offsets** (`surface_pave` `best_hex_pack`): a seed on a narrow field's centreline sets one row
  where two staggered rows fit. A flat 2.1 mm strip goes 13 → 17 stones; CB09's blades only 49 → 49–50, as the
  lens field (10 mm² upper, 7 mm² lower) bounds them.

| | #190 (MATCH 3.30) | #223, run 39564148814 | #223, run 39571122571 | **#223, seeded, runs 39598968548 = 39600939116** | **#223, refined sweep, run 39612999464** |
|---|---|---|---|---|---|
| Petal pavé | one size, 0.8 | graded 0.8 / 1.0 / 1.2, 49 stones | graded, 49 stones | **graded 0.8 / 1.0 / 1.2, 49 stones** | graded 0.8 / 1.0 / 1.2, 48 stones |
| Centre / bezels | 2.3 / 1.3 mm | 2.0 / 1.15 mm (photo ratios) | 2.0 / 1.15 mm | **2.0 / 1.15 mm** | 2.0 / 1.15 mm |
| Leaves | the AI's melted bumps | cut pavé on both: 61 + 6 stones | 59 + 6 stones | **58 + 6 stones**, midrib clear | 64 leaf stones, midrib clear |
| Stones cut (photo reads 126) | 77 | 122 | 120 | **119** | 118 |
| Seat pits, one field (`pave_seat_layout`) | 54–67 | 76, PARTIAL | 86, PARTIAL | 72, PARTIAL | 78, PARTIAL |
| Seat pits with the leaves counted | – | – | 110 (leaves along the flower's axis) | **116 (89 ring + 25 + 2 along each leaf's own facing), MATCH** (floor: ≥ 101 of 126) | **102 (74 ring + 24 + 4), MATCH** (floor ≥ 101) |
| Silhouette IoU, bore frame (AI 0.779) | 0.805 | 0.806 | 0.808 | **0.792** (see "Reproducibility") | bank 0.784; **refined 0.839** (AI: bank 0.779, refined 0.904) |
| Castability | WARN (flow) | WARN (flow only) | WARN (flow only) | **WARN (flow only)**; thickness, print, clearance pass; nothing under the warn floor | WARN (flow only); thickness, print, clearance pass; nothing under the warn floor |
| Bodies / ring gap | 1 / 0.32 | 1 / 0.30 | 1 / 0.32 | **1 / 0.32** | 1 / 0.32 |
| 18k weight, recommended | 10.11 g | 9.49 g | 9.53 g | **9.54 g** | 9.54 g |
| 18k weight, lightest (`lighten.versions`) | – | – | – | **= recommended** (9.48 g on run 39585914189's STL: open_back saves 0 %, "no lighter safe option than recommended", castability warn) | = recommended (open_back saves 0 % on this layout, run 39585914189) |

Judgment: `CB09_residuals223` (run 39564148814), `CB09_residuals223_r2` (run 39571122571) and
`CB09_residuals223_r3` (run 39612999464) in `lattice_castable/judgments.json`, all **MATCH** with the same component scores as #190. Stone layout stays 3:
- the leaf pavé reads busy (dense beads), where the photo shows clean stones either side of a bold polished midrib;
- the leaf beside the band takes only 6 stones.

**Lightest version.** The `Weight versions` step of `lattice-regen` (`weights.py`, karats from `request.json`) took
57–66 min per piece on Ubicloud (2 M triangles, castability on every candidate). On CB09 no lighter version
passes: the pavé seats and open backs run through the petals, the leaves and the hub, so there is no closed
solid mass to scoop. Recommended = lightest = 9.48 g at 18k (runs 39573962061 and 39585914189 agree).

**Reproducibility (found on the way, fixed).** Runs on the same code read IoU 0.806, 0.808, 0.811, then 0.792, and
thickness pass on one run but a 1.69 mm² "prong" patch under the warn floor on the next.
- The cause was `head_lotus`'s flower fit on `ai.sample(400_000)` with no seed. `regen.py` (three samples) and
  `envelope.py` (two, CB11's cap fit) are now seeded.
- Two seeded runs (39598968548, 39600939116) agree on every number except the timings.
- **Seeded, IoU is 0.792: under the issue's 0.805 floor.** The unseeded fits differed by about 0.03 mm and 0.1°,
  yet IoU moved 0.792 ↔ 0.811. The photo-matched pose search (`silhouette_match`, a discrete bank) jumps on such
  small changes, so this piece's IoU carries about ±0.01 of measurement jitter. The #190 baseline of 0.805 was
  itself one unseeded draw. The geometry is unchanged (the sheets look the same).
- `lattice.pad_locations` (new): it pads a patch that castability reports under its class's engine floor (a 0.45
  bead read as a 0.50-floor prong), at castability's own location, to that floor. `pad_thin` stops at 0.25.
  `run.fix()` calls it at most twice and keeps a pass only if the thin area shrinks
  (`test_lattice_gauge` 6). On the seeded runs the first castability read already passes, so it does not fire.

**The silhouette measure, corrected (run 39612999464).** The "±0.01 jitter" above was wrong.
- Five random rigid moves of 0.1° / 0.03 mm move the bank IoU by ≤ 0.003, on both the AI mesh and the rebuild. The
  0.792 ↔ 0.811 spread was the unseeded flower fits building different geometry.
- What the bank misses is the **pose**. It samples at 20° azim/elev and 10° roll. For CB09 its best view is elev 60,
  but the photo's pose is elev 46–50. `judge.silhouette_refine` (new) searches a 5° grid around the bank's 8 best
  poses, then a pattern search to 1.25°, with the same projection, raster and IoU. `test_judge` checks a pose 9° off
  the grid: the bank reads 0.55 there, against 0.82 at the true pose, and the refined search finds it.
- At the photo's pose, the AI mesh reads **0.904** and the bank-swept rebuild **0.815**. The bank had picked the
  flower's phase (18°) from the off-pose view, which turned the petals half a step against the photo's.
- CB09's phase and scale are now swept on the refined IoU (`'sweep_iou': 'refined'`, CB09 only, CB11 unchanged):
  phase 10.5°, scale 1.0. The delivered ring reads **0.839 refined** (bank 0.784), with every other criterion held.

| CB09, refined IoU at the photo's pose | value |
|---|---|
| AI mesh (Tripo) | 0.904 |
| rebuild, bank-swept phase 18° (run 39600939116) | 0.815 |
| rebuild, refined sweep, before pavé (phase 10.5°) | 0.858 |
| **rebuild, refined sweep, delivered (run 39612999464)** | **0.839** |

The issue's floor (0.805) was set on the bank measure, where the rebuild and the AI both sat at a view 14° off the
photo. On the refined measure the rebuild clears 0.805, but **its outline is still 0.065 under the AI's**: the
rebuilt petal tips are a little narrower and shorter than the photo's. The rubric verdict (MATCH 3.30) stays the
design verdict; the IoU is informational (`judge.SIL_MATCH`).

**Still open:**
- the rebuilt petals' outline against the AI's (0.839 vs 0.904 refined): blade width/length per layer from the photo;
- fewer, larger leaf beads and a wider polished midrib.

### CB09 residuals 2: the back ring's phase, the reach swap, cleaner leaf pavé (issue #279)

Run of record: `regen.py` locally on branch head `5bd0321`, seeded, cached `bench-complex-v1` mesh, 0 credits (the
Namespace runners were stalled). Results are in `regen_out/CB09_regen.json`, `CB09_regen_sheet.jpg` and
`CB09_outline_gap.png`.

**What the outline gap was.** `outline_gap.py` overlays the photo mask on the piece's silhouette at the refined pose.
On #226's build the misses were whole back petals: blue where the photo shows a gap between two upper petals, and
red beside it where the photo's back petal is. The petal tips were not too narrow.
- **Widths:** measured on the photo, 0.36–0.39 × the tip radius, which is the reading's 0.38.
- **The back ring's phase.** Pixel tips about the centre stone put each back tip 24–34° past the upper tip before it
  (mean 27.8°), not 36°. The photo turns the other way from the flower frame: on `probe_rings.py`'s overlay, a
  +phase moves a petal clockwise in the image. So the offset is **44°** in the frame. The flower-only probe
  (refined IoU) agrees:
  - 36° (#226): 0.854
  - 40°: 0.871
  - 44°: 0.878
  - 48°: 0.886

  The pixel reading, 44°, is used, not the silhouette's best.
- **Reach was swapped.** #223's own pixel measure (upper tips 414–423 px, back ≈ 398) puts the upper ring at the tip
  radius and the back ring at 0.96 of it, but the reading had the two the other way round.

**Leaves.**
- `LEAF` values are read at call time.
- Beads: `bead_d` 0.6, flat pavé's Ø0.43–0.65 (CONVENTIONS §3), at or above every karat's pave_bead floor (22k 0.55).
- Edge: `edge_add` 0.05, so the stones run up to the edge as in the photo.
- Midrib: `midrib_half` 0.5, tapering to `midrib_tip` 0.15 at the tip (from the other #279 session).
- Seat cups (0.37 × D about each seat) are kept out of `enforce_gauges`, `pad_thin` and `pad_locations`
  (`lattice.kept_out`, `run.fix(keep_out=)`). 129 cups: pad_thin skipped 113 thin samples there.

| | #226 (run 39612999464) | **#279 (local, `5bd0321`)** |
|---|---|---|
| Rings: back phase / reach (upper, back) | 36° / 0.95, 1.0 | **44° / 1.0, 0.96** |
| Chosen phase / scale | 10.5 / 1.0 | 0.0 / 1.05 |
| Silhouette IoU, **refined** at the photo's pose (AI 0.904) | 0.839 | **0.882** (≥ 0.86); bank 0.783 (AI 0.779) |
| Leaves: stones (big + band-side) | 58 + 6 | **64 + 14** |
| Big leaf: beads / stone | 94 / 58 = 1.62, Ø0.45 | 88 / 64 = **1.38, Ø0.6** |
| Stones cut (photo reads 126) | 118 | **135** (51 petal, 78 leaf, centre + 5 bezels) |
| Seat pits with the leaves counted | 102 (74 + 24 + 4), MATCH | **129 (97 + 25 + 7), MATCH** (floor ≥ 101) |
| Castability | WARN (flow only), below_warn 0 | **WARN (flow only)**: thickness, print, clearance pass; below_warn 0; feeders 14 → 9 |
| Bodies / ring gap | 1 / 0.32 | **1 / 0.335** |
| 18k weight, recommended / lightest | 9.54 / = recommended | **10.18 / = recommended** (`weights.py`: open_back saves 0 %, "no lighter safe option than recommended", castability warn; `regen_out/CB09_weights.json`) |
| Judge (rubric v3) | MATCH 3.30 | **MATCH 3.55** (`CB09_residuals279`) |

**Stone layout stays 3.** Two gaps remain:
- The midrib is a stone-free strip on the AI leaf surface, not the photo's raised, polished vein. Building that vein
  means rebuilding the leaf in CAD (full-CAD track E/D), which is beyond this issue.
- In the point render the leaf pavé still reads bead-dense.

**Weight-versions runtime.** `weights.py` took 2.9 h here on 4 cores, against 57–66 min for #223's STL. The time goes in
`lighten.classify_faces`. It ray-casts twice per "deep" inward face in a Python loop, and the 2.39 M-face STL has
382 k of them (the seat cones face the axis), at ≈ 1.3 ms a cast.

## Known limits and next steps

- **CB11 is MATCH by regeneration (above).** What still differs from the photo:
  - the openings are clean rectangles between faceted bars, where the photo's read as twisted, arrow-like cells;
  - the dome is a touch less bulbous.
  - A finer bright-cut (facets cut into the bar tops, #76) and an arched, non-ellipsoid envelope (a superellipse
    cap) are the next refinements.
- **H7's infill pattern is the AI's.**
  - It is now at gauge and castable, but it keeps the AI's irregular coral-like look inside the petals.
  - A designer pattern (scroll or hex filigree, from the photo) in each petal cell needs a region per cell and the
    photo's pattern reading. That is the `lattice()` path, not done here.
- **CB09's petal layers** are rebuilt and judged MATCH (#190, above). The graded pavé, the photo-ratio centre and the
  leaf pavé are done in #223 (above), and the pavé seat floor passes with the leaves counted. Recommended =
  lightest at 18k (9.48 g; no safe scoop). The silhouette is measured at the photo's own pose (`judge.silhouette_refine`): 0.839, against the AI's 0.904.
  What is left: the petal outline against the AI's, and cleaner leaf pavé.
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
uv run python engine/test_envelope.py && uv run python engine/test_petals.py   # offline self-checks
uv run python analysis/lattice_castable/regen.py <work> <out> CB11  # item 3: <work>/eval/CB11_repaired.stl + photos/CB11.png
```

Per-piece results: `analysis/lattice_castable/results/*.json` (the regeneration: `CB11_regen.json`).

## CB11 in the customer job: escalation region `envelope` (#146)

The regeneration above ran only in this runner, so the launch gate's CB11 job kept delivering the AI's flat plate. In
gate run 5 it escalated on `design_match` alone (PARTIAL 2.70) through 7 attempts. The job now has it as an escalation
region (`engine/escalate.py` `rebuild_envelope`, PR #237):

1. **Net reading.** `DesignSpec.net` carries the net read on the photo: pattern, holes along and across, bar
   profile. CB11's bench reading records the 11 × 13 grid with bright-cut bars from the re-read above.
2. **The job's own frame.** The job knows its frame exactly (finger axis Y, head +Z, the ordered ID), so nothing is
   re-fitted. `bore_frame` read CB11's job mesh 7.5° off, with R 9.15 for the exact 8.66.
3. **Height.** The base is at 0.862 R and four cap heights (0.54–0.86 R) are scored against the photo's mask. 5.60 mm
   wins at IoU 0.700.
4. **Gauge chain on the AI metal only.** Run over the whole ring (v2), #115's chain re-voxelised the parametric
   bright-cut bars: 6 375 wires and 981 pad balls left lumpy bars and a row of balls on the rim, and the delivery was
   judged PARTIAL (details 2). With the chain on the AI metal outside the cap: 151–407 wires, and no pad pass because
   thickness passes without it.
5. **Ordered size.** The dome is cut by the band's outer cylinder, and CB11's split shank ends on the dome's rim. The
   AI head's underside, which had closed the finger hole on top, therefore goes with the head: ID 18.20 for 17.32.
   - Keeping the band under the dome does not help: the closing metal is the head's 25 mm underside, not the band.
   - So each arm of the split shank runs on over the finger as a hidden rail: 1.2 × 1.0 (the solid-shank floor),
     19.6 mm³ each, inner face on the exact bore, over the opening only.
   - A first try with the arms' measured section (3 × 2 over ±72°) weighed 9.84 g.
6. **Rebuilt-form judgment.** The recorded gate judgments judge the Tripo form, one key per design, so no rebuild could
   change them. `verify.judgment_key` replays `CB11+envelope` (`analysis/launch_gate/judgments.json`) only on an
   attempt whose regions step rebuilt the envelope; `launch_gate.judgments_for` carries those keys.

**Results:** CB11 job on the cached `bench-complex-v1` mesh (0 credits), US 7, 18k, with `regions=['envelope']`. The
steps up to the shank ran once (repair 206 s, canonicalise 723 s, shank 2 887 s on 4 vCPU); later versions replay that
mesh.

| | v2: chain over the dome | v3: chain on AI metal | **v6: + rails (96f0ebd)** |
|---|---|---|---|
| Judgment of the delivered renders | PARTIAL (details 2: lumpy bars, rim balls) | MATCH 3.20 | **MATCH 3.20** (`CB11+envelope`) |
| `ring_id` (target 17.320) | not measured | 18.169 FAIL | **17.294 pass** (−0.026) |
| Castability | WARN | WARN | WARN |
| 18k (recommended / lightest) | – | 5.36 / 5.36 g | 5.67 / 5.67 g (21k 6.24, 22k 6.51, 14k 4.78) |
| Watertight, bodies | yes, 1 | yes, 1 | yes, 1 |

`verify` on the v6 delivery, with the gate's recorded judgments: design_match, castability (WARN), ring_id, weight
(5.67 g, predicted 1.2–6.4), stone_seats and watertight all pass. `render_quality` fails in these local runs only
because the session has no Blender (stub renders). The gate's Ubicloud runner renders with Cycles.

![CB11 job, envelope region: photo, then three-quarter, front, top, back, low](lattice_castable/img/CB11_job_envelope.jpg)
*CB11 delivered by the job with the envelope region (v6). The left image is the photo.*

![CB11 v2: gauge chain over the dome](lattice_castable/img/CB11_job_envelope_v2_lumpy.jpg)
*v2, for comparison: the gauge chain over the parametric dome made the bars lumpy (judged PARTIAL).*

**Residuals.** These keep the judgment at 3.20 and not 4:
- the photo's openings read as arrow- or star-like cells, the rebuild's as rectangles (motif 3);
- the dome is a little lower and squarer at its ends than the photo's egg-shaped bombé (silhouette 3, proportions 3).
