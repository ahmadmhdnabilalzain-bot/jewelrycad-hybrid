# Group D: classic rings and the Stark sizing study

Analyst D, 2026-10-20. Sources are only the files assigned to group D. Nothing under `blind_holdout/` was opened.

Scripts and outputs (all in this folder):
- `measure/`: output of the shared `tools/measure_stl.py` (json + views png) for every file.
- `ring_sections.py`: my own robust ring gauge. Ring size is the max inscribed circle of the free region of the axial projection, so it works for open shanks, hollow-back heads and non-round bores. It also writes the angular profile, the head-cut sections and `sections/<stem>_sections.png`.
- `stark_sizing.py` → `stark_sizing.json`: affine and uniform-scale fit across the 5 Stark sizes, using face-to-face correspondence.
- `summarize.py`: compact dump of the measure JSONs.
- `sections/R46_assembly_sections.png`: R46 shank and head sections overlaid.

Conventions used in this document:
- Angles are measured from the bottom of the shank (0° = 6 o'clock, 180° = under the head).
- "Thickness" is radial. "Width" is measured along the finger axis.
- Weights use 18k = 15.5 g/cm³ and 14k = 13.1 g/cm³.

---

## 1. Per-file table

| file (photo) | units as supplied | triangles | shells / stones in file | watertight | metal vol mm³ | 18k g / 14k g | ID mm (US) | shank bottom W × T mm | shank under head / shoulder | head top above finger mm |
|---|---|---|---|---|---|---|---|---|---|---|
| Ring008A1 (Ring008A.png), open navette frame + pin grid | mm | 73,404 | 1 / 0 | yes | 87.7 | 1.36 / 1.15 | 18.53 (8.5) | 1.00 × 1.10, D-profile | frame wire 1.0 × 1.1; pins Ø≈0.65 × 0.75 | 1.37 |
| Ring021 (Ring021.png), tulip/claw solitaire head, no stone | mm | 200,428 | 1 / 0 | yes | 539.1 | 8.36 / 7.06 | 19.81 (10.1) | 3.39 × 2.09, flat rectangle | constant 3.39 × 2.09 to the head; arms rise into a cathedral at r≈13 | 8.45 |
| Rg112Nf (Rg112A.png), oval signet, cut-out engraving | mm | 879,998 | 1 / 0 | yes | 461.7 | 7.16 / 6.05 | 18.17 (8.0)* | 1.66 × 1.70 (narrowest 1.46 W at 30°) | head plate 1.4 thick over a 1.6 mm deep hollow back | 4.42 |
| Five-Stone Bar (…-28.png + PDF report) | mm | 21,780 | 1 / 0 (stones not in STL) | yes | 235.1 | 3.64 / 3.08 (PDF: 2.97 g 14kW) | 17.33 (7.0); PDF 17.35 | 2.80 × 1.70 (PDF 2.80 × 1.70) | 1.70–1.80 all round; bar 2.80 W | 2.80 |
| ADCAD-323 (Inked{E9B2991B…}.jpg + PDF) | mm | 27,598 | 12 overlapping shells / 0 | shells yes, union no | 293.8 union (308.4 summed) | 4.55 / 3.85 (PDF: 4.80 g 14KY, 5.75 g 18KY) | 18.15 (8.0); PDF US 8 | 2.07 × 1.76 (PDF 2.0 × 1.7) | tapers to 3.55 W × 2.0 T under the stones | 3.99 |
| R46/01: split shank (no photo) | mm | 47,648 | 1 / 0 | yes | 380.4 | 5.90 / 4.98 | 17.99 (7.8) | 4.00 × 1.74, flat inside, domed outside | widens to 5.78 W × 1.87 T at the open ends (gap ≈ 45° at top) | — |
| R46/02: pear filigree head (no photo) | mm, same frame as 01 | 205,922 | 1 / 0 | yes | 208.2 | 3.23 / 2.73 | (sits on 01) | — | collet wall ≈0.8, scroll wire Ø≈1.0 | 7.94 (assembled) |
| Stark 175 (Stark_Ring.jpg) | **cm** | 386,420 | 1 main + 26 crenel blocks + slivers | no (main shell yes) | 723.9 | 11.22 / 9.48 (925 Ag 7.50) | 17.49 (7.2) | 4.45–4.94 × 1.42 | 1.42–1.44 to 75°; hollow-back head | 4.10 |
| Stark 185 | cm | 386,420 | same | no | 855.1 | 13.25 / 11.20 | 18.49 (8.4) | 5.22 × 1.50 | ×k | ×k |
| Stark 195 | cm | 386,420 | same | no | 998.1 | 15.47 / 13.08 | 19.47 (9.65) | 5.49 × 1.58 | ×k | ×k |
| Stark 205 | cm | 386,420 | same | no | 1159.6 | 17.97 / 15.19 | 20.47 (10.9) | 5.78 × 1.66 | ×k | ×k |
| Stark 215 | cm | 386,420 | same | no | 1338.6 | 20.75 / 17.54 (Ag 13.87) | 21.47 (12.1) | 5.46–6.06 × 1.74 | 1.74–1.77 to 75° | 5.03 |

\* Rg112: the shared tool reports ID 19.68 from its single mid-plane slice. The bore is not a cylinder: the edge rails sit at r = 9.09, and the middle of the inner surface is relieved by up to about 1 mm (hollow back). The ring size the finger actually meets is 18.17 mm.

Stark: in the larger sizes the measure tool flags 4 "stone-like" shells. These are crenellation cubes that grew past its 0.8 mm threshold; they are not stones.

---

## 2. Per-file construction observations

### Five-Stone Bar (PhamHan; Rhino Tech Report)
**PDF specs:** 5 × round 1.5 mm diamonds (0.06 ct total), 14k white gold 2.97 g / 1.91 dwt, ID 17.35, shank 2.80 W × 1.70 T, bar 2.00 high, bar end 1.80 / 1.65.

**Measured:**
- ID 17.33 (comfort-dome 0.07 mm, i.e. essentially flat inside).
- Shank 2.80 W constant all the way round.
- Thickness 1.70 at the bottom, rising to 1.80 at 90°.
- Volume 235.07 mm³ × 12.63 = 2.97 g, so the designer's 14kW density is about 12.6.

**Bar head:** a solid block, 2.80 W.
- In section, the rim walls rise to r = 10.5. That is 1.83 mm above the finger.
- Wall top ≈0.55 wide, at x = ±0.85…±1.4.
- Each stone sits in a conical seat whose bottom is at r = 9.9.

**Metal under the stone:** 1.23 mm (floor from 8.67 to 9.9). The seat is blind: there is no culet/light hole through to the finger.

**Prongs:** shared beads/pins between stones, as in the photo: 2 per gap and 2 at each end, so 12 for 5 stones. Bead heads are about 0.3–0.4 Ø and stand ≈0.3 above the rim.

**Stones:** not in the STL. The seats and beads are cut for 1.5 mm stones.

### ADCAD-323 (CADia): 6 × emerald-cut 3.60 × 2.60 shared-prong half-eternity
**PDF specs:** US 8; 0.85 ct total; 14KY 4.80 g; 18KY 5.75 g; the drawing calls out a 1.7 mm bottom and a 2 mm width.

**Measured:**
- ID 18.15 (US 8.02).
- Bottom 2.07 W × 1.76 T.
- Taper: about 0.25 W per 30°. At 120–150° the shank reaches 2.8–3.3 W and 2.3–2.6 T, and it is 3.55 W under the stones.

**Construction:** the shank plus 6 separate prong-block shells plus 5 small bridge shells. These overlap and are never booleaned: the summed volume is 308.4 mm³, the true union 293.8 mm³.
- Each shared prong block is solid from the finger surface (r 9.08) to the prong tip at r 12.85, i.e. 3.77 above the finger. It is 2.9 W.
- A U-shaped (cylindrical) seat is cut across the block for the stone girdle/pavilion, with its bottom at r ≈10.8–11.3.
- Between the blocks, each stone sits in an open window. The photo shows a rectangular gallery opening under every stone in the side wall, so light passes through.

**Culet clearance:** for a stone about 1.7 deep it is ≈0.8–1.0 mm above the finger.

**Weight discrepancy:** the PDF weight implies 4.80 / 12.88 = 373 mm³, but the STL union is 294 mm³ (−21%). Either the spec is for a different revision, or the STL is the lightened print version. Treat the PDF weight as an upper bound.

### Ring021: claw/tulip solitaire head, stone absent
**Shank:**
- Flat rectangular, 3.39 W × 2.09 T, constant around the whole ring.
- Square edges, no comfort fit (dome 0.00).
- ID 19.81 (US 10).

**Shoulders:** the shank rises into a "tulip" cathedral. In the ring plane the arms leave the finger circle at about ±150° and meet the head at r ≈13, so there is an open arch under the head with no metal between the finger and the basket.

**Basket:**
- A lower round gallery wire, Ø≈1.1, at r 10.45–11.5. That is only 0.55 mm above the finger line.
- Straight inner prongs ≈1.1–1.2 W from r 12.2 to 14.8.
- Outer curved claws ≈1.0 thick flaring out to r 17.8, with ball tips Ø≈1.0 (photo: about 10 ball-tipped claws in pairs).
- The claws carry a notch (bearing cut) at r ≈16. That notch is the girdle seat, about 6 mm above the finger.

**Totals:** head top is 8.45 above the finger; wall thickness p5 is 1.17 mm.

### Ring008A1: open navette frame with a grid of pins
**Shank:** wire 1.00 W × 1.10 T, D-profile (flat inside), ID 18.53 (US 8.5).

**Head:**
- The shank splits into two wires that form an eye/navette frame, 8.8 W along the finger axis.
- Inside the frame is a diagonal grid of cylinders: Ø≈0.65 × 0.75 tall, pitch ≈0.65, bottoms at r 9.3. They sit flush with the inner finger surface (r 9.26), and they touch each other, so the whole piece is one shell.
- The photo shows them as open tubes. These are decorative pins, or micro tube settings for ≈0.6 mm stones.

**Totals:** head top only 1.37 above the finger; very light at 1.36 g in 18k.

**Castability:** wall p1/p5 is 0.198/0.224 mm and 6% of samples are under 0.4 mm. These thin areas are the pin-to-pin and pin-to-frame necks.

### Rg112Nf: oval signet with cut-out engraving
- ID 18.17 at the edge rails.
- Narrow shank at the back: 1.66 W × 1.70 T, minimum 1.46 W at 30°. It widens steadily to a 10.0 W head.
- **Hollow back:** a cavity open to the finger, 1.6 mm deep (r 9.09 → 10.70), ≈6.4 wide along the axis and ≈11 long around the ring.
- Side walls taper from 1.3 at the base to 0.9.
- **Top plate:** 1.4 thick, with recessed engraving 0.45–0.5 deep (r 12.1 → 11.6). That leaves ≈0.9 mm of metal under the engraving.
- Head top 4.42 above the finger.
- Heavy mesh (880k triangles); the engraving is modelled geometrically.

### R46 (no photo; identified): two-part pear filigree solitaire
`01.stl` and `02.stl` share one coordinate frame: 02 sits on 01 with the finger axis along y and the head at +z.

**01, split shank:**
- ID 17.99 (US 7.8).
- Flat inside, domed outside: 4.00 W × 1.74 T at the bottom.
- Widens linearly to 5.78 W × 1.87 T at the two open ends.
- Gap ≈45° (165–195°), chord ≈9.3 mm. The head drops into this gap.

**02, pear basket:**
- **Collet** (pear ring): z 8–10.7, wall ≈0.8, splayed outward ≈10°. Its inner opening is ≈8.6 × 13.0 at z 10.2. The collet bottom saddles onto the shank ends.
- **Filigree scroll wires:** Ø≈1.0 in two tiers, z ≈11.5 and ≈14.
- **Prongs:** 3 (a V-prong over the pear tip plus 2 round prongs Ø≈1.4 at the shoulders). Tips reach z = 16.94, i.e. 7.94 above the finger.

**Inferred stone:** pear ≈9 × 13.5 mm.
- Girdle at z ≈14 (upper scroll tier).
- Pavilion ≈3.9, so the culet is at z ≈10.1, about 1.1 mm above the finger. The collet works as the under-gallery rail.

The two parts are not booleaned: they overlap at the saddle.

### Stark House (enbo): signet with a relief top
- **Files are in cm.** The 5 sizes are laid out side by side in one scene, with x offsets of ≈9.7 mm per size.
- **Head:** an octagonal plate with a wolf relief over a sunburst background, plus a crenellated border. The border blocks are separate 12-face boxes, 0.46 × 0.22 × 0.54 mm at size 175, that touch the main body (distance 0.002 mm) but are not unioned. Each side carries a "Winterfell" shield cartouche.
- **Hollow back:** a recess open to the finger, ≈1.55 deep (r 8.75 → 10.3), 7.8 wide along the axis.
  - Side walls are 1.2–1.3 thick.
  - The top plate is ≈1.1 thick to the relief floor, and the relief stands ≈0.3 high.
  - The bore therefore has a flat chord under the head. That is why the tool's "roundness" reads 3.1 mm. The real ID (max inscribed circle) is 17.49.
- **Shank:** flat inside (dome 0.00), 1.42 T × 4.45–4.94 W at the bottom (175). It widens smoothly to the full 10.56 head width by about 150°.

---

## 3. Sizing: the Stark 175/185/195/205/215 series

**Method:** all 5 files have exactly 386,420 faces in the same order. I fitted a full 3×3 affine transform plus translation from size 175 to each other size, using face centroids (`stark_sizing.py`), and also an isotropic-scale model.

| size | measured ID mm | label/175 | fitted k | affine singular values | off-diagonal | uniform-model residual p50 / p99 / max mm |
|---|---|---|---|---|---|---|
| 175 | 17.493 | 1 | 1 | 1,1,1 | 0 | 0 / 0 / 0 |
| 185 | 18.49 | 1.05714 | 1.05708 | 1.05708 ×3 | 0 | 0 / 0 / 0.48 |
| 195 | 19.47 | 1.11429 | 1.11311 | 1.11311 ×3 | 0 | 0 / 0 / 0.51 |
| 205 | 20.47 | 1.17143 | 1.17019 | 1.17019 ×3 | 0 | 0 / 0 / 0.06 |
| 215 | 21.474 | 1.22857 | 1.22753 | 1.22753 ×3 | 0 | 0 / 0 / 0.56 |

**Verdict: confirmed. The series is a pure uniform (isotropic) scale about the finger centre.**
- The three singular values are identical to 5 decimals and there is no shear.
- At least 99% of faces map exactly. The <1% with up to 0.56 mm residual are a few reordered faces or slivers, not design changes.
- k = ID_new / ID_175 (17.493 × 1.22753 = 21.474). The label is the ID in 0.1 mm, accurate to ≤0.03 mm.

**Consequences, all scaling by k (×1.2275 from 175 to 215):**
- Head: width 10.56 → 12.96; head height above finger 4.10 → 5.03.
- Shank: bottom thickness 1.42 → 1.74; bottom width 4.94 → 6.06.
- Relief/engraving: depth and border cubes (0.22 → 0.27 mm).
- Hollow-back depth: 1.55 → 1.90.
- Volume ∝ k³: 724 → 1339 mm³, i.e. +85% metal (silver 7.5 → 13.9 g).

**The head does not stay constant.**

**Judgement for our engine.** Uniform scaling is acceptable only for stoneless, sculptural or signet designs, and even then only within ±2 sizes. A ±12% change in head and relief is visible, and metal weight changes ±40%. It must not be used for stone-set rings: stones come in fixed calibrated sizes (e.g. 1.5 mm, 3.6 × 2.6 mm), and a scaled seat or prong spacing would no longer hold them.

The other group-D designer files (ADCAD-323 and the Five-Stone report, each built at one size with stones called out to 0.05 mm) show the standard trade practice: the head stays fixed and only the shank is regenerated to the target ID. Recommended:
- **Parametric shank:** rebuild the shank sweep at the new inner radius with the same section profile (W, T, taper).
- **Radial remap fallback:** move every shank vertex r → r + ΔR, where ΔR = (ID_new − ID_old)/2, and blend it to 0 across the shoulder-to-head transition. Head and setting geometry stay rigid; head and gallery are only translated by ΔR.

---

## 4. CONVENTIONS (engine rules)

| # | rule | numeric range | evidence | confidence |
|---|---|---|---|---|
| C1 | Ring size = max inscribed circle of the bore across the full width, not a single mid-slice. The bore may be non-round under hollow heads (flat chord) or relieved in the middle (Rg112). | ID = 15.7 + 0.8128·(US − 5) mm. Labels: Stark ID in 0.1 mm; ADCAD US 8 = 18.15; Five-Stone 17.33 = US 7. | all 11 files; PDFs match to ±0.02 mm | high |
| C2 | Resize stone-set rings by shank regeneration or radial remap with a rigid head. Uniform scale is allowed only for stoneless signet/sculptural rings, ≤ ±2 sizes, with weight re-quoted (∝ k³). | k = ID_new/ID_ref | Stark (uniform, proven); fixed calibrated stones in ADCAD and Five-Stone | high (Stark), medium (practice inference) |
| C3 | Minimum shank at the bottom (6 o'clock). | T 1.40–2.10 mm (light bands 1.70–1.76; signets 1.42–1.74; solitaire 2.09; wire ring 1.10). W 1.0 (wire) / 2.0–2.8 (stone bands) / 3.4 (solitaire) / 4.0–6.1 (signet, men's). Default: T 1.7, W 2.0–2.8 for women's stone rings. | Five-Stone 1.70×2.80; ADCAD 1.76×2.07; Rg112 1.70×1.66; Ring021 2.09×3.39; R46 1.74×4.0; Stark 1.42–1.74 × 4.9–6.1 | high |
| C4 | Shank tapers up toward the head: thickness +0.1 to +0.3 mm, width up to 1.4–2.5× by 120–150°. Constant-section shanks also occur (Five-Stone, Ring021). | taper ratios W_head/W_bottom: 1.0 (Five-Stone), 1.7 (ADCAD), 1.45 (R46), 2.2 (Stark), 6 (Rg112 signet) | profiles §2 | high |
| C5 | Inner profile is flat in all of these files. No comfort fit. | dome 0.00–0.11 mm | all files | high for this group (group D only) |
| C6 | Outer section: D-shape (Ring008A1, R46, Five-Stone rounded edges ≈0.4 R) or flat rectangle with sharp edges (Ring021). | — | sections | medium |
| C7 | Head height above finger by type. | bar/channel band 2.8; shared-prong eternity 4.0; signet 4.1–5.0; open frame 1.4; claw solitaire 8.45; pear filigree ≈7.9 | table §1 | high |
| C8 | Metal floor under small flush/bead-set stones: blind conical seat, no light hole. | floor 1.2 mm under the seat bottom for 1.5 mm stones; rim walls 0.55 wide at the top; rim 1.8 above finger | Five-Stone | medium (n = 1) |
| C9 | Shared-prong row: the prong blocks are solid down to the shank and carry a cylindrical cradle cut. Open window (gallery) under each stone between blocks. | block 2.9 W (≈1.1× stone width), prong tips 3.8 above finger, culet clearance ≈0.8–1.0 mm | ADCAD-323 | medium |
| C10 | Solitaire baskets: a gallery/under-rail ring sits just above the finger, then prongs with a bearing notch at the girdle. | gallery rail Ø≈1.1 wire with 0.5–1.1 mm clearance above the finger; prong Ø/W 1.0–1.4; ball tip Ø≈1.0; girdle 5–6 mm above finger for ≈1 ct+ (Ring021) and ≈5 mm for a 9×13 pear | Ring021, R46 | medium |
| C11 | Culet clearance above finger. | 0.8–1.1 mm (never touching) | ADCAD, R46 (inferred) | medium |
| C12 | Signets are hollowed from the back (weight and casting). | cavity depth 1.55–1.6 (≈1.0–1.1× shank T); side walls 0.9–1.3; top plate 1.1–1.4; engraving/relief depth 0.3–0.5, leaving ≥0.9 metal under it | Stark, Rg112 | high (2 of 2 signets) |
| C13 | Stones are usually not in the STL. Only seats, prongs and calls in the PDF/report are given. | 0 stone shells in all 11 files | — | high |
| C14 | Minimum feature thickness. | prong/claw ≥1.0; filigree wire ≥1.0 Ø; collet wall ≥0.8; beads ≈0.3–0.4 (smallest); pins 0.65. Flag anything < 0.4 mm. | wall stats | medium |
| C15 | Weight calibration: designers quote weight from the true union volume. Five-Stone matches at 12.6 g/cm³ (14kW). ADCAD's PDF is 21% heavier than its STL. Always recompute from the repaired union. | 14kY 12.9–13.1, 14kW 12.6, 18kY 15.4–15.5 | PDFs | high |

---

## 5. Mesh-quality and castability issues for the repair step

- **Units:** Stark is in cm (×10). The 5 sizes sit at different x offsets in one scene. Always re-centre on the bore.
- **Unboolean'd parts:**
  - ADCAD-323: 12 overlapping closed shells. The union is 293.8 mm³ with genus 7; the summed shell volume overstates by 5%.
  - R46: shank and head are separate files that overlap at the saddle.
  - Stark: 26 crenellation boxes touch the body at 0.002 mm with no overlap, plus zero-thickness 2-face slivers.
  - Repair rule: manifold union; push touching shells ≥0.05 mm into the body; delete zero-area/open slivers.
- **Thin features:**
  - Ring008A1: 6% of the surface is under 0.4 mm (pin necks; p1 0.198).
  - Five-Stone: p1 0.175, 2.3% under 0.4 (beads and rim tips).
  - Stark: p1 0.078. These are the crenels, 0.22 mm at size 175, under the castable minimum (≈0.3–0.4).
  - Repair rule: thicken to ≥0.4 mm, or accept for beads that are meant to be pushed over.
- **Measurement pitfalls:**
  - Hollow-back heads make the bore non-round (Stark flat chord, roundness 3.1–3.9 mm).
  - Rg112's relieved bore makes a single mid-slice read 19.68 instead of 18.17.
  - Use max inscribed circle over the full-width projection.
- **Heavy meshes:** Rg112 (880k tri) and Stark (386k) exhaust memory in ray-based thickness checks. Decimate a copy before analysis; keep the original for casting.
- **ADCAD weight vs STL mismatch (−21%):** don't trust spec-sheet weights for training labels.
- **Section artefact:** Ring021's section shows a stray chord from the head to the bottom. This is probably a degenerate/internal face; check it with `trimesh.repair` and a non-manifold edge report.
