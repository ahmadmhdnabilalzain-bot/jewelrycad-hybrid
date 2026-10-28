# Track K: bracelets (ledger #65)

The engine now builds bracelets from the reading: flat strips to bend, rigid oval bangles, cuffs and hinged bangles,
with braided, rope, plain or pavé crowns, hollow U-channel bodies at the designers' gauges, hinge knuckles,
an arc box clasp, the designers' runner, and links and end fittings. Each piece is compared side by side with
the designer files 91, EE1/EE2 and 20, using the same tools on both. Only training files were used; no H holdout
file was opened. No Tripo or Replicate credits were spent.

**Result.** Against the designer files, every part we build is one watertight body with no slivers. 91 itself is
not watertight and has 3,420 slivers. The geometry judge reads every pair as MATCH. Gauges and weights are within
the bars, with three exceptions listed under K2 and K4 below. The hinge and clasp work: the play is ≥ 0.1 mm
closed, the pin hole takes a 0.8–1.0 mm pin, and the halves open to 40°.

## What was built

`engine/cad/bracelets.py` holds general builders, driven by the intent. Every body is built in a strip frame
(u along the band, y across it, z out of the wrist) and bent onto its curve.

- **The bend allowance is exact.** A bangle's curve is the inner oval offset to the neutral layer, so the flat
  strip of the same band is exactly the length that bends to it: `neutral_length` = the inner perimeter +
  2π · ½ depth. A test asserts this.
- **`bangle(size, kind, surface)`** builds a rigid, cuff or hinged bangle in sizes S, M or L. The S/M/L ovals
  keep the designers' 60.3 × 50.8 aspect, one ¼-inch wrist step apart. A hinged bangle has:
  - two halves split at the major axis;
  - three alternating knuckles on solid end blocks, with a Ø1.21 pin hole drilled once through each assembled
    half (a Ø1.0 pin has 0.105 play, a Ø0.8 pin 0.205);
  - an opening relief, so the halves swing open to 40°;
  - an **arc box clasp**: the blade and the box are both revolved about the pin axis, so the blade slides in on
    its own closing arc;
  - the designers' **C12 runner**: Ø2.0 at 4.85 mm inside the band, with gates every 7.5 mm tapering
    1.2 → 0.65. It is kept as a separate, sacrificial part.
- **`flat_strip(length | size, surface, ends)`**:
  - band surfaces are laid flat at the bangle's neutral length;
  - `curb` is 91's construction: hollow twisted links at a 6.0 pitch with the curb's S, Ø2.0 rails, and rung gates
    tapering 1.42 → 1.60;
  - ends: `box` (findings.box_clasp sized to the strip), `loops` (end caps with loops), or `lobster` (a lobster
    seat, plus the bought lobster clasp and jump ring).
- **Surfaces on the crown** are one thick sheet on a parametric grid, so each is watertight by construction:
  - `braid`: two families of bundles of fused 0.26 mm strands at ±37°, plaited over and under, with bundle
    lobes over the crossing creases (the EE skin);
  - `rope`: one twisted family, track E's rope extended to many strands;
  - `plain`;
  - `pavé`: a 0.8 plate with hexagonal Ø1.2 melee in drilled seats, and a shared bead in every triangle.
