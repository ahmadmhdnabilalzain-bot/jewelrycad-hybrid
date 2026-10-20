# A2: designer sets (no photos): construction conventions

Files, all from `C:/Users/Opera/Downloads/Designer STL/`: `1 KOCANLı.stl`, `50.stl`, `51.stl`, `91.stl`, `TAKIM 6.stl`, `TAKIM 6 R.stl`.
I did not touch anything under `blind_holdout/`.

Scripts in this directory:
- `run_all.py` runs the shared measure tool; its JSON and PNG output is in `measure/`.
- `probe.py` reports mesh quality, signed volume and chunked ray thickness per component, and renders `*_comp*.png`.
- `sections.py` measures wire and strip cross-sections.
- `crop_render.py` renders zoomed crops (`*_crop*.png`, `kocanli_bail.png`, `50_comp0_under.png`).
- `pave.py`, `pave_layout.py` and `pin_height.py` measure the pavé pin system.
- `ring_r*.py` handles finger-hole sizing for open-work shanks.
- `cuff.py` measures the cuff.
- `diff_50_51.py` diffs 50 against 51.

Weights use 18k yellow at 15.5 g/cm³ and 925 silver at 10.36 g/cm³. Volumes are signed mesh volumes. Every file has 0 boundary edges and consistent winding, so the signed volume is valid even where `is_watertight` is False. That False comes only from non-manifold edges.

## 1. Per-file table

| file | category | units as supplied | triangles | components / stones | watertight? | metal vol mm³ | 18k g (925 g) | key dimensions (mm) |
|---|---|---|---|---|---|---|---|---|
| 1 KOCANLı | leaf drop: earring or pendant, filigree lattice | mm (no scaling) | 192,000 | 1 / 0 stones | yes, genus 313, 0 non-manifold | 265.5 | 4.12 (2.75) | 24.4 × 45.4 × 8.1, curved in 3D. Lattice wire Ø0.30, vein and outline wire Ø0.65, outer frame arc Ø1.70, flat loop at top |
| 50 | necklace stations, pavé leaves, 3 mirrored pairs | mm | 647,500 | 6 separate bodies / 0 stones (stones omitted) | no: 147 non-manifold edges, 721 degenerate faces, 0 open edges | 872.1 | 13.52 (9.04) | layout 135.6 × 81.8 × 6.3. Pieces: 24.8×28.4×5.3, 21.7×21.9×4.5, 9.3×20.6×3.1 (each ×2) |
| 51 | necklace stations, pavé flower centre + 2 mirrored pairs | mm | 647,176 | 5 separate bodies / 0 stones | no: 198 non-manifold edges, 458 degenerate faces, 0 open edges | 891.3 | 13.82 (9.23) | layout 126.2 × 89.9 × 7.0. Centre 32.4×39.1×6.4, pair 23.1×21.6×5.2, pair 11.3×14.6×3.2 |
| 91 | bracelet: hollow interlocking (curb-type) links between two Ø2.0 rails, box clasp | mm | 200,004 | 1 / 0 | no: 150 non-manifold edges, 3 degenerate faces | 3,560 | 55.2 (36.9), of which rails ≈1,154 mm³ ≈ 17.9 g 18k | 197.6 long × 17.5 wide × 4.7 thick. Link pitch 6.0 |
| TAKIM 6 | open cuff bangle, flower-of-life filigree with a central flower (set piece) | mm | 1,536,484 | 1 / 0 | no: 19 non-manifold edges, 75 degenerate faces | 1,153 | 17.88 (11.95) | 62.5 × 39.6 (band width at top) × 51.8. Inner width 59.8, gap at the ends 27.8 |
| TAKIM 6 R | ring of the same set: oval filigree head with the same flower, open-work shank | mm | 314,884 | 1 / 0 | yes, genus 1311 | 306.9 | 4.76 (3.18) | 24.3 × 30.8 × 23.6. Head oval about 24 × 31 (long axis along the finger). Finger hole: max inscribed Ø18.84 over the full ±2 mm shank width (≈US 8.9), Ø20.1 at the mid-plane |

## 2. Per-file construction observations

### 1 KOCANLı: filigree leaf drop
- One closed, manifold body. It is not flat: it bows about 8 mm in Z, like a curved leaf.
- Three wire gauges, all round, measured as section polygon area against πr²:
  - Lattice infill: **Ø0.30 mm**. 59 of 119 section polygons; area 0.070–0.077 mm², which matches π·0.15² = 0.071.
  - Leaf outline and veins: **Ø0.65 mm**. Area 0.34–0.40.
  - Outer half-frame arc: **Ø1.70 mm**. Area 2.25–2.30, which matches π·0.85² = 2.27.
  - Six radial bars join the frame to the leaf, about 0.65–0.85 mm thick.
