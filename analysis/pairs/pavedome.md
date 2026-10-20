# pavedome

STL: `C:/Users/Opera/jewelrycad-training-data/originals/a1.stl`  
Photo: `C:/Users/Opera/jewelrycad-training-data/originals/لقطة-الشاشة-2023-11-17-191205.jpg`  
Scripts/outputs: `analysis/pairs/scripts_figurative/` (`out/pavedome_*`)

## 1. Photo

- **viewpoint**: screenshot with 3 renders: front (along the finger axis), and two side/top 3/4 views
- **visible**:
  - a dome of separate curved pavé segments ('tiles') with dark slits between them
  - pavé of small round stones on each tile in 1-2 columns
  - plain polished shank
  - the side views show the band waving (an S-curve) rather than lying flat
- **occluded**:
  - the underside of the tiles: in the STL they are hollow boxes on a liner
  - the exact stone count
- **ambiguous**:
  - whether the slits go through (they go down to the liner, not through the ring)
  - the stone size

## 2. Scale anchoring

- **primary_anchor**: ID 16.56 = US 6.1 (full-width inscribed; earlier 16.73). The bore is about 0.5 out of round.
- **secondary_anchor**: melee size: seat pitch 0.85 (nearest neighbour), so stones are about 0.8-1.0 mm. The photo shows 4-5 stones along a tile, so the tile length is about 4.5-5.
- **proportions_in_stl**:
  - **dome_top_above_ID_top_over_ID**: 0.38
  - **tile_length_axial_over_ID**: 0.31
  - **shank_bottom_width_over_ID**: 0.19
  - **tiles_count**: 12
  - **tiles_arc_deg**: 207
  - **tile_width_arc_mm**: 1.6-3.7 (1 or 2 stone columns)
  - **slit_mm**: 0.4-0.6
  - **wave_amplitude_axial_mm**: ±1.3-1.5, one period per turn
- **how_designer_gets_mm**: ID from size; the dome height in the front view vs the hole (about 0.38 x ID); then count stones: tile length = n_rows x 0.9, tile width = n_cols x 0.9 + 2 x bead rim. The tile count is read directly from the photo (12).

## 3. Visible features

| photo | STL construction | dims (mm) | count |
|---|---|---|---|
| pavé tiles | 12 inverted-U boxes (skin 0.5-0.6) standing on a 0.6 liner band; top surface arched (height 2.2 at the end tiles to 6.3 at the centre above the finger); arrayed along the arc and each re-sized | top_height_range 2.2-6.3; tile_axial_length 4.5-5.4; skin 0.6 | 12 |
| dark slits | gaps between tiles down to the liner, 0.4-0.6 wide; they also vent the tile cavities |  | 11 |
| pavé stones | no stones; a seat + through-hole per stone (hole Ø p10/p50/p90 0.34/0.40/0.53 by the radial height-map census) and shared beads 0.35-0.45 (earlier E notes) | hole_dia_p50 0.4; pitch_p50 0.85; stone_dia_inferred 0.8-1.0 | about 55-60 visible holes (auto-detected 82 including edge false positives) |
| plain shank | solid band, bottom 3.2 wide x 1.7-1.9 thick, following the same S-wave |  | 1 |

## 4. Hidden construction

- **liner_plus_boxes**: A continuous liner band 0.6 thick (r 8.4-9.0) runs under the tiles; each tile is a box with 0.5-0.6 walls, a cavity up to about 4 mm tall, open into the slits and the seat holes (no sealed voids). Genus 168, single watertight shell.
- **wall**:
  - **ray_p50**: 0.61
  - **p10**: 0.46
  - **frac_lt_0.4**: 0.063
- **weight**: 413.7 mm3 = 6.4 g in 18k
- **rule**: Tall pavé domes: hollow tiles (0.6 skin) on a 0.6 liner; the slits and seat holes are the vents. The plain shank stays solid.

## 5. Photo vs STL

- no stones
- the photo cannot show that the tiles are hollow
- the photo stone count is approximate; the STL has a seat per stone

## 6. Recipe

- **engineered**:
  - 1. Size circle ID 16.56.
  - 2. Sweep a band along an S-wave path (axial ±1.4, one period); profile 3.2 x 1.8 at the bottom.
  - 3. Over the top 207 deg, replace the band by a 0.6 liner.
  - 4. Array 12 tile boxes along the arc, widths alternating 1- and 2-stone columns (1.6-3.7), slits 0.5, top height following a dome law 2.2 → 6.3 → 2.2.
  - 5. Pavé fill each tile top: stones Ø0.9 at 0.95 pitch, seat cone + Ø0.4 hole, beads 0.4 shared.
  - 6. Shell the tiles to 0.6, keep them open to the slits.
- **sculpted**:
  - None. This piece is fully parametric: everything is arrays, sweeps and a height law. The photo supplies only the counts (12 tiles, columns per tile) and the silhouette law.

## 7. Generalisable rules

- Pavé dome height about 0.38 x ID above the ID top.
- Pavé on tiles: hole about 0.45 x stone, pitch about stone + 0.05, skin 0.6, liner 0.6.
- Segment widths are whole stone-column multiples plus a bead rim; slits 0.4-0.6.
- S-wave band amplitude about ±1.4 (= 0.09 x ID).

## 8. Confidence

- **tile count**: high
- **hole size/pitch**: medium (height-map method)
- **stone count**: low-medium
- **construction**: high (sections)
- **photo pairing**: very high (0.95)
