# E — Earrings, figurative pieces, casting supports

Analyst E. Sources are in `C:/Users/Opera/jewelrycad-training-data/` (blind_holdout untouched).
Scripts in this folder: `supports.py` (separate-shell support census), `attach.py` (model thickness at support contacts),
`tri_diff.py` + `alola2/3.py` (exact and tolerance triangle diff), `hollow.py` (shells, finger hole, 7 sections, ray thickness).
Outputs: `measure/*.json|png` (shared tool), `hollow/*_hollow.json|_sections.png`, `t122_supports.json`, `alola_new.stl`.
Weights use 18k yellow = 15.5 g/cm3 and 925 silver = 10.36 g/cm3.

**Big corrections to the brief**
1. `3alola-earning1.stl` vs `-without.stl` is **not a sprue diff**. The only real change is an added jump ring/bail. The `.3mf` is an Elegoo Satellite print job with `HasSupport:false`. **Only file 122 contains real sprues.**
2. `originals/1.stl` (and the byte-identical copy in `extracted/rings-high-quality-…/1.stl`) is **not the panther**. It is the light-weight filigree sunflower ring that matches **f1.jpg**. The panther in **1.jpg** is **03.stl**.

## 1. Per-file table

| file | units as supplied | triangles | shells | watertight | metal vol mm3 | 18k g / 925 g | key dims (mm) |
|---|---|---|---|---|---|---|---|
| 122.stl (earring, 2 interlocked hoops) | mm | 67,752 | 2 | yes | 108.03 | 1.674 / 1.119 | big hoop OD 20.67 × 2.99 wide; small hoop 15.5 × 7.9 × 11.5; wall p50 0.49, p90 0.64 |
| 122 with casting supports, printing supports.stl | mm | 104,906 | 104 (2 model + 102 support) | every shell closed, but **not unioned** | model 107.79; supports 245.2 (sprue tree 125.8, raft and pins about 119) | n/a | 10.79 × 26.67 × 24.34 on plate; model raised 3.13 above the plate |
| 3alola-earning1-without.stl | **cm** (×10) | 990,264 | 15 | yes | 1397.9 | 21.67 / 14.48 | 24.65 × 29.55 × 24.63; 15 crossed rods Ø ≈ 2.0 |
| 3alola-earning1.stl | **cm** | 995,980 | 16 | yes | 1409.5 | 21.85 / 14.60 | same plus bail (wire Ø1.0, OD 4.04, ID 2.0) on a 1.7 × 1.8 × 2.3 post |
| 03.stl (panther ring) | mm | 106,920 | 2135 (2 open main shells + 2120 single-triangle debris + 12 bits about 1.3 mm + Ø1.9 inverted disc) | no | n/a (est. about 500–700) | n/a | 25.10 × 13.15 × 28.18; ID 19.71 (US ≈ 9.9); head 16.2 above axis; wall p50 1.18, p90 2.55 |
| 1.stl (filigree sunflower ring) | mm | 2,378,586 | 20 (1 open + 19 debris) | no | n/a | n/a | 22.82 × 15.46 × 27.77; ID 20.76 inscribed (US ≈ 11.2); wire p50 0.38, p90 0.60, 90% < 0.6 |
| dragon.stl (Targaryen signet) | mm | 1,099,629 | 296 (2 open, 254 debris < 0.8 mm) | no | 1432.7 (sum of closed shells; overlapping skins may double-count) | ≈ 22.2 / 14.8 | 22.73 × 18.82 × 23.59; ID 17.32 (US 7.0); core solid, 4–5 mm |
| drnGNf.stl (scroll band) | mm | 771,392 | 1 | yes | 556.13 | 8.62 / 5.76 | 21.97 × 9.00 × 22.01; ID 18.38 (US 8.3); wall p50 0.97, 0.75–1.4 |
| a1.stl (segmented pavé dome) | mm | 482,472 | 1 (genus 168) | yes | 413.74 | 6.41 / 4.29 | 7.38 × 25.20 × 25.32; ID 16.73 (US 6.3); wall p50 0.61 |
| goddess-of-the-sea STL....stl (mermaid) | mm | 447,628 | 2 (1 open) | no | n/a | n/a | 24.51 × 12.43 × 29.83; ID 20.4 inscribed (area-eq 23.9, irregular inner surface) (US ≈ 10.8); wall p50 0.90 |
| R46/01.stl (shank, render only) | mm | 47,648 | 1 | yes | 380.38 | 5.90 / 3.94 | 21.62 × 5.81 × 20.57, open-top band |
| R46/02.stl (pear head, render only) | mm | 205,922 | 1 | yes | 208.24 | 3.23 / 2.16 | 15.54 × 20.79 × 9.33 |

## 2. Per-file observations

