# Complex construction: pavé on sculpted surfaces, lattice and filigree, hidden sides

Ledger #48: the mermaid ring is the **minimum** difficulty. Tripo gives the form of a complex piece right
at about 1 mm. It melts what makes the piece: pavé turns into bumps, lattices into 0.2–0.45 webs, scales
into soft relief (Phase 0, PHASE0_RESULTS; complex bench, issues #67 and #73). This work adds the code
that rebuilds that detail crisply on top of Tripo's form:

| Module | What it does | Self-check |
|---|---|---|
| `engine/surface_pave.py` | pavé over any region of a mesh: packing on the curved surface, seats, holes, beads, skin, open back | `engine/test_surface_pave.py` |
| `engine/lattice.py` | openwork / relief wire work on a conformal chart of the surface: flower of life, hex, diamond, scales, hatch, rope, milgrain | `engine/test_lattice.py` |
| `tools/tripo_generate.py --route multiview` | Tripo V3 image-to-multiview → multiview-to-model | `tools/test_tripo_multiview.py` |

Both engine modules return a `seats.Setting`. `seats.apply_settings` (or `surface_pave.apply`, which also
drops floating chips) does the booleans in manifold3d, and `seats.stone_solids` gives the gem bodies for the
3DM. Seats, cones, holes and bead pins are `seats.py`'s own parts; nothing there is re-implemented.

Everything ran in this cloud session on training data (release `training-data-v1`) and on the release
`complex-multiview` Tripo outputs. The blind holdout was not touched.

## 1. Pavé on freeform surfaces (`engine/surface_pave.py`)

### How it works

1. **Region.** A face mask, or a predicate on points. `grow_region(mesh, seed, radius)` grows a smooth patch
   from one point across face adjacency and stops at creases (35°): a click, or the understanding step's
   motif location. A box in space is not enough on a sculpted figure, because it also takes the layers
   stacked under the patch (the mermaid leaf, below).
2. **Reference surface S.** Dense samples, then a local quadric fitted by Tukey-reweighted least squares
   over a 0.6–1.0 mm ball. It bridges seat holes, beads and melted bumps. Seat normals come from a quadric
   over 1.5 × D, with an outlier-only neighbour check, so a lone bump cannot tip a stone and border
   stones are not pulled inward.
3. **Packing.** An advancing front puts each new stone at exactly the pitch D + 0.05 (CONVENTIONS §3) from
   both ends of a front edge. On flat S that is the hex lattice; on curved S it closes with the defects the
   curvature forces. A greedy gap fill follows, then the gaps that remain take smaller calibrated melee
   (0.8–1.0 × D; designers mix sizes, the mermaid tail runs 1.0–1.5). Girdles that tilt into each other on
   concave parts are dropped.
4. **Seats.** `seats.round_seat_cutter` on each stone's frame: cone 0.74 × D, through-hole 0.45 × D. On an AI
   surface the seat plane sits 0.33 × D under S, because Tripo's bumps are the stone tops.
5. **Beads.** `seats.bead_pin`, Ø 0.4 × D clamped to 0.35–0.45: the figurative rule (CONVENTIONS §3
   "pavé on curved surfaces", a1 and mermaid), not the 0.43–0.65 of flat plates. Beads go at triangle
   centroids, hex "up" triangles first, then wherever a stone has fewer than 3, with border beads last.
6. **Skin and back.**
   - The metal under the stones is set to the skin (0.6–0.9, the figurative rule).
   - When the region's offset shells are sound, the skin and the clearance follow S (`region_shell`), so
     a curved skin has no terraces. Otherwise both use per-stone cells.
   - With `back='open'`, the solid behind the skin is cut away to the back of the piece wherever the back
     is within 4 mm. The holes then go through and nothing sealed remains (CONVENTIONS §1).
   - `surface_pave.apply` drops floating chips under 0.5 mm³ (old beads or bumps cut at the border).

### Calibration on the training pairs

Method:
- Each designer STL was repaired (`engine/repair.py`), then **melted** the way image-to-3D melts pavé
  (`analysis/complex/melt.py`: voxel closing 0.3 fills holes and cones, opening 0.24 removes beads,
  Taubin smoothing).
- The pavé was regenerated **from the rules only**, on the designer's own form. Stone size comes from the
  hole size (hole ratio 0.45); every other number is a rule.
- Designer and ours were then compared.
- Runner: `analysis/complex/calibrate_pave.py`. Data: `analysis/complex/results/pave_*.json`.

| Pair | | Stones | Pitch | Hole Ø (ratio) | Bead Ø | Beads / stone | Skin under the pavé | Bodies |
|---|---|---|---|---|---|---|---|---|
| **pavedome (a1)**, 12 tiles | designer | 55–60 visible (decode); real holes Ø 0.45 p50 (tile census) → D ≈ 1.0 | 0.9–1.1 along a column | 0.40–0.45 (0.45) | 0.35–0.45 | 3–4 | 0.6 | 1 |
| | **ours** | **60** (45 × 1.0, 8 × 0.9, 7 × 0.8) | 1.05 (rule D + 0.05) | 0.45 (0.45) | 0.40 | 3: 50, 4: 7, 5–6: 3 | **0.545 / 0.60 / 0.654** (p10/p50/p90) | **1** |
| **mermaid leaf** (pavé fin on the head) | designer | 1.0–1.3 ribbons (decode) | 1.15 | 0.53 (0.46) | 0.35–0.45 | 3–4 | 0.9 | 1 |
| | **ours** | 23 × 1.1 (+ 2 × 0.9) on the leaf | **1.15** | 0.495 (0.45) | 0.44 | 3: 16, 4: 5, 5: 2 | 0.36 / **0.90** / 0.94 | 1 (+ a 0-volume sliver) |
| **Tripo mermaid** (production input, ribbon) | — | — | — | — | — | — | — | — |
| | **ours** | 24 (20 × 1.1) on a 46 mm² ribbon | 1.15 | 0.495 | 0.44 | 3: 21, 4: 2, 5: 1 | **0.73 / 0.90 / 0.95**, 100 % ≥ 0.55 | **1** |

![pavedome: designer, melted, ours](complex/img/pavedome_designer_melted_ours.jpg)
*pavedome tiles: the designer (left), melted like an image-to-3D output (middle), rebuilt by rule (right).*

![Tripo mermaid ribbon: before, after](complex/img/tripo_mermaid_ribbon_before_after.jpg)
*The real Tripo mermaid (release `complex-multiview`): a ribbon of melted pavé (left) rebuilt with seats,
through-holes and beads (right). `analysis/complex/tripo_mermaid_pave.py`.*

What the calibration changed:

1. **Edge rim 0.15 → 0.35 beyond the girdle.** With + 0.15 the 12 tiles took 117 stones; the designer has
   55–60. With + 0.35 we place 60. The decode's tile rule (width = n columns × 0.9 + 2 × rim, with
   one-column tiles 1.6 wide) gives the same 0.35. The default is now 0.35.
