# Non-ring customer jobs (issue #208, launch gate blocker #1)

`engine/job.py` used to raise "Phase 3 jobs are rings" on every pendant, earring, necklace and bracelet: 12 of the
49 part-A gate failures. Since PR #216 `run_job` dispatches on the reading's category and runs these pieces through
`engine/nonring.py`:

    cast_part → repair (repair_part) → trim → symmetry → findings → seats → lighten → castability → render → export → judge

Tennis and line bracelets are rebuilt as standard links (`bracelet.line_bracelet`). The workflow `non-ring-jobs`
runs the 12 designs through the gate's own per-design runner (`tools/launch_gate.py run`, the guarded job with its
retry and escalation ladder) on their cached meshes: 0 Tripo credits. Results go to the release `non-ring-jobs`,
never to `launch-gate`.

## Run 1 (workflow run 39544583211, PR head `bdbd04a`)

Every design reached a typed outcome: no crash and no "Phase 3 jobs are rings". 2 delivered and 10 escalated.

| Design | Piece | Outcome | Failing checks (first attempt = last) |
|---|---|---|---|
| CB18 | earring, chain tassel | **delivered** | none |
| glbr0031 | line bracelet (rebuilt links) | **delivered** | none (render_quality on attempt 0, passed on the re-render) |
| H4 | halo bracelet / pendant | escalated | design_match 2.80/4, castability (thickness, print), weight **0.03 g** |
| H5 | butterfly pendant on a chain | escalated | design_match 2.40/4, castability (thickness, print, clearance), weight **0.09 g** |
| H7 | drop earring, French hook | escalated | castability (clearance), weight **0.13 g**, render_quality |
| CB10 | lattice pendant | escalated | design_match 2.00/4, castability (clearance), weight **0.01 g**, render_quality |
| CB16 | sculpted pavé pendant | escalated | design_match 1.90/4 |
| CB17 | sculpted pavé stud | escalated | design_match 1.30/4 |
| neck10010 | pendant on a chain | escalated | design_match 2.90/4, castability (clearance), weight **0.06 g**, render_quality |
| CB21 | cuff | escalated | design_match 3.25/4, watertight |
| CB22 | bangle | escalated | weight 70.57 g over the accepted 1.4–69.3 g |
| CB23 | bracelet | escalated | design_match 2.40/4 |

### Root cause of the 0.01–0.13 g pieces: the cast part came back as a hollow shell

Reproduced on H5's cached mesh.

1. `cast_part` is right: the chain is stripped at a 3-voxel opening, and the part is 29.3 × 29.3 × 16.4 mm.
2. The full-resolution repair is wrong: 3.4 mm³ in 4,402 shells (genus −4,348), where the part's analysis grid
   holds 5,664 mm³. The trim then keeps 2 mm³ in 46 bodies, which is exactly the delivered `watertight, 5.709 mm3,
   46 bodies`.
3. The crop of the part's box cuts the chain wire open, and the repair's voxel fill (`binary_fill_holes`) leaks in
   through the cut, so only the surface shell is left.
4. The first fix capped each box face, one quad per coarse cell. Each quad is an open component of about 0.5 mm²,
   and `repair.drop_debris` drops open scraps under 1 mm²: it dropped exactly the 299 caps.

| H5 part, voxel fill at the remesh pitch (0.05 mm) | Volume |
|---|---|
| run 1 (crop by triangle centre, no caps) | 3.4 mm³ (shell) |
| caps as separate quads (dropped as debris) | 214 mm³ (shell) |
| **caps as connected sheets** (`box_caps`, grown ≈ 1 mm past the cut) | **4,829 mm³** |

### Fix (PR #216)

- `nonring.crop` clips the triangles exactly at the box planes, so a cut wire ends on its cap.
- `nonring.box_caps` builds one connected sheet per cut on each box face. The cells share their corners, and each
  sheet is grown about 1 mm past the scene's solid cells there, so the debris pass keeps it. The box margin is 3
  voxels, past the trim hull's 2, so the trim removes the caps with the stubs.
- `nonring.repair_part` flags a repair under half the grid's solid volume as not solid. The job's `repair` step
  then fails instead of passing a shell on to the weight check.
- Self-checks (`engine/test_nonring.py`):
  - the trimmed synthetic pendant is one body at ≥ 90 % of its disc volume (before the fix: 0.24 of 1,776 mm³);
  - the caps survive `drop_debris`;
  - an open sphere is reported as not solid.

## Run 2

Pending: the 12 designs on the fixed head (`analysis/non_ring/RUN`).
