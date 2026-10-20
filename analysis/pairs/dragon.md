# dragon

STL: `C:/Users/Opera/jewelrycad-training-data/originals/dragon.stl`  
Photo: `C:/Users/Opera/jewelrycad-training-data/originals/1 (1).jpg`  
Scripts/outputs: `analysis/pairs/scripts_figurative/` (`out/dragon_*`)

## 1. Photo

- **viewpoint**: studio render of two copies of the same ring: one lying with the signet face up and away, one tipped towards the camera; low 3/4 angle with a reflective floor
- **visible**:
  - oval signet face with a three-headed-dragon sigil in relief
  - polished rim around the face (white metal in the render)
  - overlapping dragon-scale texture covering the whole outside
  - a bat-like wing with ribs on each shoulder (white metal)
  - the shank tapering to the bottom
- **occluded**:
  - inside of the band
  - bottom of the shank
  - how the scales meet the face rim
- **ambiguous**:
  - face reads as recessed (sigil in a well); the STL has a flat face with a 0.4-0.5 proud rim lip and a 0.4-0.5 sigil
  - two-tone is render only
  - the wing could be relief or a separate part; in the STL it is separate mirrored shells

## 2. Scale anchoring

- **primary_anchor**: ID 17.32 = US 7.0, the inscribed circle over the central 4 mm of width. Over the full width it reads 15.59, because the scale skin hangs 1.4 mm inside the finger cylinder at the face edges (|w| about 8); see hidden_construction.
- **secondary_anchor**: scale pitch: about 2-3 mm along the arc, so the number of scale rows from bottom to face (about 8-10 in the photo) gives the arc length. The face is about as wide as the ID.
- **proportions_in_stl**:
  - **face_oval_overall_mm**: about 16 x 17.5 (v x w); face over ID 0.92-1.0
  - **head_axial_width_over_ID**: 1.09
  - **head_top_above_ID_top_over_ID**: 0.25
  - **shank_bottom_width_over_ID**: 0.23
  - **shank_bottom_thickness_over_ID**: 0.14
  - **scale_pitch_over_ID**: 0.11-0.17
  - **sigil_relief_mm**: 0.45
  - **rim_lip_proud_mm**: 0.45
- **how_designer_gets_mm**: Set the ID, make the face oval about 1.0 x ID by about 0.92 x ID across, then cut the sigil 0.4-0.5 deep. Texture density is set by counting scales: about 2-3 mm per scale.

## 3. Visible features

| photo | STL construction | dims (mm) | count |
|---|---|---|---|
| oval signet face with sigil | flat face on the solid core; sigil as a 2D graphic extruded about 0.4-0.5 (step profile with vertical walls); rim lip about 0.8 wide, 0.4-0.5 proud | face_overall 16 x 17.5; flat_area 13.9 x 16; sigil_depth 0.45 | 1 |
| scale texture | a separate OPEN surface shell (602k faces) draped over the core: about 0.3 thick (ray p25 0.27 / p50 0.36), embedded 0.2 into the core and 0.37 proud at the bottom; not unioned | scale_pitch_arc 1.9-3.0; skin_proud 0.37 | several hundred scales |
| wing on each shoulder | a mirrored pair of closed shells (18.3 mm3 each, 4.0 x 7.3 x 18.8) plus 4 more mirrored pairs of thin rib/membrane shells (0.08-0.31 mm3), all separate and overlapping |  | 2 wings, 5 shell pairs |
| signet body/shank | watertight solid core 1379.8 mm3 (about 21.4 g in 18k), teardrop section, bore a true cylinder of Ø17.32 | bottom_width 4.0; bottom_thickness 2.44; head_radial_thickness 4.2-5.8 | 1 |

## 4. Hidden construction

- **solid_core**: No back hollow: the inner recess is 0 all round once the bore centre is correct. The earlier scoop reading was an artefact of using the wrong centre. The core is solid, 4.2-5.8 radial under the face and 2.2 at the bottom. 18k weight is about 22 g, and summed shells over-count because of the overlaps.
- **skin_overhang**: At the face edges (|w| about 8), the scale skin skirts reach r 7.24 from the finger axis while the bore radius is 8.66. They would press into the finger at the knuckle sides, so trim them or lift them to r >= ID/2.
- **shells**: skin (open) + core (closed) + 10 wing/rib shells in mirrored pairs + 254 debris shells < 0.8 mm
- **rule**: Large signet: the designer ships it solid. Production should add an open-back scoop (our policy: 1.0-1.2 roof wall, leave a 1.5 lip), which this file does not have.

## 5. Photo vs STL

- the photo shows two rings; the STL is one
- two-tone is a render effect
- the face looks sunk in a well; the STL face is flat with a low rim lip
- the skin is a separate overlapping surface; the photo shows it as integral
- the wings are separate shells

## 6. Recipe

- **engineered_first**:
  - 1. Size circle: ID 17.32 (US 7).
  - 2. Build the signet core as a loft: bottom section 4.0 x 2.2, flaring to an oval face about 16 x 17.5 at 4.4 above the ID top. Teardrop side profile.
- **sculpted**:
  - 3. Scale skin: an array of scale tiles 2-3 mm, wrapped over the core (procedural displacement or tiled sculpt, 0.3 thick).
  - 4. Wings: sculpt one wing (ribs and membrane) and mirror it to the other shoulder.
  - 5. Sigil: a 2D graphic, extruded 0.45 into the face (vector, not sculpt).
- **engineered_after**:
  - 6. Rim lip 0.8 wide x 0.45 around the face.
  - 7. (Missing in the file) union the skin and wings to the core; trim the skin from the finger zone; add a back scoop for weight.

## 7. Generalisable rules

- Signet face width about 1.0 x ID; head height about 0.25 x ID above the ID top.
- Signet bottom shank 0.23 x ID wide and 0.13-0.14 x ID thick.
- Graphic sigil relief 0.4-0.5 with vertical walls; rim lip 0.8 x 0.45.
- Scale-texture skin 0.3 thick, 0.35-0.4 proud, pitch about 0.11-0.17 x ID.
- Bilateral figurative ornaments (wings) are modelled once and mirrored.

## 8. Confidence

- **ID**: high after correction (the full-width inscribed circle is misleading here)
- **face dims**: medium (tilted face; height-map estimate)
- **scale pitch**: medium (FFT on one line)
- **solid core**: high
- **photo pairing**: high (0.9)
