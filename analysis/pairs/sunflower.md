# sunflower

STL: `C:/Users/Opera/jewelrycad-training-data/originals/1.stl (2.38M tris; analysed decimated to 700k/900k)`  
Photo: `C:/Users/Opera/jewelrycad-training-data/originals/f1.jpg`  
Scripts/outputs: `analysis/pairs/scripts_figurative/` (`out/sunflower_*`)

## 1. Photo

- **viewpoint**: 3/4 render from front-right and above, ring standing
- **visible**:
  - large sunflower head: a granulated centre dome, a crown of pointed petals, an outer ring of looped rope-wire petals
  - side leaves/rosettes filled with granules, small 8-petal rosettes
  - wavy gallery band of loop wires (a row of oval loops) under the head
  - shank of parallel rope wires with beaded edges; the inside is a fine rectangular wire grid
- **occluded**:
  - the far side of the head
  - how the head is supported from below (an open cage)
- **ambiguous**:
  - wire gauges (all look similar)
  - whether there is a solid liner inside (there is none)

## 2. Scale anchoring

- **primary_anchor**: ID 18.93 = US 9.0 (full-width inscribed; the earlier 20.76 was wrong or used another method). The inner rails define it.
- **secondary_anchor**: granules of about Ø0.6 and wire of about 0.4: the granule count across the centre dome (about 8 across, Ø about 5) gives mm directly
- **proportions_in_stl**:
  - **head_footprint_mm**: 14.5 x 15.3
  - **head_width_over_ID**: 0.81
  - **head_top_above_ID_top_over_ID**: 0.41
  - **shank_bottom_width_over_ID**: 0.16
  - **shank_bottom_thickness_mm**: 1.06
  - **granule_dia_mm**: 0.6
  - **inner_petal_fold**: 12
  - **outer_petal_fold**: 24
- **how_designer_gets_mm**: ID from size; head ≈ 0.8 x ID square in plan; then everything else is a wire/granule gauge (0.25-0.6) laid out by count.

## 3. Visible features

| photo | STL construction | dims (mm) | count |
|---|---|---|---|
| granulated centre dome | dome of granules (spheres about Ø0.6 at 0.6 pitch) on a domed base, centre Ø about 5, top 7.7 above the ID top |  | about 40-60 granules (24 resolved in r<2.5) |
| petal crown | polar array, 12-fold at r 1.5-3.5 (probably 2 staggered layers), pointed petals of 0.4-0.6 wire |  | 12 (x2?) |
| outer looped petals | polar array, 24-fold at r 4-7, rope/beaded wire loops |  | 24 |
| side leaves with granules and rosettes | mirrored pair at arc ±7 from the head centre, granule-filled leaf outlines |  | 2 leaves + 2 rosettes (mirrored) |
| loop-wire gallery | a row of oval wire loops swept along a wavy rail under the head; bottom rails at w ±7.4, 0.6 x 0.5, sitting on the finger |  | about 20 loops per side |
| rope-wire shank with beaded edges and an inner grid | 2 edge rails (about 0.6-0.7 wide) on the finger plus a lattice of Ø about 0.25 wires lifted 0.5-1.0 off the finger; the band tapers from 3.05 wide at the bottom to 15.3 at the head | bottom_width 3.05; bottom_thickness 1.06 |  |

## 4. Hidden construction

- **open_cage**: No liner and no solid wall anywhere. The head is an open cage (nothing between the finger and the petals except the gallery). Only the two edge rails and the head gallery rails touch the finger. Lightness comes from lace, not a hollow shell.
- **wire_gauges**:
  - **ray_p10**: 0.19
  - **p50**: 0.38
  - **p90**: 0.62
  - **frac_lt_0.4**: 0.63
- **castability**: 63 % below 0.4 → needs a thicken pass to ≥ 0.4-0.45 or flagging; 19 debris shells; 2.38M triangles (decimate before anything)
- **rule**: Filigree statement ring: rails 0.6-0.7 on the finger, lattice 0.25-0.3 lifted 0.5-1.0, ornament wire 0.4-0.6, granules 0.6.

## 5. Photo vs STL

- the photo shows the inner grid as flat; in the STL it is lifted 0.5-1.0 off the finger
- fine wires look thicker in the render than their 0.2-0.4 mm
- no differences in ornament content were found

## 6. Recipe

- **engineered**:
  - 1. Size circle ID 18.93.
  - 2. Two edge rails 0.65 swept along a tapering outline (3.05 → 15.3 wide at the head).
  - 3. Inner lattice: a rectangular grid of Ø0.25 wires between the rails, lifted 0.5-1.0.
  - 4. Head base: a wavy gallery rail with an arrayed row of oval loops, bottom rails at ±7.4.
- **procedural_ornament**:
  - 5. Sunflower = polar arrays of one petal (12 inner, 24 outer) + a granule fill of the centre dome (Ø0.6 spheres) → a deterministic generator, not free sculpt.
  - 6. Side leaves: draw one leaf outline, fill it with granules, mirror it.
- **sculpted**:
  - Minimal: only the petal and leaf primitives are drawn; AI image-to-3D would do worse here than a wire/granule generator.

## 7. Generalisable rules

- Filigree: 3 gauges (rails 0.6-0.7, ornament 0.4-0.6, lattice 0.25-0.3) + granules about 0.6.
- Flower heads are polar arrays with 2:1 fold doubling (12 → 24).
- Head width about 0.8 x ID, head height about 0.4 x ID.
- Openwork rings keep finger contact on edge rails only; inner lattice lifted 0.5-1.0.

## 8. Confidence

- **ID**: high
- **fold counts**: medium (FFT)
- **granule size**: medium
- **gauges**: medium (decimated mesh)
- **photo pairing**: very high (0.95)
