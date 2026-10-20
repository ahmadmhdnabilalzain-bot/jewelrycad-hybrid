# Symmetry: mirror plane of the AI mesh and mirror-averaging (`engine/symmetry.py`, issue #129)

PLAN §2 step 4: *"Canonicalise: … detect symmetry and mirror-average where the design is symmetric."*

## Problem
Tripo's output of a symmetric ring is lopsided: one shoulder is fatter, the head leans, the far side is softer.
Every later step inherits that: the shank fit, the seats, the weight and the judge. A designer builds a symmetric
piece symmetric. Until now nothing measured the mirror plane of the AI mesh, and nothing symmetrised it.

## What the job does (step 7b `symmetry`, after `canonicalise`)
1. **Plane.** `find_plane(mesh, x, axis=Y)`: a ring's mirror plane contains its finger axis, and the bore is the
   one feature the job makes exact. So only the turn about the axis (≤ 10°) is fitted. The fit minimises the
   truncated point-to-plane distance from the mirrored surface to the surface. Only the **head** is scored
   (`head_points`): the plain band is symmetric under any plane through the axis, so it says nothing.
   Two numbers come out:
   - `score`: the fraction of mirrored points within 0.1 mm-ish (1 % of the piece). This is surface agreement.
   - `match`: the fraction within 0.5 mm-ish (4 %). Are the same motifs present on both sides?
2. **Gate** (`should_symmetrize`): the photo reading is `mirror` **and** `match ≥ 0.80`. A `none` or `polar`
   reading never averages.
3. **Average** (`mirror_average`):
   - the signed distance on a grid symmetric about the plane: a parity inside test, then the exact point-to-plane
     distance in a 2-voxel band
   - averaged with its mirror, then marching cubes at a 0.05 mm pitch
   - repair's guarded decimation to 500 k faces
   - the result is watertight by construction
4. **Guard** (`harm`): the average is kept only if it took nothing away:
   - |volume change| ≤ 6 %
   - ≤ 1 % of the surface ends up more than half the match tolerance from the result
   - no more bodies than before
   - watertight

   Otherwise the job keeps its input mesh and reports why.

The guard exists because of a property of the average. Averaging two signed distances keeps a feature only where
it overlaps its own mirror image. A wire, prong or motif whose partner is more than its own width away is
**erased**. That straightens a lopsided piece, but it destroys an asymmetric one, or any feature Tripo put in a
different place on each side. The mean surface distance hides this; the lost surface and the volume show it.

`mirror_half` (keep one half, mirror it, union; exact) is there as well, but the job doesn't use it: it needs to know
which half is the right one, and the photo does not say.

## Calibration (training data only; the blind holdout targets were never opened)
Two sources:
- `tools/symmetry_calibration.py` on all 49 training meshes (workflow `symmetry-calibration`, run 39462933857, rows
  in `analysis/symmetry/calibration.json`)
- the Tripo ring GLBs in the cache, with my own reading of their input photos (`analysis/symmetry/tripo.json`)

Each designer file is measured in four ways:
- the plane numbers
- **no harm:** averaging the file itself. How far it moves, the volume, and the castability verdict before and after
- **lopsided known answer:** the file is distorted antisymmetrically (one side 0.12 mm fatter and the other
  thinner, the head shifted 0.25 mm sideways), then averaged. The table gives the mean distance to the original
  before → after
- **bumps:** independent smooth bumps on each side, in the JSON

The readings come from `analysis/understanding/readings_r2.json`; `—` marks a file with no decoded pair.
Generate the table with:
`uv run python tools/symmetry_calibration.py --summarise analysis/symmetry/calibration.json`.

TABLE

## What the numbers say
- **The mirror match alone does not separate the designs.** Asymmetric designer files reach match 0.93 (the
  panther), 1.00 (the rg173 bypass) and 0.97 (GLBR-0013). Under a 0.5 mm tolerance most of a piece finds *some*
  metal in the mirror. This is why the reading is a hard requirement, and why the guard looks at the result.