- Ray thickness: p1–p25 = 0.293–0.299, p50 0.62, p90 1.68. 35% of the surface is under 0.4 mm because of the 0.30 lattice.
- Hanging loop: a torus lying in the plane of the piece (not turned 90°). About 3.4 OD and 2.1 ID, with ≈0.65 wire. This is medium confidence: the dimensions are estimated from the crop render, because sections merge it with the adjoining wires. It needs a separate jump ring or ear wire, which is not modelled.
- No stones, no sprues, no hollowing.

### 50 and 51: pavé necklace stations
- **50 vs 51 is a design variant, not a size variant.** Vertex nearest-neighbour distance between the two is 3.4 mm median and up to 27 mm, so the geometry differs.
  - 50: three mirrored pairs of leaf clusters, no centre piece.
  - 51: a centre flower pendant (32×39) plus two mirrored pairs.
  - Triangle counts (647,500 vs 647,176) and the construction system are almost identical, so these are two layouts from the same collection built from the same parts library.
  - Every pair is an exact mirror in X: volumes match to 0.003 mm³.
- Parts are laid out flat in wearing position along a U/V curve, as separate bodies. No chain or links between stations is modelled. Candidate connection eyes:
  - ≈0.7–0.8 mm through-holes near the inner and outer ends of the pieces, e.g. 50 at (±64, −36) along X and (±22, −94) along Y.
  - 51 shows 0.96–1.6 mm holes.
  - Low–medium confidence that these are jump-ring eyes.
- **Pavé system (identical in 50 and 51):**
  - Seat plate: **0.40 mm** sheet. Thickness p5–p25 = 0.399–0.401 in every component, which is extremely uniform.
  - Prongs and beads: vertical cylinders **Ø0.60 mm** (section p50 0.592–0.600) with domed tops.
  - Prongs stand **0.67 mm above the plate** (median; p10 0.61, p90 0.91–1.10). 80 pins were sampled per file by down-ray tip vs plate.
  - Neighbouring prong centres are 0.69–0.70 mm apart, so the gap between pins is ≈0.1 mm. Prongs come in tight doublets on shared walls between stones.
  - The Delaunay circumradius of the pin layout is **0.74–0.75 mm**. That implies **melee of ≈1.2 mm** (stone girdle overlaps each 0.3 mm-radius prong by about 0.15 mm).
  - Pin counts: 301 on the 50 main leaf, 608 on the 51 flower, 72 on the small 50 leaf.
  - **No seat holes or light holes in the plate** were found: horizontal sections show no 0.8–1.2 mm interiors. Stones are omitted entirely, and seats are expected to be cut or drilled at the bench, or the plate is decorative pavé "beading".
- Leaves are stacked in steps (tiers about 0.5–1 mm apart), with open slits (negative space) between leaves.
- A decorative tendril/hoop of round wire runs under or beside each cluster: **Ø1.2–1.45 mm** (50 main piece 1.44, 51 about 1.1–1.3).
- Mesh: many non-manifold edges where pins and leaves touch tangentially, plus a few hundred degenerate (zero-area) triangles.

### 91: link bracelet with rail frame
- One body, 197.6 long.
- **Links are hollow.** The oval tube section is 3.1 × 1.6 outer with a **0.25 mm wall** (hole 1.8 × 0.78).
  - **Vent holes ≈0.17 × 0.30 mm** at each link centre; they are visible as dots in the top view. That explains why the hollow link is part of the same shell.
  - Ray thickness p5–p10 = 0.25. The 0.48–0.51 mode is double-wall overlaps.
- Link pitch is **6.0 mm** (section centroids at −11.99, −5.99, 0.02, 6.03, 12.03). Link pairs interlock and touch, which accounts for the 150 non-manifold edges.
- Two straight **Ø2.0 mm round rails** run the full 183.6 mm at y = ±7.76 (section area 3.11 = π·1²).
  - Every 6.0 mm a **Ø1.4 mm rung** (area 1.59) joins each rail to the link junction.
  - This is either a design "ladder frame" or an **integrated casting runner + gates** cage. It is a classic way to feed hollow links, and the rung gate of 1.4 mm is about 0.7 × rail. Low confidence on intent: there is no photo. If it is a runner, the rails are about 1/3 of the metal (≈1,154 mm³).
