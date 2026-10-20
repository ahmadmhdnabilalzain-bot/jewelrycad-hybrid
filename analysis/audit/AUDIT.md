# Independent audit of `analysis/CONVENTIONS.md` (2026-10-20)

**Scope.** I re-measured 24 numeric claims from the raw STLs with new scripts in this folder (`alib.py`, `a01`–`a10`). I did not import or reuse any analyst script. Raw outputs are in `out_a*.txt`, and the section images are `cuts_*.png` and `unroll_*.png`. I opened nothing under `blind_holdout/` and did not edit CONVENTIONS.md.

**Methods.**
- Binary STLs are read with numpy and sliced with my own plane–triangle intersector.
- Bore: a raster of the axial projection, then a least-squares circle fitted to the inner minima over ±100° around the bottom.
- Wire Ø: 2 × the maximum inscribed circle of each section polygon (shapely). This also holds for oblique cuts of round wire.
- Plate thickness: vertical chord lengths through section polygons.
- Volumes: manifold3d per-shell union.
- Link pitch: autocorrelation of face-area density along the bracelet.
- Ring clearance: closest-point distance between the two ring meshes.

**Verdicts.** ✅ CONFIRMED · ⚠️ PARTLY (the number holds, but the scope or range is wrong) · ❌ WRONG · ❔ UNVERIFIABLE

