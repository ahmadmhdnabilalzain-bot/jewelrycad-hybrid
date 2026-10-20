# adcad323: photo → STL

STL `extracted/emerald-cut-diamond-eternity-band-ring.../ADCAD-323.stl` · photo `originals/Inked{E9B2991B-96D4-455E-BCDF-33B86738EA88}.png_LI.jpg` · spec: US 8; 6 emerald 3.60 x 2.60, 0.85 ctw; 14KY 4.80 g, 18KY 5.75 g; callouts 1.7 MM (bottom T) and 2 MM (bottom W). The side view shows rectangular windows under the stones

## 1. Photo
- Viewpoint: 3/4 top view, black background; yellow gold with 6 emerald-cut stones
- Visible: 6 emerald cuts in a row over the top third of the ring, long axis along the band, double prongs (one pair at each joint) between the stones and at the ends, the shank tapers: narrow at the back, as wide as the stones under the head, flat-topped shank, rounded edges
- Occluded/ambiguous: what is under the stones (the PDF side view shows windows), the true stone orientation (perspective), how prongs and seats are built

## 2. Scale anchoring
- Anchor: calibrated stones 3.60 x 2.60 (from the PDF/gem report); the stone width sets the head width
- ID 18.15 mm (US 8.0)
- Proportions: head_W_over_stone_W 1.36; stone_W_over_bottom_W 1.26; head_W_over_bottom_W 1.71; stone_pitch_over_stone_L 1.0; prong_tip_height_over_ID 0.22; head_arc_deg 104; bottom_W_over_ID 0.114
- Recovery: Stone count and shape from the photo; stone 3.6 x 2.6 (≈0.14 ct each). Head W = stone W + 2 x 0.47; pitch 17.4 deg puts 3.6 of arc at the girdle (r ≈ r_in + 2.8). Shank = ID-driven taper 2.07 → 3.55

## 3. Visible features
| photo | STL construction | mm | n |
|---|---|---|---|
| 6 emerald cuts | NOT modelled; 6 seat-unit shells, each spanning its 17.4-deg pitch, solid from the finger (r 9.08) to r 13.04, 3.55 wide, with a U cradle cut across (bottom r 10.8-11.3) and a window underneath | stone 3.60 L (along the band) x 2.60 W (across); unit_pitch_deg 17.4; arc_pitch_at_girdle 3.6; unit_W 3.55 | 6 |
| double prongs | 5 small U-shaped shared-prong shells at the unit joints (r 10.77-12.44, 2.75 across, 4.5 deg thick ≈ 0.85-1.07); the prong tips are the raised corners of the units at a = +-1.15-1.5, 3.97 above the finger at the centre (3.4 at the ends because of curvature); the open shank ends act as the outer prongs | tip_height 3.97; tip_spacing_across 2.3 | 5 shared + 2 end |
| tapering shank | open C-shank, flat inside, ends cut radially at ±52 deg from the top | W_bottom 2.07; T_bottom 1.76; W_90 2.56; T_90 2.0; W_135 3.25; T_120 2.33; W_head 3.55 | 1 |

## 4. Hidden construction
- a see-through window under each stone (measured 2.1-2.2 mm2 under the centre pair and 1.1-1.2 mm2 under the next; the end ones merge with the shank ends) (rule: an open gallery under emerald cuts; culet clearance ≈0.8-1.0 above the finger)
- 12 shells never booleaned: shank 201.8 + 6 units (15.85-18.37) + 5 prong shells (1.29 each); summed 308.4, union 293.8 mm3 (rule: union before weight)
- the PDF weight 4.80 g 14KY implies 373 mm3, 21% more than the STL union (rule: PDF weight is an upper bound)

## 5. Photo vs STL
- stones omitted
- the prongs are separate overlapping shells (invisible in renders)
- PDF weight ≠ STL weight (-21%)

## 6. Recipe
1. Bore Ø18.15; sweep the shank from 2.07 W x 1.76 T at the bottom, growing to 3.55 W x ~2.3 T, ending at ±52 deg
2. Lay out 6 stone stations at 17.4-deg pitch centred on the top (stones 3.6 along the band, 2.6 across)
3. For each station, a radial block 3.55 W from r_in to r_in + 3.96; cut a U cradle across (bottom r_in + 1.7..2.2) and a window below it
4. At each of the 5 joints, a U-shaped shared-prong bar ~0.9 thick whose two arms rise as the prong pair
5. Union all 12 bodies

## 7. Generalisable rules
- Shared-prong row of fancy shapes: one seat block per stone at angular pitch = (stone length + 0.0-0.1)/r_girdle; one U prong bar per joint; shank ends = end prongs
- Head width = stone width + ~0.95 (0.47 per side)
- Prong tips ~3.8-4.0 above the finger for a 2.6 x 3.6 emerald
- Taper the shank 1.7x in width from the bottom to the head

## 8. Confidence
- stone orientation along the band: H (unit pitch 17.4 deg = 3.6 mm at the girdle radius; matches the PDF top view)
- dimensions: H
- role of each shell: M