- One end has a **box clasp with tongue**, plus small side eyes for a safety catch: crop 77–94.5 mm in X, about 17 × 17.5 × 4.7.

### TAKIM 6 (cuff) and TAKIM 6 R (ring): a matching set
- **Same set confirmed.** Both use the same flower-of-life lattice, the same central multi-petal flower, and the same gauges.
  - Ring thickness p25/p50 = 0.262/0.280; cuff 0.259/0.274.
  - Under 0.4 mm: 80% of the ring surface, 69% of the cuff.
  - "R" = ring of "TAKIM 6" (set 6).
- **Filigree lattice strips are ≈0.27–0.30 mm** in both cross-section dimensions (ring sections: 181/250 polygons in the 0.3 bin, area about 0.062–0.064 mm²).
- Rims and borders are 0.55–0.8 mm (cuff thickness p75–p90 = 0.56–0.61; ring section minors 0.6–0.8).
- **Cuff:**
  - Inner width **59.8**. Inner Z from about −23.3 to 27.4, so the opening is an ellipse of about 59.8 × 51.
  - **End gap 27.8 mm** at mid-width (ends at x = ±13.9).
  - Band width 39.6 at the top, tapering towards the ends (trapezoid seen from the side).
  - Radial band thickness is **0.34 mm** in lattice zones (r 29.93 → 30.27) and **1.1–1.35 mm** under the raised flower (top centre).
  - Not hollowed: it is open-work, so there is no back.
- **Ring:**
  - The shared tool returned `ring: null` because the open-work shank gives no closed hole in the mid-section. I wrote my own sampled max-inscribed-circle script (`ring_r3.py`).
  - Finger hole: **Ø18.84** across the full 4 mm shank width; Ø20.12 using only the ±0.5 mm mid-slab. The inner surface is **domed (comfort-fit), about 0.6 mm per side** between edge and centre.
  - Bottom shank: **1.25 thick × 3.98 wide**. It flares to 1.38 × 4.6 at 60° and 1.46 × 5.7 at 90° from the bottom, then into the head.
  - The head rises 2.1 mm above the top of the finger hole (z 10.9 → 13.0).
  - Watertight and manifold.

## 3. CONVENTIONS (engine rules)

| # | rule | value / range | evidence | confidence |
|---|---|---|---|---|
| C1 | Units: files arrive in mm and need no scaling | 1 unit = 1 mm | all 6 | high |
| C2 | Filigree / open-work lattice gauge (decorative infill, castable in resin) | **0.27–0.30 mm** wire or strip; never below 0.25 | KOCANLı 0.30 round; TAKIM 6 / 6 R 0.27–0.30 | high |
| C3 | Hierarchy of wire gauges in one piece | infill 0.30 → outline and veins 0.6–0.65 → structural frame or rim 1.2–1.7 → rails 2.0 | KOCANLı (0.30/0.65/1.70); 50/51 (0.4/0.6/1.2–1.45); 91 (0.25 wall/1.4/2.0) | high |
| C4 | Pavé seat plate thickness | **0.40 mm** constant | 50, 51 (all 11 bodies) | high |
| C5 | Pavé prongs and beads | cylinders **Ø0.60** with domed tip, **0.6–0.7 mm** above the plate (up to 1.1 on tilted tiers), doublet spacing 0.69 mm centre to centre (≈0.1 mm gap) | 50, 51 | high |
| C6 | Pavé melee and prong layout | prong centres on a circle of R ≈ **0.75 mm** around each stone (≈1.2 mm stones); 3–4 shared prongs per stone; prong overlaps the girdle by ≈0.15 mm | 50, 51 Delaunay | medium |
| C7 | Stones in delivered STL | **omitted** (no gem bodies). No seat or light holes in pavé plates | 50, 51 (and none of the 6 files has stones) | high for "omitted"; medium for "no holes" |
| C8 | Ring shank (filigree ring, ≈US 9) | bottom **1.25 thick × 4.0 wide**, widening to ≈1.45 × 5.7 at the sides, then into the head | TAKIM 6 R | medium (n=1) |
| C9 | Ring inner comfort dome | edge Ø is about 1.3 mm smaller than mid Ø (≈0.6 mm per side). **Size by the inscribed Ø over the full shank width** | TAKIM 6 R (18.84 vs 20.12) | medium |
| C10 | Head height over finger | head top 2.1 mm above the hole top (low-profile filigree dome) | TAKIM 6 R | low |
| C11 | Cuff | inner ≈60 × 51 ellipse, end gap ≈28 mm, band wall 0.34 in lattice, 1.1–1.35 under motifs; band tapers from 39.6 mm at the top towards the ends | TAKIM 6 | medium |
| C12 | Hanging loop on drops | flat torus in the piece plane, ID ≈2.1, wire ≈0.65 (same as the outline gauge); jump ring not modelled | KOCANLı | medium |
| C13 | Multi-part necklaces: stations as separate bodies, mirrored pairs, laid flat in wearing order; chain and jump rings not modelled; connection eyes ≈0.7–1.0 mm | 50, 51 | medium |
| C14 | Hollow links (weight saving) | wall **0.25 mm**, vent hole ≈0.2–0.3 mm per link | 91 | medium |
| C15 | Link bracelet | link pitch 6.0, link tube 3.1 × 1.6, box clasp at one end; optional Ø2.0 rails with Ø1.4 gates every link (runner pattern) | 91 | low–medium |
| C16 | Matching sets reuse identical motif and gauges across pieces, so the engine can share a "set style" | same lattice 0.27–0.30, same flower | TAKIM 6 / 6 R; 50 / 51 | high |
| C17 | Metal budgets (18k) | drop 4.1 g; filigree ring 4.8 g; filigree cuff 17.9 g; 3-pair pavé necklace stations 13.5–13.8 g; heavy link bracelet 55 g (≈37 g without rails) | all | high (measured) |