2. **Bead Ø 0.35–0.45 on curved pavé.** The flat-plate rule gave 0.55 on 1.1 stones. Both figurative
   decodes read 0.35–0.45.
3. **Stone size from the hole, not the pitch.** The pavedome radial map compresses s on 6 mm-tall tiles,
   so its 0.85 "nearest pitch" understates the stones. The holes (Ø 0.45 at ratio 0.45) give D = 1.0,
   which reproduces the count.
4. **Bugs the real files exposed, all fixed and covered by the self-check:**
   - A positional region took the inner face of a hollow 0.6 tile (stones placed inside); fixed with the
     `outward` filter.
   - The quadric slope tipped seats 15–70° on narrow, bumpy tiles; fixed with the plane/quadric normal
     over 1.5 D.
   - A conforming clearance over flat skin discs split thin hollow tiles into 16–66 bodies; now both
     shells or neither, plus a volume check on each shell.
   - Unbounded multi-hit rays ran out of memory on 600k-face hosts; rays now go against a tube-cropped
     submesh.

Not run: the **panther** (03.stl). `engine/repair.py` segfaults on it, which is issue #93. Its stone row
is a prong-set rail (5 × 1.8 with 12 prong beads Ø 1.33), not pavé. `seats.pave_field(layout='rail')`
already covers that layout.

**Census tools.** `analysis/complex/pave_census.py` (3D) reads a known dome exactly:
- holes 108 / 109, hole Ø 0.450, beads −9 %, pitch −0.03.

On the designer's sculpted surfaces both censuses (3D and radial map) misread beads and tile edges. So the
designer columns above use the pair decodes, a per-tile hole census and a visual recount, as labelled.
Our columns are exact (from the construction itself).

## 2. Lattice, openwork and filigree (`engine/lattice.py`)

### How it works

1. **Chart.** The region's patch on S is flattened by least-squares conformal maps, one per connected piece,
   scaled to surface area. Holes under 20 mm of perimeter are closed first, so a lattice the AI kept
   partly open is one envelope. A pattern drawn in the chart flows along the surface.
2. **Patterns:**
   - flower of life (TAKIM 6 / 6 R, 011)
   - hex
   - diamond trellis
   - fish scales (mermaid, dragon)
   - parallel hatch (ribbed petals)
   - along curves: **rope** (twisted strands) and **milgrain** (a bead row)
3. **Wire.** Round wire is a chain of capsule hulls. **Strip** profile is a flat ribbon, thickness along
   the normal × width along the surface; the TAKIM lattices are 0.25–0.3 strips, not round wire. The
   region border becomes the **frame** wire, and every infill wire runs into it.
