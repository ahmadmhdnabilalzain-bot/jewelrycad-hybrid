# Surfaces: what a senior does in Rhino or MatrixGold, and what we have

2026-12-23. Founder's order (ledger #117): build the gaps, buy neither program. Built from what the tools do and the shapes
they make; nothing of their code or part libraries was opened.

| Command | What it is for | Ours before | Ours now |
|---|---|---|---|
| NetworkSrf | one surface through crossing curves | none (lofts through one family: `bench.coil.loft`, `cad.contour.loft`) | `bench.surface.through`, tested |
| Loft | a surface through sections | those lofts, straight between rings; `bench.cage.loft` (a cage, tested) | `through`: smooth, passes through every section |
| Sweep2 | sections carried along two rails | `bench.trays` (two rims, one section family, tested), `bench.foliage` (tested) | `through`: rails are `along` |
| BlendSrf | a smooth bridge between two edges | `cad.blend.fillet` (only where two solids already cross) | `bench.surface.between`: position, tangent and curvature at both edges, measured and refused past 0.01 mm, 1 deg, 5 %; tested |
| Patch | a surface filling any closed outline | none | **still missing**: `through` needs four sides or a tip |
| FlowAlongSrf | a flat design wrapped on a curved surface | `bench.blender.along_curve` (round a curve), `drape` (onto a surface, heights kept), both tested; pavé on surfaces | **still missing** as a general wrap with its own u, v |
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