**122 earring (key sprue study).** The STL holds two separate interlocked filigree hoops, genus 350 and 185. The ear-wire and the flower bead in the photo are **not** in the STL; they are findings added later. Mesh wire is thin: p10 0.26, p50 0.47–0.49, 99th percentile about 1.1. In the supported file:
- The hoops are re-oriented to stand upright, with the hoop axis horizontal.
- The model is **decimated**: 41,114 → 10,102 faces on the big hoop, volume −1.1%.
- Every support is a **separate, overlapping closed shell, not booleaned**.

**3alola.** Fifteen solid rods, Ø ≈ 2.0, crossed in a hyperboloid. The rods are separate overlapping shells, not unioned. The "with" version adds one closed genus-1 bail: a torus of Ø1.0 wire, OD 4.04, ID 2.0, on a rectangular post 1.70 × 1.80 × 2.29. The bail adds 11.6 mm3 and 40.7 mm2 and sits at the top of the piece. The other 288k "changed" triangles are float-rounding re-exports; at 5 µm tolerance there are 0 changes. The 3mf print settings are 0.05 mm layers, 8 bottom layers, 3 s exposure, resin density 1.15. The piece is solid and heavy at **21.9 g in 18k**; nobody hollowed the rods.

**03 panther (= photo 1.jpg).** The body (59.7k faces) and the shank (33.3k faces) are two open shells. They share an identical 370-edge seam, so they close only when stitched. The construction is **solid cast**, not hollowed:
- The ring band in section is 1.2–3.5 mm thick.
- The head, paws and tail are solid lumps up to 3.9 mm (largest inscribed circle in the section).
- No internal voids and no drain holes.

The 5-stone channel on the side carries 12 tiny convex prong-tip bits (1.31–1.37 mm) and one Ø1.9 inverted disc (a stone placeholder). There are also 2120 loose single triangles.

**1.stl sunflower filigree (= f1.jpg).** "Light weight" is achieved through **open wire filigree, not a hollow shell**:
- Every section is a lace of 0.3–0.6 mm wires; the largest inscribed circle in any section is ≤ 0.58.
- The inner shank is a grid of wires.
- 61.8% of samples are < 0.4 mm. That is **below the castable minimum**, so a repair or thicken pass is required.

**dragon (= 1 (1).jpg).** A solid signet core with no hollowing; shoulders and top reach 4–5 mm (inscribed). A separate **scale skin** of open, overlapping surfaces about 0.3 mm thick lies over the core and is not unioned. Ray thickness p5 0.07 and p10 0.15 come from those skin layers. The oval face is flat with a low-relief sigil. At about 22 g in 18k it would need back-hollowing for production, but the designer did not provide it.

**drnGNf (= Dn2A.png).** A clean single watertight band:
- 9.0 mm wide, solid wall 0.75 (rims) to 1.4.
- Relief scrolls are unioned onto the band.
- One small hole through the band passes from a stone seat to the inside (a seat light hole, visible in the views).
- No hollowing is needed at 8.6 g.

**a1 (= Arabic screenshot 2023-11-17).** A single watertight ring. Construction:
- A thin inner comfort band about 0.7 mm thick runs all the way round.
- Raised segments ("tiles") are **open-backed U-channels** with 0.6 mm walls; the axial section shows the open box.
- Pavé tiles have through seat holes of 0.29–0.85 mm2 area (Ø ≈ 0.6–1.0) in the floor, under each stone.
- Bead prongs about 0.35–0.45 are left between the seats.
- Slits separate the tiles.

Pavé is cut into thin tiles rather than set into solid metal. The model contains no stone meshes.

**mermaid ring.** The figurative surface has the same treatment as a1:
- Pavé seats are holes in a skin about 0.9 mm thick (p50), with bead prongs.
- The shank is an openwork scale lattice (13–22 islands per section, 5–8 small voids).
- The section through the head is a **U open toward the finger**: the setting gallery is open-backed.
- A 4-claw centre-stone basket (claws Y-forked).
- No enclosed voids anywhere.

The model has 2 shells, 1 of them open, and no stones.

**R46 01/02 (render only).** 02 is the pear-stone basket head: 4 claws, a V-tip prong, and a scroll-loop gallery of Ø ≈ 0.9 wire. 01 is the tapered shank, 5.81 wide, with a gap at the top where the head drops in. Together they make **08.png**.

## 3. Sprue and support rules (from file 122; the only real sample)

