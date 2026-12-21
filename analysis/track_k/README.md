# Track K: bracelets (ledger #65)

The engine now builds the bracelets in the designer files 91, EE1/EE2 and 20, as general builders driven by the
intent:
- flat strips to bend, rigid oval bangles, cuffs and hinged bangles;
- braided, rope, plain or pavé crowns, on hollow U-channel bodies at the designers' gauges;
- hinge knuckles, an arc box clasp and the designers' runner;
- curb links in a rail ladder;
- links and end fittings.

Every piece is measured side by side with the designer file, with the same tools on both. Only training files
were used; no H holdout file was opened. No Tripo or Replicate credit was spent. No workflow was dispatched.

**Result.**
- **K3 and K6.** Every engine part is one closed, watertight body with 0 non-manifold edges and 0 slivers. Every
  part passes the quality gate, and castability reads warn, as every designer file does. None of the designer
  files is watertight, and 91 ships 3,420 slivers along 183 mm rails.
- **K1.** The geometry judge reads every pair as MATCH (0.92–0.97).
- **K4.** Weights are within the 15 % bar: EE1 +0.6 %, EE2 +11.4 %, 91 −9.9 %, 20's link −4.7 %.
- **K2.** The wrist rails, runner, rails, rungs, link walls and EE1's plates are within 2.5 % of the designer.
- **K5.** The hinge and clasp work: ≥ 0.1 play everywhere, a Ø1.21 pin hole for a 0.8–1.0 pin, and the halves open
  to 40° without touching.
- **What misses the bar:**
  - **The braid strands read 19–22 % thicker than EE's (K2).** This is deliberate; see "K2: why the braid strands
    are thicker".
  - **EE2's plates (K2).** The designer thickens them next to its hinge, the only place a section cuts one.
  - **The quadric residual on the EE halves (K3).** It is 7.5–8.2 µm against the designer's 3.4–3.5. It passes
    the gate's 20 µm bar. The designer's strands are all edges to that metric, while our fused ridges are faces.
    On plain-metal wobble, the other polish read, every engine part is smoother than its designer file (EE1 0.10
    against 0.27 µm).

## What was built

`engine/cad/bracelets.py` builds every body in a strip frame (u along the band, y across it, z out of the wrist)
and bends it onto its curve.

- **Bend allowance, exact.** A bangle's curve is the inner oval offset to the neutral layer, at half the depth. The
  flat strip of the same band is that curve's length: `neutral_length` = the inner perimeter + π × depth. A test
  checks that the M flat band is exactly the rigid M bangle's neutral length.
- **`bangle(size, kind, surface)`**: rigid, cuff (gap 27.8) or hinged, in sizes S/M/L. The S/M/L ovals keep the
  designers' 60.3 × 50.8 aspect, one ¼-inch wrist step apart. The hinged version has:
  - two halves, split at the major axis;
  - three alternating knuckles (outer ones on the top half, as on EE1), carried on solid end blocks;
  - a Ø1.21 pin hole drilled once through each assembled half;
  - an opening relief, so the halves swing open 40°;
  - an **arc box clasp**: the blade and box are revolved about the pin axis, so the blade slides in along its own
    closing arc, with a spring split;
  - the designers' **C12 runner**: Ø2.0 at 4.85 mm inside the band, gates every 7.5 mm tapering 1.2 → 0.65. It is
    a sacrificial part; `Bracelet.cast(name)` is the half with its runner.
  - a split gap of 0.3 between the halves.
- **`flat_strip(length | size, surface, ends)`**:
  - band surfaces are laid flat at the bangle's neutral length;
  - `curb` is 91's construction (see below);
  - ends: `box` (findings.box_clasp), `loops` (end caps with loops), or `lobster` (a lobster seat, plus the bought
    lobster clasp and jump ring).
- **Crown surfaces** are one thick sheet on a parametric (u, s) grid, watertight by construction:
  - `braid`: two families of bundles of strand ridges at ±37°, crossing over and under in a checkerboard. Each
    bundle rises into a lobe between creases (EE: crown 6.3 over a crease of 4.5).
  - `rope`: one twisted family, track E's rope extended to many strands.
  - `plain`.
  - `pavé`: a 0.8 plate with hexagonal Ø1.2 melee in drilled seats and a shared bead in every triangle.
