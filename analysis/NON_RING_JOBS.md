# Non-ring customer jobs (issue #208, launch gate blocker #1)

Until #208, `engine/job.py` stopped every pendant, necklace, earring and bracelet with "Phase 3 jobs are rings",
so 12 of the 49 launch-gate part-A designs could never pass. They are H4, H5, H7, CB10, CB16, CB17, CB18, CB21,
CB22, CB23, glbr0031 and neck10010. They now run through the same guarded customer job as rings
(`retry.guarded_job` → `job.run_job` → `verify`), with steps 6–9 replaced:

| step | module | what |
|---|---|---|
| cast_part | `engine/nonring.py` | Tripo models the **whole photo** (both earrings of a pair, ear wires, the necklace chain, the full bracelet loop: seen on all 12 gate meshes). The cast part is found on a coarse voxel grid of the closed scene. **Earrings:** one of the pair, plus the bought ear wire stripped by position (top slices with < 30 % of the fullest slice; H7's hook is as thin as its own filigree, and a morphological opening took CB17's tassels). **Bought chain in the reading:** stripped by the smallest opening after which the largest thick body spans < ½ of the scene (H5: 3 voxels). **Real size:** the largest dimension of a pendant or earring = the class size `weight.py` predicts from (25 / 25 / 30 mm); a bracelet loop's centreline = the ordered length; a bangle or cuff inner perimeter = `bracelet.oval_for_wrist`'s. **Frame:** `findings.py`'s (hang +Y, face XY); bracelets: loop axis → Y. |
| repair | `nonring.repair_part` → `engine/repair.py` | the part's crop, clipped exactly at the box planes and capped over the scene's solid cells; the voxel remesh closes gaps of 1, 3, then 6 voxels until the repaired volume reaches half the analysis grid's solid (see run 1) |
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

**Root cause of the 0.01–0.13 g deliveries** (the five pieces whose part is cut out of a larger scene): run 1
cropped the raw triangles to the part's box and repaired the crop. The crop cut the chain wire open, and the part,
magnified 3–8× past the nominal size the ring path repairs at, has micro-gaps wider than the remesh's one-voxel
closing. The voxel fill leaked, and the crop repaired to a shell: H5 3.2 mm³ in 4 402 shells (402 shells even at a
0.26 mm pitch). Two fixes after run 1:
- the crop is clipped exactly at the box planes and capped (`nonring.box_caps`);
- `repair.repair(close_vox=…)` closes wider gaps (1 → 3 → 6 voxels) until the part is solid. H5 is then
  4 840 mm³ at close 3.

Repairing the whole scene at real size also closes it (H5: one body, 4 564 mm³ trimmed, 0.166 mm pitch), as
`analysis/phase4/holdout_generate.py` did. The crop keeps a finer pitch on the part, so the crop path was kept.

**What is not this job path's to fix:**
- `design_match` on CB16, CB17 and CB23 reads the recorded judgment of the Tripo form (`launch_gate.judgments_for`,
  kind `gate`/`bench`), which rates that form as different or partial before the engine touches it.
- Castability on filigree and lattice (H7, CB10, neck10010) needs procedural lattice at the designer gauge
  (`engine/lattice.py`), as PHASE4_RESULTS §3.7 found.