**Casting sprue tree** (printed in resin with the piece; it becomes metal feeders):
- **Button/hub**: one cylinder on the plate, Ø3.05 at the base tapering to Ø2.18 at the top, 2.79 tall, 14.2 mm3. It sits off-axis of the piece.
- **Feeders**: 8 per earring pair-part. That is 6 on the big hoop and 2 on the small hoop, with ≥ 2 per separate shell, plus one short 3.9 mm feeder.
- **Feeder shape**: all leave the hub at z = 1.58 and fan upward.
  - Tilt from vertical 10–44°, median about 25°.
  - Length 10.5–22.1 mm.
  - Bulged profile: Ø1.5–2.0 at the hub, Ø2.3–3.7 mid-length (reservoir), Ø1.24–2.41 at the contact (median 1.4–1.9).
  - Feeder volume 6.7–22.7 mm3. Total tree 125.8 mm3 = **1.17 × piece volume** (piece 107.8).
- **Attachment points**:
  - On the **inner (concealed) surface of the hoops**, all on one face side (x ≈ +1.1).
  - They land at the **upper half of the hoop as printed**: 15–23 mm up, i.e. the points that would otherwise be last to fill.
  - The landing is at slightly thicker spots: local wire 0.47–0.54 against a model p50 of 0.47, i.e. **70th percentile thickness**.
  - Contact Ø (1.2–2.4) is **3–4× the local wire thickness**. The feeder bridges several filigree wires and the frame band instead of a single wire.
  - Spacing is about 4–7 mm around the hoop, so every point of the 0.5 mm lace is ≤ about 6 mm of flow from a feeder.

**Printing supports** (resin, removed before investment):
- **Raft**: a 0.5 mm thick plate, 9.83 × 26.31 (64.5 mm3), plus 4 small 0.5 mm pads (1.3–3.2 × 2.1–4.2).
- **Lift**: the model is raised **3.13 mm** above the plate.
- **Straight pins**: 71 total — 45 × Ø0.8, 12 × Ø0.7, 14 × Ø0.6. Length 3.3–18.2 (median 8.2), vertical.
  - The tip cone tapers over the last about 20% of length.
  - Tip Ø 0.32–0.33 on Ø0.6 pins and 0.40–0.57 (mostly 0.46–0.49) on Ø0.7/0.8 pins.
- **Trunk + branch trees**: 4 trunks with a foot of Ø1.77–1.97 and a body of Ø1.04–0.83, 6.8–12.2 tall, ending 0.4–1.2 below the model.
  - 13 branches leave the trunk tops, tilted 10–44°, 3.4–13.0 long.
  - Branches taper from Ø1.02 to a **tip of Ø0.40–0.42**.
  - Branches go to the opposite hoop face (x ≈ −1.17) from the sprues.
- **Contact density**: 84 contacts on 108 mm3 / about 2 × 21 mm hoops. Pin-contact nearest-neighbour spacing is p10 0.86, **p50 1.31**, p90 1.67 mm. The contacts sit on the lowest down-facing wires and edges; locally 0.28–0.54 thick.

## 4. Hollowing rules (observed)

| piece | wt 18k | strategy |
|---|---|---|
| 03 panther | n/a (solid) | solid cast; figure 1.2–3.9 thick; no cavities |
| dragon | ≈ 22 g | solid core 4–5 mm with a 0.3 mm skin; **not hollowed** (a production risk) |
| a1 | 6.4 g | **open-backed U-channels**, 0.6 walls over a 0.7 inner band |
| mermaid | n/a | open-backed head plus openwork lattice shank, skin about 0.9 |
| 1.stl sunflower | n/a | **openwork filigree** wires of 0.3–0.6 (lightweight by lace) |
| drnGNf band | 8.6 g | solid wall about 1.0 (no reduction needed) |
| 3alola rods | 21.9 g | solid rods Ø2 (no reduction) |

**None** of the 7 pieces uses a closed hollow shell with drain/escape holes. The pattern is:
- There are no inverted inner shells and no internal voids above 4 mm2 in any section.
- Designers reduce weight with **open backs and openwork**, never with sealed cavities.
- Large solid figurative pieces (panther, dragon) are left solid by the designer.

## 5. Photo ↔ STL pairing

| photo | STL | confidence | evidence |
|---|---|---|---|
| 1.jpg (panther) | **originals/03.stl** | high (0.9) | crouched cat over shank, paws down the side, 5-stone channel with side prongs (the 12 prong bits) |
| f1.jpg (sunflower filigree) | **originals/1.stl** (= rings-high-quality "light weight" 1.stl) | very high (0.95) | sunflower dome, loop-wire gallery, lattice shank; same in the 4-view render |
| لقطة-الشاشة-2023-11-17-191205.jpg | **originals/a1.stl** | very high (0.95) | segmented pavé tiles with slits on a dome band, plain inner band |
| 1 (1).jpg (dragon-scale signet) | **originals/dragon.stl** | high (0.9) | scale skin, oval signet face with sigil, wing on shoulder |
| Dn2A.png (scroll band, blue stone) | **originals/drnGNf.stl** | high (0.85) | 9 mm band with rims, acanthus scrolls, 4-prong stone seat; naming like Rg112A.png ↔ Rg112Nf.stl |
| 08.png (pear citrine, scroll gallery) | **extracted/R46/01.stl + 02.stl** | high (0.85) | pear basket with V-tip, 4 ball claws, scroll loops under the stone, wide tapered shank (01 has the gap for the head) |
| present.png (crossed-rod pendant) | **extracted/3alola-earning1/3alola-earning1.stl** | high (0.85) | crossed Ø2 rods in a bow-tie, bail at the top (the added piece) |
| 03c2b934….png (mermaid) | goddess-of-the-sea STL....stl | given | — |
| 122-3.jpg | 122.stl | given | two filigree hoops; ear-wire and flower bead not modelled |