| # | Claim (CONVENTIONS §) | File(s) | My measurement | Verdict | Note |
|---|---|---|---|---|---|
| 1 | §1 "44 training STLs (11 designer + 33)" | all | 50 STL files, 47 unique by MD5 (duplicates: `1 (154) (1)`, extracted `1.stl`, second Five-Stone copy); 39 non-designer files | ❌ | Wrong count. Minor, but the "2 of 44 in cm" claim below depends on it |
| 2 | §1 Units: Stark and 3alola are in cm; "2 of 44" | Stark ×5, 3alola ×2 | Stark max extent 2.19–2.69, 3alola 2.955 (so cm). Every other file is ≥ 10.96 | ⚠️ | Units correct. The count is **7 files (2 designs)**, not 2. The "< 8 → ×10" rule separates all 47 files, but a mm stud or charm under 8 mm would be wrongly scaled |
| 3 | §2 Size label = ID in 0.1 mm, ±0.03 | Stark 175–215 | Circle-fit ID 17.50 / 18.50 / 19.48 / 20.48 / 21.48 (Δ ≤ 0.02) | ✅ | Number holds, but **H confidence rests on one design by one designer**. No other file carries a size label → should be **M** |
| 4 | §2 Stark resized by uniform scale | Stark ×5 | LS similarity fit on vertices: k = 1.05708 / 1.11311 / 1.17019 / 1.22753; affine singular values equal to 5 dp; residual p99 = 0.000 mm | ✅ | k = ID ratio, not label ratio (1.11311 vs 1.11429). Again a single design, so H is generous |
| 5 | §2 Default size ≈ US 7 (ID 17.3) | B ×9, Five-Stone | All 9 B rings: 17.30 (rms ≤ 0.006); Five-Stone 17.34 | ✅ | Other rings range 16.75–19.83, so this is a default and not a norm. M is right |
| 6 | §2 Inside profile flat; "comfort dome on TAKIM 6 R, 0.6" | 18 rings | Dome (edge minus centre inner radius) is 0.000–0.02 on B ×9, Five-Stone, ADCAD, Ring021, Ring008A1, Rg112, Stark, a1. drnGNf is +0.13 (slight). **TAKIM 6 R bottom: flat inside (dome −0.002)**. At 45° the centre is *relieved* (edge rails touch the finger), which is the opposite of a comfort fit | ⚠️/❌ | "Flat is the norm" is confirmed. **The TAKIM 6 R comfort-dome exception is wrong**: its 18.84 vs 20.12 gap comes from openwork relief, not a dome. See `cuts_TAKIM6R.png` |
| 7 | §2 Thin fashion shank 1.00 × 1.43, → 0.9 under the head | B ×9 | T = 1.00–1.03 on all 9. W = 1.43–1.44 on **5/9** (173/190/193/230/188). The others are 1.28, 1.28, 1.60, 1.62. At 150° W = 0.88 on 173/190/193 only | ⚠️ | 1.43 → 0.88 is **one half-shank mesh** reused in 4 rings, so it is effectively n = 1. **One designer → M**, and the width should read 1.28–1.62 |
| 8 | §2 Classic shank 1.7–2.1 T × 2.0–3.4 W (Five-Stone 2.80×1.70, ADCAD 2.07×1.76, Ring021 3.39×2.09) | same | 2.80 × 1.72; 2.13 × 1.80; 3.39 × 2.09; Ring008A1 1.00 × 1.11; Rg112 1.66 × 1.70 | ✅ | ADCAD is within 0.06 (bottom angle ambiguous on a tapered shank) |
| 9 | §2 Openwork → solid sizing segment 3.3–3.4 × 1.4–1.5, 6–7 mm of arc | 011, 5 (7), plus TAKIM 6 R and 1.stl | 011: 3.34–3.35 × 1.43, solid ≈ 7.2 mm of arc, D-profile. 5 (7): 3.40 × 1.57–1.60, solid ≈ **9 mm** of inner arc. TAKIM 6 R: solid 3.99 × 1.25. **1.stl: no solid segment** (rails plus wires; solid strip ≈ 0.3 mm) | ⚠️ | Widths confirmed. Corrected ranges: 3.3–4.0 W × 1.25–1.6 T, 7–9 mm arc. It is **not universal** (1.stl). Marked H on 2 files, which the document's own legend calls M |
| 10 | §2 Wide band/signet: Rg112 back-hollow, Stark 1.42 T | Rg112, Stark | Rg112 bottom 1.66 × 1.70, ID 18.19; Stark175 4.45 × 1.42, 215: 5.46 × 1.74 | ✅ | Back depth and top plate not re-measured |
| 11 | §2 Post tube Ø2.0 / bore 1.2 | 173 | OD 2.000, bore 1.200, length 2.17 | ✅ | |
| 12 | §3 Through-hole 0.4–0.7 × stone (H) | 180, 188, 193 | Bore/cup OD: 180 0.38–0.41; 188 0.40 (centre 0.48); **193 0.29** (0.475 / 1.635) | ❌ | Measured range is **0.29–0.48**. The 0.7 upper end comes only from an *inferred* stone size in 20.stl (A1 notes say inference). Downgrade to M |
| 13 | §3 Seat cone opens to 0.74 × stone | 180, 188, 193 | Cone Ø at 85 % of cup height: 0.64–0.70 × OD | ⚠️ | Close. My sample is just below the rim, so 0.65–0.74 is a fair range |
| 14 | §3 Prong Ø ≈ 0.38 × stone (H) | 180, 188, 193 | Prongs are waisted. Mid-height Ø 0.54 / 0.55 / 0.51, so 0.36 / 0.37 / **0.31** × cup OD. Analysts' end Ø ≈ 0.39 | ⚠️ | Holds **only for ~1.5 mm stones in one designer's family**. It contradicts the same row's 0.60 Ø for 3 mm stones (0.38 × 3 = 1.14). Drop the ratio or limit it to ≤ 1.6 mm stones |
| 15 | §3 Pavé plate 0.40 constant (H) | 50, 51 | Modal vertical chord 0.40–0.44 (tilted tiers inflate it) | ✅ | Number confirmed. 50 and 51 are **one collection built from one parts library** → M |
| 16 | §3 Pavé pins Ø0.60 (50/51), beads 0.43–0.65 | 50, 51 | Round pin sections: mode 0.58–0.60, p50 0.58 | ✅ | |
| 17 | §4 Filigree infill 0.22–0.30, constant per piece (011, TAKIM 6, EE, 122, 1.stl) | 011, TAKIM 6 R, 122, KOCANLı, EE1, 1.stl, 5 (7) | p50 of small sections: 011 **0.246** (very constant); TAKIM 6 R 0.272; 122 0.275; KOCANLı 0.300; EE1 0.28 (p10 0.18); 5 (7) 0.256–0.30 class. **1.stl: broad 0.25–0.45, p50 0.33, not constant** | ⚠️ | Correct for 5 of 6 pieces. Remove 1.stl from the evidence, or note that it is mixed 0.25–0.45. EE strands go below 0.22 |
| 18 | §4 Gauge hierarchy 0.30 → 0.65 → 1.70 (KOCANLı) | KOCANLı | Modes 0.25–0.30 (234 sections, p50 0.300) and 0.60–0.65 (50) | ✅ | 1.70 frame not isolated by my bins (sections > 1.5 mm² were excluded) |
| 19 | §5 Line-bracelet link pitch 5.3–6.0 | 91, GLBR-0031 | 91: autocorrelation pitch **6.00** | ✅ / ❔ | 6.0 confirmed. **5.3 for GLBR-0031 is UNVERIFIABLE**: the links are an exploded grid (28 × frame 5.11 × 5.89, bar 6.93 × 1.00 × 0.80), and the analyst said it was inferred |
| 20 | §5 Interlocked rings clearance 0.038 → fuse | 12#10010P | Closest-point gap 0.038 mm | ✅ | One file; the ≥ 0.3 rule is industry practice, not data. "H" is fine for the rule, not as evidence |
| 21 | §6 Sprue button Ø3.0 → 2.2, 2.8 tall | 122 supported | Ø2.95 → 2.12, height 2.79, 14.2 mm³ | ✅ | n = 1, M is right |
| 22 | §6 Feeders ≥ 2 per shell, 10–45° tilt; supports: pins Ø0.6–0.8, raft 0.5, lift 3.1 | 122 supported | 6 feeders leave the hub at z = 1.58, plus 2 more attached higher (8 total), bbox tilt 15–46°. Pins: Ø0.6 ×17, 0.7 ×22, 0.8 ×46 (+ 6 trunks 0.9–1.0). Raft 0.500 thick (9.82 × 26.31). Model lift 3.131. Model volume 107.79 | ✅ | Pin tip Ø: I get 0.20–0.24 at 0.03 mm below the apex. The quoted 0.32–0.5 depends on where the "tip" is taken → ❔ |
| 23 | §1 Stones never modelled, 0 gem bodies (H) | 42 files < 50 MB | 0 faceted gem-shaped shells. All convex candidates are prongs, blocks, spacers or the sprue button. **03.stl has an inverted Ø1.9 × 0.25 disc (stone placeholder)** | ✅ | Files > 50 MB (011, 5 (7), EE1/2, TAKIM 6, 1.stl) were not shell-scanned. The analysts report them as 1 shell each, so no loose gem is possible there |
| 24 | §7 Summing shells overcounts 7–20 % | ADCAD, GPD-0006, GLBR-0031 | 5.0 %, 8.8 %, 19.2 % | ⚠️ | Range is **5–20 %** |
| 25 | §8 Weights (18kY, union) | Five-Stone, drnGNf, a1, TAKIM 6 R, 50, 20, GLBR-0031, GPD, GLBR-0020 | 3.64, 8.62, 6.41, 4.76, 13.52, 10.57, 30.86, 1.14, 3.55 g | ✅ | Five-Stone is 3.64 g in 18kY (the table says 3.5; 3.08 g in 14k) |

