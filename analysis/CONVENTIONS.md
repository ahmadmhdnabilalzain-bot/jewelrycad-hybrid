# Designer construction conventions (merged, 2026-10-20)

Sources:
- 44 training STLs: 11 designer files plus 33 photo-paired originals.
- Six analyses: `A1_designer_large`, `A2_designer_sets`, `B_rosegold_rings`, `C_bracelets_pendants`,
  `D_classic_rings_sizing`, `E_earrings_figurative_casting`. Each has a `notes.md` with per-file numbers and scripts.
- The 7 blind-holdout targets were not opened (`BLIND_HOLDOUT.md`).

Confidence: **H** = consistent across several files or designers · **M** = 1–2 files or one designer · **L** = inferred.
All dimensions are in mm.

## 1. What a delivered STL is

| Rule | Value | Evidence | Conf |
|---|---|---|---|
| Stones are **never** modelled in the cast STL; each stone is represented by its seat and prongs | 0 gem bodies in 44 files | all | H |
| Bought findings are not modelled: chains, clasps on chains, ear wires, jump rings between parts | GLBR-0020, GPD-0006, 12#10010P, 122, KOCANLı | C, E, A2 | H |
| Multi-part pieces are shipped as separate bodies laid flat (links in a grid, stations in wearing order, mirrored pairs) | GLBR-0013/31, 50/51, 20, EE1/EE2 | A1, A2, C | H |
| Units: mm normally; **some files are in cm** (Stark, 3alola) → detect from size (max extent < 8 → ×10) | 2 of 44 in cm | D, E | H |
| Weight is reduced with **open backs (U-channels) or openwork**, never with sealed hollows; hollow links/bands are vented | 7/7 figurative; 91, 20, EE | E, A1, A2 | H |
| Large solid figurative rings (panther, dragon, about 20 g in 18k) are left solid by designers. Our policy: open-back scoop with a 1.0–1.2 wall | 03, dragon | E | L |

## 2. Ring sizing and shank

| Rule | Value | Evidence | Conf |
|---|---|---|---|
| Size label = inner Ø in 0.1 mm (e.g. "175" = 17.5) | Stark ×5, within ±0.03 | D | H |
| Measure size as the **max inscribed circle over the full shank width** (mid-slice fails on relieved bores, openwork and struts) | Rg112, TAKIM 6 R, 5 (7) | D, A2, A1 | H |
| Designers resize by **uniform scale** (Stark). **Do not copy this for stone-set rings**: regenerate the shank and keep the head rigid | Stark (×1.2275 scales the head, seats and relief) | D | H |
| Default model size ≈ US 7 (ID 17.3) for fashion lines | B family (9 rings), Five-Stone | B, D | M |
| Inside profile: **flat** (no comfort fit) is the norm; comfort dome only on some filigree | 11/11 classic flat; TAKIM 6 R 0.6 dome | D, A2 | H |
| Thin fashion shank | 1.00 thick × 1.43 wide at the bottom, narrowing to 0.9 under the head; 0.1 edge rounds; built as mirrored half-shanks | B (9 rings) | H |
| Classic/solitaire shank | bottom 1.7–2.1 thick × 2.0–3.4 wide | Five-Stone 2.80×1.70, ADCAD 2.07×1.76, Ring021 3.39×2.09 | H |
| Wide band/signet | 4.0–6.1 wide × 1.4–1.75 thick; signets **hollowed from the back** (back depth ≈ 1.6, top plate 1.4) | Stark, Rg112, R46 | M |
| Openwork/lattice shank → **solid sizing segment at the bottom** | 3.3–3.4 wide × 1.4–1.5 thick, 6–7 mm of arc | 011, 5 (7) | H |
| Openwork shank elsewhere | rails 0.6 × 0.9–1.1 + 0.25 cross-wires, or a double wall (0.35–0.4 liner, 1.1 gap) | 011, 5 (7) | M |
| Head height above the finger | low filigree 2.1; pavé dome 7.4; solitaire 3.8–8.5; cocktail 11.9 | A1, A2, D | M |
| Gallery wire under a solitaire head | ≈ 1.1 thick, 0.55 above the finger | Ring021 | M |
| Head-to-shank joint (fashion rings) | post tube Ø2.0 / bore 1.2, flush with the finger hole and open both ends; or cups sunk 0.06–0.21 into the shank top | B | M |

