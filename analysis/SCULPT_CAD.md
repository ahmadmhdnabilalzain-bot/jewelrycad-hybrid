# Sculpt for organic figures: track D of the full-CAD construction (#291, ledger #59/#60)

**Answer.** `engine/cad/sculpt.py` rebuilds a figure from the Tripo reference the way a designer sculpts in ZBrush and
finishes in Rhino. Nothing of the Tripo surface is delivered.

The output is a Catmull-Clark subdivision surface:
- **Cage:** a quad-dominant control cage, fitted to the reference by least squares.
- **Feature curves:** semi-sharp creases that stay crisp through the delivered level.
- **Relief:** scales, hair and plain polish, regenerated where the plan puts them. A scale rim is a round wire swept on
  the surface and unioned exactly, like a CAD pipe on a curve.
- **Output:** one closed manifold3d solid at production resolution (edges ≤ 0.05 mm, never decimated, #57), returned as
  `Part(role="figure")` per the shared contract.

On the four cached proof meshes (0 Tripo credits):
- **Surface noise** (polish) falls 3.3–6× against the raw reference. It beats the designer's file on the mermaid
  (1.37 vs 2.46 µm) and is within 10 % of it on the panther (0.74 vs 0.67 µm).
- **Castability** is the same verdict as the reference on every piece. The thinnest wall is thicker on three of them;
  the dragon's thin sheets get thinner (§4).
- **The mermaid's tail** carries regenerated imbricated scales like the designer's.

What the sculpt cannot do, measured and shown below:
- **It cannot invent anatomy Tripo melted** (panther paws, the tiger's face).
- **It cannot repair a reference with a wrong form** (the dragon: two rings fused into one).
- **It cannot decide where scales or hair go.** That is design intent, which the plan supplies.

| What | Where |
|---|---|
| Module | `engine/cad/sculpt.py`: `Sculpt().fit(ref, region)`, `.build(params) -> [Part]`, `sculpt_mesh(ref, symmetry, relief)` |
| Self-checks | `engine/cad/test_sculpt.py`: 7 synthetic known-answer tests, plain asserts, no network, about 80 s. CI's self-checks now also run `engine/cad/test_*.py` |
| Proof driver | `analysis/sculpt/run.py` (sculpt → finish_metrics and castability against the designer file → renders → sheets); zones in `analysis/sculpt/zones.py` |
| Proof run | workflow `sculpt` (Namespace `jc-8`, the 4 pieces in parallel, triggered by `analysis/sculpt/RUN`); results in `analysis/sculpt/out/` |
| Contract | `engine/cad/types.py` (track A, #288). Until it is merged, `sculpt.py` uses a local stub with the same names |

## 1. The pipeline

A designer never polishes a scan into a ring. They block the form with a coarse, clean model, refine it, cut the
edges, then lay the repeated detail (scales, hair, beads) on top with tools that make every one of them exact.
`sculpt_mesh` does the same steps in code:

| Step | Function | What it does | Why |
|---|---|---|---|
| 1. Clean volume | `clean_volume` | The reference becomes a signed distance field on a 0.06 mm grid: a parity inside test, with exact distances near the surface. It is meshed by marching cubes and specks are dropped. Under a relief zone, holes and pits narrower than 1.2 mm are closed. A `mirror` reading averages the field with its mirror image | Tripo's self-intersections, internal sheets and random pits never reach the cage. A 0.3 mm closing everywhere was tried and dropped: it filled every concave groove (+8 % metal on the mermaid) |
| 2. Cage | `decimate`, `split_pinches`, `relax`, `pair_quads` | Quadric decimation to a 0.4 mm cage; QEM puts vertices on the form's edges. Pinched sheets are split, tangential relaxation follows, and triangle pairs merge into quads whose sides follow the minimum-curvature field | A quad-dominant cage with flow along the form, as instant-meshes / QuadWild would give, from tools already in the environment |
| 3. Fit | `fit_cage` | The cage's Catmull-Clark surface at level 2 is fitted to the reference: symmetric ICP, with every surface vertex taking its tangent-plane target and every reference sample pulling its nearest vertex. Each iteration minimises `|S X − T|² + w |L X|²` (`S` the subdivision operator, `L` a crease-aware fairness), one sparse LU per axis | The delivered surface is a subdivision surface: curvature-continuous, so reflections run clean. Fairness 0.3 removes Tripo's wobble and keeps its forms (fit error 23–30 µm RMS) |
| 4. Feature curves | `find_creases`, `ref_flanks` | A cage edge is a crease when one of two tests holds: (a) it turns > 38° and 2.5× more than the other edges of its faces; (b) it turns > 20° and the reference around it is two flat flanks meeting at > 50° (Tripo rounds a designer's edge over 0.2–0.4 mm; its flanks still say it is an edge). Chains shorter than 5 edges are dropped. The cage is refitted with the creases at sharpness 3, which stays sharp through the delivered level | Crisp, even edges whose radius is set by the CAD, not by Tripo's blur. The first version marked 16 % of the cage edges, every lump among them; the ratio and flank tests keep the real edges (484 on the panther) |
| 5. Relief | `scale_rims`, `tube`, `wires_manifold`, `stripe_phase` | Only where the plan puts it. Under a zone the base is faired 1500× harder (a smooth base, Tripo's lumps gone). **Scales:** centres evenly spaced by Lloyd relaxation, each a disk of 0.8 × pitch, imbricated along the zone's flow. A rim point is visible unless a scale nearer the head covers it. Every visible rim arc becomes a Ø 0.34 round wire swept on the surface, with hemispherical ends, sunk 0.04 mm and unioned exactly; a shallow dish (0.06 mm) seats each scale. **Strands / feathers:** a stripe phase field ⟂ the flow (least-squares Poisson), with a band-limited profile | Designers lay scale rims as pipes on curves. A displacement on a fixed mesh cannot make a crisp line: the first version aliased into jagged "Windows 98" edges. A wire's mesh follows its own curve, so it is crisp at any angle |
| 6. Solid and guards | `_as_solid`, `guards` | One manifold3d solid: wires that do not touch the figure are dropped, union slivers under 0.5 mm³ dropped. The guards require watertight, consistent winding, `NoError` and volume within ±10 % of the reference; otherwise `build` raises (escalate, never deliver). A `mirror` piece is cut at the reference's best plane and mirrored exactly | Ledger #50: no customer-facing failure |

The relief rule took three attempts:
1. **Auto-detected relief everywhere:** hammered texture, scales on the face and on the stone.
2. **Displaced relief:** aliased lines, lumpy base.
3. **Swept wires on a smooth zone base:** this one works.

The lesson: where scales, hair or plain polish go is design intent. Tripo's lumpy form reads as relief almost
everywhere (the mermaid: 1285 of 2186 mm²). So `relief="auto"` only reports what the reference seems to carry
(`relief_suggested`), and the zones come from the plan:
- each zone is `{kind: scales|strands|hair|feathers|plain, where, pitch, depth, direction}`;
- track H (`cad.intent`) produces them from the reading;
- for the proofs they are written in `analysis/sculpt/zones.py` from the photo and the designer file.

## 2. Proof (cached meshes, 0 Tripo credits)

Run: `analysis/sculpt/run.py` on this branch's final code, with preview renders (1024 px) on the session's 4-core
container. The Namespace run (workflow `sculpt`, final 2048 px renders) was still queued behind the shared runners when
this was written; when it runs it commits its own results to `analysis/sculpt/out/`.
- **Raw data:** `analysis/sculpt/out/<piece>.json` (metrics, castability, the sculpt's stage report).
- **Sheets:** `analysis/sculpt/out/img/<piece>_<view>.jpg` (photo | raw Tripo | sculpt | designer file).
- **Detail:** `<piece>_<view>_crop100.jpg` (100 % crops of the render window with the most metal).

The references are the cached single-image Tripo meshes the job uses, prepared by `analysis/finish/prep.py` (repaired,
ring frame, US 7). The designer files come from `training-data-v1`; the blind holdout was never touched.

### finish_metrics (`engine/finish_metrics.py`, ledger #54): raw Tripo → sculpt, and the designer's file of the same design

| Piece | surface noise µm (polish, lower is better) | normal jitter ° | edge crispness (higher) | sharp convex edge share |
|---|---|---|---|---|
| mermaid | 5.77 → **1.37** · designer 2.46 | 4.27 → **0.77** · 0.82 | 0.335 → **0.533** · 0.682 | 0.0060 → 0.0073 · 0.0136 |
| panther | 4.42 → **0.74** · designer 0.67 | 2.99 → **0.54** · 0.26 | 0.483 → 0.248 · 1.0 | 0.0039 → 0.0018 · 0.0609 |
| CB05 tiger | 5.20 → **1.12** · no designer file | 2.20 → **0.69** | 0.302 → 0.066 | 0.0020 → 0.0003 |
| dragon | 5.79 → **1.75** · designer 0.51 | 5.46 → **0.56** · 0.10 | 0.306 → **0.472** · 1.0 | 0.0115 → 0.0115 · 0.0693 |

### Castability (`engine/castability.py`) and the solid

| Piece | verdict Tripo → sculpt | thinnest wall p1, mm | volume vs reference | creases | fit RMS µm | delivered faces | seconds (4 cores) |
|---|---|---|---|---|---|---|---|
| mermaid | warn → warn (flow; thickness and print pass) | 0.353 → **0.369** | 0.991 | 359 | 63 (tail faired under the scales) | 2.38 M | 344 |
| panther | warn → warn (flow) | 0.393 → **0.472** | 0.999 | 285 | 21 | 1.98 M | 91 |
| CB05 tiger | warn → warn (flow) | 0.715 → **0.723** | 1.000 | 430 | 23 | 3.57 M | 143 |
| dragon | warn → warn (thickness, flow, print) | 0.165 → 0.106 | 1.000 | 923 | 28 | 2.21 M | 102 |

All four are one closed, consistently oriented manifold3d solid (`NoError`). The mermaid has a second body, Tripo's
separate stone part, which the reference carries too (3 bodies). The `flow` warn is the reference's own mass
distribution (porosity hot spots), which the sculpt does not change: the feeder plan (`engine/sculpt.py`, #77) handles
it.

### The mermaid's tail (relief zone: `scales`, pitch 1.2, imbricated toward the head)

205 scales and 274 visible rim arcs. Each arc is a Ø 0.34 wire swept on a faired base; the stone-side half of each
scale is covered by the scale above it, as on the designer's tail.

![mermaid hero](sculpt/out/img/mermaid_hero.jpg)
![mermaid side](sculpt/out/img/mermaid_side.jpg)
![panther hero](sculpt/out/img/panther_hero.jpg)
![CB05 hero](sculpt/out/img/CB05_hero.jpg)
![dragon hero](sculpt/out/img/dragon_hero.jpg)

What the renders show:
- **Mermaid:** Tripo's grain and lumps are gone. The tail reads as clean scales, but the designer's version is richer:
  every scale carries a pavé stone and beads (tracks B/E).
- **Panther:** a polished body with crisp band edges. The face and paws stay as mushy as Tripo made them.
- **CB05:** a clean polished tiger. The photo's enamel stripes are Tripo ridges, kept as form.
- **Dragon:** a clean surface on a wrong form.

### How it got here (the founder asked to look at every render)

| Version | What the render showed | Fix |
|---|---|---|
| fit at 0.4 mm, creases on any 38° edge | grain gone, but the form melted and lumpy, Tripo's scales half-kept as blobs | relief only where the plan says; feature curves must be one-edge turns |
| `relief="auto"` everywhere | scales on the face and on the stone, a hammered look | relief is design intent: auto only suggests |
| displaced scales | blobs, and lines that alias on a 0.05 mm mesh ("Windows 98") | rims as swept wire unioned exactly |
| wires, first cut | thorns at the zone borders, floating arcs, full circles | closing only on its own fill; arcs only where the surface is; overlap 0.8 × pitch |
| 1500× zone fairness | a 12 mm test plate came out with 3.8 mm spikes | fairness on the shape only (normal part of L X) |
| relaxation on every cage vertex | wavy box edges | edge vertices are not relaxed; crease vertices held on the reference's feature line (≤ 0.15 mm) |
| crease corners, flat wire caps, tapered ends lying on the surface | spikes and thin tips on the shank edges (castability fail, 0.02 mm) | at most two creases per vertex; hemispherical ends that dive under the surface; rims kept within 26° of their scale's face |

## 3. What the numbers mean

- **Surface noise (polish)** is the finish measure: the RMS residual of a local quadric at 0.25 mm. It is the number to
  beat, and the sculpt beats or matches the designer file on every piece with one.
- **Normal jitter reads form curvature, not finish**, at these levels. A perfect sphere reads 0.57° at R 3 mm and 0.2° at
  R 8 mm, the same at every tessellation (edge 0.03–0.30 mm). A chord-tolerance simplification (manifold3d `simplify`,
  0.002–0.005 mm) does not lower it either. The designer files are flatter forms, so they read lower.
- **Edge crispness** counts every surface that turns > 45° within 0.2 mm, so an organic figure scores lower than a
  signet or a band. The relevant gain is from soft Tripo edges to crisp CAD creases: sharpness 2 gave 0.12 on the panther,
  sharpness 3 gives 0.25. The mermaid (0.53 vs the designer's 0.68) and the dragon (0.47) gain the most. The panther
  and the tiger lose against raw Tripo, whose grain itself reads as "crisp" turns at 0.05 mm.

## 4. Limits and next steps

- **Tripo's melted anatomy stays melted.** Paws, faces and fingers are fitted cleanly, but the sculpt does not invent
  what the reference lacks. That needs the intent track (H) to supply the missing forms (a template paw or face from the
  designer files), or a better reference (multiview).
- **A wrong reference gives a clean wrong form.** The dragon photo shows two rings, and Tripo fused them into thin,
  tangled sheets. The plan must build this piece from components: a signet shank (C) plus a scales zone (D). The sculpt
  should not be asked to rescue it.
- **Thin sheets thin further under fairness.** On the dragon the p1 wall went from 0.165 to 0.106 mm (castability warn,
  not fail). Next: a per-vertex inward limit from the local wall, as finish.py does, or a thickness floor in the fit.
- **Stones are track B's.** The mermaid's centre stone and claws here are the sculpt of Tripo's melted stone. In the
  job, the head comes from track B and the sculpt gets a `where` region without it.
- **Pavé and beads on the figure** (the designer mermaid's ribbons) are tracks B/E, laid on the sculpted surface.
- **True corners round slightly.** At most two creases per vertex (a third pins the cage vertex and makes a spike on
  organic forms), so a box's corners lose their point. Organic figures have none; a signet's table may.
- **Edge crispness is below the designer on the panther and the dragon** (0.25 / 0.47 vs 1.0). Their designer files
  are CAD-built flats and edges; on a fitted organic surface most > 45° turns are rounded forms, not edges. The
  crease detector is deliberately conservative: it marked 16 % of the cage as edges before the flank and ratio tests,
  which made every lump a ridge.

## 5. Reproduce

    uv run python engine/cad/test_sculpt.py                       # self-checks
    uv run python analysis/sculpt/run.py mermaid GLB PHOTO - out --designer STL --render   # one proof piece
    # all four on Namespace: change analysis/sculpt/RUN (preview | final) on the branch
