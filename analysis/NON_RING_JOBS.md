# Non-ring customer jobs (issue #208, launch gate blocker #1)

Until #208, `engine/job.py` stopped every pendant, necklace, earring and bracelet with "Phase 3 jobs are rings",
so 12 of the 49 launch-gate part-A designs could never pass. They are H4, H5, H7, CB10, CB16, CB17, CB18, CB21,
CB22, CB23, glbr0031 and neck10010. They now run through the same guarded customer job as rings
(`retry.guarded_job` → `job.run_job` → `verify`), with steps 6–9 replaced:

| step | module | what |
|---|---|---|
| cast_part | `engine/nonring.py` | Tripo models the **whole photo** (both earrings of a pair, ear wires, the necklace chain, the full bracelet loop: seen on all 12 gate meshes). The cast part is found on a coarse voxel grid of the closed scene. **Earrings:** one of the pair, plus the bought ear wire stripped by position (top slices with < 30 % of the fullest slice; H7's hook is as thin as its own filigree, and a morphological opening took CB17's tassels). **Bought chain in the reading:** stripped by the smallest opening after which the largest thick body spans < ½ of the scene (H5: 3 voxels). **Real size:** the largest dimension of a pendant or earring = the class size `weight.py` predicts from (25 / 25 / 30 mm); a bracelet loop's centreline = the ordered length; a bangle or cuff inner perimeter = `bracelet.oval_for_wrist`'s. **Frame:** `findings.py`'s (hang +Y, face XY); bracelets: loop axis → Y. |
| repair | `nonring.repair_part` → `engine/repair.py` | the part's crop, clipped exactly at the box planes and capped with one connected sheet per cut (`box_caps`: over the scene's solid cells and over the fine mesh's own cross-section), so the voxel fill cannot leak through a cut chain wire; the photo-floor pass only when the scene had a floor (H4, run 2); a repair under half the analysis grid's solid is reported as not solid |
| trim | `nonring.trim` | the repaired scene ∩ the part's hull (its voxels dilated past the opening), debris < 5 % dropped |
| symmetry | `symmetry.symmetrize(ring=False)` | as for rings, gated by the reading |
| findings | `pendant.make_pendant`, `earring.make_earring`, bracelet notes | bail from the reading (`none` when the AI modelled one), hook / lever-back / post / eye from the reading, mirrored or copied pair laid flat; station bracelets list their bought chain and clasp |
| (tennis / line) | `bracelet.line_bracelet` | standard links from the photo's stone, repeated to the ordered length, never the AI loop (ledger #52) |

Then the shared steps run unchanged: seats, lighten (with the real category), castability (`kind=None`, like
`verify`), render, export (bought findings on the spec sheet) and judge. A non-ring order has no finger size:
`{'length_mm': L}` or `{'wrist_mm': W}` for bracelets; the gate's US 7 is ignored (`order.target_id_mm` = null,
so the weight check predicts from the class size).

Self-checks: `engine/test_nonring.py` (synthetic chain, pair and loop scenes; 4 end-to-end non-ring jobs) and
`engine/test_job.py` (rings, unchanged).

## Run 1 (workflow `non-ring-jobs`, run 39544583211, engine `bdbd04a`, cached meshes, 0 Tripo credits)

| design | piece | outcome | attempts | failing after the escalation |
|---|---|---|---|---|
| CB18 | earring, chandelier (wire loops) | **pass** | 1 | none |
| glbr0031 | bracelet, tennis (rebuilt as 28 standard links) | **pass** | 2 | none (attempt 0: render_quality) |
| CB16 | pendant, figurative pavé | escalated | 5 | design_match (different, 1.90/4) |
| CB17 | earring, chandelier | escalated | 6 | design_match (different, 1.30/4) |
| CB23 | bracelet, link | escalated | 5 | design_match (partial, 2.40/4) |
| CB22 | cuff | escalated | 3 | weight (70.6 g; accepted 1.4–69.3) |
| CB21 | cuff, pavé figurative | escalated | 4 | design_match (partial 3.25/4), watertight |
| H4 | station bracelet | escalated | 6 | design_match, castability, weight (0.03 g) |
| H5 | pendant on chain | escalated | 6 | design_match, castability, weight (0.09 g) |
| H7 | earring drop, filigree | escalated | 8 | castability, weight (0.13 g), render_quality |
| CB10 | pendant on chain | escalated | 7 | design_match, castability, weight (0.01 g), render_quality |
| neck10010 | pendant on chain | escalated | 7 | design_match, castability, weight (0.06 g), render_quality |