## 3. Stone settings

| Rule | Value | Evidence | Conf |
|---|---|---|---|
| Seat cup (small round) | cup OD = stone Ø; cone ≈ 0.2 deep opening to 0.74 × stone at the rim | B | M |
| Through-hole under each small stone | **0.4–0.7 × stone Ø** (≈ 0.4 for 0.9 melee; 0.7–0.9 for 1.2 stones) | B, A1 (20), E (a1, mermaid) | H |
| Exceptions: blind seats | Five-Stone has 1.2 mm metal under the stones and no hole; 50/51 pavé plates have no holes | D, A2 | M |
| Claw/prong Ø | ≈ 0.38 × stone; 0.55–0.62 for 1.5 stones; 0.60 for ≤ 3; 0.70 for 3–5; 0.85–1.08 for ≥ 5 (princess) | B, C | H |
| Prong height above the cup/seat | 0.6–1.0 | B, A2 | H |
| Pavé plate (sheet under melee) | **0.40** constant | 50/51 (11 bodies) | H |
| Pavé beads | Ø0.43–0.65 domed pins, 0.65–0.86 tall; 3–4 shared beads per stone; stone pitch ≈ stone + 0.05 | B, A2, A1, E | H |
| Pavé on figurative/curved surfaces | thin skin 0.6–0.9, a through-hole per stone, beads Ø0.35–0.45 | a1, mermaid | H |
| Tube/collet setting | OD ≈ stone + 0.8–1.0; wall 0.4–0.5 at the base → 0.25 at the lip; height ≈ 1.8; open bottom | 5 (7) | M |
| Emerald-cut half-eternity | solid shared-prong blocks, curved seat cut, open window under each stone | ADCAD-323 | M |
| Halo/gallery under the centre stone | two frames 0.8–1.3 thick | C | M |

## 4. Wire and wall gauges

| Rule | Value | Evidence | Conf |
|---|---|---|---|
| Gauge hierarchy within a piece | infill 0.25–0.30 → outline 0.6–0.65 → frame/rim 1.2–1.7 → rails 2.0 | KOCANLı, 50/51, 91, 011 | H |
| Filigree infill designers ship | 0.22–0.30 (constant per piece) | 011, TAKIM 6, EE, 122, 1.stl | H |
| **Engine floor** | 0.30 lattice (warn below); 0.45 structural lace; ≥ 0.8 load-bearing; shank ≥ 1.0 | our policy from above | M |
| Hollow shells (figurative) | wall 0.45–0.6, never < 0.3, open or barred back | 20 | M |
| Hollow links | 0.25–0.4 wall + vent holes (thicken to ≥ 0.4 with ≥ 0.8 vents for resin) | 91, 20 | M |

## 5. Bracelets, pendants, earrings, bangles

| Rule | Value | Evidence | Conf |
|---|---|---|---|
| Line bracelet length = **repeat identical links**, never scale | pitch 5.3–6.0 | GLBR-0031, 91 | H |
| Station bracelet: the cast part is fixed (≈ 60 mm); wrist size changes only the chain | GLBR-0020 | C | M |
| Hinge tab through an eye | bar 0.7–1.0 × 0.65–0.8; **add ≥ 0.3 clearance** (designers ship 0 and fit at the bench) | GLBR-0013/31 | M |
| Box clasp carries stones, so the stone row continues through it | GLBR | C | M |
| Bangle | medium oval inner 60 × 50; hinged halves, pin hole Ø2.2 with ≥ 0.9 wall; band 10.5–11 wide | EE1/EE2, TAKIM 6 (59.8 × 51, cuff gap 27.8) | M |
| Bail/jump ring | wire 0.6–1.0, ID 1.0–2.1, OD 2.2–4.0; flat loop in the piece plane on drops | C, E (3alola), A2 | M |
| Interlocked rings cast in place | clearance ≥ 0.3 (one file had 0.038 → it would fuse) | 12#10010P | H |
| Pendant chain length | not geometry; only the bail is sized | C | H |