- **The hollow U-channel** has:
  - edge rails at the skin's feet;
  - wrist rails 0.4 × 0.4 at y = 0 and ±1.6, tied by a zigzag lattice;
  - 0.38 plates under the crown, a pair every gate pitch, each following the sheet over it at both top corners
    (on EE1 these plates are local stiffeners, not continuous walls);
  - 0.52 end caps.
- **91, the curb strip:**
  - hollow twisted links at a 6.0 pitch, 3.1 × 1.6 tube with a 0.27 wall;
  - each link's two sides slid apart into the curb's S;
  - pockets sealed off by a neighbour's wall drained by their own Ø0.5 vents (filled, they cast as hot spots);
  - Ø2.0 rails at ±7.76, with rung gates tapering 1.42 → 1.60, as measured on 91;
  - a box clasp at one end and its tongue at the other.
- **20, the link:** two hollow channel blocks (wall 0.34) at the ends of the long axis, each with one bead-set
  stone, joined by Ø0.6 side wires. Outer 12.1 × 17.7; the designer's is 12.8 × 17.7.
- **The weld pass**, on every delivered part:
  - a Ø0.24 bead at any touching contact a union leaves;
  - edges cut to ≤ 0.5 mm;
  - sealed voids drained or filled.

  Delivered STLs weld to closed 2-manifolds, which `test_bracelets.py` checks after an STL-style vertex weld.

**Wiring:**
- `cad.intent.design_intent` sends a bracelet reading to `bracelet_intent`. That function reads the body (hinged,
  rigid, cuff or strip), the surface, the closure and the size, and records every decision in the report.
  - The body comes from `bracelet.bangle.hinged` / `slip_on` / `cuff`, a hinge in the reading, or any other type
    (a strip).
  - The surface comes from words in the reading: braid, plait, woven, rope, twisted, curb, or pavé stones; plain
    otherwise.
- `cad.plan.build` builds it (`build_bracelet`): one Part per cast part, with the mechanism checks in the report.
- In `engine/job.py`, an engineered bracelet (`cad.bracelets.engineered`: bangles, cuffs, braid/rope/curb strips)
  takes `step_cad_bracelet` before any Tripo call, so it costs 0 credits. Tennis, line and station bracelets keep
  `engine/bracelet.py`.

## The bar: the same tools on both

Tools:
- `measure.py`: metal (manifold3d volume, a welded trimesh for watertightness, non-manifold edges, and slivers:
  triangles over 3 mm with an aspect ratio above 50);
- section gauges (shapely, every 2.5° round the halves, every 6.5 mm along the strip);
- `engine/castability.py` local thickness per zone, with its verdict;
- both of the quality gate's polish reads (`finish_surface` plain-metal wobble, `finish_metrics` quadric residual);
- `cad.quality.gate` (gauges on the same castability report, surface, edges) on the engine parts;
- `judge_pairs.py` for the geometry judge.

