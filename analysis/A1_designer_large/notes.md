# A1 — Designer STLs, no photos, large files

Files: `C:/Users/Opera/Downloads/Designer STL/` 011.stl, 20.stl, "5 (7).stl", EE1.stl, EE2.stl. No blind_holdout file was opened.

## Tools / method
- `tools/measure_stl.py` ran on all 5 (outputs `<stem>.json`, `<stem>_views.png`), but **mostly failed on these files**: every file is one or a few non-watertight shells (non-manifold edges), so it reported metal volume 0, found no ring hole (5 (7) has struts across the hole; 011's mid-plane cuts the head), and the wall-thickness rays raised MemoryError/RTreeError. Its decimated renders are unusable because fast_simplification breaks on non-manifold input (you get long spurious triangles).
- I wrote my own scripts in this folder (shared tool not edited):
  - `quality.py`: topology stats (boundary and non-manifold edges, degenerate faces, edge lengths, Euler genus) plus **splat renders** (`*_splat.png`, a z-buffer of face centroids that works at full resolution).
  - `sect.py`: planar sections in world coordinates plus raster thickness (2×EDT on the medial ridge).
  - `polys.py`: per-polygon centroid, area, equivalent diameter, min-rectangle width×length and hole diameters, with optional PNG.
  - `ring.py`: ring sizing with 360 radial rays that start 2.5 mm out from the centre, then re-centring. The median ignores struts.
  - `wires.py`: histogram of section-polygon short side, i.e. wire/strand diameters.
- Volumes: `trimesh.volume` on the merged mesh, cross-checked with `manifold3d` (it accepts 20 and 5 (7) as-is and gives identical volumes). Volumes are trustworthy to about 1%. Weights use 18k yellow at 15.5 g/cm³.
- Memory: the machine had less than 1 GB free while other analysts were running. Heavy steps were run one file at a time with retries.

## (1) Per-file table

| file | category (inferred) | units supplied | triangles | components / stones | watertight? | metal vol mm³ | 18k g | key dimensions |
|---|---|---|---|---|---|---|---|---|
| 011.stl | Filigree flower cocktail ring, 10 petals, lattice dome centre | mm (Materialise binary, colour header) | 2,276,534 | 1 shell / 0 stones | no (0 boundary edges, 20 non-manifold edges, 1,413 degenerate faces) | 891.1 | **13.81** | 41.4×42.0×33.9 mm; inner Ø ≈ 20.0 mm (US ≈ 10.3, EU ≈ 63); head 11.9 mm above finger; shank bottom 3.34 w × 1.40 t |
| 20.stl | Bracelet centre-piece: two pavé panther heads joined by an oval link, with end loops | mm | 966,830 | 3 shells (2 mirrored heads at 299.6 mm³ each, link 83.0 mm³) / 0 stones | no (753 non-manifold edges, 44,222 degenerate faces); link shell is watertight | 682.2 | **10.57** | 54.3×17.7×9.4 mm; head 24.2×13.5×9.4; link 12.8×17.7×2.29 |
| 5 (7).stl | Bombé/dome openwork lattice ring (flower lattice, tube settings) **with an internal strut "spider" inside the finger hole** | mm | 1,629,982 | 1 shell / 0 stones | no (15 non-manifold edges, 2,037 degenerate faces) | 457.2 (struts ≈ 90 est.) | **7.09** (≈ 5.7 without struts) | 25.7×17.0×27.7 mm; inner Ø 18.3–18.6 (US ≈ 8.4, EU ≈ 58); dome 7.4 mm above inner surface |
| EE1.stl | Hinged oval bangle, top half; braided/rope surface | mm | 1,650,130 | 1 shell / 0 | no (33 non-manifold edges, 3,134 degenerate faces) | 1048.5 (≈ 265 of it is the sprue runner, est.) | **16.25** (≈ 12.1 net) | 74.15×11.22×34.29 |
| EE2.stl | Same bangle, bottom half (carries the centre hinge knuckle) | mm | 1,636,788 | 1 / 0 | no (22 non-manifold edges, 3,164 degenerate faces) | 1004.9 (≈ 265 runner, est.) | **15.58** (≈ 11.5 net) | 74.14×11.22×33.97. Assembled bangle: outer 74.1 × ≈ 65 mm, **inner opening ≈ 60.3 × 50.8 mm oval** |

All files: binary STL with a Materialise `COLOR=…MATERIAL=…` header, already in mm (the size heuristic would not rescale them). Median edge length is 0.02–0.10 mm and the maximum is 3.5–10.7 mm (long slivers), so these are dense exports, probably from ZBrush/Rhino. **None of the files models stones.**

## (2) Per-file construction observations

### 011: filigree flower ring
- **Wire construction everywhere.** Section short-side histogram over 8 planes (n = 1,356 polygons): p10/p25/p50 = **0.245 / 0.247 / 0.249 mm**. The petals, dome and shank cage are built from **0.25 mm round wire**, deliberately constant. A second class at **0.40–0.60 mm** forms the petal-edge rails and shank rails (p90 ≈ 0.50).
- Petals are open filigree lattices, a single wire layer with no backing sheet. The centre is a lattice hemisphere: radius ≈ 3.5 mm, 0.25 mm wires, sitting at z 3–7.6.
- **Shank = open cage:** two side rails, each 0.60 × 0.88–1.09 mm, joined by 0.25 mm cross wires. At x = 5 mm the total metal section is only ≈ 1.4 mm².
- **Solid sizing segment at the bottom of the shank:** 3.34 mm wide × 1.40 mm thick, smooth. The splat shows it as a plain band about 6–7 mm long between the ribbed cage parts. This is the resizing zone.
- Inner Ø: median 20.0–20.1 mm on planes y = ±1.5. Min 18.8–19.3, because wire nodes protrude a little. There is no comfort dome; the inside is a cage.
- No sprues and no supports. Not hollow in the "shell" sense: it is all wire.

### 20: pavé panther bracelet centre
- **Heads are hollow shells:** wall p50 0.48–0.56 mm, p5 0.25–0.32 mm (sections x = −15, −13). The back (z ≈ −1.8) is mostly open, with a few 0.25–0.3 mm bars.
- **Pavé:** stones are omitted. Each seat has raised **bead prongs**: round heads Ø **0.54–0.67 mm** on short necks, tips **≈ 0.8 mm** above the shell surface (shell top z ≈ 6.05, bead tops 6.85). Prongs pair up around each seat with a prong centre spacing of ≈ **1.5 mm**. Seat cut-outs at the crown are round notches Ø ≈ **0.7–0.9 mm**. This implies stones of about 1.1–1.3 mm, with the seat hole ≈ 65–70 % of stone Ø (inference, medium confidence).
- **Through-holes under the stones:** Euler genus ≈ 3,330 per head (manifold3d reports 5,150 for the whole file). Sections show the shell broken under each seat. Every seat is drilled through, for light and for wax/metal flow.
- **Link:** hollow, sealed-profile oval, cross-section ≈ 2.3 × 2.3 mm with an arched top, **wall 0.31–0.40 mm** (p50 0.36). The shell is watertight with genus 18, so the internal void is vented through decorative holes.
- End loops (bracelet attachment) are part of each head shell. The two heads are exact mirror copies (299.58 vs 299.59 mm³).

### 5 (7): bombé lattice ring
- **Internal strut spider in the finger hole:** a hub at the ring centre (z ≈ 0.6) with:
  - a vertical rod **Ø 1.20 mm** down to the shank bottom;
  - horizontal rods **Ø 1.00–1.04 mm** in pairs at y = ±2.2 out to the side walls;
  - six rods **Ø 1.00 mm** fanning up into the dome (at z = 5 they sit at x = 0, ±3.44 and y = ±3.9–4.1).
  These are sacrificial anti-distortion / feeder struts for print and cast, to be cut off. Estimated volume ≈ 90 mm³, about 20 % of the file.
- **Shank is double-walled:** an openwork inner liner made of **0.35–0.40 mm** thick strips about 2.3 mm long at r ≈ 9.0–9.5, plus an outer openwork layer at r ≈ 10.9 (0.4 mm), with a gap of ≈ 1.1 mm between them.
- **Solid bottom sizing plate:** 3.4 mm wide × ≈ 1.5 mm thick, ≈ 6 mm long (x ±3.04).
- Lattice wire classes: fine **0.26–0.30 mm** (many dots measure 0.279 mm) and structural **0.40–0.52 mm** (p50 0.41–0.46).
- **Tube (collet) settings** at the flower centres, e.g. at the apex: outer Ø ≈ 2.3 mm, bore ≈ 1.1–1.3 mm, wall 0.4–0.5 mm at the base thinning to ≈ 0.25 mm at the lip, height ≈ 1.8 mm. Open bottom, so light/casting hole = the full bore. That fits stones of about 1.3–1.5 mm (inference). No stones are modelled.
- Inner Ø 18.3–18.6 mm (median of 360 rays on 3 planes; struts block 28–55 rays, which are excluded). Shell genus ≈ 975, i.e. heavily perforated.

### EE1 / EE2: hinged braided oval bangle (two halves)
- Oval inner opening ≈ **60.3 × 50.8 mm**, the standard medium oval. Band 10.5–11.2 mm wide, radial depth 6.7 mm at the sides and 7.0 mm at the top.
- **Hollow U-channel band.** The braid is a thin skin of separate strands: short side p25–p50 ≈ **0.22–0.27 mm** (oblique cuts give upper bounds), p90 0.45. Inside the skin, two side plates **0.4–0.5 mm** thick and about 5 mm tall stiffen the band. The **wrist side is open**, with only 5 longitudinal rails of **0.40 × 0.40–0.51 mm** at y = 0, ±1.2, ±3.7 and edge rails of 0.79 × 1.0 mm.
- **Built-in sprue runner:** a round rod **Ø 2.0 mm** follows the inside of each half about **4.1–4.3 mm** inside the band's inner face. It joins the band through radial gates every **≈ 7.5–8 mm**. The gates taper from ≈ 1.2 mm at the runner to ≈ **0.6–0.7 mm** where they meet the band, so they break off cleanly. This is designer-placed sprueing / anti-warp tie for an open C-shape. Estimated ≈ 265 mm³ per half.
- **Hinge:** knuckle pin hole **Ø 2.21 mm**, knuckle about 4.0 × 5.1 mm, so ≈ 0.9–1.0 mm of wall around the pin. EE2 carries the centre knuckle (y ≈ 0); EE1 carries the knuckle on the +y side (y 1–4.5). The opposite end has no pin hole (clasp side). The halves overlap at z −1.7…+1.4 where they interleave.
- End caps close the hollow band: plates **0.52 mm** thick × 2.05 mm.

## (3) CONVENTIONS for the engine

| # | Rule | Value / range | Evidence | Conf. |
|---|---|---|---|---|
| C1 | Units: designer STLs are mm; reject or rescale anything whose max extent is under 8 or over 400 | 25–75 mm parts | all 5 | high |
| C2 | **Never model stones in the cast STL.** Represent each stone by its seat: prongs/beads plus a through hole | 0 stone bodies | 20, 5 (7), all | high |
| C3 | Pavé bead prongs: round head on a neck | head Ø 0.55–0.65 mm, standing 0.7–0.8 mm above the shell, prong pitch ≈ 1.5 mm for 1.1–1.3 mm stones | 20 | med |
| C4 | Through-hole under every small stone (light + metal flow) | hole Ø ≈ 0.65–0.7 × stone Ø (0.7–0.9 mm for ≈ 1.2 mm stones) | 20 (genus ≈ 3.3k per head), 5 (7) tube bores | med |
| C5 | Tube/collet setting for small round stones | OD ≈ stone + 0.8–1.0 mm; wall 0.4–0.5 at the base, 0.25 at the lip; open bottom; height ≈ 1.8 mm | 5 (7) | med |
| C6 | Hollow figurative pieces: shell wall | 0.45–0.6 mm (p50 0.5); never under 0.3 mm; open or barred back | 20 heads | med |
| C7 | Small hollow links: wall | 0.35–0.4 mm, with vent holes so there is no sealed void | 20 link | low–med |
| C8 | Filigree/lattice wire: one constant designed diameter | fine 0.25–0.30 mm; structural/frame 0.40–0.60 mm (2 classes) | 011 (0.249 p50), 5 (7) (0.279 / 0.41–0.46), EE strands 0.22–0.27 | high that designers do this. Engine floor should still be ≥ 0.30 mm unless the caster agrees |
| C9 | **Solid sizing zone at the bottom of any openwork/lattice shank** | 3.3–3.4 mm wide × 1.4–1.5 mm thick, 6–7 mm of arc, smooth | 011, 5 (7) | high (2/2 rings) |
| C10 | Openwork shank elsewhere: rails plus cross-wires, or a double wall | rails 0.6 × 0.9–1.1 mm; inner liner 0.35–0.4 mm, 1.1 mm gap to the outer skin | 011, 5 (7) | med |
| C11 | Large dome/bombé heads on a ring: add internal sacrificial struts from a central hub | rods Ø 1.0 mm (vertical stem 1.2 mm), 8–10 rods | 5 (7) | med (1 file) |
| C12 | Open C-shapes (bangle halves): built-in runner plus tapered gates | runner Ø 2.0 mm, 4 mm inside the band; gates every 7.5–8 mm, tapering 1.2 → 0.6–0.7 mm at the part | EE1, EE2 | med |
| C13 | Bangle hinge | pin hole Ø 2.2 mm; ≥ 0.9 mm wall round the pin; knuckles alternate between halves | EE1/EE2 | med |
| C14 | Bangle sizing | oval inner 60 × 50 mm (medium); band 10.5–11 wide, 6.7–7 deep, hollow; wrist side open with 0.4 mm rails | EE | med |
| C15 | Hollow-band end caps | 0.5 mm plate | EE | low |
| C16 | Weight targets (18k) as a sanity check | filigree cocktail ring ≈ 14 g; lattice dome ring ≈ 5.7 g; pavé bracelet centre ≈ 10.6 g; braided hollow bangle ≈ 23.6 g net | all | med |

## (4) Mesh-quality / castability issues the repair step must handle
1. **Non-watertight by trimesh's definition while having no open boundary.** Boundary edges are 0 in all files, but there are 15–753 **non-manifold edges** (edges shared by more than 2 faces). Simple volume and split logic then reports volume 0. manifold3d accepts the meshes as-is (status NoError) and gives the correct volume, so route volume and booleans through manifold3d, not `trimesh.is_watertight`.
2. **Degenerate faces:** 1.4k–44k zero-area triangles (20.stl: 4.6 %). Remove them before ray tests or decimation.
3. **Huge triangle counts (1–2.3 M) and long slivers (max edge up to 10.7 mm next to a 0.02–0.1 mm median).** RTree ray casts run out of memory and quadric decimation produces garbage. Clean first (merge, remove degenerates, fix non-manifold) and only then decimate. For QA renders, use a point-splat or raster renderer.
4. **Sub-castable features designers ship anyway:** 0.25 mm wires (011), 0.22–0.27 mm strands (EE), 0.25 mm bezel lips (5 (7)), 0.31 mm link walls (20). The engine's thin-wall check must flag anything under 0.3 mm and either thicken it (offset) or warn about the cast risk. It should not silently pass these because "designers do it".
5. **Sacrificial geometry inside the part:** strut spiders (5 (7)) and runners/gates (EE). Ring-size measurement must ignore them (median ray method). Weight estimates must subtract them (≈ 20–25 % of volume). The engine must know which bodies are sacrificial.
6. **Sealed internal voids:** hollow links and bands need vents. 20's link has genus 18, i.e. vented. Check for internal cavities with no exit.
7. **Multi-part assemblies in separate files** (EE1 + EE2 overlap 3 mm at the hinge). Do not union them; keep them as separate cast parts with a clearance at the knuckles.
8. **Mirrored duplicate shells** (20 heads), which is fine. No debris shells under 0.8 mm were found in any file.
