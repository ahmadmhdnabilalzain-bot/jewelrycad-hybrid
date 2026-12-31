# Thin true walls on the stored pieces (casting, 2026-12-31)

True wall: metal under the limit straight across, between faces within 20 degrees of parallel; patches joined over
0.15 mm; under 0.03 mm (films) left out. Each cell: mm2 of faces in all / largest patch. Nothing refuses yet.
Read at the commit named; a newer build of a piece may differ.

Rule: `engine/castability.py true_walls`. "Without lips" drops metal above a stone's girdle at its edge (bezel lips,
claw tips), from the stones the build lists. Its bounds are my judgement. It drops most of ring008's cup rims.

PARTIAL: 4 builds read so far.

## All metal

| build | commit | <0.10 | <0.15 | <0.20 | <0.25 |
|---|---|---|---|---|---|
| glbr0031_std | fd51d9e9 | 0 / 0 | 13.86 / 0.16 | 13.88 / 0.16 | 13.88 / 0.16 |
| rehearsal_r5_light | fd51d9e9 | 8.49 / 0.22 | 10.18 / 0.44 | 10.77 / 0.49 | 11.12 / 0.52 |
| rehearsal_r6_std | fd51d9e9 | 2.23 / 0.42 | 6.29 / 0.8 | 11.44 / 1.02 | 16.62 / 1.02 |
| ring008_new | 55e0ae37 | 0 / 0 | 0 / 0 | 8.36 / 0.13 | 9.19 / 0.15 |

## Without lips and claw tips at stones

| build | commit | <0.10 | <0.15 | <0.20 | <0.25 |
|---|---|---|---|---|---|
| glbr0031_std | fd51d9e9 | 0 / 0 | 13.86 / 0.16 | 13.88 / 0.16 | 13.88 / 0.16 |
| rehearsal_r5_light | fd51d9e9 | 8.49 / 0.22 | 10.18 / 0.44 | 10.77 / 0.49 | 11.12 / 0.52 |
| rehearsal_r6_std | fd51d9e9 | 1.65 / 0.42 | 4.44 / 0.8 | 6.99 / 0.9 | 9.73 / 0.9 |
| ring008_new | 55e0ae37 | 0 / 0 | 0 / 0 | 0.29 / 0.06 | 0.66 / 0.07 |

## The three largest places under 0.25 mm

mm thick, mm2 of faces, mm long, place in the casting file's own coordinates.

- **glbr0031_std** (fd51d9e9): 0.13 mm, 0.16 mm2, 0.5 long, at [-30.7, 2.4, -1.0]; 0.13 mm, 0.16 mm2, 0.5 long, at [28.8, 2.4, 10.7]; 0.13 mm, 0.16 mm2, 0.4 long, at [29.9, -2.4, -7.1]
- **rehearsal_r5_light** (fd51d9e9): 0.06 mm, 0.52 mm2, 1.0 long, at [32.3, 22.6, 0.1]; 0.06 mm, 0.46 mm2, 0.8 long, at [29.3, 25.3, -5.4]; 0.05 mm, 0.40 mm2, 0.9 long, at [-31.2, 22.1, -5.5]
- **rehearsal_r6_std** (fd51d9e9): 0.08 mm, 1.02 mm2, 1.1 long, at [-0.9, 13.8, 5.7]; 0.12 mm, 0.88 mm2, 1.1 long, at [1.5, 13.9, 5.7]; 0.21 mm, 0.66 mm2, 1.1 long, at [-1.0, 14.7, 5.5]
- **ring008_new** (55e0ae37): 0.18 mm, 0.15 mm2, 0.3 long, at [-1.0, 1.8, 10.2] (at a stone lip); 0.18 mm, 0.13 mm2, 0.3 long, at [-2.3, -0.4, 10.0] (at a stone lip); 0.18 mm, 0.13 mm2, 0.3 long, at [-0.4, -0.4, 10.3] (at a stone lip)
