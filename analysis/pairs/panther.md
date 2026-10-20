# panther

STL: `C:/Users/Opera/jewelrycad-training-data/originals/03.stl`  
Photo: `C:/Users/Opera/jewelrycad-training-data/originals/1.jpg`  
Scripts/outputs: `analysis/pairs/scripts_figurative/` (`out/panther_*`)

## 1. Photo

- **viewpoint**: 3/4 render from front-left and above, ring standing on its shank, head of the panther towards the camera
- **visible**:
  - crouched panther over the top of the ring, head down and forward
  - both front legs draped down one side of the shank, paws with toes spread
  - rear body and haunch on the far side
  - tapered plain shank widening towards the figure
  - row of 5 round stones across the shank below the paws, with small round prong tips protruding at both band edges
  - dark faceted gap under the haunch (right)
- **occluded**:
  - inside of the ring: the open back channel is invisible
  - tail and the far flank
  - the bottom of the shank
- **ambiguous**:
  - two-tone (white panther, rose shank) is a render material choice; the STL is one metal
  - whether the figure is solid or shelled
  - stone size (no ruler)
  - the dark gap under the haunch reads as shadow; in the STL it is where the back channel is deepest (5.1 mm)

## 2. Scale anchoring

- **primary_anchor**: finger hole: ID 18.97 (full-width inscribed circle; the earlier 19.71 was a mid-slice) = US 9.0. Every other size is a ratio of the ID.
- **secondary_anchor**: the 5 melee stones: catalogue size about 1.8 mm. 5 stones at 1.9 pitch fill the 9.3 mm shank width at that point, so counting stones across the band gives the band width in mm.
- **proportions_in_stl**:
  - **shank_bottom_width_over_ID**: 0.22
  - **shank_bottom_thickness_over_ID**: 0.09
  - **shank_width_under_figure_over_ID**: 0.48
  - **figure_max_axial_width_over_ID**: 0.69
  - **figure_top_above_ID_top_over_ID**: 0.4
  - **figure_arc_span_deg**: 155
  - **stone_dia_over_ID**: 0.095
  - **stone_row_length_over_shank_width_there**: 1.0
- **how_designer_gets_mm**: Set the ID from the ring size, measure figure width / hole diameter and figure height / hole diameter in the photo (foreshortened 3/4 view, so +-15%), then check that the stone row (n stones x (stone + 0.1)) fills the band width at its location.

## 3. Visible features

| photo | STL construction | dims (mm) | count |
|---|---|---|---|
| crouched panther figure | free-form sculpted mesh (separate open shell, 59.7k faces) welded onto the shank along a shared 370-edge seam. Over about 30 deg of arc (raw 22-52 deg) the shank shell is absent and the sculpt forms the band itself. | axial_width_max 13.15; height_above_finger 7.56; radial_thickness_at_head 7.5 | 1 |
| tapered plain shank | swept band, separate shell (33.3k faces); elliptical (comfort-like) section at the bottom | bottom_width 4.2; bottom_thickness 1.7; width_at_shoulders 9.1; thickness_at_shoulders 3.3; outer_r_bottom 11.2 | 1 |
| 5-stone row across the shank | no stones; 12 prong-tip beads modelled as separate closed shells (1.31-1.37 x 0.7 tall, 0.364 mm3 each), 6 rows x 2. Prong rows sit at w = +-1.0, +-2.9, +-4.6 (shared prongs between stones); the two beads of a row are 6 deg (1.25 mm) apart along the arc. | stone_pitch 1.85; stone_dia_inferred 1.8; prong_bead_dia 1.33 | 5 stones, 12 beads |
| paws with toes, face detail | sculpted detail inside the figure mesh, about 0.5-1 mm features |  | 2 front paws |

## 4. Hidden construction

- **open_back_channel**: The inside of the ring is an open U-channel under the whole figure and shoulders: about 205 deg of arc (arc length -15.5..+22 mm on the ID circle). It is 1.5-2.0 deep under the body and 5.1 deep under the haunch, and two rails of about 1.0-1.6 mm each rest on the finger. The figure above the channel is solid, roof 1.2-2.4 thick (5.6 at the head). The earlier E notes call this ring 'solid cast'; that is true only in the sense that it has no sealed voids.
- **wall_thickness**:
  - **ray_p10**: 0.73
  - **p50**: 1.18
  - **p90**: 2.39
- **shells**: 2 open main shells (sculpt + shank) with a shared seam, 12 closed prong beads, an inverted disc of Ø1.9 x 0.25 (stone-size placeholder), 2120 single-triangle debris
- **stone_seats**: the stone row sits over the open channel, so the stones are open underneath; no separate seat holes are needed
- **rule**: Figurative head on a band: keep 1.0-1.6 mm rails on the finger and scoop the back 1.5-2 mm deep under the figure; the shank bottom (about 110 deg) stays solid.

## 5. Photo vs STL

- no gemstones in the STL (only the prong beads)
- two-tone metal is a render effect
- the back channel is invisible in the photo
- debris triangles and a placeholder disc are present in the STL, not in the photo
- the photo makes the figure look like one cast piece; the STL keeps figure and shank as separate open shells (they must be stitched)

## 6. Recipe

- **engineered_first**:
  - 1. Size circle: ID 18.97 (US 9).
  - 2. Sweep a tapered shank: bottom 4.2 x 1.7 elliptical section, widening to 9.1 x 3.3 under the figure.
  - 3. Reserve the top 155 deg of arc for the figure.
- **sculpted**:
  - 4. Sculpt the panther free-form (AI image-to-3D in our engine): body over the top, head forward, front legs down one shoulder, haunch on the other. Fit its underside to the shank's outer surface; where the haunch meets the band (about 30 deg), the sculpt replaces the band.
- **engineered_after**:
  - 5. Boolean/stitch the sculpt to the shank (here left as 2 shells with a shared seam).
  - 6. Cut the open back channel from the inside: 1.5-2.0 deep, leave 1.0-1.6 rails.
  - 7. Place the stone row across the shank below the paws: 5 x Ø1.8 at 1.9 pitch, shared prongs (6 rows x 2 beads Ø1.33), stones open to the channel.
  - 8. Clean: remove debris and the placeholder disc.

## 7. Generalisable rules

- Figure arc span about 150-160 deg, figure width about 0.7 x ID, figure height about 0.4 x ID above the ID top.
- Shank bottom 0.22 x ID wide and 0.09 x ID thick, widening to about 0.5 x ID at the shoulders.
- Open back channel under a solid figure: depth 1.5-2.0, rails 1.0-1.6, about 200 deg of arc.
- Accent stone row: n stones with pitch = stone + 0.05-0.1; shared prong beads at stone/2 + 0.3 off the row line.

## 8. Confidence

- **ID**: high
- **channel**: high (sections + inner unwrap)
- **stone size**: medium (inferred from prong pitch and the Ø1.9 disc)
- **figure proportions**: high
- **photo pairing**: high (0.9)