**Done-criterion 1 met:** all 12 reach delivery or a typed escalation; none stops with "Phase 3 jobs are rings",
none crashes. 2 of 12 pass.

**Root cause of the 0.01–0.13 g deliveries.** These are the five pieces whose part is cut out of a larger scene.
- Run 1 cropped the raw triangles to the part's box and repaired the crop. The crop cut the chain wire open, the
  repair's voxel fill (`binary_fill_holes`) leaked in through the cut, and the part came back as a shell.
- H5: 3.4 mm³ in 4,402 shells. The analysis grid holds 5,664 mm³. The trim then kept 2 mm³ in 46 bodies, which is
  the delivered `watertight, 5.709 mm3, 46 bodies`.

Measured on H5's cut-out part (fill at the remesh pitch, 0.05 mm):

| H5 cast part | fill, 1-voxel closing | fill, 3-voxel closing |
|---|---|---|
| run 1: crop by triangle centre, no caps | 3.4 mm³ (shell, in `repair`) | n/a |
| caps, one quad per coarse cell (`5834eb8`) | 214 mm³ (shell) | 23 mm³ in `repair` (shell) |
| **caps as connected sheets (`61cc08a`)** | **4,829 mm³**; `repair`: **4,719 mm³, 1 shell, genus 12, watertight, 119 s** | 4,840 mm³ |

- **The caps had to survive `repair.drop_debris`.** It drops open components under 1 mm². One quad per 0.68 mm
  coarse cell is about 0.5 mm², so the pass dropped exactly H5's 299 caps.
  - An early experiment closed 3 voxels on the *welded* crop, before the debris pass, so it kept the caps. It read
    as "the micro-gaps need a 3-voxel closing" (`5834eb8`, the run 2 first dispatched).
  - Inside `repair`, a 3-voxel closing still gave a 23 mm³ shell.
- **The fix (`61cc08a`):** `box_caps` builds one sheet per cut. The cells share their corners, and each sheet is
  grown about 1 mm past the scene's solid cells on the box face.
  - The debris pass now keeps them (0 open scraps dropped), and the default one-voxel closing fills the part.
  - `repair.py` is back to main's version, and rings are untouched.
- **Self-checks:**
  - the trimmed synthetic pendant is one body at ≥ 90 % of its disc volume (before the fix: 0.24 of 1,776 mm³);
  - the caps survive `drop_debris`;
  - an open sphere is reported as not solid.

Repairing the whole scene at real size also closes it (H5: one body, 4 564 mm³ trimmed, at a 0.166 mm pitch), as
`analysis/phase4/holdout_generate.py` did. The crop keeps a finer pitch on the part (0.05 mm), so the crop path was
kept.

**What is not this job path's to fix:**
- `design_match` on CB16, CB17 and CB23 reads the recorded judgment of the Tripo form (`launch_gate.judgments_for`,
  kind `gate`/`bench`), which rates that form as different or partial before the engine touches it.
- Castability on filigree and lattice (H7, CB10, neck10010) needs procedural lattice at the designer gauge
  (`engine/lattice.py`), as PHASE4_RESULTS §3.7 found.

## Run 2 (workflow run 39560173149, engine `61cc08a`, cached meshes, 0 Tripo credits)

All 12 designs reach delivery or a typed escalation. 2 pass: CB18 and glbr0031, as in run 1. The cut-out parts are
solid now: CB10, H5, H7 and neck10010 deliver one watertight body at real grams. Only H4 is still a shell; it is
fixed after the run (below).

