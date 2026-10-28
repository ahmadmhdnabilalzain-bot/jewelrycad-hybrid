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

The `textured_mesh` check now always runs: `engine/texture.py` is on main. It hammers a band and checks the bore
stays exact and the volume within 8 %. Further checks: the graded filigree fill, the two-layer flower's rings, the
rope's end collars, and the butterfly (one piece, even pavé, plate walls, and in a ring: one body, bore exact, no
band under it).

## 4. Track E pass bar (founder, 2026-10-27; #292)

Measured with the engine's own tools: `tools/ornaments_bar.py` (castability, finish_metrics, the caps detector)
and the photo-vs-CAD judge (`tools/cad_compare.py`, session answers in `analysis/compare/answers.json`).

| # | Bar | Result |
|---|---|---|
| E1 | sparse filigree, two-layer flower, `textured_mesh` check | ✓ graded fill (12 scrolls in the 10 × 7 panel where the hex packing had 4); inner flower ring 0.30 shorter per layer; texture check unconditional |
| E2 | gauges ≥ designer floors, nothing under 0.18 | ✓ 13/13 (rope ends were 0.15 wedges: now collared) |
| E3 | castability never FAIL, alone or on a band | ✓ 13/13 (pass or warn) |
| E4 | house_level, repeated CV ≤ 0.35 | ✓ 13/13 (CV ≤ 0.08 where beads are found) |
| E5 | W2's rope and W1's flowers from the library, judge MATCH, details ≥ 3 | W1 ✓ match, details 3 (`ornaments.stone_flower`); W2 ✗ different: the rope is the library's, but the ring is one band with the ovals in a cross (tracks A/B's split arms and cluster) |
| E6 | pitch and diameter within 10 % of the designer files | ✓ milgrain −6.9 % (1.stl beaded shank edge, pitch 0.475); granules +0.8 % (1.stl dome, 0.498); filigree wire +9.8 % / +9.8 % / −9.7 % (011, TAKIM 6 0.246; KOCANLi 0.299). Not measured: rope (no designer rope file isolates one), scroll pitch |

### E2–E4 per ornament (`analysis/ornaments/bar/bar.md`)

House level is graded on the ornament fused to a band (a finished piece, as the bar was calibrated); alone, a row of
0.5 beads is all curvature and its normal spread reads as jitter (milgrain alone 6.8°).

| Ornament | gauge min / floor (mm) | thickness p1 | E2 | cast alone / fused | E3 | noise µm / jitter ° | repeated CV | house | E4 |
|---|---|---|---|---|---|---|---|---|---|
| rope 2 × 0.6 (W2) | 0.6 / 0.18 | 0.451 | ✓ | warn / warn | ✓ | 0.05 / 0.0 | None | pass | ✓ |
| rope 3 × 0.5 | 0.5 / 0.18 | 0.383 | ✓ | warn / warn | ✓ | 0.05 / 0.0 | None | pass | ✓ |
| twisted 0.6 | 0.6 / 0.18 | 0.414 | ✓ | pass / pass | ✓ | 0.05 / 0.0 | None | pass | ✓ |
| wheat 1.2 | None / 0.18 | 0.334 | ✓ | pass / warn | ✓ | 0.05 / 0.0 | 0.076 | pass | ✓ |
| milgrain 0.5 (band edge) | 0.5 / 0.18 | 0.491 | ✓ | pass / pass | ✓ | 0.05 / 0.0 | 0.043 | pass | ✓ |
| granule pyramid 4 | 0.48 / 0.18 | 1.371 | ✓ | warn / warn | ✓ | 0.05 / 0.0 | 0.061 | pass | ✓ |
| filigree panel (graded) | 0.27 / 0.25 | 0.269 | ✓ | pass / warn | ✓ | 0.05 / 0.0 | 0.035 | pass | ✓ |
| filigree oval (graded) | 0.27 / 0.25 | 0.269 | ✓ | warn / warn | ✓ | 0.05 / 0.0 | None | pass | ✓ |
| lattice diamond | 0.27 / 0.25 | 0.27 | ✓ | warn / warn | ✓ | 0.05 / 0.0 | 0.074 | pass | ✓ |
| leaf | 0.6 / 0.18 | 0.577 | ✓ | pass / warn | ✓ | 0.05 / 0.0 | None | pass | ✓ |
| flower 5 | None / 0.18 | 0.531 | ✓ | warn / warn | ✓ | 0.05 / 0.0 | None | pass | ✓ |
| flower 6 × 2 layers | None / 0.18 | 0.207 | ✓ | warn / warn | ✓ | 0.05 / 0.05 | None | pass | ✓ |
| butterfly (H3) | 0.9 / 0.4 | 0.912 | ✓ | pass / pass | ✓ | 0.06 / 0.1 | None | pass | ✓ |

