# Ornaments library: FULL-CAD track E (#292)

`engine/cad/ornaments.py` builds every ornament as an exact CadQuery / OCC solid at the designers' gauges.
The gauges come from CONVENTIONS §3–§4 and `knowledge/techniques.yaml`. There is no Tripo and no network.

The builders cover:

- rope, twisted and wheat wire
- milgrain
- granulation
- C- and S-scrolls and filigree panels
- leaves, petals and flowers
- lattice panels
- V engraving

Each builder returns a `Part` (role `ornament`) whose `shape` is one closed, valid solid. `to_mesh` gives its export
tessellation.

## 1. Catalogue

`tools/ornaments_catalogue.py` builds every variant and records the following in
[ornaments/catalogue.json](ornaments/catalogue.json):

- whether the solid is valid
- the solid count
- whether the mesh is watertight
- volume and grams in 18k
- the builder's meta

It then renders each variant in karat gold with the job's own Blender scene (`engine/render.py`, preview preset,
hero view) and assembles the sheet (second run, after the fixes in §2) [ornaments/catalogue.jpg](ornaments/catalogue.jpg).

Run of 2026-10-22, local. The Namespace jc-8 run (39687946187) stayed queued for over an hour and was cancelled.
Rendering locally with the `render/setup.sh` bpy wheel uses the same scene.

**25 of 25 variants are one valid solid with a watertight tessellation.**

| Variant | mm³ | g 18k | Variant | mm³ | g 18k |
|---|---|---|---|---|---|
| wire 0.62 outline | 3.79 | 0.06 | granule pyramid 6 | 4.83 | 0.08 |
| wire 0.28 infill | 0.77 | 0.01 | C-scroll | 0.77 | 0.01 |
| rope 2 × 0.6 | 6.89 | 0.11 | C-scroll flat wire | 1.97 | 0.03 |
| rope 3 × 0.5 | 7.01 | 0.11 | S-scroll | 1.05 | 0.02 |
| rope ring 2 × 0.6 (Ø10) | 17.85 | 0.27 | filigree panel 12 × 8 | 15.52 | 0.24 |
| twisted 0.6 | 4.53 | 0.07 | filigree oval 12 × 8 | 12.18 | 0.19 |
| wheat 1.2 | 7.80 | 0.12 | leaf / leaf long | 7.22 / 11.57 | 0.11 / 0.18 |
| milgrain 0.5 ring | 4.51 | 0.07 | petal | 3.99 | 0.06 |
| milgrain 0.65 ring | 7.42 | 0.12 | flower 5 / 6 × 2 layers | 23.48 / 38.34 | 0.36 / 0.59 |
| granule pyramid 4 | 2.30 | 0.04 | lattice diamond / grid / hex | 16.4 / 17.3 / 16.6 | ≈ 0.26 |
| | | | engraved plate 12 × 8 × 1.6 | 152.48 | 2.36 |

## 2. What I saw in the renders

### Good

- **Round wires:** clean and even.
- **Twisted wire:** a regular twist.
- **Wheat:** a clear chevron of grains.
- **Milgrain rings:** even beads all round, with no gap at the join.
- **Granule pyramids:** granules sit close-packed on their plate.
- **C- and S-scrolls:** they read as filigree.
- **Square and oval filigree panels:** the scrolls are stemmed to the frame.
- **Lattice panels (diamond, grid, hex):** straight bars with solder beads at the nodes, in a frame.

### Defect found and fixed

**The oval filigree frame was missing from the first sheet.** The panel rendered as loose scrolls with no frame.

The smooth closed frame was swept along one periodic spline edge. That solid reads valid on its own, but turns
inside out in an OCC boolean. The fuse then threw the frame away and kept the scrolls (2.7 mm³, one scroll dropped).

Fixes:

- `_spline` now builds a closed spine as two edges of the same periodic curve.
- `_union` falls back to pairwise fuses when the batch fuse loses an input.

The oval panel is now 12.18 mm³ with its frame and all 3 scrolls. `test_ornaments.py` checks that the panel
outweighs its frame. A closed wire is still an exact torus (volume within 0.2%).

### Defects found on the first sheet and fixed on the second

- **Rope ends:** the strands spiked out at the ends, to 1.29 mm from the axis on a 0.50 mm rope. A smooth loft
  overshoots near its free ends. The rope is now lofted a pitch past each end and cut square at the true ends. The
  farthest point is now 0.504 mm from the axis, which is the rope's radius. The neck between strands is filleted
  0.1 strand Ø (the solder line of a fused rope) and sampled evenly; the sharp cusp creased the loft.
- **Leaf, petal and flower tips:** they read as crumpled foil. The 0.35 mm cup was kept where the blade narrows to
  its 0.3 tip, which folded the tip into a sharp V. The cup now scales with the blade's width, and the section's
  edges are rounded at the full skin. Smooth spline sections were tried first; they made the flower's fuse take
  more than 20 min, so the sections stay polygons.

### Weak, not yet to the founder's bar

- **Two-layer flower:** the inner ring is shorter and steeper and crowds the outer one; it reads busy. One layer
  reads clean.
- **Filigree fill is sparse:** the square panel has 4 scrolls and the oval 3. The packing is a hex grid of equal
  scrolls. Designers fill with graded scrolls and S-links. The castability is right; the density is not.
- **Engraved plate:** shows three straight graver lines. That is the fallback until `engine/texture.py` (#233) is
  on main. The catalogue then engraves the running scroll that `texture.scroll_band` lays out.

## 3. Tests

`engine/cad/test_ornaments.py` runs in CI through `engine/test_cad_ornaments.py`. It passes locally and checks:

- one valid solid per builder, whose tessellation is watertight and within 1% of the solid's volume
- known-answer volumes:
  - wire and torus
  - rope = section × length
  - twisted = side² × length
  - engraved groove within 15% of its V section × length
- pitches:
  - milgrain overlaps 0.05 mm, a whole number round the edge
  - closed ropes have whole-number twists
  - scroll turns keep a 0.35 web
- refusals below the floors: wire Ø0.2, granule Ø0.3, a 0.4 blade, lattice openings under 0.5
- under 0.4, milgrain becomes the spec-sheet note "hand milgrain"
- the oval filigree panel keeps its frame

The `textured_mesh` check runs once #233 puts `engine/texture.py` on main.
