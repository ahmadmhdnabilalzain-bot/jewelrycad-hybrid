# Group B: rose-gold thin fashion-ring family (one designer)

Files analysed (only these): `originals/1 (154|158|168|173|180|188|190|193|230).stl` plus their `1-N-@R-viwe2/4.png` photos.
`1 (154) (1).stl` is a **byte-identical duplicate** of `1 (154).stl` (same size 3,739,384 B, MD5 ce75a066…). Drop it from training.

Scripts are in `scripts/`; raw outputs are `components.txt`, `shank.txt`, `volumes.txt`, `sections_N.png`, `cups_rz.png`, `montage_*.png`, and the tool's `1 (N).json/_views.png`.

**Tool caveats.** `tools/measure_stl.py` returned `ring: null` for all 9 files, so it gave no ring size or shank profile (the ring axis is **Y** in this family). Its `stone_like` count is wrong for this family: those shells are beads, prongs and seat cups, and **no file contains a stone**. Its volume and weight figures leave out the open shank shells. I replaced all of these with my own scripts:
- `shank.py`: circle fit to the inner surface, then thickness and width every 15°.
- `components.py`, `loops.py`, `cup_rz.py`, `sections.py`: settings.
- `volume_est.py`: manifold union of the closed shells, plus the hole-filled volume of the open shells.

## 1. Per-file table

All files are supplied in **mm** (no rescale). Ring axis = Y, finger-hole centre at (0,0), head at +Z. Angles are measured from the bottom (0°) to the head (180°). Thickness is radial (t) and width is along Y (w).

| file | tris | shells (debris<0.8) | stones | watertight | metal vol mm³ (est.) | 18k rose / 14k rose g | ID mm / US | bottom w × t | under head (150–165°) w × t | head top above finger | key head dims |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 154 | 74,786 | 1091 (1051 flat slivers) | 0 (omitted) | no | ~119 | 1.80 / 1.55 | 17.30 / 7.0 | band A 1.20–1.26 × 1.00; band B 1.6→3.0 × 1.00 | 1.59 t | 3.26 | 13 pavé seats + 3-prong centre on a 3-leaf motif |
| 158 | 39,506 | 16 (0) | 0 | **yes** (every shell closed) | 110 | 1.67 / 1.43 | 17.29 / 7.0 | 1.61 × 1.00 | 1.37–2.0 t, 4–5 w (ribbons merge) | 2.26 | pavé ribbon, 12 beads |
| 168 | 67,088 | 13 (10 = beads) | 0 | shells closed, 2 shanks overlap (30 mm³) | 120 | 1.81 / 1.56 | 17.30 / 7.0 | 1.60 × 1.01 | 1.69 w × 1.47 t | 2.39 | Ø4.07 × 0.95 halo plate |
| 173 | 42,098 | 171 (144) | 0 | no (3 open plate shells) | ~87 | 1.32 / 1.13 | 17.30 / 7.0 | 1.433 × 1.00 | 1.05–1.11 w × 1.03 t | 3.18 | Ø2 post + 7-stone round plate |
| 180 | 59,182 | 51 (12) | 0 | no (4 open shank shells) | ~137* | 2.08 / 1.78* | 17.30 / 7.0 | 1.28 × 1.01 | 2.4–2.9 w × 1.5–1.6 t | 3.46 | 7-cup flower |
| 188 | 54,018 | 158 (132) | 0 | no (2 open shank shells) | ~134* | 2.03 / 1.74* | 17.30 / 7.0 | 1.44 × 1.02 | 1.4 w × 1.48–1.68 t | 3.25 | 7-cup cluster + swirl |
| 190 | 22,144 | 284 (280 caps) | 0 | no (standard open half-shanks) | ~97 | 1.46 / 1.26 | 17.30 / 7.0 | 1.433 × 1.00 | 0.94 w × 1.00 t | 5.14 | Ø2 post + wire loops (no seats) |
| 193 | 61,372 | 312 (280 caps) | 0 | no (same) | ~108 | 1.64 / 1.40 | 17.30 / 7.0 | 1.433 × 1.00 | 0.88 w × 1.00 t | 4.76 | Ø2 post + honeycomb gallery, 7 cups |
| 230 | 40,130 | 288 (280 caps) | 0 | no (same) | ~80 | 1.22 / 1.04 | 17.30 / 7.0 | 1.433 × 1.00 | 0.94 w × 1.00 t | 2.11 | Ø2 post + 5 scroll petals (no seats) |

