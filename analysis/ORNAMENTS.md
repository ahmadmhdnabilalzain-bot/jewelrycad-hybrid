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
hero view) and assembles the sheet [ornaments/catalogue.jpg](ornaments/catalogue.jpg).

Run of 2026-10-22, local. The Namespace jc-8 run (39687946187) stayed queued for over an hour and was cancelled.
Rendering locally with the `render/setup.sh` bpy wheel uses the same scene.

**25 of 25 variants are one valid solid with a watertight tessellation.**

| Variant | mm³ | g 18k | Variant | mm³ | g 18k |
|---|---|---|---|---|---|
| wire 0.62 outline | 3.79 | 0.06 | granule pyramid 6 | 4.83 | 0.08 |
| wire 0.28 infill | 0.77 | 0.01 | C-scroll | 0.77 | 0.01 |
| rope 2 × 0.6 | 7.00 | 0.11 | C-scroll flat wire | 1.97 | 0.03 |
| rope 3 × 0.5 | 7.08 | 0.11 | S-scroll | 1.05 | 0.02 |
| rope ring 2 × 0.6 (Ø10) | 17.78 | 0.27 | filigree panel 12 × 8 | 15.52 | 0.24 |
| twisted 0.6 | 4.53 | 0.07 | filigree oval 12 × 8 | 12.18 | 0.19 |
| wheat 1.2 | 7.80 | 0.12 | leaf / leaf long | 7.68 / 12.26 | 0.12 / 0.19 |
| milgrain 0.5 ring | 4.51 | 0.07 | petal | 4.29 | 0.07 |
| milgrain 0.65 ring | 7.42 | 0.12 | flower 5 / 6 × 2 layers | 24.84 / 39.66 | 0.39 / 0.62 |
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

### Weak, not yet to the founder's bar

- **Rope ends:** the strands flare at the cut. The lofted section's last station is not trimmed square, so an open
  rope end looks ragged. In a piece, the ends run into the part they join (bezel, terminal cap), so this mostly
  shows only in isolation. A clean end would need a trim or cap. *Next.*
- **Leaf, petal and flower tips:** the blade pinches to the 0.3 tip and the loft creases there; the renders show
  crumpled tips. The thickness never goes under the 0.6 skin, so they still cast. They do not look hand-chased.
  A loft with a rounded tip section would fix it. *Next.*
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