### E6: how

The caps detector's patch size depends on how far a bead stands proud, so a touching row's diameter is its pitch
(centre spacing). Changes it made: granule 0.6 → 0.48 (the sunflower's dome granules touch at 0.498; the pairs
note's "about 0.6" was read off the photo), filigree infill 0.28 → 0.27 (inside 10 % of every designer file).

### H3: the butterfly (`butterfly`, `butterfly_head`)

The judge's reading: "the band's two ends rise into an UPRIGHT butterfly of PLATE-WALLED wings, pavé on two loops".
Built: four teardrop wings as plate walls (0.9; the pavé wings stone + 2 × 0.40), a slim body, pavé evenly on the
two wings of one side (the reading's count: 22 at 0.85, stepping down from 1.0 to fit), each run clear of the body
with beads past its ends; the butterfly sits into the band at 25° on its hindmost wall's outer face; the band stops
under the wings (0.85 half spans) and its ends rise, as tubes of the band's own section on rotation-minimising
frames, into two diagonally opposite wings: a bypass.

| Round | What changed | Judge |
|---|---|---|
| 2 | first build (the compare renders had hidden the ring under the bore centre: render.py fixed) | band reads single; butterfly the whole ring top |
| 3 | 0.6 of the ring, walls 2.2, band ends from 40° | structure matches; a step at the band-to-riser joints |
| 4 | riser as a rounded rectangle | ledge left; sliver seams where two band sweeps overlap |
| 5 | riser in the band's own section | joint seamless; seams left |
| 6 | an open band is one sweep (plan.py) | 0 mismatches, but it lies flat on the top |
| 7 | stood up 50°, both ends into the lower wings | the band reads single: a pendant on a bail |
| 8 | 50°, ends into diagonal wings | 0 mismatches, but a pendant on a stem (the coordinator) |
| 9 | 25°, the band running on under the wings; `motif_pose` judge question | **0 mismatches** (motif_pose tilted both) |
| proof | 22 pavé at 0.85, mesh-tube band ends, thinned beads | **0 mismatches**; quality gate pass; render gate catalogue both options; final hero catalogue |

The proof runs' 100 % crops found and fixed: end stones cutting into the body; end stones held on one side; a 1 mm
loop opening read as an empty seat (render gate reject); 19 of the reading's 22 stones (track G's seat count); the
band-to-riser joint crumpled after the track C merge (OCC tessellated the swept D section into 0.9-1.7 M slivers:
the riser is now a mesh tube, 8-9 k faces). Sheets: `analysis/ornaments/h3/H3_proof.jpg` and its crops.

### W1: stone flowers (`stone_flower`)

Each petal is a lofted blade (the hull of tapered cups under its line of stones, and its point), smoothed between
its rim edges; the blade is 0.75 deep with 35° sides, so the flower sits down onto its wire (1.2 stood it on
blocky posts: track H's judge). The streaks inside the spiral passes were the renderer's smoothing across long
strips (fixed with face-area weighted normals, `render/scene.py`). Compare: 0 mismatches. Proof
`analysis/ornaments/w1/W1_proof.jpg`: both render options catalogue, final hero catalogue. W1's job runs out of 15 GB
in castfix on 5.2 M faces (track A's arms, not the flowers): its proof is rendered straight from the plan.