- **The hollow U-channel** has:
  - edge rails at the skin's feet;
  - three wrist rails, 0.4 × 0.4;
  - a zigzag wrist lattice (the designers' star lattice, simplified);
  - plate pairs of 0.38 under the crown, one per gate pitch, each following the plait over it;
  - 0.52 end caps.
- **Links and end fittings:**
  - `oval_link`: 20's centre link, a hollow pavé channel ring 17.7 × 12.8;
  - `end_loop`, `lobster_seat` and `jump_ring` (findings).
- **Every delivered part gets a weld pass** (`finish`): a 0.06 bead at any contact a union leaves, edges cut to
  ≤ 0.5 mm, and sealed pockets vented or filled. Delivered STLs weld to closed 2-manifolds.

**Wiring:**
- `cad.intent.design_intent` sends a bracelet reading to `bracelet_intent`. That function reads the body
  (hinged, rigid, cuff or strip), the surface (braid, rope, curb, pavé or plain, from the type, techniques,
  motifs and notes), the closure and the size, and records every decision in the report.
- `cad.plan.build` builds it (`build_bracelet`): one Part per cast part, with the mechanism checks in its report.
- In `engine/job.py`, an engineered bracelet takes `step_cad_bracelet` and spends no Tripo credit. Tennis, line
  and station bracelets keep `engine/bracelet.py`.

## The bar (same tools on both)

Tools: `measure.py` measures metal (manifold3d volume, welded watertightness, non-manifold edges, slivers),
section gauges (shapely), castability (`engine/castability.py`), and smoothness (`finish_surface.curvature_noise`).
`judge_pairs.py` runs the geometry judge. The quality gate is `cad.quality.gate` (gauges on the same castability
report, plus surface and edges).

<<TABLE>>

How to read the table:

- **Weights are as cast.** The EE halves include their runners, as the designer files do. The engine's net
  weight without runners is <<NET>>.
- **Gauges:**
  - A strand is a solid wire, so its gauge is the median local thickness.
  - A hollow link's wall is read at p25. Its p50 is the A2 notes' double-wall mode (0.48–0.51 on 91), where two
    walls lie on each other.
  - Plates and rails are the short side of each member in the cross-sections.

## K1: same design

The repo's geometry judge (`engine/judge.py`: silhouettes, D2 shape distribution, proportions, symmetry, openwork)
reads every pair as **MATCH** (table above). The judge does not grade braid style, so here is a written
comparison from the renders (repo renderer, Cycles on CPU, metal only, the same views for both).

- **EE (hinged braided bangle).** The two pieces share:
  - the oval and its size;
  - a crown plaited from bundles of fine strands, its lobes alternating over creases;
  - the wrist side open over a lattice;
  - the runner ring with its gates;
  - the hinge at one end of the major axis and the clasp at the other.

  The differences:
  - The designer's strands are separate and stand slightly apart, and its bundles are more sculpted. Ours are
    fused into one sheet, which is castable and watertight, so the plait reads a little flatter.
  - The designer's wrist lattice is an Islamic star pattern; ours is a zigzag.
  - The designer's hinge takes a Ø2.0 pin; ours takes 0.8–1.0, as the brief asks.

  ![EE](img/ee_pair.jpg)

- **91 (curb strip).** Both are a 197.6 × 17.5 × 4.7 strip: a central curb of hollow links at a 6.0 pitch inside
  a Ø2.0 rail ladder with tapered rungs at every link, and a box clasp at one end with its tongue at the other.
  - The designer's links are flattened and diamond-cut (faceted almonds). Ours are oval tubes with the curb's S
    shear, which read as interlocked ovals. Diamond-cut facets would be a later finishing step.
  - The designer's box is narrower than ours.

  ![91](img/91_pair.jpg)

- **20 (pavé link).** Both are an oval ring 17.7 × 12.8 of hollow channel with bead-set pavé on the crown.
  - The designer's ring is split into two C halves for assembly. Ours is closed, so it is soldered shut after
    threading.
  - The panther heads are figurative sculpture. They belong to `cad.sculpt` (they need a reference), not to a
    general builder, and are not compared here.

  ![20](img/link_pair.jpg)

- **More bodies the same builders make:** a rope rigid bangle (S), a plain cuff (L), a pavé rigid bangle (M,
  1,781 stones) and a braided flat strip with a box clasp (M).

  ![more](img/more.jpg)

## K5: the mechanism

![K5 sections](k5_sections.png)

The checks are in `k5_checks.json`, from `Bracelet.checks()`:

- **Closed:** the smallest gap between the halves is 0.149 mm. That gap is the clasp blade's play in its box;
  the split itself is 0.2.
- **Pin:** the hole is Ø1.21. A Ø1.0 pin has 0.105 radial play and a Ø0.8 pin 0.205. The pin is bought and
  riveted, 1.25 per side.
- **Opening:** the top half, with its knuckles and blade, is turned about the pin axis. The gap to the bottom half
  is 0.30 at 5°, 0.30 at 15°, 0.30 at 25° and <<OPEN40>> at 40°. The halves never touch.
- **Closing:** the blade travels its own arc into the slot. The play is 0.15 on every side, and the blade has a
  0.3 spring split along 70 % of its length.

## K6: better than 91

91 is one body, but it is not watertight: 150 non-manifold edges where links and pins touch, and 3,420 slivers
(its rails are single 183 mm triangles). Our strip has 0 non-manifold edges, 0 slivers, edges of 1.07 mm at
most, and one closed body with no sealed void. Its hollow links drain through vents.

## Sizes

| size | inner oval | inner perimeter | hinged net / as cast (g 18k) | flat band to bend (neutral length) |
|---|---|---|---|---|
| S | 58.11 × 48.95 | 168.5 | 21.7 / 28.3 | 190.2 |
| M | 60.3 × 50.8 | 174.8 | 22.3 / 29.3 | 196.5 |
| L | 62.49 × 52.65 | 181.2 | 22.9 / 30.2 | 202.9 |

## What is not matched yet (and why)

<<GAPS>>

## Files

| file | what it is |
|---|---|
| `engine/cad/bracelets.py` | the builders |
| `engine/cad/test_bracelets.py` | its tests: bend allowance, welded watertightness, hinge and clasp checks, sizes, pavé, cuff, strips, link, intent → plan |
| `engine/test_job_bracelet.py` | the job path |
| `run_all.sh` | rebuilds, measures, judges and draws the sections |
| `build.py` | builds the engine's pieces |
| `measure.py` | the measurements |
| `judge_pairs.py` | K1 |
| `sections.py` | K5 |
| `table.py` | the table above |
| `render_pair.py` | the renders |
| `json/` | the measurements behind the table |
