# Surfaces: what a senior does in Rhino or MatrixGold, and what we have

2026-12-23. Founder's order (ledger #117): build the gaps, buy neither program. Built from what the tools do and the shapes
they make; nothing of their code or part libraries was opened.

| Command | What it is for | Ours before | Ours now |
|---|---|---|---|
| NetworkSrf | one surface through crossing curves | none (lofts through one family: `bench.coil.loft`, `cad.contour.loft`) | `bench.surface.through`, tested |
| Loft | a surface through sections | those lofts, straight between rings; `bench.cage.loft` (a cage, tested) | `through`: smooth, passes through every section |
| Sweep2 | sections carried along two rails | `bench.trays` (two rims, one section family, tested), `bench.foliage` (tested) | `through`: rails are `along` |
| BlendSrf | a smooth bridge between two edges | `cad.blend.fillet` (only where two solids already cross) | `bench.surface.between`: position, tangent and curvature at both edges, measured and refused past 0.01 mm, 1 deg, 5 %; tested |
| Patch | a surface filling any closed outline | none | `bench.surface.patch`: any outline, sharp corners where named, inner points, least bending; tested |
| FlowAlongSrf | a flat design wrapped on a curved surface | `bench.blender.along_curve` (round a curve), `drape` (onto a surface, heights kept), both tested; pavé on surfaces | `bench.surface.flow`: a flat solid along the two directions of a `through` or `between` face, true size or stretched; tested |
| SubD with creases | a cage with crisp loops | `cad.sculpt.subdivide`, `bench.cage`, tested | unchanged |
| QuadRemesh | a clean quad cage from a rough form | `cad.sculpt.decimate` + `pair_quads`, tested | unchanged (trial below) |

## Trial of two outside tools (virtual environment outside the repository; nothing added to it)

Parts: a cupped petal, a cathedral shoulder, the mass of the panther head (`bench.heads`). mm, worst / 95 %.

**Surface through curves.** Distance to the given curves; 95 % turn between facets; distance to the true form.

| | petal | shoulder | head |
|---|---|---|---|
| loft through cross curves (what we had) | .199 / .133, 2.2 deg | .030 / .022, 2.5 deg | .312 / .150, 8.8 deg |
| ocp-gordon 0.2.1 | .000, 2.1 deg, form .012 | .000, 1.4 deg, form .001 | .000, 11.9 deg, form .54 |
| the same formula, numpy and scipy | .000, 2.0 deg, form .002 | .000, 1.4 deg, form .001 | .000, 10.6 deg, form .56 |
| OCCT filling (in cadquery already) | .004, 3.8 deg, form .084 | .004, 4.2 deg, form .005 | did not finish in 120 s |

**Dropped ocp-gordon:** nothing it does measurably better than the formula itself, which is 10 to 30 times faster. On the
head both miss by half a millimetre between the curves (the eyes), and a 0.8 wall folds there: the tool refuses that.
Given a rough form (`through(..., form=)`) it also refuses a miss that does not fold, naming the place and the curves.

**Quad cage**, edge 0.3 mm, both fitted by `cad.sculpt.fit_cage`: distance to the form; 95 % turn; share of quads.

| | petal | shoulder | head |
|---|---|---|---|
| ours | .045 / .004, 14.3 deg, 22 % | .050 / .005, 15.9 deg, 12 % | .046 / .004, 7.9 deg, 43 % |
| pyinstantmeshes 1.0.0 | .090 / .018, 11.4 deg, 100 % | .089 / .029, 13.7 deg, 100 % | .233 / .012, 8.9 deg, 100 %, not closed |

**Dropped pyinstantmeshes:** cleaner quads and the same result each run, but 2 to 6 times further from the form, and one
head cage did not close. Its `remesh()` also hands quads back as triangles. Edge 0.6 mm showed the same.

## Proof on real pieces (2026-12-23)

The founder approved opening the designer files of `training_originals.zip` for this. One face each of three designs
(the archive's own pairs; no file or photo is in this repository). `surface.through`, wall 0.5; distances in mm,
median / 95 % / worst.

**Curves read off the designer's file** (5 to 9 across, 6 along, 11 points across): the tool alone.

| face | ours to theirs | theirs to ours | the piece with our face in place of theirs |
|---|---|---|---|
| signet shoulder to head, 48 deg of the ring | .005 / .032 / .048 | .005 / .032 / .050 | one failing line, the same as the designer's own file (turn p95 27.8 deg) |
| wave band, outer face | .000 / .004 / .006 | .000 / .003 / .006 | fails only lines the designer's own file fails (16 bodies, overlap, size) |
| curled ribbon, top face (nearest to a leaf) | .001 / .002 / .007 | .001 / .002 / .006 | not run: the designer's file is not a closed solid |

**Curves read off the design photo** (pixels traced by eye, camera from `bench.camera.fit_ring`, depth chosen without
the file). "Placed" uses the file only to pick which of two ways the finger axis points; "best fit" moves our face
rigidly onto theirs, which is lenient on so small a face (it can slide).

| face | camera overlap | placed | best fit |
|---|---|---|---|
| shoulder | 0.93 | .43 / 1.65 / 2.53 | .20 / .50 / .84 |
| wave | 0.83 (clicks 0.7 mm off: the band is not plain) | .28 / .82 / 1.21 | .03 / .18 / .52 |
| curled ribbon | 0.90 | .33 / .69 / .82 | .03 / .13 / .26 |

So the surface is not what limits us: reading one photo is. The shoulder's widths came out wrong (narrowing where the
designer's widen), and `through` refused its wall (a fold at 0.5 mm); it was measured as a face only.

**The shoulder again, with the measured reading** (audit-02 at 405a5d36: `fit_ring` for the camera, `start.hoop` with
`shoulders` for widths and thickness; my marks are outline points only; the cross section stays the model's). Same
stretch, both ways, built to the edge rounding (middle 60 % across):

| shoulder | by eye | measured |
|---|---|---|
| the side the reading matches | .43 / 1.65 / 2.53 | .12 / .28 / .36 |
| the mirrored side | | 1.58 / 1.86 / 1.90 |

The second row is the fitted band's thickness varying round the ring, which one view does not hold. The two rows of the
first table are not the same width of face, so compare them for placing, not for coverage.

**`patch` and `flow` on the same three faces** (mm median / 95 % / worst, ours to designer). `patch`: the face's edge with
its four corners, plus points of the inner curves. `flow`: a coarse face from the two edge curves and two end sections,
the designer's relief over it laid flat (0.3 mm thick) and flowed back on; it tests the placing, not a design.

| face | `patch` | coarse face alone | `flow` of the relief |
|---|---|---|---|
| signet shoulder | .024 / .135 / .200 | .051 / .172 / .220 | .000 / .001 / .003 |
| wave | .001 / .005 / .007 | .001 / .003 / .006 | .000 / .000 / .000 |
| curled ribbon | .003 / .010 / .018 | .016 / .031 / .035 | .000 / .000 / .002 |

On the shoulder `patch` is far behind `through` (.005 / .032 / .048): where the curves run in two directions, use `through`.
With a design 1 mm tall `flow` refused the shoulder and the ribbon: their edges bend tighter than that.

**Limit found:** the wall is offset along the normals, so a face that includes an edge rounding tighter than the wall
(the designers round about 0.2 mm) is refused. Build the top face up to the rounding, or each side as its own surface.