## 6. Conventions (engine rules)

| rule | value | evidence | confidence |
|---|---|---|---|
| Sprue button (hub) | cylinder Ø3.0 tapering to 2.2, 2.8 tall | 122 | med (n = 1) |
| Feeders per separate shell | ≥ 2; about 1 per 4–7 mm of perimeter for lace hoops | 122: 6 on a 21 mm hoop, 2 on a 15 mm hoop | med |
| Feeder diameter | contact 1.2–2.4 (≈ 3–4 × local wire); mid-length bulge 2.3–3.7 | 122 | med |
| Feeder angle and length | 10–45° from the pull direction; 10–22 mm | 122 | med |
| Feeder landing | concealed/inner face, at the 70th-percentile-thick spots, farthest from the hub; never on display faces | 122 | med |
| Sprue tree volume | ≈ 1.0–1.2 × piece volume | 122 (1.17) | low-med |
| Print supports: pins | Ø0.6–0.8 body, tip Ø0.32–0.5, contact spacing ≈ 1.3 mm (0.9–1.7), raft 0.5 thick, lift 3.1 mm | 122 | med |
| Print supports: trees | trunk foot Ø1.8–2.0, body Ø0.85–1.05; branches Ø1.0 tapering to 0.41 | 122 | med |
| Supports as separate shells | the shipped STL keeps supports as separate overlapping closed shells; union only at slicing/print | 122 | high |
| Bail/jump ring for pendants and earrings | wire Ø1.0, ID 2.0, OD 4.0 on a 1.7 × 1.8 post, unioned at the top centre | 3alola | med |
| Min wire / wall | target ≥ 0.45 for lace (designers ship 0.26–0.3 minima, which needs a thicken pass); skin under pavé 0.6–0.9; band 0.75–1.4 | 122, 1, a1, mermaid, drnGNf | high |
| Pavé on figurative surfaces | thin skin (0.6–0.9) with a through seat hole Ø0.6–1.0 per stone and bead prongs Ø0.35–0.45; no stone meshes in the cast STL | a1, mermaid | high |
| Weight reduction | open back (U-channel) or openwork lattice; **no sealed hollow + drain hole** | 7 of 7 files | high |
| Large solid figures (> 15 g in 18k) | designers leave them solid; the engine should add an open-back scoop with a 1.0–1.2 wall (our policy, not observed) | panther, dragon | low (inferred) |
| Units | detect cm (extents < 5 → ×10); 1 of 12 files was in cm | 3alola | high |

## 7. Mesh quality and castability issues (for the repair step)

- **Overlapping, non-unioned shells**:
  - 3alola has 15 rods; dragon has scale skins over the core; 122 has 102 supports.
  - **Boolean-union them before volume/weight calculation and casting.** Summed shell volume overestimates weight; dragon's 22 g is an upper bound.
- **Open seams**: 03 has 2 shells with matching 370-edge borders, so stitching or merging vertices closes them. The mermaid and 1.stl each have 1 open shell.
- **Debris**: 03 has 2120 single loose triangles; dragon has 254 shells < 0.8 mm; 1.stl has 19. Remove shells < 0.3 mm3 / < 0.8 mm.
- **Inverted stone placeholder**: 03 has a Ø1.9 disc with negative volume. Remove it, or flip it and treat it as a stone.
- **Thin features**:
  - 1.stl: 61.8% of samples < 0.4 mm and p5 0.15.
  - 122: 44% < 0.4, p1 0.24.
  - Repair should thicken to ≥ 0.4–0.45 or flag the piece.
- **Over-dense meshes**: 1.stl has 2.38M triangles (119 MB), dragon 1.1M, 3alola 1.0M. The designer decimated 122 by 4× for the supported print. Decimate to ≤ about 300k with a 0.01 mm tolerance before support generation.
- **Missing findings**: earring 122 ships without the ear-wire or bead. The engine must add findings (hook, bail) separately.
- **Memory**: on this 16 GB machine, files > 50 MB failed in `measure_stl.py` (MemoryError). Use a memmap reader (`tri_diff.py`) for large-file diffs.