## 6. Casting prep that designers sometimes include

| Rule | Value | Evidence | Conf |
|---|---|---|---|
| Sprue button | Ø3.0 → 2.2, 2.8 tall | 122 | M |
| Feeders | ≥ 2 per separate shell, one per 4–7 mm of hoop; contact Ø1.2–2.4 (3–4 × wire); 10–45° tilt; land on concealed faces at the thicker spots | 122 | M |
| Built-in runners on open C-shapes | runner Ø2.0, 4 mm inside the band, gates every 7.5–8 mm tapering 1.2 → 0.6–0.7 | EE1/EE2, maybe 91 | M |
| Dome rings: sacrificial strut spider inside the finger hole | rods Ø1.0, stem 1.2 | 5 (7) | M |
| Print supports (resin) | pins Ø0.6–0.8, tips 0.32–0.5, contact spacing ≈ 1.3, raft 0.5, lift 3.1 | 122 | M |
| Sacrificial geometry must be **excluded** from size and weight (≈ 20–25 % of the volume) | 5 (7), EE | A1 | H |

## 7. Repair step: what every input will need

1. **Volumes and booleans through manifold3d.** Most files have non-manifold edges with zero open edges.
   `trimesh.is_watertight` is then False and the volume reads 0, but manifold3d accepts the mesh and
   gives the correct volume.
2. **Union overlapping shells** before weight: summing shells overcounts by 7–20 %. Affects prongs, beads,
   rods and scale skins.
3. Drop degenerate faces (up to 44k in one file) and debris (single triangles, shells < 0.3 mm³). Keep
   real small closed parts such as beads under 0.8 mm.
4. Stitch open seams: mirrored half-shanks, the panther body and shank with their shared 370-edge seam.
5. Close gaps < 0.3 mm or open them to ≥ 0.3 mm.
6. Flag or thicken walls < 0.30 mm. Do **not** blanket-thicken filigree to 0.5, because that destroys the design.
7. Remove inverted placeholder discs; vent sealed cavities.
8. Clean first, then decimate to ≤ 300–500k faces. Quadric decimation on dirty, sliver-filled meshes
   produces garbage.
9. Keep separate cast parts separate (bangle halves, stations): do not treat them as debris or union them.

## 8. Weight sanity table (18k yellow, union volume)

| Piece type | g |
|---|---|
| Thin fashion rings (B) | 1.3–2.2 |
| Five-stone bar | 3.5 |
| Filigree ring | 4.8–5.7 |
| Pavé dome | 6.4 |
| Scroll band | 8.6 |
| Pavé bracelet centre | 10.6 |
| Filigree cocktail ring | 13.8 |
| Stark signet | 11–21 by size |
| Necklace stations | 13.5 |
| Filigree cuff | 17.9 |
| Hollow bangle | 23.6 net |
| Line bracelet | 10–31 |
| Heavy link bracelet | 37–55 |

## Known limits of `tools/measure_stl.py`

Phase 1 replaces this tool with manifold3d-based measurement. Its current faults:
- **Stone flag:** it flags convex metal parts (bars, beads, hinge blocks) as stones.
- **Volume:** it reports 0 for non-manifold meshes.
- **Ring size:** it fails on open-work and half-shell shanks.
- **Wall thickness:** its rays run out of memory above about 150k faces.