| piece | metric | designer | engine | Δ | bar | pass |
|---|---|---|---|---|---|---|
| EE1 (top half) | K1 geometry judge |  | MATCH 0.9311 |  | MATCH | ✅ |
| EE1 (top half) | K2 strand local thickness p50 | 0.234 | 0.286 | +22.2 % | ±10 % | ❌ |
| EE1 (top half) | K2 wrist rail p50 | 0.402 | 0.4 | -0.5 % | ±10 % | ✅ |
| EE1 (top half) | K2 runner Ø p50 | 1.988 | 1.999 | +0.6 % | ±10 % | ✅ |
| EE1 (top half) | K4 weight 18k (g, as cast) | 16.25 | 16.34 | +0.6 % | ±15 % | ✅ |
| EE1 (top half) | K3 watertight · bodies · non-manifold edges | False · 1 · 33 | True · 1 · 0 |  | true · 1 · 0 | ✅ |
| EE1 (top half) | K3 quality gate · castability | — · warn | pass · warn |  | pass · pass/warn | ✅ |
| EE1 (top half) | K3 plain-metal wobble (µm, finish_surface) | 0.266 | 0.1 |  | ≤ designer | ✅ |
| EE1 (top half) | K3 quadric residual (µm, finish_metrics; edge share) | 3.42 (0.77) | 7.54 (0.255) |  | ≤ designer | ❌ |
| EE1 (top half) | K6 slivers · longest edge (mm) | 1412 · 9.53 | 0 · 0.75 |  | 0 · short | ✅ |
| EE2 (bottom half) | K1 geometry judge |  | MATCH 0.9494 |  | MATCH | ✅ |
| EE2 (bottom half) | K2 strand local thickness p50 | 0.235 | 0.279 | +18.7 % | ±10 % | ❌ |
| EE2 (bottom half) | K2 wrist rail p50 | 0.402 | 0.4 | -0.5 % | ±10 % | ✅ |
| EE2 (bottom half) | K2 runner Ø p50 | 1.989 | 1.999 | +0.5 % | ±10 % | ✅ |
| EE2 (bottom half) | K4 weight 18k (g, as cast) | 15.58 | 17.35 | +11.4 % | ±15 % | ✅ |
| EE2 (bottom half) | K3 watertight · bodies · non-manifold edges | False · 1 · 22 | True · 1 · 0 |  | true · 1 · 0 | ✅ |
| EE2 (bottom half) | K3 quality gate · castability | — · warn | pass · warn |  | pass · pass/warn | ✅ |
| EE2 (bottom half) | K3 plain-metal wobble (µm, finish_surface) | 0.317 | 0.127 |  | ≤ designer | ✅ |
| EE2 (bottom half) | K3 quadric residual (µm, finish_metrics; edge share) | 3.54 (0.769) | 8.16 (0.331) |  | ≤ designer | ❌ |
| EE2 (bottom half) | K6 slivers · longest edge (mm) | 1608 · 9.79 | 0 · 0.75 |  | 0 · short | ✅ |
| 91 (curb strip) | K1 geometry judge |  | MATCH 0.9674 |  | MATCH | ✅ |
| 91 (curb strip) | K2 link wall local thickness p25 | 0.265 | 0.271 | +2.3 % | ±10 % | ✅ |
| 91 (curb strip) | K2 rail Ø p50 | 1.99 | 1.994 | +0.2 % | ±10 % | ✅ |
| 91 (curb strip) | K2 rung Ø p50 | 1.566 | 1.551 | -1.0 % | ±10 % | ✅ |
| 91 (curb strip) | K4 weight 18k (g, as cast) | 55.19 | 49.75 | -9.9 % | ±15 % | ✅ |
| 91 (curb strip) | K3 watertight · bodies · non-manifold edges | False · 1 · 150 | True · 1 · 0 |  | true · 1 · 0 | ✅ |
| 91 (curb strip) | K3 quality gate · castability | — · warn | pass · warn |  | pass · pass/warn | ✅ |
| 91 (curb strip) | K3 plain-metal wobble (µm, finish_surface) | 0.055 | 0.034 |  | ≤ designer | ✅ |
| 91 (curb strip) | K3 quadric residual (µm, finish_metrics; edge share) | 2.85 (0.119) | 1.47 (0.16) |  | ≤ designer | ✅ |
| 91 (curb strip) | K6 slivers · longest edge (mm) | 3420 · 183.13 | 0 · 1.07 |  | 0 · short | ✅ |
| 20 (oval link) | K1 geometry judge |  | MATCH 0.922 |  | MATCH | ✅ |
| 20 (oval link) | K2 link wall local thickness p25 | 0.362 | 0.353 | -2.5 % | ±10 % | ✅ |
| 20 (oval link) | K4 weight 18k (g, as cast) | 1.29 | 1.23 | -4.7 % | ±15 % | ✅ |
| 20 (oval link) | K3 watertight · bodies · non-manifold edges | True · 1 · 0 | True · 1 · 0 |  | true · 1 · 0 | ✅ |
| 20 (oval link) | K3 quality gate · castability | — · warn | pass · warn |  | pass · pass/warn | ✅ |
| 20 (oval link) | K3 plain-metal wobble (µm, finish_surface) | 0.376 | 0.134 |  | ≤ designer | ✅ |
| 20 (oval link) | K3 quadric residual (µm, finish_metrics; edge share) | 2.28 (0.291) | 0.41 (0.312) |  | ≤ designer | ✅ |
| 20 (oval link) | K6 slivers · longest edge (mm) | 0 · 2.87 | 0 · 0.67 |  | 0 · short | ✅ |
| EE1 (top half) | K2 plate p50 (an earlier build with the same 0.38 plates; the final build's sections never cut a plate clear of the sheet) | 0.376 | 0.38 | +1.1 % | ±10 % | ✅ |
| EE2 (bottom half) | K2 plate p50 (EE2: 8 cuts, all next to its hinge where its plates thicken) | 0.50 | 0.38 | -24 % | ±10 % | ❌ |

How to read the table:
- **Weights are as cast:** the EE halves carry their runners, as EE1/EE2 do. Without runners, the engine's hinged
  bangle weighs 26.7 g net (33.7 g as cast with runners, against the designer pair's 31.8 g as cast). The designer's net was estimated at 23.6 g in the A1 notes.
- **A strand's gauge** is its median local thickness.
- **A hollow wall's gauge is p25.** Its p50 is where two walls lie on each other (0.48–0.51 on 91, the A2 notes'
  "double wall").
- **Plates and rails** are the short side of each member in the sections. Runner, rails and rungs are equivalent
  diameters.

## K2: why the braid strands are thicker

EE's skin is about 1,850 separate round wires per half. They read 0.234 local thickness (0.254 as the section's
short side) and touch only where they cross, so EE1 has 33 non-manifold edges and EE2 22.