`*` The shanks of 180 and 188 are made of overlapping open shells, so these volumes may be up to about 10% high. Densities used: 18k rose 15.15 g/cm³, 14k rose 13.0, 18k yellow 15.5, 14k yellow 13.1. Yellow values are in `volumes.txt`. The standard half-shank pair adds 61.0 mm³ (2 × 30.5; 173 holds a closed copy).

## 2. Per-file construction notes

- **154 (split band + 3-leaf motif + pavé).**
  - Shank: band A is a closed full ring, 1.20 w × 1.00 t. Band B is a wider open band (up to 3.0 w) that joins it at the bottom.
  - Pavé on band A: 13 seat **through-holes Ø0.40** at **0.93–0.97 mm pitch** on the band centre line, giving stones of about 0.9 mm (the photo shows 11 visible).
  - Beads: **Ø0.43–0.45 vertical pins, about 0.84 tall, 28 in total** (14 per rail). They sit in two rails **±0.27–0.29 mm** either side of the stone line (rail spacing 0.57). There are two beads in each gap between stones, so each stone is held by 4 shared beads.
  - Beads are separate closed shells that only overlap the band (not unioned).
  - Centre stone: seat cup OD 1.79 with bore Ø1.25, 0.68 tall. Three prongs Ø0.645 × 2.63 at radius 1.08 suggest a stone of about 1.75–1.8 mm.
  - Leaves are about 1.9 thick.
  - Prongs and cup are open meshes. There are 1051 zero-area sliver shells.
- **158 (pavé ribbon crossover).** The only fully closed file.
  - Two half-shanks, each 1.61 w × 1.00 t, plus two ribbon head pieces.
  - 12 beads Ø0.50 × 0.86 (0.106–0.130 mm³).
  - Seat/clean-out holes **Ø0.44–0.65** under the pavé, for stones of about 0.9–1.0 mm.
- **168 (twisted crossover + halo plate).**
  - Two mirrored, identical shank shells (8,766 faces each) that cross over and overlap, with 30 mm³ of overlap.
  - Each shank is 1.6 w × 1.0 t at the bottom and thickens to **1.47 t** at the shoulders.
  - Halo plate: Ø4.065 × 0.95. Centre seat hole **Ø1.82**, for a stone of about 2.0 mm.
  - Halo: 10 seat holes **Ø0.432** on a circle of r = 1.50 (36° pitch, 0.93 mm chord), for stones of about 0.9 mm.
  - Beads: 10 at **Ø0.47 × 0.65**, at r = 1.87 between the halo stones. They are 0.45–0.67 mm, so the tool counted them as debris.
- **173 (standard shank + post + round cluster plate).**
  - Plate: rim OD 4.55, inner 3.55.
  - 7 seat holes **Ø0.56–0.575** at about 1.07 mm centre-to-centre, for stones of about 1.0 mm.
  - Prongs: 6 inner at **Ø0.53** and 6 outer at **Ø0.58**, each about 1.06 tall.
  - Also a small 0.86 × 1.79 × 0.8 closed lens part (the drop in the photo).
  - Its standard half-shank on the −X side is closed. The +X half is a 3.9-wide variant that carries the plate.