| Design | Outcome | Attempts | Delivered (attempt 0) | Failing after the escalation |
|---|---|---|---|---|
| CB18 | **pass** | 1 | 3.94 g, 2 bodies | none |
| glbr0031 | **pass** | 2 | 30.69 g, 28 links | none |
| CB10 | escalated | 5 | 17.50 g, 1 body (run 1: 0.01 g) | design_match (partial, 2.00/4) |
| CB16 | escalated | 5 | 14.95 g, 1 body | design_match (different, 1.90/4) |
| CB17 | escalated | 6 | 15.59 g, 4 bodies | design_match (different, 1.30/4) |
| CB23 | escalated | 5 | 56.26 g, 1 body | design_match (partial, 2.40/4) |
| neck10010 | escalated | 5 | 3.33 g, 1 body (run 1: 0.06 g) | design_match (partial, 2.90/4) |
| H7 | escalated | 7 | 4.09 g (run 1: 0.13 g) | castability (thickness, print: AI filigree under the gauge) |
| H5 | escalated | 6 | **70.26 g** (run 1: 0.09 g) | design_match (2.40/4), weight (over the accepted 0.9–42.8 g), render_quality |
| CB22 | escalated | 3 | 70.57 g, 1 body | weight (over the accepted 1.4–69.3 g) |
| CB21 | escalated | 4 | 47.81 g | design_match (3.25/4), watertight |
| H4 | escalated | 6 | 0.03 g, 18 bodies | design_match, castability, weight (still a shell: fixed after the run) |

### H4: the caps read as a photo floor

