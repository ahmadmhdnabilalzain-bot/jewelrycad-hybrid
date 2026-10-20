# ring021: photo → STL

STL `originals/Ring021.stl` · photo `originals/Ring021.png`

## 1. Photo
- Viewpoint: front 3/4 view from slightly above, head at the top; Arion render, gold, no stone
- Visible: flat rectangular band with square edges, the shoulders pull up into a high 'tulip' head, 12 ball-tipped claws: 4 singles + 4 pairs, inside: short straight posts and a small round ring at the base of the head
- Occluded/ambiguous: whether a stone is meant to be set (none in the render), how deep the posts go, whether the head is open underneath

## 2. Scale anchoring
- Anchor: finger ID from ring size; the band width is the second anchor (photo: band width ~= 0.17 x the visible bore)
- ID 19.81 mm (US 10.1)
- Proportions: shank_W_over_ID 0.171; shank_T_over_ID 0.106; head_diam_over_ID 0.432; head_height_over_ID 0.427; head_diam_over_shank_W 2.53; claw_tip_circle_over_head_diam 0.84; ball_d_over_shank_T 0.48
- Recovery: From the photo, the head is ~2.5 band widths across and as tall as it is wide. With the ID fixed, band W = 0.171 ID, head Ø = head height = 0.43 ID

## 3. Visible features
| photo | STL construction | mm | n |
|---|---|---|---|
| flat band | rectangular section with sharp edges, constant all the way round, flat inside (dome 0.00) | W 3.39; T 2.09 | 1 |
| pulled-up shoulders | the band leaves the bore circle at about +-30 deg from the top and runs as two straight tangents up to r 12.5-13 (2.7-3.2 above the finger), where it meets the claws; this leaves an open arch under the head | shoulder_T 1.83; join_height_above_finger 3.0 | 2 |
| ball-tipped claws | curved claw stalks ~1.0 thick flaring outward from the head base to r 17.8; ball tips Ø ~1.0; a knuckle/notch on the inner face at r ~16. 4 single claws on the axes plus 4 pairs on the diagonals (pair spacing ~0.75) | tip_circle_radius_from_head_axis 3.6; tip_height_above_finger 7.9; pair_tip_height 8.2; ball_d 1.0; stalk_thickness 1.0 | 12 |
| inner posts | 4 straight posts 1.1-1.2 wide at +-1.2 from the head axis, r 12.2 to 14.8 (2.4-4.9 above the finger) | post_W 1.15 | 4 |
| small ring at the base | round gallery ring, wire Ø1.1, centre-line Ø ~2.6, flat-bottomed at r 10.45 (0.55 above the finger) | wire_d 1.1; ring_cl_d 2.6; clearance_above_finger 0.55 | 1 |

## 4. Hidden construction
- the head is open from below: a 0.9 mm2 see-through hole on the head axis, and only the small gallery ring and claw roots touch the shoulders (rule: solitaire heads stay open underneath for light and cleaning)
- the gallery ring sits 0.55 above the finger line, inside the arch formed by the shoulders (rule: lowest head wire 0.5-1.1 above the finger)
- single shell, 539 mm3 (18k 8.4 g, a heavy US 10 ring); the head footprint is 8.56 x 8.56

## 5. Photo vs STL
- no stone in either. If a stone were set at the claw knuckles (bearing Ø ~5.2 at 6.1 above the finger), its pavilion would hit the inner posts (posts top 4.9 above the finger vs a culet near 3.7). The head is a decorative tulip/crown, or a stone model was never finished
- the photo hides the flat-bottomed gallery ring and the open arch under the head

## 6. Recipe
1. Bore Ø19.81; sweep a 3.39 x 2.09 rectangle around it
2. Cut the top 60 deg of the band; replace it with two straight tangent shoulders that rise to r ~12.8 under the head axis (cathedral/tulip pull-up)
3. Head axis radial at the top. Gallery: torus, wire Ø1.1, centre-line Ø2.6, bottom at r_in + 0.55
4. 4 straight posts 1.15 wide at radius 1.2 around the axis, up to r_in + 4.9
5. 12 claws: an S-curved sweep (Ø1.0) from the head base out to radius 3.6 at r_in + 7.9-8.2, ball tip Ø1.0; 4 single on the axes, 4 pairs on the 45-deg diagonals
6. Union all

## 7. Generalisable rules
- Cathedral/tulip shoulders: the band leaves the bore at +-30 deg from the top and goes straight up to ~3 mm above the finger
- High solitaire-style head: height ~= width ~= 0.43 x ID; claws ~1.0 thick with Ø1.0 balls
- Flat-band solitaire shank: 3.4 x 2.1, constant section, square edges, no comfort fit
- Gallery wire 0.55 above the finger, wire Ø ~1.1

## 8. Confidence
- dimensions: H
- claw count 12: H (12 peaks in the top map)
- stone intent: L
