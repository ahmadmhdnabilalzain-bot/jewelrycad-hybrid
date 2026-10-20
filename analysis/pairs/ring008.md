# ring008: photo → STL

STL `originals/Ring008A1.stl` · photo `originals/Ring008A.png`

## 1. Photo
- Viewpoint: 3/4 top view from the front-left, head tilted toward the camera; Arion render, gold, no stones
- Visible: thin round-wire shank, the shank splits into two wires that form an eye/navette frame across the top, inside the eye: a diamond-oriented grid of short cylinders (about 6 x 6), touching each other, the band continues behind/under the eye
- Occluded/ambiguous: the photo cannot show whether the pins are tubes (with a bore) or solid rods: the dark circles are the gaps between 4 pins, not bores, how deep the pins go (they reach the finger), how the grid is tied to the frame

## 2. Scale anchoring
- Anchor: finger ID from ring size (no stone). The wire width then sets everything else
- ID 18.53 mm (US 8.5)
- Proportions: shank_W_over_ID 0.054; shank_T_over_ID 0.059; eye_width_axial_over_ID 0.476; eye_length_circumf_over_ID 0.54; pin_d_over_shank_W 0.7; pin_pitch_over_pin_d 1.31; head_height_over_ID 0.074
- Recovery: ID = 11.63 + 0.8128*US. The photo gives eye width ~= 9 x wire width and ~= 0.48 x ID; the pin grid fills the eye with 6 pins per side

## 3. Visible features
| photo | STL construction | mm | n |
|---|---|---|---|
| round wire shank | D-profile wire swept around the bore, flat inside | W 1.0; T 1.1 | 1 |
| eye/navette frame | the shank wire forks at +-31 deg from the top (s = +-5.0) into two arcs that bulge to +-4.4 on the finger axis and stay on the ring cylinder; frame wire ~0.9-1.0 seen from the top, 1.3 radial at the top | eye_axial 8.83; eye_circumf 10.0; wire_top_view 0.9; frame_top_above_finger 1.37 | 2 |
| grid of cylinders | radial cylinders standing on the bore, a 6x6 square lattice rotated 45 deg; neighbouring pins fused by ~0.2 necks | pin_d 0.7; lattice_pitch 0.92; pin_top_above_finger 1.0; rows_along_axis 1-2-3-4-5-6-5-4-3-2-1 | 36 |

## 4. Hidden construction
- the pins run from the finger surface outward (bottoms flush with the bore at r 9.26-9.3), so the grid is a perforated lattice the finger touches; it is not a plate with pins on top (rule: pin length = shank T (1.0-1.1))
- 2 tie bars on the finger-axis line (s = 0, a = +-3.3..3.9, ~0.35 wide) join the grid to the two frame wires (rule: a floating lattice needs >= 2 ties to the frame)
- see-through openings: 2 large eye windows of 9.3-9.8 mm2 between grid and frame, plus 21 small gaps (0.08-0.30 mm2) between the pins (rule: light passes through; there are no seats)
- single shell, watertight; volume 87.7 mm3 (18k 1.36 g)

## 5. Photo vs STL
- none of substance: no stones in either
- the pin-to-pin necks are only 0.2 mm thick (wall p1 0.198); the render makes them look like clean separate tubes

## 6. Recipe
1. Bore circle Ø18.53 (ring size). Sweep a 1.00 W x 1.10 T D-profile wire around it
2. At +-31 deg from the top, split the wire into two rails; loft each rail as a curve on the ring cylinder bulging to a = +-4.4 (navette/eye outline 10.0 x 8.83 projected)
3. Inside the eye, place a 45-deg-rotated square grid of radial cylinders Ø0.70, pitch 0.92, clipped to the eye outline (36 pins); extrude each from the bore radius out to r_in + 1.0
4. Add 2 tie bars along the finger axis from the grid tips to the frame
5. Boolean-union everything into one body; keep the bore surface continuous

## 7. Generalisable rules
- Open 'eye' heads on wire rings: fork the shank wire at about +-30 deg from the top; eye width on the finger axis is ~0.48 x ID
- Decorative pin/grid infill: radial cylinders from the bore out to the shank thickness, Ø ~0.7 x wire width, pitch ~1.3 x pin Ø, tied to the frame by >= 2 bars
- Wire rings of 1.0 x 1.1 weigh ~1.4 g in 18k at US 8.5

## 8. Confidence
- dimensions: H (direct measurement)
- pin count: H (36 discs found by distance-transform peaks)
- interpretation as decorative (not micro tube settings): M: no bores and no seats in the pins, so no stones were intended
- castability: L: 0.2 necks are below the 0.3 floor; the engine should thicken the necks to >= 0.3
