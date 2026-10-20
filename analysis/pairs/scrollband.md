# scrollband

STL: `C:/Users/Opera/jewelrycad-training-data/originals/drnGNf.stl`  
Photo: `C:/Users/Opera/jewelrycad-training-data/originals/Dn2A.png`  
Scripts/outputs: `analysis/pairs/scripts_figurative/` (`out/scrollband_*`)

## 1. Photo

- **viewpoint**: oblique high 3/4 render (Arion), band lying tilted, outer face and part of the inside visible
- **visible**:
  - wide straight band with a raised plain rim on each edge, separated from the centre field by a cut line
  - acanthus scrolls and a fleur-de-lis in raised relief (white metal) in the centre field
  - a blue round stone in a 4-prong seat; prongs of a second seat at the top right
  - small blue dots on the inner surface (the culets of the stones seen through the seat holes)
- **occluded**:
  - the third seat and a third of the ornament
  - the exact inner profile
- **ambiguous**:
  - whether the scroll panels repeat or are all different
  - whether the blue dots are inner stones (they are not: they are the through-holes under the 3 seats)
  - two-tone is render only

## 2. Scale anchoring

- **primary_anchor**: ID 18.94 = US 9.0 (full-width inscribed; the earlier 18.38 differs). The band is a constant 9.0 wide = 0.475 x ID.
- **secondary_anchor**: the stone: Ø about 2.0 (4 prongs on a 1.6 x 1.9 rectangle). In the photo the stone is about 1/4.5 of the band width.
- **proportions_in_stl**:
  - **band_width_over_ID**: 0.475
  - **rim_width_over_band_width**: 0.15
  - **field_width_over_band_width**: 0.6
  - **relief_height_over_wall**: 0.5
  - **stone_dia_over_band_width**: 0.22
  - **seat_count**: 3
  - **seat_pitch_deg**: 120
- **how_designer_gets_mm**: Choose the ID; band width = photo band width / photo hole diameter x ID (here about 0.47). Then split the band width 15/10/50/10/15 % into rim/step/field/step/rim, and size the stone at about 0.22 x band width.

## 3. Visible features

| photo | STL construction | dims (mm) | count |
|---|---|---|---|
| edge rims | swept profile, constant all round; rim top 1.31-1.42 above the finger at |w| 3.1-4.4, outer edge rounded down to 0.65 at |w| 4.5 | rim_width 1.35; rim_height 1.4 | 2 |
| cut line between rim and field | step/groove at |w| 2.75-3.0, top at 0.91 (the thinnest wall, 0.74) | groove_width 0.3 | 2 |
| centre field | slightly crowned field, 0.91 at the edges to 1.04 at the centre | field_width 5.5; field_height 1.0 | 1 |
| scroll / fleur-de-lis relief | unioned relief with rounded tops, 0.4-0.65 proud of the field (tops at 1.4-1.68 above the finger). 2D ornament curves turned into rounded relief, not free sculpt; each panel mirror-symmetric about its centre | relief_height 0.4-0.65; panel_length_arc 19.85 | 3 panels (fleur and rosette variants) |
| 4-prong stone seat | prongs at (±0.81 along the arc, ±0.93 across) from the seat centre, tops 1.73 above the finger (about 0.3 above the rims); through-hole Ø about 0.8 under the stone to the inside | stone_dia_inferred 2.0; prong_rect 1.6 x 1.9; hole_dia 0.8 | 3 seats at 120 deg (arc pitch 19.85 = C/3) |

## 4. Hidden construction

- **comfort_inside**: The inner surface is domed: 0 at the centre line and 0.5 at the edges, a crown radius of about 20 mm. This contradicts CONVENTIONS 'flat inside is the norm' for wide bands.
- **wall**:
  - **ray_p50**: 0.97
  - **field_wall**: 1.0
  - **min_wall_at_groove**: 0.74
  - **rim_wall**: 1.05
- **seat_holes**: 1 through-hole per seat, about 0.4 x stone Ø
- **solid**: single watertight shell, 556.1 mm3, 8.6 g in 18k; no hollowing (the wall is already about 1.0)
- **rule**: Wide (>= 0.45 x ID) ornamental band: about 1.0 wall + 0.5 comfort dome; reliefs add 0.4-0.65 on top, no back hollowing.

## 5. Photo vs STL

- no stones in the STL
- two-tone render; the STL is one body
- the photo suggests inner stones (blue dots) but these are the seat holes
- only 1.5 of the 3 seats are visible in the photo, so the count needs the 120 deg symmetry assumption

## 6. Recipe

- **engineered**:
  - 1. Size circle ID 18.94.
  - 2. Sweep the band profile around the circle: width 9.0; rims 1.35 wide x 1.4; groove step 0.3; field 5.5 wide x 1.0, slightly crowned; comfort inside dome 0.5.
  - 3. Polar array of 3 seat positions at 120 deg: 4 prongs on a 1.6 x 1.9 rectangle, 1.73 high, Ø0.8 through-hole.
- **sculpted_or_drawn**:
  - 4. Draw one ornament panel (scrolls / fleur) as 2D curves in the 19.85 x 5.5 field between seats, mirror it about the panel centre, and raise it 0.4-0.65 with rounded tops (emboss / 'relief from curves'). AI can supply the panel graphic from the photo; the rest is deterministic.
- **engineered_after**:
  - 5. Wrap the flat panel onto the field (flow along surface), union, and array or vary it ×3.

## 7. Generalisable rules

- Ornamental band: width 0.45-0.5 x ID, wall about 1.0, rims about 15 % of the width each.
- Applied relief on a band: 0.4-0.65 proud = about 0.5 x wall.
- Accent seats in a polar array (here 3 at 120 deg), prong tops about 0.3 above the highest band surface, through-hole about 0.4 x stone.
- Comfort-fit crown 0.5 on wide bands.

## 8. Confidence

- **profile numbers**: high
- **stone size**: medium (from prong geometry)
- **panel repetition**: medium (2 panel designs seen in the unwrap)
- **photo pairing**: high (0.85)