4. **Gauges** (CONVENTIONS §4): infill 0.28, outline 0.62, frame 1.4. The floor is 0.25, the thinnest
   designers ship; below it the call is refused.
5. **Modes.**
   - `openwork` cuts the melted sheet through and the wires carry the region, flush with S.
   - `relief` keeps a skin and stands the wires 0.38 proud (scale skin 0.3–0.4 proud, GROUP_figurative
     §4.4).
6. **A stone per cell**, optional: `seats` seat + two beads per scale, as on the mermaid's tail.

### Designer gauges (the target)

`analysis/complex/gauges.py`: castability's thickness field, wire-class samples, area-weighted peaks.
Data: `analysis/complex/results/gauges_designer.json`.

| File | Wire peaks (mm, share of wire area) | Wire p10 / p50 / p90 | Reading |
|---|---|---|---|
| TAKIM 6 R | **0.287** (46 %), 0.46, **0.59**, **1.26** | 0.28 / 0.45 / 0.97 | infill → outline → frame, exactly the §4 hierarchy |
| 011 | **0.26**, 0.39, 0.49 (59 %), **0.59** | 0.25 / 0.50 / 0.60 | fine infill + outlines |
| 5 (7) | **0.29**, 0.36, 0.54, 0.71–0.99 | 0.28 / 0.43 / 0.94 | infill, collet walls, rails |
| TAKIM 6 | 0.26, **0.64** (92 %) | 0.57 / 0.63 / 0.66 | the cuff's lattice is flat strips on edge (95 % "plate" class), 0.64 deep |

Rule check: infill 0.26–0.29 on every file (rule 0.25–0.30), outlines 0.59–0.64 (rule 0.6–0.65), frames
1.26 (rule 1.2–1.7). The engine's defaults sit on those peaks.

### Calibration

`analysis/complex/calibrate_lattice.py`. Data: `analysis/complex/results/lattice_*.json`.

**TAKIM 6 R, the flower-of-life plate.**
- The region is the flat plate between the centre flower and the rim: r 9.2–11.3 mm, z 10.5–11.4. Its
  section shows flat strips 0.28 thick, 0.3–0.5 wide.
- The designer's form was melted to a sheet (closing 0.6, then smoothing), then rebuilt with
  `lattice(..., 'flower_of_life', cell=2.16, profile='strip', strip_width=0.4)`.
- The cell is the designer's own repeat, read by autocorrelation (2.16 mm). Gauges are the rule.

| | Open area along +Z | Metal (mm³ per mm² of face) | Wire gauge peaks | Bodies |
|---|---|---|---|---|
| designer | 0.545 | 0.134 | **0.287** (strips) | 1 |
| melted (image-to-3D proxy) | 0.441 | 0.169 | 0.287 (plate class 97 %) | 1 |
| **ours** | 0.63 | 0.158 | **0.31** (strips), 1.26 (the rim kept from the host) | **1** |

![TAKIM 6 R: designer, melted, ours](complex/img/takim6r_designer_melted_ours.jpg)
*TAKIM 6 R plate, seen from above: the designer (left), melted (middle), rebuilt (right). The vesica
petals come back as crisp 0.28 × 0.4 strips.*

Reading:
- The rebuilt lattice is one body, with its strips on the designer's gauge (0.31 vs 0.29).
- It is a little more open (0.63 vs 0.55) and 18 % heavier than the designer's per unit of face. The
  heavier part is our 0.4 strip width against the designer's 0.3–0.5 strips, which overlap at the nodes.
- The chart came out in 7 pieces, and 186 of its faces are flipped: the narrow annulus is torn where the
  centre flower's petals melted onto it. So the pattern is continuous within each piece, not across the
  tears. Fixing that is a region-extraction issue, as for pavé.
- The first try, on an unsmoothed voxel melt, gave twisted strips. Smoothing the melt and smoothing the
  normals along each wire fixed it.

**Mermaid tail: relief fish scales with a stone in each.**
- The region is the outer face of the right shank, s 10–19.5 mm, melted.
- It was rebuilt with `lattice(..., 'scales', cell=2.25, mode='relief', outline=0.62, stone_d=1.0)`.
  2.25 is the designer's centre-row repeat.
- Both sides go through the same radial hole census over the same window.

| | Seat holes (census) | Hole Ø p50 | Hole pitch p50 | Rim gauges |
|---|---|---|---|---|
| designer | 24 | 0.56 | 1.32 | 0.49, 0.71, 0.81 |
| **ours** | 20 (15 placed exactly) | 0.48 (rule 0.45 × 1.0) | **1.30** | 0.61 (the outline rule) |

Reading:
- The stone rhythm matches: pitch 1.30 vs 1.32.
- The designer's rims are heavier than the 0.62 outline rule (0.71–0.81 on the tail), and its stones a
  little larger (hole 0.56 → D ≈ 1.2).
