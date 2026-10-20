# mermaid

STL: `C:/Users/Opera/jewelrycad-training-data/extracted/goddess-of-the-sea/CreatorWorld/jcr-1009-goddess-of-the-sea-sterling-mermaid-ring/rar_out/STL....stl`  
Photo: `C:/Users/Opera/jewelrycad-training-data/originals/03c2b934-d270-4dbc-a571-7c00d794006f.png`  
Scripts/outputs: `analysis/pairs/scripts_figurative/` (`out/mermaid_*`)

## 1. Photo

- **viewpoint**: product photo (retouched), 3/4 side view, ring standing
- **visible**:
  - large round blue centre stone in 4 Y-forked claws
  - a mermaid figure: head and hair on one side of the stone, torso down the shank side, arm/fin looping around
  - pavé on the hair/arm ribbons
  - the tail as pavé fish scales (larger stones) down the shank
  - a plain bottom band
- **occluded**:
  - under the stone
  - the other side of the figure
  - the inner surface
- **ambiguous**:
  - the stone's exact size
  - the scale-stone sizes vary
  - whether the shank sides are solid (they are open-backed)

## 2. Scale anchoring

- **primary_anchor**: ID 16.56 = US 6.1 (full-width inscribed). It is set by the solid bottom sizing segment (D-section, flat inside); the sides are recessed. The earlier 20.4 was a mid-section fit through the recessed sides.
- **secondary_anchor**: the centre stone: claw tips on a 8.1 x 7.9 square (diagonal 11.4) → round stone of about 10 mm = 0.6 x ID. A standard calibrated size (10 mm round) is the strongest anchor in the photo: the stone looks about 0.6 x the hole diameter.
- **proportions_in_stl**:
  - **centre_stone_over_ID**: 0.6
  - **claw_tip_above_ID_top_over_ID**: 0.72
  - **head_axial_width_over_ID**: 0.71
  - **shank_bottom_width_over_ID**: 0.24
  - **shank_bottom_thickness_mm**: 1.6
  - **pave_stone_dia_mm**: 1.0-1.3 (ribbons), up to about 1.5-2 (tail scales)
- **how_designer_gets_mm**: Pick the centre stone from the catalogue (here about 10 mm round), scale the head to it (claw square = stone + claw Ø), then fit the figure and the shank between the stone and the size circle.

## 3. Visible features

| photo | STL construction | dims (mm) | count |
|---|---|---|---|
| centre stone + 4 Y-forked claws | 4 claws with forked tips; main tips at r 18.8-19.5 from the axis, square 8.1 x 7.9; secondary fork tips about 1.5 off; stone opening open beneath | stone_dia_inferred 10.0; claw_tip_dia about 1.0-1.4 | 4 |
| mermaid head/hair/torso | free-form sculpt next to the stone (highest non-claw mass at r about 18.3), torso running down one shoulder |  | 1 |
| pavé ribbons (hair/arm) | skin 0.9 (ray p50) with seats, through-holes Ø0.36/0.53/0.71 (p10/p50/p90) at nearest pitch 1.15, beads between |  | about 100+ stones in total (38 holes resolved from the radial view; side-facing seats not counted) |
| tail scales with stones | scale outlines as raised rims with one larger seat each, in about 3 rows across the shank (pitch about 1.7); holes about 1 mm |  | about 10-14 per side |
| plain bottom band | solid sizing segment, D-section 4.0 x 1.6, flat inside, over about 100 deg at the bottom |  | 1 |

## 4. Hidden construction

- **sizing_segment_plus_rails**: Only the bottom ~100 deg touches the finger fully. From there 2 edge rails (0.8-1.0 wide, recessed 0.2-0.5) run up each side to the head, and between them the shank is an open-backed scale lattice. The head gallery is an open U towards the finger, and the stone seat is open beneath.
- **wall**:
  - **pave_skin_p50**: 0.9
  - **ray_frac_lt_0.4**: 0.088
- **shells**: 2 shells, 1 open; no sealed voids
- **rule**: Figurative pavé ring: a solid sizing segment at the bottom (about 0.24 x ID wide), rails up the sides, open back under all pavé and under the centre stone.

## 5. Photo vs STL

- no stones in the STL (centre or pavé)
- the photo is a retouched product shot and may come from a different size/variant
- the inner side openings are not visible in the photo

## 6. Recipe

- **engineered_first**:
  - 1. Choose the centre stone (10 mm round) → head: 4 claws on an 11.4 diagonal, tips about 12 above the ID top, open seat.
  - 2. Size circle ID 16.56; bottom sizing segment 4.0 x 1.6 D-section over about 100 deg; edge rails up to the head.
- **sculpted**:
  - 3. Mermaid figure (head, hair, torso, arm loop) sculpted around the stone and down one shoulder (AI image-to-3D).
  - 4. Tail-scale pattern laid over the shank (drawn scale outlines → raised rims).
- **engineered_after**:
  - 5. Pavé fill on the sculpted ribbons and scales: stones 1.0-1.3 at pitch about stone + 0.1, holes about 0.45 x stone, beads 0.35-0.45, skin 0.9.
  - 6. Open the back between the rails and under the head (U-gallery).

## 7. Generalisable rules

- Centre-stone figurative ring: stone Ø ≈ 0.6 x ID; claw tips ≈ 0.7 x ID above the ID top.
- Sizing segment at the bottom ≈ 100 deg, D-section 0.24 x ID wide and 1.6 thick.
- Pavé on a figure: skin 0.9, hole 0.45-0.5 x stone, pitch ≈ stone + 0.1.
- Y-forked claws: main tip on the stone diagonal circle, fork about 1.5 off.

## 8. Confidence

- **ID**: high (sections + inner unwrap)
- **centre stone size**: medium (claw geometry)
- **pavé count**: low
- **construction**: high
- **photo pairing**: given
