# fivestone: photo → STL

STL `extracted/14k-gold-five-stone-bar-ring-.../Five-Stone Bar Ring - Ready for printable - 3D Model.stl (identical md5 copy also in the _unz folder)` · photo `originals/Five-Stone-Bar-Ring-Ready-for-printable-3D-Model-28.png` · spec: Rhino Tech Report: 5 x round 1.5 mm diamonds 0.06 ct; 14k white 2.97 g / 1.91 dwt; ID 17.35; shank 2.80 W x 1.70 T; bar 2.00; bar end 1.80 / 1.65

## 1. Photo
- Viewpoint: 3/4 top view from the front-left; white-gold render with stones
- Visible: a straight rectangular bar across the top with a raised rim, 5 round stones in a row, each held by small beads (2 between each pair of stones, 2 at each end), a plain rounded (D) shank, a slight neck where the shank meets the bar ends
- Occluded/ambiguous: what is under the stones (holes or solid?), whether the bar is straight or curved: the photo suggests straight, shank thickness

## 2. Scale anchoring
- Anchor: stone size is the strongest anchor (calibrated 1.5 mm rounds); then ID from size
- ID 17.33 mm (US 7.0)
- Proportions: stone_d_over_band_W 0.54; stone_pitch_over_stone_d 1.27; bar_length_over_ID 0.62; bar_length_over_stone_d 7.1; channel_opening_over_stone_d 1.07; bar_rail_height_over_ID 0.106; bead_d_over_stone_d 0.37
- Recovery: Count the stones (5) and read the band-to-stone ratio from the photo (~1.9 stones per band width). Pick the calibrated stone (1.5); band W = 2.8, pitch = 1.9, bar length = n*1.9 + ~1.2

## 3. Visible features
| photo | STL construction | mm | n |
|---|---|---|---|
| straight bar | a straight prism (a flat chord, not curved) 2.80 W across the top; rim rails ~0.55 wide; rail top 1.83 above the finger | length 10.7; W 2.8; rail_top 1.83 | 1 |
| 5 round stones | NOT modelled; 5 conical seats in a channel 1.6 wide, seat bottom at r 9.9 (1.23 above the finger) | stone_d 1.5; pitch 1.9; gap 0.4 | 5 |
| beads between the stones | domed pins in pairs across the channel at a = +-0.37 (0.75 apart), one pair per gap plus one pair at each end; ~0.3 above the rail | bead_d 0.55; pair_spacing 0.75; top_above_finger 2.1 | 12 |
| D shank | rounded-edge rectangle 2.80 W, constant width; T 1.70 at the bottom → 1.80 at 90 deg; flat inside (dome 0.07) | W 2.8; T_bottom 1.7; T_90 1.8 | 1 |
| neck at the bar ends | concave waist: T drops to 0.89 at about +-45 deg from the top, just outside the bar ends, then thickens into the bar | T_min 0.89 | 2 |

## 4. Hidden construction
- blind seats: 1.2 mm of solid metal under every stone, no light holes (rule: metal floor 1.2 under 1.5 mm melee in a bar; the exception to the 0.4-0.7 x stone through-hole rule)
- the bar is a flat chord whose top lies below the shank's outer circle; the shank outer surface dives to T 0.89 on each side before the bar (rule: bar-top rings: flat chord plus a waist on each side)
- single shell, watertight; 235.07 mm3 x 12.63 = 2.97 g, exactly the PDF's 14kW figure (rule: the designer's 14kW density is 12.6)

## 5. Photo vs STL
- the stones are omitted (they are in the PDF stone map)
- otherwise identical; the PDF dimensions match to ±0.02

## 6. Recipe
1. Bore Ø17.33; sweep a 2.80 x 1.70 rounded rectangle (T growing to 1.80 at the sides)
2. Bar: a straight box 10.7 x 2.80, top at r_in + 1.83, centred on the top; flatten/cut the shank top with it
3. Blend the shank into the bar ends with a concave waist (T 0.89)
4. Channel: pocket 1.6 wide between 0.55 rails
5. Seats: 5 conical cutters for 1.5 rounds at pitch 1.90, bottom at r_in + 1.23 (blind)
6. Beads: 12 domed pins Ø0.55 in pairs 0.75 apart at the stone gaps and ends, 0.3 proud of the rail
7. Union; report weight from volume x 12.6 (14kW)

## 7. Generalisable rules
- Bar/channel-row rings: stone pitch = stone + 0.4; bar length = n x pitch + ~1.2; channel = stone + 0.1
- Bead-set row: 2 beads per gap, Ø ≈ 0.37 x stone, ~0.3 proud
- Small melee in a solid bar can be blind-seated over 1.2 of metal
- Women's stone band: 2.8 W x 1.7 T, near-constant section

## 8. Confidence
- dimensions: H (PDF agrees)
- waist T 0.89: M (MIC centre is offset ~0.5 toward one end; the waist is on both sides)
- bead count: H (12 in the photo; 6 measured on the centre segment, symmetric)