## Other discrepancies with per-analyst notes (not in CONVENTIONS, but they feed it)
- **drnGNf ID**: E reports 18.38. My bore fit gives **18.99**, which matches the extents (21.97 − 2 × 1.5 wall). E's value looks wrong.
- **TAKIM 6 R ID**: A2 reports 18.84. I get **18.58** from the finger-contact circle (edge rails).
- **5 (7) sizing plate length**: A1 reports ≈ 6 mm. The inner solid region is ≈ 9 mm of arc (`unroll_5(7).png`).
- **122 wire**: E's p50 of 0.47–0.49 is a ray-thickness mix. The infill wire itself is 0.27, so CONVENTIONS is right to cite 122 for 0.22–0.30.
- **011, dragon, mermaid IDs**: these could not be reproduced reliably. The bores are irregular (rms 0.1–0.2), so treat the notes' IDs as ±0.5 mm.

## Not audited (no fresh measurement)
Bangle 60 × 50 and hinge pin Ø2.2 (EE1/EE2 > 80 MB, and an internal runner complicates the opening), hinge eye vs. tab 0 clearance, head heights, gallery wire, halo frames, runner/gate dimensions, strut spider, hollow-link wall 0.25.

## Corrections CONVENTIONS.md needs
1. §1 Sources: 50 STL files / 47 unique (3 duplicates), not 44. Units row: **7 files (Stark ×5, 3alola ×2) are in cm**. Warn that "< 8 mm → ×10" will misfire on a genuine mm stud or charm under 8 mm.
2. §1 Stones row: add "03.stl contains an inverted Ø1.9 disc placeholder" (it is already in repair step 7).
3. §2 Size label and uniform-scale rows: confidence **M** (one design, one designer).
4. §2 Inside profile: delete "TAKIM 6 R 0.6 dome". TAKIM 6 R is flat inside at the bottom and relieved at the sides. No measured ring has a comfort fit (drnGNf ≈ 0.13 is the most).
5. §2 Thin fashion shank: width **1.28–1.62** (1.43 is one reused half-shank mesh). Confidence **M** (one designer).
6. §2 Openwork sizing segment: **3.3–4.0 W × 1.25–1.6 T, 7–9 mm arc**, present in 3 of 4 openwork rings (absent in 1.stl). Confidence M.
7. §3 Through-hole: **0.3–0.5 × stone measured** (193 = 0.29). The 0.7 value is an inference from 20.stl. Confidence M.
8. §3 Prong Ø: limit "≈ 0.35 × stone" to stones ≤ 1.6 mm, or remove it. It conflicts with the 0.60 / 0.70 / 0.85 bands in the same row. Note that the prongs are waisted (mid 0.51–0.55).
9. §3 Pavé plate and beads: confidence M (one collection).
10. §4 Filigree infill: drop 1.stl as evidence, or state it is mixed 0.25–0.45. EE strands reach 0.18.
11. §5 Link pitch: 6.0 measured (91). The 5.3 value (GLBR-0031) is inferred, so mark it as such.
12. §7.2 Shell-sum overcount: **5–20 %**.
13. §8 Five-stone bar: 3.6 g in 18kY.