The engine fuses its strands into one castable sheet. Built at the designer gauge, that sheet fails both of the
quality gate's polish reads:

- **`finish_metrics`:** a sheet 0.20–0.25 thick puts both of its faces inside the 0.25 mm quadric ball. That reads
  40–70 µm against the 20 µm bar.
- **`finish_surface`:** a ripple shallower than 0.05 counts as plain metal on the bent band and reads as wobble.

So the final sheet is 0.24–0.29 thick, with a smooth hidden underside and crease-free strand ridges 0.25 apart
standing 0.05 proud. It is offset along its own normal, so no lobe thins it. It reads 0.28–0.29 local thickness and
passes both reads; the strand spacing and the bundles follow the designer's. Building separate touching wires the
way the designer did would bring back the non-manifold seams K6 asks us to beat.

## K1: same design

The repo's geometry judge (`engine/judge.py`: silhouettes, D2 shape distribution, proportions, symmetry, openwork)
reads every pair as MATCH. It does not grade braid style, so here is a written comparison from the renders. They
use the repo renderer (Blender Cycles on the CPU), metal only, with the same views and the same frame for both.

**EE (hinged braided bangle).** The two pieces share:
- the same oval and size;
- a crown plaited from bundles of fine strands, with lobes over creases;
- an open wrist side over a lattice;
- a runner ring with gates;
- the hinge at one end of the major axis and the clasp at the other.

The differences:
- The designer's strands are separate wires with dark gaps between them, and its bundles cross more sharply as a
  three-strand plait. Ours is a fused sheet with crisp ridges, and its lobes are softer and rounder.
- The designer's wrist lattice is an Islamic star pattern; ours is a zigzag.
- The designer's hinge takes a Ø2.0 pin; ours takes 0.8–1.0, as the brief asks.

![EE](img/ee_pair.jpg)
![EE crop](img/ee_crop.jpg)

**91 (curb strip).** Both pieces are:
- a 197.6 × 17.5 × 4.7 strip;
- a central curb of hollow links at a 6.0 pitch;
- a Ø2.0 rail ladder with tapered rungs at every link;
- a box clasp at one end and its tongue at the other.

The differences:
- The designer's links are flattened and diamond-cut (faceted almonds). Ours are round oval tubes with the curb's S,
  which read as interlocked ovals. Diamond-cut facets would be a finishing step on top of them.
