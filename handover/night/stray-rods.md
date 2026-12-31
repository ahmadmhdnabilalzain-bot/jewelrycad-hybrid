# Stray rods: the pegs the export's cleaning leaves (lead's job after the judge of met238030)

`export.seal_pinches` lays a rod (or ball) where two surfaces only just touch. `export.clean_for_stl` now records each
one by place and size (`rep['placed']`, and in the manifest under `stl_integrity.cleaning`). `seal_pinches` lays the
same metal as before. `bench/stray_rods.py` measures each on the written STL against the metal before the cleaning;
`checklist.sign_off` calls it, on the whole piece and on each part cast apart.

- under 0.03 mm proud or inside the metal: a count in the notes;
- proud: one remark (spec sheet too), worst first, with the cure "let the two parts sink into each other by 0.05 mm";
- refused: on a stone's seat (within 0.1 mm of the stone), on a bought part, within 1.5 mm of a declared hinge's axis,
  within 2 mm of a brooch pin's joint or catch, or past the front outline / standing in an opening.

Tests: `engine/bench/test_stray_rods.py` (15). Planted: a wire resting edge on edge, two wires touching in a line, a rod
across a seat, on a pin, past the outline; healthy twins sunk 0.05 mm lay no rod and say nothing.

## Weak
- A thread, catch or knuckle modelled in the metal and declared nowhere is not known as one.
- "Breaking the outline / in an opening" is judged from the front only (the camera's, else +Z). A drilled hole or a
  finger bore seen edge on is not covered; rods on the bore's wall are cut out, not added, and are counted.
- A fault reproduces only where the two surfaces share an edge. A wire touching the middle of a flat face lays no rod
  (and the export has nothing to seal).
- The distances (0.1, 1.5, 2 mm) are judgement.

## Table over the stored pieces

25 rows, each from the piece's own build.py, cleaned and measured as the sign-off would. `commit` is the
checkout the row was built from (ba92d8f7: the owl the judge saw, with this check applied to it).

**Proof on the fault that started it:** on the judged owl the check refuses one peg on a stone's seat, 0.12 mm proud
(the judge measured 0.11 mm into the agate).

**Refusals on stored pieces:** the judged owl, and rehearsal_r6 (3 on a stone's seat, 0.13 mm; no sign_off.json
stores it). Proud but only remarked: met238030 as on this base, sunflower, rehearsal_r5, rehearsal_r6's others.
None of the refusals or remarks has been looked at by eye on a picture, the judged owl's 14 on the outline included.

**What the rows are not:** where "the stored piece?" says no, the build as it stands does not make the stored mesh,
so that row speaks for today's build only. "stand-in" means a blank or cut-out stand-in took the photo's place, with
the photo's fingerprint check (and, for rg173, its outline guard) switched off in the measuring script only; a "yes"
beside it says the face count still matches the stored one. Not measured: neck10010 (reads its edges off the photo,
which is not here), rehearsal_r1 and rehearsal_r4 (their build.py neither signs off nor leaves a piece).

| piece | commit | shape | the stored piece? | photo | rods | proud | worst mm | would be refused |
|---|---|---|---|---|---|---|---|---|
| H5 | 95b2b77b | 09715a2808e8 | no: 504400 faces, stored 516066 | stand-in | 0 | 0 | 0 | - |
| N5 | 95b2b77b | e4cd90fbb108 | no: 235880 faces, stored 214908 | stand-in | 0 | 0 | 0 | - |
| N6 | 95b2b77b | be37a36925eb | yes | stand-in | 0 | 0 | 0 | - |
| N7 | 95b2b77b | 47e1393d0fef | no: 635340 faces, stored 533490 | stand-in | 0 | 0 | 0 | - |
| glbr0031 | 95b2b77b | 53a0aac0cb10 | yes | stand-in | 0 | 0 | 0 | - |
| met238030 | 95b2b77b | e7fb9e4c889d | yes | own | 126 | 78 | 0.195 | - |
| met238030_judged | ba92d8f7 | 5193497d4857 | yes | own | 226 | 145 | 0.341 | 1 on a stone's seat; 14 breaking the outline or standing in an opening |
| met446732 | 95b2b77b | 6153cd3a7dd9 | no: 1209324 faces, stored 1209314 | own | 0 | 0 | 0 | - |
| met447021 | 95b2b77b | 61c9d5803432 | yes | stand-in | 0 | 0 | 0 | - |
| met450957 | 95b2b77b | a646c5a6b6c1 | yes | own | 0 | 0 | 0 | - |
| met451447 | 95b2b77b | cbc7f1e8b909 | no: 4257764 faces, stored 4257692 | own | 1 | 0 | 0 | - |
| panther | 95b2b77b | 20f6792802d9 | no: 437114 faces, stored 433118 | stand-in | 0 | 0 | 0 | - |
| rehearsal_r2 | 95b2b77b | ddc05fbb343f | no: 2429240 faces, stored 2428852 | stand-in | 0 | 0 | 0 | - |
| rehearsal_r3 | 95b2b77b | 0ec5d7c8643b | yes | stand-in | 0 | 0 | 0 | - |
| rehearsal_r5 | 95b2b77b | e5a06d0b3866 | yes | stand-in | 20 | 13 | 0.106 | - |
| rehearsal_r6 | 95b2b77b | cc02df44af83 | no sign_off.json | stand-in | 74 | 70 | 0.13 | 3 on a stone's seat |
| rehearsal_r7 | 95b2b77b | ad68e13765f0 | no sign_off.json | stand-in | 0 | 0 | 0 | - |
| rg154 | 95b2b77b | 9c99784260dd | yes | stand-in | 0 | 0 | 0 | - |
| rg158 | 95b2b77b | 345afa40d10e | yes | stand-in | 0 | 0 | 0 | - |
| rg173 | 95b2b77b | 101bf5af6f95 | yes | stand-in | 0 | 0 | 0 | - |
| rg193 | 95b2b77b | c72977bc961a | yes | stand-in | 0 | 0 | 0 | - |
| rg230 | 95b2b77b | 5d7718ef67fa | no: 666744 faces, stored 667676 | stand-in | 0 | 0 | 0 | - |
| ring008 | 95b2b77b | 3c05cb2ae0a4 | yes | stand-in | 0 | 0 | 0 | - |
| scrollband | 95b2b77b | 70fa0fb7fe61 | no: 974076 faces, stored 517096 | stand-in | 0 | 0 | 0 | - |
| sunflower | 95b2b77b | 9bb23f8ed2f4 | yes | stand-in | 24 | 16 | 0.108 | - |

The four worst places of each with proud pegs (mm, the piece's own frame):

- met238030: 0.19 at [13.79, -12.72, 2.19], 0.13 at [16.51, -12.48, 1.41], 0.13 at [-20.08, 2.94, 1.43], 0.13 at [-15.98, -12.78, 1.28]
- met238030_judged: 0.34 at [-12.45, -17.74, 1.31], 0.3 at [-12.84, -17.76, 1.22], 0.28 at [-12.84, -17.52, 1.6], 0.23 at [-12.84, -17.64, 1.4]
- rehearsal_r5: 0.11 at [-27.59, 15.34, 7.55], 0.11 at [27.59, 15.34, 7.55], 0.1 at [-28.03, 4.84, 7.55], 0.1 at [28.03, 4.84, 7.55]
- rehearsal_r6: 0.13 at [-10.15, -3.97, 3.88], 0.13 at [6.18, 9.94, 3.66], 0.13 at [6.18, 9.93, 3.68], 0.13 at [6.18, 9.94, 3.64]
- sunflower: 0.11 at [-7.13, 3.52, 9.93], 0.11 at [7.13, -3.52, 9.93], 0.05 at [-8.97, -2.97, 4.47], 0.05 at [-4.37, -5.75, 10.18]
