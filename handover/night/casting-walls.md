# Thin true walls on the stored pieces (casting, 2026-12-31)

True wall: metal under the limit straight across, between faces within 20 degrees of parallel; patches joined over
0.15 mm; under 0.03 mm (films) left out. Each cell: mm2 of faces in all / largest patch. Nothing refuses yet.
Read at the commit named; a newer build of a piece may differ.

Rule: `engine/castability.py true_walls`. "Without lips" drops metal above a stone's girdle at its edge (bezel lips,
claw tips), from the stones the build lists. Its bounds are my judgement. It drops most of ring008's cup rims.

All pieces read.

## The rule as it is now, every stored build (2027-01-01)

mm2 of faces the rule adds up (0.20 at a stone's rim), on the same casting files as below. "Sampled" is the reading
before: it moved with the seed. "Fixed" is the one in force, one answer for any seed. Refused from 0.25 mm2: 15 of 34; the same builds under both readings.

| build | sampled, seed 0 | sampled, seed 1 | fixed | refused |
|---|---|---|---|---|
| sunflower_std | 80.36 | 79.95 | 81.19 | yes |
| rehearsal_r2_std | 48.77 | 47.82 | 49.17 | yes |
| rehearsal_r5_std | 17.34 | 16.35 | 17.95 | yes |
| rehearsal_r6_std | 14.77 | 14.87 | 15.09 | yes |
| rehearsal_r5_light | 13.24 | 13.11 | 14.18 | yes |
| glbr0031_std | 13.88 | 13.94 | 13.77 | yes |
| met450957_std | 10.15 | 9.72 | 10.14 | yes |
| met238030_light | 9.01 | 8.8 | 9.93 | yes |
| met238030_std | 8.8 | 8.81 | 9.81 | yes |
| panther_std | 6.78 | 6.56 | 6.74 | yes |
| ring008_new | 6.61 | 6.59 | 6.57 | yes |
| rehearsal_r4_std | 2.07 | 2.25 | 2.17 | yes |
| rehearsal_r1_light | 1.04 | 0.95 | 0.94 | yes |
| rg158_std | 0.45 | 0.42 | 0.42 | yes |
| rehearsal_r1_std | 0.34 | 0.41 | 0.27 | yes |
| met451447_std | 0.13 | 0.15 | 0.19 | no |
| H5_std | 0 | 0 | 0 | no |
| N5_std | 0 | 0 | 0 | no |
| N6_light | 0 | 0 | 0 | no |
| N6_std | 0 | 0 | 0 | no |
| N7_std | 0 | 0 | 0 | no |
| met446732_light | 0 | 0 | 0 | no |
| met446732_new | 0 | 0 | 0 | no |
| met446732_std | 0 | 0 | 0 | no |
| neck10010_std | 0 | 0 | 0 | no |
| rehearsal_r3_light | 0 | 0 | 0 | no |
| rehearsal_r3_std | 0 | 0 | 0 | no |
| rehearsal_r7_std | 0 | 0 | 0 | no |
| rg154_std | 0 | 0 | 0 | no |
| rg173_std | 0 | 0 | 0 | no |
| rg193_std | 0 | 0 | 0 | no |
| rg230_std | 0 | 0 | 0 | no |
| ring008_std | 0 | 0 | 0 | no |
| scrollband_std | 0 | 0 | 0 | no |

## The older measurement (no face pairs joined, nothing refused then)

## All metal

| build | commit | <0.10 | <0.15 | <0.20 | <0.25 |
|---|---|---|---|---|---|
| glbr0031_std | fd51d9e9 | 0 / 0 | 13.86 / 0.16 | 13.88 / 0.16 | 13.88 / 0.16 |
| rehearsal_r5_light | fd51d9e9 | 8.49 / 0.22 | 10.18 / 0.44 | 10.77 / 0.49 | 11.12 / 0.52 |
| rehearsal_r6_std | fd51d9e9 | 2.23 / 0.42 | 6.29 / 0.8 | 11.44 / 1.02 | 16.62 / 1.02 |
| ring008_new | 55e0ae37 | 0 / 0 | 0 / 0 | 8.36 / 0.13 | 9.19 / 0.15 |
| met446732_new | f407477a | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg173_std | 1ef27a11 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| H5_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N5_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N6_light | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N6_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N7_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| met238030_light | ba92d8f7 | 0 / 0 | 0.45 / 0.1 | 3.69 / 0.25 | 7.05 / 0.27 |
| met238030_std | ba92d8f7 | 0 / 0 | 0.43 / 0.1 | 3.55 / 0.31 | 6.43 / 0.32 |
| met446732_light | 08e659f3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| met446732_std | 08e659f3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| met450957_std | fd51d9e9 | 0 / 0 | 0.04 / 0.04 | 0.22 / 0.09 | 8.18 / 0.35 |
| met451447_std | fd51d9e9 | 0.09 / 0.05 | 0.09 / 0.05 | 0.09 / 0.05 | 0.09 / 0.05 |
| neck10010_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| panther_std | fd51d9e9 | 0.49 / 0.49 | 0.79 / 0.79 | 2.56 / 1.1 | 7.18 / 1.34 |
| rehearsal_r1_light | fd51d9e9 | 0.26 / 0.22 | 0.26 / 0.22 | 0.26 / 0.22 | 0.74 / 0.22 |
| rehearsal_r1_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0.37 / 0.22 |
| rehearsal_r2_std | fd51d9e9 | 0.84 / 0.12 | 0.94 / 0.12 | 2.99 / 0.13 | 44.58 / 0.21 |
| rehearsal_r3_light | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rehearsal_r3_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rehearsal_r4_std | fd51d9e9 | 0.83 / 0.83 | 1.01 / 1.01 | 1.21 / 1.01 | 2 / 1.01 |
| rehearsal_r5_std | fd51d9e9 | 8.86 / 0.26 | 10.74 / 0.35 | 11.25 / 0.36 | 15.47 / 2.11 |
| rehearsal_r7_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg154_std | cbab8f78 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg158_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0.3 / 0.16 | 0.45 / 0.23 |
| rg193_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg230_std | eae80f19 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| ring008_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| scrollband_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| sunflower_std | fd51d9e9 | 1.23 / 0.18 | 1.43 / 0.18 | 1.46 / 0.18 | 79.26 / 4.78 |

## Without lips and claw tips at stones

| build | commit | <0.10 | <0.15 | <0.20 | <0.25 |
|---|---|---|---|---|---|
| glbr0031_std | fd51d9e9 | 0 / 0 | 13.86 / 0.16 | 13.88 / 0.16 | 13.88 / 0.16 |
| rehearsal_r5_light | fd51d9e9 | 8.49 / 0.22 | 10.18 / 0.44 | 10.77 / 0.49 | 11.12 / 0.52 |
| rehearsal_r6_std | fd51d9e9 | 1.65 / 0.42 | 4.44 / 0.8 | 6.99 / 0.9 | 9.73 / 0.9 |
| ring008_new | 55e0ae37 | 0 / 0 | 0 / 0 | 0.29 / 0.06 | 0.66 / 0.07 |
| met446732_new | f407477a | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg173_std | 1ef27a11 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| H5_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N5_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N6_light | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N6_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N7_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| met238030_light | ba92d8f7 | 0 / 0 | 0 / 0 | 0.11 / 0.06 | 2.74 / 0.13 |
| met238030_std | ba92d8f7 | 0 / 0 | 0 / 0 | 0.09 / 0.04 | 2.32 / 0.15 |
| met446732_light | 08e659f3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| met446732_std | 08e659f3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| met450957_std | fd51d9e9 | 0 / 0 | 0.04 / 0.04 | 0.22 / 0.09 | 8.18 / 0.35 |
| met451447_std | fd51d9e9 | 0.09 / 0.05 | 0.09 / 0.05 | 0.09 / 0.05 | 0.09 / 0.05 |
| neck10010_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| panther_std | fd51d9e9 | 0.49 / 0.49 | 0.79 / 0.79 | 2.56 / 1.1 | 7.18 / 1.34 |
| rehearsal_r1_light | fd51d9e9 | 0.26 / 0.22 | 0.26 / 0.22 | 0.26 / 0.22 | 0.74 / 0.22 |
| rehearsal_r1_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0.37 / 0.22 |
| rehearsal_r2_std | fd51d9e9 | 0.84 / 0.12 | 0.94 / 0.12 | 2.99 / 0.13 | 44.58 / 0.21 |
| rehearsal_r3_light | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rehearsal_r3_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rehearsal_r4_std | fd51d9e9 | 0.83 / 0.83 | 1.01 / 1.01 | 1.21 / 1.01 | 2 / 1.01 |
| rehearsal_r5_std | fd51d9e9 | 8.86 / 0.26 | 10.74 / 0.35 | 11.25 / 0.36 | 15.47 / 2.11 |
| rehearsal_r7_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg154_std | cbab8f78 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg158_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0.3 / 0.16 | 0.45 / 0.23 |
| rg193_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rg230_std | eae80f19 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| ring008_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| scrollband_std | fd51d9e9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| sunflower_std | fd51d9e9 | 1.23 / 0.18 | 1.43 / 0.18 | 1.46 / 0.18 | 79.26 / 4.78 |

## The three largest places under 0.25 mm

mm thick, mm2 of faces, mm long, place in the casting file's own coordinates.

- **glbr0031_std** (fd51d9e9): 0.13 mm, 0.16 mm2, 0.5 long, at [-30.7, 2.4, -1.0]; 0.13 mm, 0.16 mm2, 0.5 long, at [28.8, 2.4, 10.7]; 0.13 mm, 0.16 mm2, 0.4 long, at [29.9, -2.4, -7.1]
- **rehearsal_r5_light** (fd51d9e9): 0.06 mm, 0.52 mm2, 1.0 long, at [32.3, 22.6, 0.1]; 0.06 mm, 0.46 mm2, 0.8 long, at [29.3, 25.3, -5.4]; 0.05 mm, 0.40 mm2, 0.9 long, at [-31.2, 22.1, -5.5]
- **rehearsal_r6_std** (fd51d9e9): 0.08 mm, 1.02 mm2, 1.1 long, at [-0.9, 13.8, 5.7]; 0.12 mm, 0.88 mm2, 1.1 long, at [1.5, 13.9, 5.7]; 0.21 mm, 0.66 mm2, 1.1 long, at [-1.0, 14.7, 5.5]
- **ring008_new** (55e0ae37): 0.18 mm, 0.15 mm2, 0.3 long, at [-1.0, 1.8, 10.2] (at a stone lip); 0.18 mm, 0.13 mm2, 0.3 long, at [-2.3, -0.4, 10.0] (at a stone lip); 0.18 mm, 0.13 mm2, 0.3 long, at [-0.4, -0.4, 10.3] (at a stone lip)
- **met238030_light** (ba92d8f7): 0.15 mm, 0.27 mm2, 2.5 long, at [8.8, 1.3, 8.8] (at a stone lip); 0.18 mm, 0.20 mm2, 1.5 long, at [-9.9, 1.3, 8.5] (at a stone lip); 0.18 mm, 0.20 mm2, 1.5 long, at [5.6, -0.7, 9.0] (at a stone lip)
- **met238030_std** (ba92d8f7): 0.17 mm, 0.32 mm2, 2.7 long, at [5.2, -2.5, 9.1] (at a stone lip); 0.16 mm, 0.29 mm2, 2.3 long, at [8.6, 1.3, 8.8] (at a stone lip); 0.16 mm, 0.29 mm2, 2.4 long, at [-11.8, 1.4, 8.3] (at a stone lip)
- **met450957_std** (fd51d9e9): 0.21 mm, 0.35 mm2, 1.3 long, at [2.9, -9.9, 12.4]; 0.23 mm, 0.21 mm2, 1.7 long, at [9.1, 5.5, 12.4]; 0.24 mm, 0.19 mm2, 1.3 long, at [10.1, 3.2, 12.5]
- **met451447_std** (fd51d9e9): 0.05 mm, 0.05 mm2, 0.2 long, at [-4.4, -18.3, 41.4]; 0.03 mm, 0.04 mm2, 0.1 long, at [-4.5, -18.5, 41.2]
- **panther_std** (fd51d9e9): 0.21 mm, 1.34 mm2, 2.0 long, at [-11.1, -1.7, 7.4]; 0.14 mm, 1.32 mm2, 1.3 long, at [-4.4, 0.2, 7.5]; 0.22 mm, 1.28 mm2, 2.1 long, at [-11.1, 1.7, 7.4]
- **rehearsal_r1_light** (fd51d9e9): 0.23 mm, 0.22 mm2, 1.8 long, at [11.1, 0.1, 18.5]; 0.04 mm, 0.22 mm2, 2.1 long, at [10.8, -0.1, -6.4]; 0.23 mm, 0.21 mm2, 1.2 long, at [11.3, -0.3, 18.5]
- **rehearsal_r1_std** (fd51d9e9): 0.23 mm, 0.22 mm2, 1.4 long, at [11.3, -0.0, 18.5]; 0.23 mm, 0.08 mm2, 0.8 long, at [11.1, -0.4, 18.5]; 0.23 mm, 0.06 mm2, 0.4 long, at [11.1, 0.3, 18.5]
- **rehearsal_r2_std** (fd51d9e9): 0.21 mm, 0.21 mm2, 0.5 long, at [2.0, -4.7, -4.7]; 0.21 mm, 0.20 mm2, 0.4 long, at [-0.9, -6.5, -4.7]; 0.21 mm, 0.19 mm2, 0.5 long, at [-2.3, -5.1, -4.7]
- **rehearsal_r4_std** (fd51d9e9): 0.07 mm, 1.01 mm2, 1.1 long, at [18.3, -35.0, 3.9]; 0.21 mm, 0.93 mm2, 2.1 long, at [9.5, -32.5, 8.7]; 0.20 mm, 0.06 mm2, 0.1 long, at [10.0, -33.3, 8.1]
- **rehearsal_r5_std** (fd51d9e9): 0.21 mm, 2.11 mm2, 1.6 long, at [33.7, 10.3, 0.0]; 0.20 mm, 2.08 mm2, 1.6 long, at [33.9, 10.3, -0.0]; 0.06 mm, 0.36 mm2, 0.6 long, at [-31.2, 22.0, 5.6]
- **rg158_std** (fd51d9e9): 0.19 mm, 0.23 mm2, 1.0 long, at [3.8, 1.4, 8.4]; 0.19 mm, 0.22 mm2, 1.0 long, at [4.0, 1.5, 8.4]
- **sunflower_std** (fd51d9e9): 0.22 mm, 4.78 mm2, 3.5 long, at [2.6, -5.1, 12.6]; 0.22 mm, 4.77 mm2, 3.3 long, at [4.8, -2.4, 12.4]; 0.22 mm, 4.76 mm2, 3.3 long, at [-5.0, 1.7, 12.6]

## The lead's draft rule (not in force)

Summed area under 0.25 mm, a rim at a stone counted only under 0.20 mm. N6, rg154 and rg173 read 0.00, so they do
not set the refusing area. Builds refused if it were: 0.25 mm2 (the area a thin place already needs): 15; 0.5 mm2: 13; 1 mm2: 12 of 34. ring008 at 55e0ae37 is refused by all three.

| build | commit | summed mm2 | largest patch |
|---|---|---|---|
| sunflower_std | fd51d9e9 | 79.26 | 4.78 |
| rehearsal_r2_std | fd51d9e9 | 44.58 | 0.21 |
| rehearsal_r5_std | fd51d9e9 | 15.47 | 2.11 |
| rehearsal_r6_std | fd51d9e9 | 14.18 | 1.02 |
| glbr0031_std | fd51d9e9 | 13.88 | 0.16 |
| rehearsal_r5_light | fd51d9e9 | 11.12 | 0.52 |
| ring008_new | 55e0ae37 | 9.19 | 0.15 |
| met450957_std | fd51d9e9 | 8.18 | 0.35 |
| panther_std | fd51d9e9 | 7.18 | 1.34 |
| met238030_light | ba92d8f7 | 6.35 | 0.25 |
| met238030_std | ba92d8f7 | 5.83 | 0.32 |
| rehearsal_r4_std | fd51d9e9 | 2 | 1.01 |
| rehearsal_r1_light | fd51d9e9 | 0.74 | 0.22 |
| rg158_std | fd51d9e9 | 0.45 | 0.23 |
| rehearsal_r1_std | fd51d9e9 | 0.37 | 0.22 |
| met451447_std | fd51d9e9 | 0.09 | 0.05 |
| met446732_new | f407477a | 0 | 0 |
| rg173_std | 1ef27a11 | 0 | 0 |
| H5_std | fd51d9e9 | 0 | 0 |
| N5_std | fd51d9e9 | 0 | 0 |
| N6_light | fd51d9e9 | 0 | 0 |
| N6_std | fd51d9e9 | 0 | 0 |
| N7_std | fd51d9e9 | 0 | 0 |
| met446732_light | 08e659f3 | 0 | 0 |
| met446732_std | 08e659f3 | 0 | 0 |
| neck10010_std | fd51d9e9 | 0 | 0 |
| rehearsal_r3_light | fd51d9e9 | 0 | 0 |
| rehearsal_r3_std | fd51d9e9 | 0 | 0 |
| rehearsal_r7_std | fd51d9e9 | 0 | 0 |
| rg154_std | cbab8f78 | 0 | 0 |
| rg193_std | fd51d9e9 | 0 | 0 |
| rg230_std | eae80f19 | 0 | 0 |
| ring008_std | fd51d9e9 | 0 | 0 |
| scrollband_std | fd51d9e9 | 0 | 0 |

Not read: met447021 (no casting file built here), the CB pieces.
