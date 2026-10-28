# Track I: organic lattice (ledger #65), WIP, on hold for the founder's plan approval

**Answer.** `engine/cad/organic.py` builds KOCANLı's family (a leaf drop: 0.65 outline and midrib, S-veins, a 0.30
net of crossing arcs, a bail loop, a 1.7 runner with 6 gates, cupped across its width) as **one watertight solid
with smooth fused nodes**. Measured with the same tools on both meshes, it meets I2-I5 against KOCANLı. The judge
(I1) is a written comparison below: the same design and construction, with silhouette and vein differences named.
The same generator fills 011's centre (a 0.25 net fused onto a ball) and a ring shank panel (I6).

All numbers: this session, 0 Tripo / Replicate credits, training files only (the blind holdout was not opened).
Rows: `bar.json` (`tools/track_i_bar.py measure`), builds: `build.json`.

## The bar

| # | Bar | KOCANLı (designer) | ours | |
|---|---|---|---|---|
| I1 | same design per the judge | leaf drop, 45.4 x 24.4 x 8.1 | 46.5 x 25.3 x 10.8; same parts and gauges (written comparison below) | ⚠ same family; silhouette and veins close, not identical |
| I2 | wire p10 / p50 / p90 within 10 % | 0.298 / 0.302 / 0.653 mm (n 1531) | 0.298 / 0.304 / 0.650 mm (n 1503): **0.0 / +0.7 / -0.5 %** | ✅ |
| I3 | surface smoothness ≤ designer's | 0.946 µm (plain 20 %) | **0.145 µm** (plain 25 %) | ✅ |
| I3 | smooth fused nodes at 100 % | crossings hard-edged | filleted (crop below); face turn p99.9 31° vs 58° for the same tubes hard-unioned (test) | ✅ |
| I4 | one watertight body; quality gate; castability | 1 body; gate escalate (detail: chord 20 µm, turn 34°); castability WARN (6 masses need a feeder) | **1 body, watertight; gate pass** (gauges, surface, detail, edges); castability **WARN** (3 masses need a feeder) | ✅ |
| I5 | weight within 15 % at the same outline | 265.5 mm³, 4.12 g 18k | 255.2 mm³, **3.96 g (-3.9 %)** | ✅ |
| I6 | the same generator fills 011's dome and a shank panel | 011 centre: a ball R 2.63 with a 0.25 wire net on it (measured here) | ball R 2.64 + 0.25 net, genus 0, watertight; panel R 9.5 x 70° x 6, 0.30 net / 0.60 rails, genus 39, watertight | ✅ (renders) |

Tools, the same on both meshes: I2 section polygons under 1 mm² every 0.5 mm across x and y, their minimum-rectangle
short side (A1's `wires.py` method); I3 `finish_surface.curvature_noise` (the gate's plain-metal wobble); I4
`castability.analyse(kind="pendant")` and `cad.quality.gate` (metal-only checks); I5 manifold3d volume x 15.5 g/cm³.

## Renders (engine/render.py, metal only, CPU preview preset; both pieces in ONE scene: same camera, same light)

KOCANLı left, ours right. These are from the build before the last silhouette and vein pass (egg-shaped leaf, 4 veins); the final
build's outline is the one in the overlay below. Its pair render was stopped by the hold.

![pair front](pair_front.jpg)
![pair hero](pair_hero.jpg)

The same 7 mm window on both, at 100 %: both nets are crossing arcs in T and X junctions; ours fuse with a fillet
(blend 0.6 x the thinner radius), KOCANLı's crossings are hard booleans.

![crop](crop_7mm.jpg)

Final outline, net and runner drawn over KOCANLı's top view (grey):

![overlay](overlay_top.jpg)

I6: 011's centre (left, cropped from 011.stl) and ours (right), then the dome and the shank panel alone.

![011 dome pair](i6_011_dome_pair_high.jpg)
![dome](i6_dome.jpg)
![shank panel](i6_shank_panel.jpg)

## I1, written (the judge does not cover pendants)

Same: a leaf drop on a bail loop in the piece's plane, a 0.65 outline, a 0.65 midrib, S-veins leaving the midrib
and ending free in round caps, a 0.30 net of long arcs crossing the leaf in T and X junctions, the leaf cupped
across its width (R 12.8, KOCANLı's fit), a 1.7 runner arc 3.8 off the left edge with 6 gates and a short
gate into the tip, and the same three gauges (0.30 / 0.65 / 1.7).

Different: KOCANLı's veins are longer and more sinuous, and its arcs are slightly longer and more even. Our runner
hooks past the tip, and our piece stands 10.8 deep against 8.1 (the runner follows the cup's tangent down; KOCANLı's
runner lies flatter). The silhouette was matched in the final build (overlay), but its render is pending.

## What is built (engine/cad/organic.py)

- `web(region, rails, cell, irregularity, style)`: any closed (u, v) outline. style "arcs" (`arc_net`, KOCANLı's
  net): circular arcs laid through the emptiest point, each end stopping on a wire (T) or crossing it (X), with
  near-parallel runs and shallow ends refused and pinholes merged away (`clean_net`). style "voronoi": a seeded
  Voronoi foam chained into smooth strokes (domes, panels). Seeded and deterministic.
- `leaf_web` / `leaf_outline` / `teardrop_outline` / `vein_curves`, `bail_loop`, `runner`, `pendant`.
- Surfaces: `cupped` (a top-view drawing projected onto the leaf's cylinder, as a designer projects in Rhino),
  `hemisphere`, `cylinder_panel`.
- The solid: the smooth-min SDF of polyline tubes (numba kernel), marching cubes on a narrow band, tangential
  relaxation, every vertex Newton-projected onto the exact field, decimated, every edge split to the printer's
  0.1 mm detail edge, checked as a manifold3d Manifold. The KOCANLı leaf takes 300 s on 4 cores, 1.45 M faces.
- Vocabulary: technique `openwork.organic_lattice` (techniques.yaml); `cad.intent` reads it, or words like
  "vein filigree", "skeleton leaf" or "Voronoi". A pendant, drop or necklace reading gets `lattice_intent` (leaf or
  drop + bail); a ring reading gets an organic shank panel. `cad.plan` builds `ornament.organic_lattice`, and
  `cad.ornaments.organic_lattice` wraps it.
- Tests: `engine/cad/test_organic.py` (≈ 1 min): determinism, every end on metal, castable openings, one watertight
  body whose genus is its cell count, Ø0.30 kept, fillets vs a hard union, ball dome genus 0, shank panel, and
  reading → intent → plan → one body.

## Open / next

- The final build's pair render (the hold stopped it): `tools/track_i_bar.py render OUT --designer DIR --parts pair`.
- Reuse (the coordinator's audit, after the fact): `engine/lattice.py` already has the LSCM chart on a sculpted
  surface, pattern families, capsule-chain wires, gauge enforcement, neck widening and bridging. `cad.organic` should
  take its `Chart` for free-form patches and run its castability guards (`enforce_gauges`, `widen_necks`) on the result.
- Faces: 1.45 M (70 MB STL) against KOCANLı's 192 k: the printer bar needs facets under 0.1 mm across the curve.