Engine implications:
1. Lattice minimum 0.27–0.30 is the **designer's** minimum. Treat it as the floor and do not go thinner. For a print-and-cast pipeline, expect fill problems below 0.3. Thicken to 0.35 for 14k or silver if the caster complains.
2. For pavé, generate a 0.40 plate plus Ø0.60 × 0.65 domed pins on a 0.75 R pattern, with no stones.

## 4. Mesh-quality and castability issues the repair step must handle

1. **Non-manifold edges with zero open edges** (50: 147, 51: 198, 91: 150, TAKIM 6: 19). They come from tangent or touching wires: pins against leaves, interlocking links. The shared tool reports `metal_volume = 0` and `watertight = false` for these files, but the signed volume is valid. The repair should union them (manifold3d) or nudge them apart by ≥0.05 mm.
2. **Degenerate zero-area triangles** (50: 721, 51: 458, TAKIM 6: 75, TAKIM 6 R: 19, 91: 3). Remove them.
3. **Unmerged STL vertices**: raw vertex count is 3× faces everywhere. Merge on load.
4. **Huge triangle counts**: TAKIM 6 has 1.54 M faces. The shared tool's wall-thickness function hit MemoryError on every file over about 150k faces, because it casts unchunked rays. Chunk the rays (50 at a time; see `probe.py`) or decimate first.
5. **Thin walls are designer-intended**: 70–80% of the TAKIM surfaces are under 0.4 mm and 35% of KOCANLı is 0.30. A naive "thicken everything below 0.5" would destroy filigree. Thicken only structural parts (shank, rims), or apply a uniform floor of about 0.3.
6. **Hollow sealed-looking parts with micro vents** (91 links: 0.25 wall, ≈0.2–0.3 vents). Resin printing needs drain or vent holes ≥0.5 mm. Casting a 0.25 hollow shell is risky. Either fill solid or keep the shell at ≥0.4 with ≥0.8 vents.
7. **Open-work ring shanks** break mid-plane hole detection. The tool's `ring_analysis` returned null for TAKIM 6 R. Size rings by the max inscribed circle of a point slab over the full shank width.
8. **Multi-body layouts** (50, 51): each station must be cast as its own tree. The engine should not treat separate bodies as debris.
9. **Sprue or rails** may already be present (91 rails and gates, if they are runners). Detect long straight Ø≈2 rods tied to the piece at a regular pitch before adding new sprues.

Tool notes. I did not edit the shared tool. Its issues on this group:
- Ray MemoryError on large meshes.
- `ring: null` on the open-work shank.
- Volume of 0 for meshes with non-manifold edges but no open edges.
- My `run_all.py` crashed printing the Turkish ı on a cp1252 console. Set `PYTHONIOENCODING=utf-8`.

The machine was at about 0.3 GB free RAM during the run, so scripts set `OPENBLAS_NUM_THREADS=1` and run sequentially.