- **180 (7-stone flower).** The tool's 18 "stones" are actually cups and gallery pieces.
  - Cups: 6 seat cups OD **1.485** (stone 1.5) and a centre cup OD **1.60**. Each has a through-**bore Ø0.62** and a seat cone that opens to **Ø1.10 at the rim over 0.19 mm**. Cone half-angle is about 50° from the axis, matching a pavilion of about 40°. Cup heights are 1.22.
  - Prongs: 12 at **Ø0.585 × 2.08**. Six inner prongs are shared between neighbouring stones (r 0.88 from the centre) and six are outer (r 2.34).
  - Prong centres sit 0.83–0.87 from the stone centre, so the inner face of each prong overlaps the girdle by about 0.19 mm (about ⅓ of the prong diameter).
  - Prongs rise 0.85 above the cup rim.
  - Joint: outer prongs and cups start at z = 9.44, so they sink **0.21 mm** into the shank (shank OD top is 9.65). Below them is an 8-piece gallery.
  - Shank: two overlapping skins, an inner liner 0.33 t and an outer 0.78 t, overlapping by 0.1. It tapers from 1.0 t × 1.28 w at the bottom to 1.6 t × 2.9 w at the shoulder.
- **188 (7-stone cluster + swirl).**
  - Cups: 6 at OD **1.466** (bore **Ø0.606**, cone opening to Ø1.09) and a centre cup OD **1.68** (bore **Ø0.82**, cone to Ø1.30). Cup height 1.36 / 0.96.
  - Prongs: 6 at **Ø0.59–0.62 × 2.31**, rising 0.97 above the cup rims.
  - Cup bases sit at z = 9.59, i.e. 0.06 mm into the shank.
  - Shank: asymmetric, 1.02 t at the bottom and up to 1.68 t at the shoulders.
- **190 (standard shank + post + wire loops).**
  - The head is a single closed wire-loop solid, 8.3 × 6.8 × 6.2.
  - The photo shows small stones, but the STL has **no seats, no prongs and no holes**. The setting was left for later.
- **193 (standard shank + post + honeycomb marquise).**
  - Hex-cell gallery plate about 1.0 thick.
  - Cups: 7, OD **1.57–1.61**, bores **Ø0.49–0.52**.
  - Prongs: 18, **Ø0.55–0.57**, waisted (r 0.27 mid, 0.36 at the ends), 1.90–1.94 tall.
  - The post is shortened to 1.774.
- **230 (standard shank + post + 5 scroll petals).**
  - Petals are about 1.2–1.5 thick.
  - As with 190, the photo shows small stones but the STL has no seats or prongs.

## 3. CONVENTIONS (engine rules)