- **The harm separates them cleanly.**
  - Every mirror-read designer file that the gate and guard average comes back almost unchanged: it moves
    0.001–0.07 mm, the volume changes −0.4 % to +0.6 %, and the castability verdict is never worse (Ring021 goes
    warn → pass).
  - Every asymmetric or mismatched design loses metal: rg230 −8 %, the key pendant 12#10010P −10 %, rg158 −45 %,
    011 −67 %.
- **The gate (0.80) refuses the two mirror-read files whose average would destroy them:** the a1 pavé dome (match
  0.72, −45 %) and the 122 earring (0.64, −50 %).
  - Every mirror-read file that averages safely has match 1.00.
  - The highest match the gate itself must stop is 0.72.
  - 0.80 sits between the two, and it stays loose enough for lopsided copies: the lopsided known answers of rg168,
    rg180 and Ring021 keep match 1.00 (`analysis/symmetry/lopsided_subset.json`).
- **The guard's limits come from the same subset.**
  - Straightening a lopsided mirror ring changes the volume by −1.0 % (Ring021), −2.2 % (rg180) and −4.3 % (rg168),
    and erases at most 0.04 % of the surface.
  - Erasing unmatched motifs changes it by −8 % or more (rg230 −8.1 %, rg173 −9.7 %, 12#10010P −10 %, rg193 −13 %)
    and erases ≥ 7.6 % of the surface (H6 13 %).
  - So the limits are volume ≤ 6 % and lost surface ≤ 1 % (H1, averaged, loses 0.8 %). A first limit of 2 % would
    have refused the rg168 and rg180 known answers: the step would never have fired on a lopsided ring.
- **The guard catches what the gate lets through.** rg230 (read `mirror`, match 0.96, −8 %; castability would go
  pass → warn) and 12#10010P (−10 %) are refused.
- **Known answer: on mirror designs, averaging removes the lopsidedness.** Mean distance to the true design,
  before → after: 01 0.119 → 0.008 mm, Five-Stone 0.116 → 0.019, rg168 0.109 → 0.031, rg180 0.112 → 0.043,
  ADCAD-323 0.110 → 0.041, Ring021 0.121 → 0.050. That is 2.4–15× closer.
- **Independent noise is not removed, only spread.** Averaging halves each bump and copies it to the other side, so
  the mean error stays and the RMS drops a little (rg168 0.093 → 0.081 mm). The step straightens the piece; it
  does not denoise it.

### Real Tripo output (phase 0b pre-autofix GLBs, the default input)
| GLB | Photo reading | Match | Surface score | Job | Why |
|---|---|---|---|---|---|
| H1 (halo solitaire) | mirror | 1.000 | 1.000 | **average** | moves 0.042 mm; volume −0.1 %, 0.8 % of the surface lost |
| H6 (princess solitaire, pavé shank) | mirror | 1.000 | 0.818 | keep input (guard) | the average would lose 13 % of the surface and 10 % of the volume, and merge 2 bodies into 1 |
| H2 (S-wave, point-symmetric only) | none | 1.000 | 0.654 | keep input (gate) | the average would destroy it: −53 % volume |
| H3 (butterfly bypass) | none | 0.838 | 0.460 | keep input (gate) | the average would destroy it: −39 % volume, 36 % of the surface lost |

H6 is the case the step was written for, but it is lopsided at the scale of its features. Its pavé and prongs do not
sit where their mirror images are, so averaging would erase them. The guard keeps the mesh, and the seats and pavé
are rebuilt procedurally later anyway. Straightening such a mesh needs part-level alignment (pair each prong and
seat with its mirror partner, then average the pairs); that is follow-up work, not this step.

## Limits
- Rings: only the left/right plane (x = 0) is applied. `detect` also measures the front/back plane (y = 0) and the PCA
  planes of other pieces, but nothing averages them yet. A non-ring piece laid flat (EE1/EE2, TAKIM 6) has no
  canonical frame, and its known-answer test is not meaningful (TAKIM 6 lopsided: 0.09 → 1.54 mm on a PCA plane).
- The average takes about 60 s on a 22 mm ring at a 0.05 mm pitch. The grid is capped at 60 M voxels, and the pitch
  grows beyond that.