- Our box clasp is wider and longer than the designer's slim box.

![91](img/91_pair.jpg)

**20 (link).** Both pieces have two hollow end blocks with one bead-set stone each, joined by thin side wires. The
designer's blocks are faceted, and its wires sit on the outer edge. The panther heads of 20 are figurative
sculpture; they belong to `cad.sculpt` with a reference and are not compared here.

![20](img/link_pair.jpg)

**More bodies the same builders make:**
- a rope rigid bangle (S);
- a plain cuff (L);
- a pavé rigid bangle (M, 1,781 stones);
- a braided flat strip with a box clasp (M, laid flat at the bangle's neutral length).

![more](img/more.jpg)

## K5: the mechanism

![K5 sections](k5_sections.png)

The values come from `Bracelet.checks()` and are saved in `k5_checks.json`:
- **Closed:** the smallest gap between the halves is 0.149 mm. That gap is the clasp blade's play in its box; the
  split itself is 0.2.
- **Pin:** the hole is Ø1.21. A Ø1.0 pin has 0.105 radial play and a Ø0.8 pin 0.205. The pin is bought and
  riveted, 1.25 per side.
- **Opening:** the top half, with its knuckles and blade, is turned about the pin axis. The gap to the bottom half
  is 0.30 at 5°, 0.30 at 15°, 0.30 at 25° and 0.26 at 40°.
- **Closing:** the blade follows its own arc into the slot, with 0.15 play on every side, and has a 0.3 spring
  split along 70 % of its length.

## K6: better than 91

91 is one body, but it is not watertight. It has:
- 150 non-manifold edges where links touch;
- 3 degenerate faces;
- 3,420 slivers, including its rails, which are single 183 mm triangles.

Our strip has no non-manifold edges, no slivers and no edge longer than 1.07 mm. It is one closed body whose hollow
links drain through vents, and castability reads warn where 91 also reads warn.

## Sizes

| size | inner oval | inner perimeter | flat band to bend (neutral length) |
|---|---|---|---|
| S | 58.11 × 48.95 | 168.5 | 190.2 |
| M | 60.3 × 50.8 | 174.8 | 196.5 |
| L | 62.49 × 52.65 | 181.2 | 202.9 |

## Not matched yet

- **The plait's character.** EE's bundles are clearly separate wires crossing in a sharp three-strand plait.
  Ours are fused ridges on softer, rounder lobes, and the fine strands read less in the renders.
  - Next step: build each bundle as a ribbon of touching round wires (a level set, or swept tubes unioned), with
    real gaps. Then the strands become edges to the polish reads, as on the designer file.
- **91's links.** The designer's links are flat and diamond-cut. Ours are round tubes, and our box clasp is wider
  than 91's slim box.
- **The wrist lattice.** The designer's is an Islamic star pattern; ours is a zigzag.
- **20's panther heads.** They are figurative (`cad.sculpt` with a reference), not a general bracelet builder.
- **The intent reading.** It reads braid / rope / curb / pavé from the type, techniques, motifs and notes. The
  vocabulary has no `braid` technique yet, so a reading has to say it in words.
- **Not run:**
  - the full `job.py` end to end (renders, export) on a bracelet reading. `step_cad_bracelet` is tested on its own
    (`engine/test_job_bracelet.py`).
  - the vision judge (it needs a paid provider).


## Files

| file | what it is |
|---|---|
| `engine/cad/bracelets.py` | the builders |
| `engine/cad/test_bracelets.py` | its tests |
| `engine/test_job_bracelet.py` | the job path |
| `run_all.sh` | rebuilds, measures, judges and draws the sections |
| `build.py` | builds the engine's pieces |
| `measure.py` | the measurements |
| `judge_pairs.py` | K1 |
| `sections.py` | K5 |
| `table.py` | the table above |
| `render_pair.py` | the renders |
| `strand_pitch.py` | a strand-spacing read, tried and dropped (91's and EE's strands are too irregular for a clean spectrum) |
| `json/` | the measurements behind the table |
