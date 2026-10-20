# stark: photo → STL

STL `extracted/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_195.stl (cm, x10)` · photo `originals/Stark_Ring.jpg`

## 1. Photo
- Viewpoint: 3/4 view from the front-left and above; oxidised silver render, dark background
- Visible: octagonal (chamfered rectangle) signet plate, a crenellated border of small square blocks around the plate, a wolf-head relief over a sunburst of rays, a stepped double frame line under the plate edge, a shield cartouche reading 'WINTER FELL' on each shoulder, a broad, faceted shank tapering to the back
- Occluded/ambiguous: whether the head is hollow, the relief height, the inner profile

## 2. Scale anchoring
- Anchor: finger ID from ring size (the size is in the filename: 195 = 19.5 mm ID). A signet has no stone, so everything is a proportion of the ID
- ID 19.47 mm (US 9.65)
- Proportions: head_axial_W_over_ID 0.6; crenel_border_axial_over_ID 0.51; crenel_border_circumf_over_ID 0.6; bottom_W_over_ID 0.257; bottom_T_over_ID 0.081; cavity_depth_over_bottom_T 1.05; plate_top_above_finger_over_ID 0.15; crenel_size_over_ID 0.026
- Recovery: All features scale with the ID: the designer resizes by uniform scale k = ID/17.49 (proven over 5 sizes, see notes). Read the plate aspect (~1.17 circumf:axial) from the photo

## 3. Visible features
| photo | STL construction | mm | n |
|---|---|---|---|
| octagonal plate | flat plate whose field sits ~2.9 above the finger line; outer plate edge 11.75 across the finger axis; chamfered corners | plate_axial 11.75; crenel_ring 11.7 circumf x 10.0 axial; field_above_finger 2.9; corner_max_radial 4.56 | 1 |
| crenellated border | 26 separate 12-face boxes sitting on a raised border step (~0.3 above the field), touching the body (0.002 gap) but not unioned | block 0.51 x 0.25 x 0.52; top_above_finger 3.5 | 26 |
| wolf + sunburst relief | sculpted relief up to ~0.45 above the field; rays are low ridges | relief_h 0.45 | 1 |
| WINTER FELL cartouches | shield plates with raised lettering on both shoulders (modelled geometry) |  | 2 |
| broad tapering shank | flat inside; lofted from the bottom to the full head width by ~150 deg | W_bottom 5.01; T_bottom 1.58; W_90 9.23; W_150 11.74; T_90 1.7 | 1 |

## 4. Hidden construction
- hollow back open to the finger: cavity 8.6 wide (axial) at the bore, depth 1.65 (r 9.75 → 11.4); plate over it ~1.25 thick to the field (rule: cavity depth ≈ bottom T; side walls ~1.5)
- the bore has a flat chord under the head because of the cavity; the true ID is the max inscribed circle (19.47)
- the 5-size series is a pure uniform scale about the finger centre (k = 1.057-1.228); the head, relief and crenels all scale (rule: only acceptable for stoneless signets)
- 1 main shell 996.5 mm3 + 26 crenel boxes (0.07-0.08 mm3 each) + 1 zero-volume sliver; 18k ≈ 15.5 g, 925 Ag ≈ 10.4 g

## 5. Photo vs STL
- none visible: it is a stoneless signet
- the crenels are 0.25 thick (0.22 at size 175), which is at or below the castable floor
- the crenel boxes are not unioned (a repair step is needed)

## 6. Recipe
1. Bore Ø19.47 (or 17.49 then uniform scale k)
2. Loft the shank: 5.0 W x 1.58 T at the bottom, widening to 11.75 W by 150 deg; faceted shoulders
3. Head: an octagonal plate 11.7 x 10.0 (crenel ring) on an 11.75-wide base, field at r_in + 2.9; stepped frame lines under the edge
4. Border step +0.3; place 26 crenel boxes 0.51 x 0.25 x 0.52 around it
5. Relief: displacement/sculpt of the wolf and sunburst, ≤ 0.45 high
6. Shoulder cartouches: shield outline plus raised text
7. Hollow back: subtract a box 8.6 axial x ~10 circumf, depth 1.65 from the bore
8. Union (designer did not union the crenels: do it)

## 7. Generalisable rules
- Men's signet: bottom W ≈ 0.26 ID, T ≈ 0.08 ID; plate width ≈ 0.60 ID; field ≈ 0.15 ID above the finger
- Hollow back depth ≈ bottom T (1.55-1.65), plate 1.1-1.4
- Repeated border ornaments (crenels/beads): ≥ 0.4 thick for casting

## 8. Confidence
- dimensions: H for widths and depths; M for heights, because the head-direction estimate is ~11 deg off (crenel heights read 2.1-3.8 across the plate); the plate is planar, so the axial-cut heights are used
- crenel count: H (26 shells)