- The chart tore into 34 pieces on the melted, multi-layer shank, so we place fewer scales than the
  designer: 15 against about 24.
- The rule to update: a scale rim on a figure is 0.7–0.8, not 0.62. That needs a second figure to
  confirm it; for now, pass `outline=0.75` for tails.

### Self-check (`engine/test_lattice.py`, 22 s)

On a dome cap (shell R 10 → 9.2):
- **Openwork flower of life** (cell 1.6): genus 0 → 401 (the cells are open), and a mid-depth layer of the
  cap is 4 % metal (the melted sheet is gone).
- Gauges read off sections ⟂ the wires: infill **0.273** (rule 0.28 ± 0.02), frame **1.424** (1.4 ± 0.03).
- Chart stretch 0.93–1.06, no flipped faces. One watertight body.
- **Relief scales** with a seat per scale: 71 seats, hole Ø **0.450**, one body.
- **Rope** Ø 0.6, **strip** 0.4 × 0.28, and a 0.2 infill is refused (floor 0.25).

## 3. Hidden sides: Tripo multiview (`tools/tripo_generate.py --route multiview`)

Full write-up: `analysis/multiview/MULTIVIEW_RESULTS.md`.

- **Route.** `POST /v3/generation/image-to-multiview`, then `/v3/generation/multiview-to-model` with
  `inputs: [{"task_id": …}]`. The live API returns the views under `output.generate_multiview_image` (the
  V2 shape); the code reads both shapes. Every paid step is resumable.
- **Compared** single-image vs multiview on the mermaid, panther and dragon training photos, scored against
  the designer STLs. "Hidden" is the surface the photo cannot see.

| Photo | Route | Chamfer mm | F@0.5 | Hidden recall@1.0 | Visible recall@0.5 | Credits |
|---|---|---|---|---|---|---|
| mermaid | single | **0.430** | **0.757** | 0.906 | **0.845** | 40 |
| mermaid | multiview | 0.442 | 0.696 | **0.953** | 0.746 | 50 |
| panther | single | **0.366** | **0.774** | **0.960** | **0.886** | 40 |
| panther | multiview | 0.505 | 0.621 | 0.846 | 0.608 | 50 |
| dragon | single | 1.410 | 0.293 | 0.561 | 0.429 | 40 (the photo shows two rings) |

- **Verdict: single-image stays the default for complex pieces.**
  - Single-image already completes ring backs: hidden recall@1.0 is 0.91–0.96.
  - Generated views add no real information and blur the visible design.
  - Multiview is worth retesting only with real extra photos, which the endpoint accepts. That form is not
    wired yet.
- **Budget:** 7 of 8 tasks, 220 of 320 credits (observed: 40 per model, 10 per multiview).

## 4. Known limits and next steps

- **Region extraction** is the weak link on real sculpted pieces:
  - A box or a positional predicate over a figure takes stacked layers. On the mermaid leaf it produced
    a messy first result; `grow_region` from a seed fixes that case.
  - The pavé field still has to be found automatically on the AI mesh (issue #67 step 1: bump texture plus
    the photo's sparkle mask). This PR takes the region as input.
- **Bead shape.** `bead_pin` is a 0.75-tall pin, as CONVENTIONS §3 says. pavedome's beads are balls
  standing about 0.4 proud. A ball option in `seats.py` would match it better; that belongs to the
  seats module.
- **Melted bumps outside the region** (tile rims) stay as Tripo made them. They are a separate region to
  clean (repair or milgrain regeneration).
- **Chart on fragmented patches.** The LSCM chart works per piece. A region that the AI tore into many
  pieces gets a pattern per piece, not one continuous lattice.
- **Panther** pavé calibration waits on issue #93 (repair segfault on 03.stl).
- **Runtime:**
  - pavé: 10–40 s per region, plus booleans of 10–60 s on 0.5M-face hosts
  - lattice: 3–10 s for the chart and wires, plus the booleans
  - self-checks: 1 m 30 s (pavé) and 22 s (lattice)

## Reproduce

```
uv run python engine/test_surface_pave.py && uv run python engine/test_lattice.py     # offline
uv run python analysis/complex/calibrate_pave.py <stl dir> <out> pavedome mermaid     # training STLs
uv run python analysis/complex/calibrate_lattice.py <stl dir> <out> takim6r mermaid_tail
uv run python analysis/complex/gauges.py <out.json> <designer STLs…>
uv run python analysis/complex/tripo_mermaid_pave.py mermaid-single.glb <out>         # release complex-multiview
```

`<stl dir>` holds `pavedome.stl` (a1.stl), `mermaid.stl` (goddess-of-the-sea), `takim6r.stl`
(TAKIM 6 R.stl), and so on, from release `training-data-v1`.