| # | Rule | Value | Evidence | Conf. |
|---|---|---|---|---|
| C1 | Sample size | All files built at **US 7: ID 17.30 mm (r 8.65)**, OD 19.30 | 9/9, circle-fit rms ≤ 0.011 | high |
| C2 | Shank radial thickness | **1.00 mm constant** on plain thin shanks. Shouldered variants run 1.00 at the bottom → 1.2–1.6 under the head | 9/9 bottom 1.00–1.02 | high |
| C3 | Standard shank width | **1.433 at the bottom, tapering to 0.88–0.94 at 150–210°**, i.e. narrower under the head (reverse taper). Wider variants are 1.2–1.6 at the bottom | 173/190/193/230 share an identical half-shank mesh | high |
| C4 | Shank cross-section | **Flat inside and outside** (no comfort fit), with edge rounds of about **0.10 mm (inner) and 0.10–0.15 mm (outer)** | YZ sections of 190 and 154 | high |
| C5 | Shank build | Two mirrored half-shanks (x ≥ 0 and x ≤ 0), split at the bottom and top. The engine should generate one closed sweep instead | 6/9 | high |
| C6 | Head–shank joint (post type) | **Tube post OD 2.00 / bore Ø1.20**, height 2.15 (z 8.60–10.76). The bottom is flush with the finger-hole ID (±0.05), and the top sits **1.1 mm above shank OD** with a 0.15 chamfer. The bore is open at both ends (it doubles as a clean-out/light hole), and the shank bar (0.88 w) crosses it | 173/190/193/230 identical mesh | high |
| C7 | Head–shank joint (direct type) | Settings and prongs sink **0.06–0.21 mm** into the shank top, and the shank thickens to 1.5–1.6 t under them. Ribbon heads simply overlap the shank | 180/188/168/158 | med |
| C8 | Stones | **Never modelled.** The STL has metal only (seats and prongs, or nothing) | 9/9 | high |
| C9 | Seat cup (prong cluster) | Cup **OD = stone Ø** (1.47–1.68). Height 1.0–1.36. **Through-bore ≈ 0.40–0.50 × D** (Ø0.49–0.82). Seat cone from the bore to **≈0.74 × D at the rim**, about **0.19–0.20 mm deep**, about 50° from the axis | 180/188/193 r-z profiles | high |
| C10 | Prongs (cluster) | **Ø0.55–0.62 (≈0.38 × D)**. Centre placed at **≈0.57 × D from the stone centre**, overlapping the girdle by about 0.19. Rise **0.6–1.0 above the cup rim**. Adjacent stones **share** prongs. Bases embedded ≥0.2 | 180/188/193/173 | high |
| C11 | Prongs (single centre stone ~1.8) | 3 × Ø0.645 × 2.63 at r = 1.08 | 154 | med |
| C12 | Pavé (stones ~0.9–1.0) | Stone pitch **0.93–0.97**. Seat through-hole **Ø0.40–0.43 (≈0.45 × D)**, one per stone. Beads are **Ø0.43–0.50 vertical pins, 0.65–0.86 tall**, 2 per inter-stone gap at **±0.27–0.29 from the stone line**, i.e. 4 shared beads per stone. On a halo they sit on the outer circle, between stones. Pavé seats in band/plate 0.95–1.2 thick | 154/158/168 | high |
| C13 | Small-cluster plate (7 × ~1.0) | Seat holes Ø0.56–0.575 (≈0.55 × D), c-c 1.07. Prongs Ø0.53 inner / Ø0.58 outer, about 1.06 tall. Rimmed plate 4.55 OD | 173 | med |
| C14 | Minimum metal | Shank t ≥ 1.0. Shank w ≥ 0.84. Beads ≥ Ø0.43. Prongs ≥ Ø0.53. Plates/galleries ≥ 0.95 | all | high |
| C15 | Weight band | 80–137 mm³, i.e. **1.0–1.8 g in 14k rose (1.2–2.1 g in 18k)**. The shank pair alone is 61 mm³ ≈ 0.8 g 14k | all | med |
| C16 | Head envelope | Head top 2.1–5.1 mm above the finger (z 10.8–13.8). Head footprint ≤ 9.6 × 11.7 | all | high |
| C17 | Sprues | **None modelled**: no sprue stubs in any file | 9/9 | high |

Engine recipe for this family:
1. Build a closed flat-flat shank sweep: 1.0 t, 1.43 → 0.9 w, 0.1 edge rounds.
2. Join the head with an Ø2.0/1.2 tube post (or sink the settings 0.2 mm into the shank).
3. Generate cups, prongs and beads from stone Ø using C9, C10 and C12.
4. Never emit stones.
5. Boolean-union everything.

## 4. Mesh / castability issues the repair step must handle

1. **Unwelded seams and caps.** The standard half-shank is open, and its end caps are 280 loose 0.12 × 0.11 sliver shells at x = 0. 154 has 1051 zero-area slivers, 173 has 144 and 188 has 132. Weld at 1e-3, drop zero-area shells, and cap or merge the halves. Welding with `merge_vertices(3)` alone made 230 worse, so do it per component with hole-fill.
2. **Overlapping, non-unioned shells everywhere.** Beads cross the band, prongs cross cups, two shank shells cross (168: 30 mm³ overlap), and there is a two-skin shank (180). A manifold boolean union is required before export, and volume and weight must be computed after the union.
3. **Open prong and cup meshes** (154: 3 prongs and the centre cup are open). Hole-fill them before the union.
4. **Debris-sized real parts.** The beads in 168 (0.45–0.67 mm) look like debris, so the debris filter must not delete closed convex shells of 0.4–0.8 mm that touch metal.
5. **Missing stone seats** (190, 230). The photo shows stones but the CAD has none. The engine must add seats when the photo shows stones.
6. **Memory.** 168's dense halo plate (23k faces) made the tool's wall-thickness raycast run out of memory, so decimate first or sample the rays.
7. **Duplicate file** `1 (154) (1).stl`: deduplicate by hash.
