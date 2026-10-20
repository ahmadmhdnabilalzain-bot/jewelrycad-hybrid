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
The 27 photo-read files were re-run with the harm guard (workflow run 39470537314,
`analysis/symmetry/calibration_guard.json`, list in `analysis/symmetry/rerun.txt`). That run adds the lost surface and
the bodies, for the file itself and for its lopsided copy. Those rows replace the sweep rows for the same file. `Job`
and the lopsided `guard` column apply the *current* limits to the stored numbers (`guard_ok`). Generate the table with:
`uv run python tools/symmetry_calibration.py --summarise analysis/symmetry/calibration.json analysis/symmetry/calibration_guard.json`.

| File | Reading | Match | Surface score | Moves (mm) | Volume | Lost surface | Job | Castability before → after | Lopsided: mean before → after (mm) | Lopsided: volume, lost, guard |
|---|---|---|---|---|---|---|---|---|---|---|
| 01.stl | mirror | 1.000 | 1.000 | 0.001 | -0.0% | 0.0% | average | warn → warn | 0.1192 → 0.0076 | -0.8%, 0.0%, ok |
| 011.stl | — | 0.959 | 0.589 | 0.2706 | -66.7% | — | no: gate | warn → fail | 0.0963 → 0.2952 | — |
| 02.stl | — | 1.000 | 1.000 | 0.0045 | -0.1% | — | no: gate | warn → warn | 0.1114 → 0.0877 | — |
| 03.stl | none | 0.933 | 0.444 | 0.2596 | -14.0% | 15.2% | no: gate | warn → warn | 0.1202 → 0.258 | -13.8%, 14.5%, refused |
| 1.stl | mirror | 1.000 | 1.000 | 0.0155 | +0.3% | 0.0% | average | warn → warn | 0.0762 → 0.0659 | -44.7%, 0.0%, refused |
| 12#10010P.stl | mirror | 0.916 | 0.884 | 0.0871 | -10.0% | 9.2% | no: guard | warn → warn | 0.0789 → 0.1514 | -22.9%, 9.6%, refused |
| 122.stl | mirror | 0.642 | 0.477 | 0.4833 | -49.6% | 27.2% | no: gate | pass → warn | 0.0998 → 0.4175 | -50.6%, 29.2%, refused |
| 122_with_casting_supports,_printing_supports.stl | — | 0.888 | 0.566 | 0.2665 | -47.1% | — | no: gate | warn → warn | 0.0916 → 0.2771 | — |
| 1_(154).stl | none | 0.807 | 0.674 | 0.1179 | -13.6% | 11.9% | no: gate | pass → pass | 0.1159 → 0.1445 | -17.9%, 13.9%, refused |
| 1_(154)_(1).stl | — | 0.807 | 0.674 | 0.1179 | -13.6% | — | no: gate | pass → pass | 0.1159 → 0.1445 | — |
| 1_(158).stl | none | 0.869 | 0.278 | 0.4084 | -44.9% | 36.3% | no: gate | warn → warn | 0.1117 → 0.4384 | -45.9%, 40.4%, refused |
| 1_(168).stl | mirror | 1.000 | 1.000 | 0.0152 | -0.4% | 0.0% | average | warn → warn | 0.1088 → 0.0305 | -4.3%, 0.0%, ok |
| 1_(173).stl | none | 1.000 | 0.844 | 0.0801 | -9.7% | 7.6% | no: gate | pass → pass | 0.1186 → 0.1018 | -13.6%, 6.7%, refused |
| 1_(180).stl | mirror | 1.000 | 1.000 | 0.0039 | -0.1% | 0.0% | average | warn → warn | 0.1122 → 0.0431 | -2.2%, 0.0%, ok |
| 1_(188).stl | none | 0.857 | 0.739 | 0.1573 | -21.5% | 15.3% | no: gate | warn → warn | 0.12 → 0.1404 | -17.8%, 13.6%, refused |
| 1_(190).stl | none | 0.794 | 0.323 | 0.149 | -22.5% | 12.2% | no: gate | warn → pass | 0.1214 → 0.171 | -25.2%, 11.4%, refused |
| 1_(193).stl | none | 0.936 | 0.691 | 0.0939 | -13.4% | 7.8% | no: gate | warn → warn | 0.1164 → 0.1319 | -17.3%, 7.9%, refused |
| 1_(230).stl | mirror | 0.963 | 0.681 | 0.0809 | -8.1% | 4.2% | no: guard | pass → warn | 0.1175 → 0.13 | -12.0%, 5.8%, refused |
| 1_KOCANLi.stl | — | 0.952 | 0.643 | 0.444 | -42.7% | — | no: gate | warn → fail | 0.0986 → 0.4263 | — |
| 20.stl | — | 1.000 | 0.957 | 0.0398 | -5.8% | — | no: gate | warn → warn | 0.068 → 0.0589 | — |
| 3alola-earning1-without.stl | — | 1.000 | 0.650 | 0.1589 | -3.0% | — | no: gate | warn → warn | 0.1133 → 0.1655 | — |
| 3alola-earning1.stl | — | 1.000 | 0.694 | 0.1565 | -2.6% | — | no: gate | warn → warn | 0.0779 → 0.1673 | — |
| 50.stl | — | 1.000 | 1.000 | 0.0112 | -0.8% | — | no: gate | warn → warn | 0.092 → 0.0504 | — |
| 51.stl | — | 0.994 | 0.981 | 0.0592 | -6.1% | — | no: gate | warn → warn | 0.0805 → 0.0885 | — |
| 5_(7).stl | — | 1.000 | 0.998 | 0.0126 | -1.7% | — | no: gate | warn → warn | 0.0815 → 0.0595 | — |
| 91.stl | — | 1.000 | 1.000 | 0.0979 | -13.4% | — | no: gate | warn → warn | 0.0558 → 0.1196 | — |
| ADCAD-323.stl | mirror | 1.000 | 1.000 | 0.001 | -0.0% | 0.0% | average | warn → warn | 0.1095 → 0.0414 | -1.7%, 0.0%, ok |
| EE1.stl | — | 1.000 | 0.999 | 0.0328 | -3.5% | — | no: gate | warn → warn | 0.0674 → 0.0644 | — |
| EE2.stl | — | 1.000 | 0.999 | 0.0324 | -3.4% | — | no: gate | warn → warn | 0.0668 → 0.0636 | — |
| Five-Stone_Bar_Ring_-_Ready_for_printable_-_3D_Model.stl | mirror | 1.000 | 0.977 | 0.005 | -0.1% | 0.0% | average | warn → warn | 0.1158 → 0.019 | -1.6%, 0.0%, ok |
| GLBR-0013.stl | none | 1.000 | 0.971 | 0.093 | -14.0% | 0.4% | no: gate | warn → warn | 0.04 → 0.1012 | -13.7%, 0.5%, refused |
| GLBR-0020.stl | none | 1.000 | 0.936 | 0.0459 | -7.8% | 0.0% | no: gate | pass → warn | 0.0355 → 0.0583 | -11.5%, 0.0%, refused |
| GLBR-0031.stl | polar | 0.997 | 0.879 | 0.2244 | -33.2% | 3.1% | no: gate | warn → warn | 0.0604 → 0.2711 | -38.2%, 5.8%, refused |
| GPD-0006.stl | mirror | 1.000 | 1.000 | 0.0008 | -0.2% | 0.0% | average | warn → warn | 0.096 → 0.0666 | -3.2%, 0.9%, ok |
| Rg112Nf.stl | none | 1.000 | 0.921 | 0.0117 | +0.2% | 0.0% | no: gate | warn → warn | 0.1161 → 0.0755 | +0.0%, 0.5%, ok |
| Ring008A1.stl | mirror | 1.000 | 1.000 | 0.0041 | -0.2% | 0.0% | average | warn → warn | 0.1091 → 0.0632 | -5.2%, 0.0%, ok |
| Ring021.stl | mirror | 1.000 | 1.000 | 0.0057 | -0.0% | 0.0% | average | warn → pass | 0.1206 → 0.0504 | -1.0%, 0.0%, ok |
| Ring_StarkHouse_175.stl | — | 1.000 | 0.988 | 0.0047 | -0.0% | — | no: gate | warn → warn | 0.1054 → 0.0393 | — |
| Ring_StarkHouse_185.stl | — | 1.000 | 0.988 | 0.005 | -0.0% | — | no: gate | warn → warn | 0.1062 → 0.0343 | — |
| Ring_StarkHouse_195.stl | mirror | 1.000 | 0.989 | 0.0055 | -0.1% | 0.0% | average | warn → warn | 0.1062 → 0.0468 | -0.4%, 0.0%, ok |
| Ring_StarkHouse_205.stl | — | 1.000 | 0.988 | 0.0055 | -0.1% | — | no: gate | warn → warn | 0.1067 → 0.0546 | — |
| Ring_StarkHouse_215.stl | — | 1.000 | 0.987 | 0.0055 | -0.0% | — | no: gate | warn → warn | 0.1068 → 0.0328 | — |
| STL....stl | — | 0.865 | 0.506 | 0.2827 | -39.0% | — | no: gate | warn → warn | 0.1034 → 0.294 | — |
| TAKIM_6.stl | — | 1.000 | 1.000 | 0.0422 | -9.9% | — | no: gate | warn → warn | 0.0927 → 1.5443 | — |
| TAKIM_6_R.stl | — | 0.921 | 0.535 | 0.2864 | -52.0% | — | no: gate | warn → fail | 0.0835 → 0.2856 | — |
| a1.stl | mirror | 0.723 | 0.393 | 0.3925 | -45.2% | 40.6% | no: gate | warn → warn | 0.1019 → 0.3872 | -46.3%, 39.9%, refused |
| dragon.stl | mirror | 1.000 | 0.964 | 0.0694 | +0.6% | 1.4% | no: guard | warn → warn | 0.0836 → 0.0649 | -7.2%, 0.2%, refused |
| drnGNf.stl | polar | 1.000 | 0.950 | 0.0212 | -1.0% | 0.1% | no: gate | warn → pass | 0.1 → 0.0389 | -3.1%, 0.8%, ok |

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
    and erases at most 0.04 % of the surface. The full guard re-run over every photo-read file confirms this:
    the lopsided copies of all 11 averaged mirror designs fall between −0.4 % (stark) and −5.2 % (Ring008A1) in
    volume, and lose at most 0.9 % of the surface (GPD-0006, a 12 mm pendant). Two exceptions are refused, both
    correctly: the sunflower `1.stl`, whose thin petals break apart under a 0.12 mm thinning (the average has 35
    bodies), and the dragon, whose own average already erases 1.4 % of its sculpted surface.
  - **The margins are narrow.** The lowest harmful volume change (−8.1 %, rg230) sits only 2.9 points above the
    largest safe one (−5.2 %), and the 0.9 % lost surface sits just under the 1 % limit. The two harmful files the
    gate lets through (rg230, 12#10010P) trip both the volume and the lost-surface limit. The dragon trips only
    the lost surface (1.4 %), so that limit alone decides it.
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