H4's cast part is the triple-halo station: 36.3 × 11.7 × 6.1 mm, cut out of the chain at the two ends of the bracelet
axis.
- With `floor=True` (the job's setting), `repair.drop_floor_sheets` takes the two caps for photo-floor sheets: thin,
  flat sheets at the extremes of the part (z = −17.9 and +18.2, 0.001 mm thick). It drops them, and the fill leaks
  again. At the 0.04, 0.08 and 0.16 mm pitches, H4 comes back as 3, 9 and 57 mm³ shells. The surface itself
  encloses 1,032 mm³ with consistent normals.
- **Fix:** `repair_part` runs the photo-floor pass on the part only when the scene's own repair found a floor
  (`cast_part` records `analysis_grid`'s floor-sheet count as `CastPart.scene_floor`).
- H4 then repairs to 1,035 mm³ in 1 shell (genus 19, watertight, 86 s). The trim keeps 1 body of 965.6 mm³:
  **14.97 g** in 18k, inside the predicted 0.6–21.9 g. The test helper now repairs through `repair_part(floor=True)`,
  as the job does.

### What is left on these 12, and whose it is

- **design_match** (CB10, CB16, CB17, CB23, neck10010, H5, CB21) reads the recorded judgment of the Tripo form
  (`launch_gate.judgments_for`), which rates that form as partial or different before the engine touches it.
  This is the gate's form-fidelity work (recognize-and-rebuild #194, gate issues #136, #137), not this job path's.
- **castability**: H7's AI filigree is under the designer gauge. Procedural lattice at the gauge is `engine/lattice.py`'s
  work (PHASE4_RESULTS §3.7, gate issues #146, #202).
- **weight over the band**: H5 (70.3 g against an accepted ≤ 42.8 g) and CB22 (70.6 against ≤ 69.3). H5's
  butterfly comes out 29 × 29 × 16 mm at the 30 mm class size: the AI form is deep, and lighten keeps it solid.
- **watertight**: CB21's delivered STL. This is the same pinch class as the rings (#209, `export.seal_pinches` on
  PR #213).

## Run 3 (workflow run 39570896475, engine `fa9edd4`, cached meshes, 0 Tripo credits)

The H4 fix holds: H4 delivers one watertight body at **14.96 g**, inside the predicted 0.6–21.9 g (run 2: a 0.03 g
shell in 18 bodies), and its weight and castability checks now pass; only design_match is left. Every other design
repeats run 2 exactly (same grams, same failing checks), so nothing regressed. 12/12 reach delivery or a typed
escalation; 2 pass (CB18, glbr0031).

| Design | Outcome | Attempts | Delivered (attempt 0) | Failing after the escalation |
|---|---|---|---|---|
| CB18 | **pass** | 1 | 3.94 g, 2 bodies | none |
| glbr0031 | **pass** | 2 | 30.69 g, 33 bodies (links) | none |
| H4 | escalated | 5 | **14.96 g, 1 body** (run 2: 0.03 g) | design_match (partial, 2.80/4; weak: stone_layout) |
| CB10 | escalated | 5 | 17.50 g, 1 body | design_match (partial, 2.00/4) |
| CB16 | escalated | 5 | 14.95 g, 1 body | design_match (different, 1.90/4) |
| CB17 | escalated | 6 | 15.59 g, 4 bodies | design_match (different, 1.30/4) |
| CB23 | escalated | 5 | 56.26 g, 1 body | design_match (partial, 2.40/4) |
| neck10010 | escalated | 6 | 3.33 g, 1 body | design_match (partial, 2.90/4), castability (flow) |
| H7 | escalated | 7 | 4.09 g, 4 bodies | castability (thickness, print: AI filigree under the gauge) |
| H5 | escalated | 6 | 70.27 g, 1 body | design_match (2.40/4), weight (over the accepted 0.9–42.8 g), render_quality |
| CB22 | escalated | 3 | 70.57 g, 1 body | weight (over the accepted 1.4–69.3 g) |
| CB21 | escalated | 4 | 47.81 g | design_match (3.25/4), watertight (#209) |

The remaining escalations are the other blocks' work listed above; this job path's done-criteria are met.

## Weight over the band: H5 and CB22 (#251)

**Cause.** `lighten.versions` did find an open back on both pieces. The **recommended** scoop was then rejected by
castability, and the recommended version, which is the one the gate orders, shipped the solid Tripo metal.
- **H5.** Tripo models the butterfly as a slab about 16 mm deep, so the cast part is 4,534 mm³ (70.27 g in 18k).
  - The recommended open back (wall 1.25, `min_depth` 1.0) failed `thickness` and `print`: one 0.10 mm "web" of
    30 mm² at the back face (z ≈ 4.2).
  - The lightest one (wall 0.6) passed at 35.94 g, but the gate orders the recommended version.
- **The web is a knife-edge rim around the whole mouth.** `_clean`'s morphological opening (a ball of radius
  `min_depth / 2`, 0.5 mm for the recommended version) rounds the cavity's rim where it meets the concealed face.
  - That leaves a fillet of metal that thins to nothing at the face.
  - The lightest version's 0.25 mm ball leaves a smaller one, which castability only warns about.
  - A synthetic 20 × 16 × 10 slab shows the same thing: 20 rim patches of 0.11–0.16 mm, with `thickness` and
    `print` at WARN.

**Fix (`lighten._square_mouth`).** After the opening, the protected voxels within the opening radius of both the
air and the cleaned cavity are given back.
- The channel walls now run straight out to the back face, as a designer's U-channel does.
- Every wall is still bounded by `_protect`, so the karat floors are unchanged.
- `engine/sculpt.py` builds its figure scoop with the same `open_back_mask`, so CB22 (a figurative serpent cuff)
  gets the fix too.

**Self-check:** `test_lighten.test_deep_slab_mouth_square`. On the synthetic slab, the mouth is as wide as the
channel at mid-depth, and `thickness` and `print` read PASS. It fails on main (thickness p1 0.16 mm, 9.95 mm²
under the warn floor) and passes with the fix (p1 1.27 mm, 0 mm²). `test_lighten` and `test_sculpt` pass in full.

**Local results** (cached gate meshes, 0 Tripo credits, the job's own `versions()` on the mesh after `seats`, 18k):

| Design | Recommended before (run 3) | Recommended after | Lightest after | Castability | Accepted band |
|---|---|---|---|---|---|
| H5 | 70.27 g (solid; the scoop was rejected) | **41.29 g** (open back) | 35.93 g | WARN (no regression) | 0.9–42.8 g |
| CB22 | 70.57 g (as built) | **52.93 g** (figure scoop, wall 1.5 / rail 1.6) | 33.79 g (wall 0.8) | WARN | 1.4–69.3 g |

- CB22's figure ladder: the recommended 1.2 mm wall (35 % saved, 5 porosity-risk masses) was rejected for having
  more porosity-risk masses than the solid, so the 1.5 mm wall (25 % saved, 1 mass) is the one used.
- **H5 is inside the band, but only just**, because the 16 mm depth is still Tripo's. A flat pavé butterfly
  pendant is 2–3 mm deep. Correcting the depth needs a depth estimate in the photo reading (it has none today),
  so it is left as a follow-up rather than guessed.

## Run 4 (workflow run 39596380314, engine `b53acfa` = #251's fix, cached meshes, 0 Tripo credits)

**H5 and CB22 now pass `weight`.** The other 10 designs repeat run 3's outcome and failing checks, so nothing
regressed. 12/12 reach delivery or a typed escalation; 2 pass (CB18, glbr0031).

| Design | Run 3 | Run 4 | Failing after the escalation (run 4) |
|---|---|---|---|
| H5 | 70.27 g, weight FAIL | **41.29 g, weight pass** (2,664 mm³, 1 body, castability WARN) | design_match (2.40/4), render_quality (as in run 3) |
| CB22 | 70.57 g, weight FAIL | **52.93 g, weight pass** (3,415 mm³, 1 body, castability WARN) | render_quality (see below) |
| CB18, glbr0031 | pass | pass | none |
| H4, CB10, CB16, CB17, CB23 | escalated | escalated | design_match (as in run 3) |
| neck10010 | escalated | escalated | design_match, castability (flow) (as in run 3) |
| H7 | escalated | escalated | castability (as in run 3) |
| CB21 | escalated | escalated | design_match, watertight (as in run 3) |

**CB22's new failure: `render_quality` on the hollowed cuff.**
- `render_01`: highlight clipping 0.067–0.068 against ≤ 0.0427; after the rerender, object luma 0.707 against
  ≥ 0.7067.
- The failure follows the hollowed metal, not this change:
  - builder-c's branches, which also deliver CB22 hollowed (53.14 g; runs 39592558121 and 39594940127), fail with
    the same numbers;
  - every run that ships the solid cuff (70.57 g) passes.
- The open back on the wrist side is the designer's build for a cuff; the render's lighting and framing do not yet
  handle the visible inner channel. Follow-up: #261.

## Run 5 (workflow run 39615015498, engine `981d082` = #261's fix, cached meshes, 0 Tripo credits)

**CB22 is delivered.** It needs one attempt, with every check passing:

| Check | CB22 result |
|---|---|
| weight | 52.93 g |
| watertight | yes, 3,415 mm³, 1 body |
| castability | WARN |
| design_match | MATCH 3.70/4 |
| render_quality | 7 renders at catalogue quality |

The other 11 designs have the same status and failing checks as run 4. 3 designs now pass: CB18, glbr0031 and CB22.

**Cause (#261).** The judge composites each PNG on white, downscales it to 1024 px and masks alpha > 0.5. The
anti-aliased silhouette pixels, blended with white, therefore count as "blown". The hollowed cuff has much more
silhouette than the solid one.
- On CB22's hero linear buffer at the same exposure, the straight-colour blown share is 3.6 % but the judged share
  is 6.4 %.
- The first fix (13f0151) was a highlight-priority meter on straight colour, so it could not see this. CI run
  39605770423 still failed with clip 0.064, and the retry dropped luma to 0.682.

**Fix.** `render.highlight_priority`, called in `develop_png`, measures each candidate exposure with the judge itself
(`render.judged`). It steps down 0.05 stop until the judged clip_high is ≤ 0.040, never to a judged luma under the
floor + 0.005. Views that don't clip are developed as before, and the bands are unchanged.

CB22's views after the fix:

| View | clip_high (ceiling 0.0427) | object_luma (band 0.7067–0.8246) |
|---|---|---|
| hero | 0.0381 | 0.724 |
| three_quarter_left | 0.0368 | 0.716 |
| side | 0.0322 | 0.736 |
| front | 0.0390 | 0.753 |

**Gold render gate on `981d082`** (release `renders-gold-claude-builder-a-cuff-render`):
- 9/9 designs pass, with no new failing view.
- rg154's top view goes from clip 0.083 to 0.080. Its exposure is held at the luma floor, so it still fails, as it
  already did on v1.
