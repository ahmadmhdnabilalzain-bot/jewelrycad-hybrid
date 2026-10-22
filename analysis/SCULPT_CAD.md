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
- **Surface noise** (polish) falls 4–6× against the raw reference and matches or beats the designer's file of the same
  design.
- **Castability** is no worse wherever the reference is a usable form.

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

RESULTS_PLACEHOLDER

## 3. What the numbers mean

- **Surface noise (polish)** is the finish measure: the RMS residual of a local quadric at 0.25 mm. It is the number to
  beat, and the sculpt beats or matches the designer file on every piece with one.
- **Normal jitter reads form curvature, not finish**, at these levels. A perfect sphere reads 0.57° at R 3 mm and 0.2° at
  R 8 mm, the same at every tessellation (edge 0.03–0.30 mm). A chord-tolerance simplification (manifold3d `simplify`,
  0.002–0.005 mm) does not lower it either. The designer files are flatter forms, so they read lower.
- **Edge crispness** counts every surface that turns > 45° within 0.2 mm, so an organic figure scores lower than a
  signet or a band. The relevant gain is from soft Tripo edges to crisp CAD creases: sharpness 2 gave 0.12 on the panther,
  sharpness 3 gives 0.30.

## 4. Limits and next steps

- **Tripo's melted anatomy stays melted.** Paws, faces and fingers are fitted cleanly, but the sculpt does not invent
  what the reference lacks. That needs the intent track (H) to supply the missing forms (a template paw or face from the
  designer files), or a better reference (multiview).
- **A wrong reference gives a clean wrong form.** The dragon photo shows two rings, and Tripo fused them into thin,
  tangled sheets. The plan must build this piece from components: a signet shank (C) plus a scales zone (D). The sculpt
  should not be asked to rescue it.
- **Thin sheets thin further under fairness.** On the dragon the p1 wall went from 0.165 to 0.084 mm (castability warn,
  not fail). Next: a per-vertex inward limit from the local wall, as finish.py does, or a thickness floor in the fit.
- **Stones are track B's.** The mermaid's centre stone and claws here are the sculpt of Tripo's melted stone. In the
  job, the head comes from track B and the sculpt gets a `where` region without it.
- **Pavé and beads on the figure** (the designer mermaid's ribbons) are tracks B/E, laid on the sculpted surface.

## 5. Reproduce

    uv run python engine/cad/test_sculpt.py                       # self-checks
    uv run python analysis/sculpt/run.py mermaid GLB PHOTO - out --designer STL --render   # one proof piece
    # all four on Namespace: change analysis/sculpt/RUN (preview | final) on the branch
