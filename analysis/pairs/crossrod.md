# crossrod: crossed-rod (hyperboloid) pendant on a rolo chain

STL `extracted/3alola-earning1/3alola-earning1.stl` · photo `originals/present.png` · units cm in the file -> x10 to mm

## 1. Photo
- Viewpoint: 3/4 lifestyle photo on velvet; pendant hangs with the rod bundle horizontal
- Visible: about 15 straight round rods with flat cut ends crossing in an X / bow-tie; a small loop bail at the top centre; rolo chain
- Occluded / ambiguous: rods at the back; that the rods form a regular ruled surface; where the bail joins

## 2. Scale anchoring
- Anchors: rod diameter vs chain link; rod length / diameter ratio; bail ring
- STL proportions: rods 15; rod_len 33.9; rod_d 2.0; len_over_d 17; waist_r 4.65; tilt_deg 32.8; bundle 29.55 wide x 24.6 x 24.6; bail OD 4.04, ID 2.0, wire 1.0 on a 1.7 x 1.8 x 2.3 post
- Photo: rod dia about 22 px against about 330 px of visible rod length gives a ratio of about 15-17 (STL 17). The rolo chain links (about 2.5 mm) are about the rod diameter. Choose d = 2.0; rod length = 17 d; the waist radius follows from tangency (below).

## 3. Visible features
| photo | STL construction | key mm | n |
|---|---|---|---|
| 15 crossing rods | 15 identical closed cylinders (66k faces each) on the generators of a one-sheet hyperboloid about the Y axis: centres on a circle r 4.65 every 24 deg, each tilted 32.8 deg from the axis | d 2.0; len 33.9 | 15 |
| top bail | torus ring in the YZ (face) plane, OD 4.04 / ID 2.0 / wire 1.0, on a post sunk into the top rods at the waist, 1.1 off centre in Y | id 2.0 | 1 |

## 4. Hidden construction
- **tangent waist** (neighbour_gap 0.001-0.006; waist_r 4.65; d_over_2sin(pi/N) 4.81): Same-family generators never intersect; the waist radius is chosen so neighbours just touch, which fuses the bundle into one casting along 15 contact lines. r is about 0.97 x d / (2 sin(pi/N)).
- **solid rods, no hollowing** (volume_sum 1409.5; g_18k 21.9): Heavy; the engine should offer tube rods (wall >= 0.5, vented) if the weight is a concern.
- **bail added as a separate later shell** (added_vol 11.6): The 'without' file is identical except for the bail.

## 5. Photo vs STL
- chain absent
- model in cm
- rods not unioned (they only touch)

## 6. Recipe
- 1. Count rods (N = 15) and estimate L/d from the photo (17).
- 2. d = 2.0, L = 33.9.
- 3. Waist r = 0.97 d / (2 sin(pi/N)) = 4.65; tilt about 33 deg.
- 4. Place N cylinders: centre on the waist circle at angle 360k/N, axis = cos(t) Y + sin(t) tangent.
- 5. Bail: ring dia-1 wire, ID 2.0, in the face plane, on a 1.7 x 1.8 post fused into the top of the waist.
- FIXED: no length parameter (pendant); N, d and tilt are the style knobs.

## 7. Generalisable rules
- ruled-surface pendants: parametrise by N, d, L, tilt; waist from tangency
- bail ring in the pendant face plane so it faces forward
- pendant bail: wire 1.0, ID 2.0 (chains <= 1.5 mm)

## 8. Confidence
- geometry: H
- photo_rod_count: M (back rods hidden)

Conventions checked: units cm detection confirmed (max extent 2.96 -> x10); bail wire 1.0 / OD 4.0 / ID 2.0 on a 1.7x1.8 post confirmed

Metal: volume_mm3 1409.5; g_18k 21.85
