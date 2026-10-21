# Two weight versions: "recommended" and "lightest possible" (ledger #40, #41)

Gold is expensive, so every design is offered in two builds, with grams for the karat the customer picks
(**18k, 21k, 22k**, rarely 14k). The engine quotes the way a designer does from a photo: "recommended about X g,
lightest about Y g", and then exact grams from the mesh.

| Version | What it is | Module |
|---|---|---|
| **recommended** | the normal durable build, solid where designers make it solid. Only masses that designers hollow (signet-style heads, a 4–5 mm figurative core) get a back scoop, with durable karat walls | `engine/lighten.py` `versions()["recommended"]` |
| **lightest possible** | gold removed only where it is safe, only by the methods the designers' production files use, walls at the karat floor | `engine/lighten.py` `versions()["lightest"]` |
| **grams before any 3D** | ranges for both versions and every karat, from the photo reading (DesignSpec) and the ordered size | `engine/weight.py` `estimate()`, `quote_text()` |
| **exact grams** | manifold3d union volume of the delivered mesh × karat density | `engine/weight.py` `exact()`, `weight_g()` |

## Summary

- **Calibration:** all 40 training designer files (release `training-data-v1`; the 29 photo pairs plus the mermaid
  and 10 designer-only files) × 4 karats. That includes the whole complex set of ledger #48: **mermaid, panther,
  dragon, sunflower**. `holdout_targets.zip` was never downloaded.
- **Every delivered version went through `engine/castability.py`.** There are **0 castability regressions** in
  the 320 delivered versions (40 files × 4 karats × 2 versions), all scored by main's castability.py (#80: FAIL
  only beyond every production-proven designer file). On that castability.py, 39 of the 40 designer files rate
  PASS or WARN, and every version made from them stays PASS or WARN. EE2 fails before lightening and still fails
  after.
- **Designer files that were already light stay at their weight** (thin fashion, filigree, lattice, openwork,
  hollow bangles and links, the mermaid and panther open backs). There is nothing safe left to remove there, which
  is what a designer would say.
- **Solid builds get real savings in the lightest version.** At 18k: ring021 −12 %, R46 −15 %, Stark −18 %, and
  the dragon 25.0 → 17.9 g recommended → 14.8 g lightest (−41 % vs the designer file). Softer 21k/22k keep thicker
  walls, so they save less: the dragon saves −33 % at 21k and −29 % at 22k, Stark −11 % / −8 %.
- **Photo estimate (before 3D):** rings ±36 % median, leave-one-out on 22 rings, against 67 % for size alone. The
  quoted range (10th–90th percentile) holds 73 % of the rings. Non-rings are indicative only (7 pairs).
- **Exact grams come from the mesh**, so the spec sheet and the final quote never use the estimate.

## 1. How the lightest version removes gold (and why it is safe)

Only methods found in the designers' production-proven files are used. Sources: `CONVENTIONS.md` §1, §2, §4;
`pairs/GROUP_figurative.md` §4.5; `pairs/GROUP_classic.md`; `E_earrings_figurative_casting/notes.md` §4.

| Strategy | What it does | Designer evidence | Used for |
|---|---|---|---|
| `open_back` (U-channel) | Metal is scooped from the concealed side (the finger bore, or the body side). A wall stays under every visible face, and rails stay along the side faces. The ring's bottom **sizing segment** (60°) stays solid. The channel needs a straight line of sight to the concealed side (no undercuts: investment fills it, and a polisher reaches it). It must be ≥ `min_depth` deep | panther open back channel 1.5–2.0, rails 1.0–1.6; signets hollowed from the back (Rg112 1.6 / plate 1.4, Stark 1.65 / 1.25); mermaid sizing segment + rails + open back under the pavé | rings, pendants, earrings |
| `hollow_vented` | A sealed-profile core with ≥ 2 vents (Ø 0.8) drilled out through the concealed side, at opposite ends of each cavity. A cavity that cannot be vented is not cut | hollow links: 91 (0.25 wall + vents), 20 (0.31–0.40 wall, genus 18); CONVENTIONS §4 resin floor: vents ≥ 0.8 | link / chain / curb pieces |
| `openwork_back` | A cavity behind a 0.6 liner on the concealed side, with Ø 1.6 windows pierced **only through that liner**. **Only when the design already has openwork** (DesignSpec `openwork`, or filigree / lattice / lace techniques: `lighten.has_openwork`). A closed design never gets new windows, and visible faces are never pierced | pavedome boxes on a 0.6 liner vented by holes; open windows under stones (ADCAD-323) | openwork / filigree / lattice designs |
| thinning to the karat floor | The wall left under visible faces **is** the karat floor, so every scoop thins heads, walls and shank sides down to that floor and no further. Parts thinner than floor + `min_depth` (prongs, beads, filigree, fashion shanks) are never touched. For the parametric shank, `shank_floor(karat, style)` gives `engine/shank.py` its lightest section | CONVENTIONS §2 (shank ≥ 1.0 fashion, 1.7 classic), §4 floors | all |

**Karat floors come from `engine/karat.py`** (knowledge/expert/gold_production/engine_defaults.yaml). The 18k
designer values are the floors; soft 21k/22k get them × the hardness multiplier (flat ×1.24 / ×1.36, rounded up
to 0.05), and 14k keeps the 18k floor.

| karat | lightest: wall under visible faces | lightest: rails | recommended: wall / rails |
|---|---|---|---|
| 14k | 0.60 | 1.00 | 1.25 / 1.25 |
| 18k | 0.60 | 1.00 | 1.25 / 1.25 |
| 21k | 0.75 | 1.25 | 1.55 / 1.55 |
| 22k | 0.85 | 1.40 | 1.70 / 1.70 |

- Lightest wall 0.6 = the thinnest proven open-back wall (the pavedome a1 tiles in 18k). Karat part:
  `structural_wall`.
- Lightest rail 1.0 = the thin fashion shank floor (CONVENTIONS §2), which holds the ring size. Karat part:
  `shank_fashion` minimum (1.0 / 1.25 / 1.4).
- Recommended 1.25 = the signet plate over a hollow back (Stark 1.25, Rg112 1.4).
- Minimum cut depth: 0.5 (lightest), or 1.0 for recommended, so that only real masses are scooped (like the
  designers' 1.55–1.65 deep signet cavities).

**How it works (deterministic):**
1. Classify every face as visible or concealed.
   - **Ring:** a face is concealed if it faces the axis within 0.3 mm of the *local* bore radius (per 2°, because
     bores are not round), or if metal hides it along the finger axis on both sides (the inside of an existing
     open back).
   - **Flat piece:** a face is concealed if it faces the body.
2. Voxelise (pitch 0.1 mm, ≤ 30 M voxels). Distance fields to visible, side and concealed faces.
3. The cavity is every voxel farther than wall (+ one voxel) from every visible face. Then the line-of-sight
   filter, a morphological opening (ball Ø = `min_depth`), and the sizing segment excluded.
4. Cavity → manifold (`Manifold.level_set`), then `metal − cavity`, then a 1 µm `simplify`. Without the simplify,
   castability.py's seam welder reads the level-set slivers as open surfaces. Zero-volume boolean slivers
   (< 0.001 mm³) are dropped; they are neither bodies nor voids.
5. Geometry checks. Any failure falls back to the unchanged metal:
   - every new wall is ≥ the floor from the visible faces (measured off the cavity vertices)
   - manifold, no new bodies, no new sealed void, specks ≤ 0.5 % of the volume
6. **Castability gate (`versions`):** `engine/castability.analyse` runs on each version it delivers, with the
   ordered karat (SOFT_KARAT warnings). A version may not fail castability when the designer file did not, nor
   fail a check that the designer file passed (`castability_regression`). A rejected lightest candidate is
   replaced by the next lighter safe one, then by the recommended. A rejected recommended scoop is replaced by
   the metal as built.

## 2. Calibration on the 40 training designer files

- **Files:** all 40 (the 29 photo pairs, the mermaid unpacked with `unar`, 10 designer-only files).
- **Cleaning:** `weight_variants/prepare_data.py` → `engine/repair.py` (`floor=False`), as merged on main
  (#109). It falls back to castability.py's repair-lite if repair.py crashes; on main's repair.py, no file needs
  that fallback.
- **Sunflower:** main's repair.py keeps all 2.38 M faces, because decimating would change its genus. It runs at
  full resolution, one karat per process (`KARATS=18k …`, #185): one karat peaks at about 9.2 GB, while four
  karats in one process exceeded 15 GB. Its castability is computed on the real 271.9 mm³ body. Before #185,
  castability's 10 µm weld broke lighten's manifold of this mesh and read a false "no closed solid" FAIL (§6). An
  earlier table used a 500 k-face decimation, which hid that and also missed the 21k/22k SOFT_KARAT warnings.
- **Run:** `weight_variants/calibrate_lighten.py` → `lighten.versions()` per karat. It ran in a cloud session
  container (4 vCPU, 15 GB).
- **Tables:** `weight_variants/report.py`.
- **"designer g"** is the cleaned designer file. **"saved vs designer file"** is lightest against that file.
- The castability column gives the verdicts of the designer file → the recommended version → the lightest
  version, as `engine/castability.py` reports them for that karat. SOFT_KARAT-style warnings are named in brackets.
- **Bold** = the complex set (ledger #48: the mermaid is the minimum difficulty).

### 18k: grams per file, % saved, castability verdicts

| file | designer build | designer g | recommended g | lightest g | saved rec → light | saved vs designer file | lightest by | castability: designer → rec → lightest |
|---|---|---|---|---|---|---|---|---|
| rg154 | thin fashion, openwork | 1.60 | 1.60 | 1.60 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| rg158 | thin fashion | 1.71 | 1.71 | 1.71 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg168 | thin fashion | 1.85 | 1.85 | 1.85 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg173 | thin fashion | 1.33 | 1.33 | 1.33 | 0.0% | 0.0% | — (nothing safe to remove) | warn → pass → pass |
| rg180 | thin fashion | 1.98 | 1.98 | 1.98 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg188 | thin fashion | 2.01 | 2.01 | 2.01 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg190 | thin wire | 1.48 | 1.48 | 1.48 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg193 | thin fashion | 1.67 | 1.67 | 1.67 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg230 | thin wire | 1.23 | 1.23 | 1.23 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| ring008 | openwork pavé cocktail | 1.36 | 1.36 | 1.36 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| ring021 | solid solitaire shank 3.4 × 2.1 | 8.36 | 8.36 | 7.35 | 12.0% | 12.0% | open_back | warn → warn → warn |
| rg112 | signet, hollow back 1.6 | 7.16 | 7.16 | 7.05 | 1.5% | 1.5% | open_back | warn → warn → warn |
| fivestone | solid bar shank 2.8 × 1.7 | 3.64 | 3.64 | 3.64 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| adcad323 | solid shared-prong blocks | 4.55 | 4.55 | 4.55 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| stark | signet, hollow back 1.65 | 15.48 | 15.48 | 12.74 | 17.7% | 17.7% | open_back | warn → warn → warn |
| r46 | solid tapered shank 5.8 wide | 9.12 | 9.12 | 7.77 | 14.8% | 14.8% | open_back | warn → warn → warn |
| **dragon** | solid core 4–5 mm (not hollowed) | 25.04 | 17.88 | 14.83 | 17.0% | 40.8% | open_back | warn → warn → warn |
| **panther** | open back channel 1.5–2.0 | 15.26 | 15.26 | 14.87 | 2.5% | 2.5% | open_back | warn → warn → warn |
| pavedome | hollow tile boxes on a 0.6 liner | 6.41 | 6.41 | 6.41 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| scrollband | solid wall 0.75–1.4 | 8.62 | 8.62 | 8.62 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| **sunflower** | openwork filigree | 4.21 | 4.21 | 4.21 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| **mermaid** | open back under the pavé, rails, solid sizing segment | 10.77 | 10.77 | 10.72 | 0.4% | 0.4% | open_back | warn → warn → warn |
| crossrod | solid Ø2 rods | 21.31 | 21.31 | 21.28 | 0.1% | 0.1% | open_back | warn → warn → warn |
| earring122 | filigree lace | 1.67 | 1.67 | 1.67 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| glbr0013 | open-gallery line links | 10.11 | 10.11 | 10.11 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| glbr0020 | open frames | 3.55 | 3.55 | 3.55 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| glbr0031 | open-seat tennis links | 30.86 | 30.86 | 30.82 | 0.1% | 0.1% | open_back | warn → warn → warn |
| gpd0006 | openwork head, open back | 1.14 | 1.14 | 1.14 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| neck10010 | open back | 1.57 | 1.57 | 1.57 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_011 | filigree cocktail | 13.81 | 13.81 | 13.81 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_5_7 | lattice dome | 7.09 | 7.09 | 7.09 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_takim6r | filigree | 4.76 | 4.76 | 4.76 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_1kocanli | filigree | 4.12 | 4.12 | 4.12 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_20 | hollow heads, hollow vented link | 10.57 | 10.57 | 10.57 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_50 | pavé plates 0.40 | 13.52 | 13.52 | 13.52 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_51 | pavé plates 0.40 | 13.82 | 13.82 | 13.82 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_91 | hollow vented links + rails | 55.19 | 55.19 | 55.19 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_ee1 | hollow bangle, open wrist side | 16.25 | 16.25 | 16.25 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_ee2 | hollow bangle, open wrist side | 15.58 | 15.58 | 15.58 | 0.0% | 0.0% | — (nothing safe to remove) | fail → warn → warn |
| d_takim6 | filigree cuff | 17.88 | 17.88 | 17.88 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |

### 21k: grams per file, % saved, castability verdicts

| file | designer build | designer g | recommended g | lightest g | saved rec → light | saved vs designer file | lightest by | castability: designer → rec → lightest |
|---|---|---|---|---|---|---|---|---|
| rg154 | thin fashion, openwork | 1.76 | 1.76 | 1.76 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| rg158 | thin fashion | 1.88 | 1.88 | 1.88 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg168 | thin fashion | 2.04 | 2.04 | 2.04 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg173 | thin fashion | 1.46 | 1.46 | 1.46 | 0.0% | 0.0% | — (nothing safe to remove) | warn → pass (SOFT_KARAT) → pass (SOFT_KARAT) |
| rg180 | thin fashion | 2.18 | 2.18 | 2.18 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg188 | thin fashion | 2.22 | 2.22 | 2.22 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg190 | thin wire | 1.63 | 1.63 | 1.63 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg193 | thin fashion | 1.84 | 1.84 | 1.84 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg230 | thin wire | 1.36 | 1.36 | 1.36 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| ring008 | openwork pavé cocktail | 1.50 | 1.50 | 1.50 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| ring021 | solid solitaire shank 3.4 × 2.1 | 9.20 | 9.20 | 8.60 | 6.5% | 6.5% | open_back | warn → warn → pass |
| rg112 | signet, hollow back 1.6 | 7.88 | 7.88 | 7.88 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| fivestone | solid bar shank 2.8 × 1.7 | 4.01 | 4.01 | 4.01 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| adcad323 | solid shared-prong blocks | 5.01 | 5.01 | 5.01 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| stark | signet, hollow back 1.65 | 17.03 | 17.03 | 15.10 | 11.3% | 11.3% | open_back | warn → warn → warn |
| r46 | solid tapered shank 5.8 wide | 10.04 | 10.04 | 9.07 | 9.7% | 9.7% | open_back | warn → warn → warn |
| **dragon** | solid core 4–5 mm (not hollowed) | 27.56 | 21.42 | 18.42 | 14.0% | 33.2% | open_back | warn → warn → warn |
| **panther** | open back channel 1.5–2.0 | 16.79 | 16.79 | 16.67 | 0.7% | 0.7% | open_back | warn → warn → warn |
| pavedome | hollow tile boxes on a 0.6 liner | 7.06 | 7.06 | 7.06 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| scrollband | solid wall 0.75–1.4 | 9.49 | 9.49 | 9.49 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| **sunflower** | openwork filigree | 4.64 | 4.64 | 4.64 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| **mermaid** | open back under the pavé, rails, solid sizing segment | 11.85 | 11.85 | 11.83 | 0.2% | 0.2% | open_back | warn → warn → warn |
| crossrod | solid Ø2 rods | 23.46 | 23.46 | 23.46 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| earring122 | filigree lace | 1.84 | 1.84 | 1.84 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| glbr0013 | open-gallery line links | 11.13 | 11.13 | 11.13 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| glbr0020 | open frames | 3.90 | 3.90 | 3.90 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| glbr0031 | open-seat tennis links | 33.96 | 33.96 | 33.96 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| gpd0006 | openwork head, open back | 1.26 | 1.26 | 1.26 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| neck10010 | open back | 1.73 | 1.73 | 1.73 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_011 | filigree cocktail | 15.20 | 15.20 | 15.20 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_5_7 | lattice dome | 7.80 | 7.80 | 7.80 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_takim6r | filigree | 5.24 | 5.24 | 5.24 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_1kocanli | filigree | 4.53 | 4.53 | 4.53 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_20 | hollow heads, hollow vented link | 11.64 | 11.64 | 11.64 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_50 | pavé plates 0.40 | 14.88 | 14.88 | 14.88 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| d_51 | pavé plates 0.40 | 15.21 | 15.21 | 15.21 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| d_91 | hollow vented links + rails | 60.74 | 60.74 | 60.74 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| d_ee1 | hollow bangle, open wrist side | 17.89 | 17.89 | 17.89 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_ee2 | hollow bangle, open wrist side | 17.14 | 17.14 | 17.14 | 0.0% | 0.0% | — (nothing safe to remove) | fail → warn → warn |
| d_takim6 | filigree cuff | 19.68 | 19.68 | 19.68 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |

### 22k: grams per file, % saved, castability verdicts

| file | designer build | designer g | recommended g | lightest g | saved rec → light | saved vs designer file | lightest by | castability: designer → rec → lightest |
|---|---|---|---|---|---|---|---|---|
| rg154 | thin fashion, openwork | 1.84 | 1.84 | 1.84 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| rg158 | thin fashion | 1.96 | 1.96 | 1.96 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg168 | thin fashion | 2.13 | 2.13 | 2.13 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg173 | thin fashion | 1.53 | 1.53 | 1.53 | 0.0% | 0.0% | — (nothing safe to remove) | warn → pass (SOFT_KARAT) → pass (SOFT_KARAT) |
| rg180 | thin fashion | 2.27 | 2.27 | 2.27 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg188 | thin fashion | 2.31 | 2.31 | 2.31 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg190 | thin wire | 1.70 | 1.70 | 1.70 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg193 | thin fashion | 1.92 | 1.92 | 1.92 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg230 | thin wire | 1.42 | 1.42 | 1.42 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| ring008 | openwork pavé cocktail | 1.56 | 1.56 | 1.56 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| ring021 | solid solitaire shank 3.4 × 2.1 | 9.60 | 9.60 | 9.60 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg112 | signet, hollow back 1.6 | 8.22 | 8.22 | 8.22 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| fivestone | solid bar shank 2.8 × 1.7 | 4.18 | 4.18 | 4.18 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| adcad323 | solid shared-prong blocks | 5.23 | 5.23 | 5.23 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| stark | signet, hollow back 1.65 | 17.77 | 17.77 | 16.30 | 8.3% | 8.3% | open_back | warn → warn → warn |
| r46 | solid tapered shank 5.8 wide | 10.48 | 10.48 | 9.75 | 7.0% | 7.0% | open_back | warn → warn → warn |
| **dragon** | solid core 4–5 mm (not hollowed) | 28.75 | 23.20 | 20.31 | 12.4% | 29.4% | open_back | warn → warn → warn |
| **panther** | open back channel 1.5–2.0 | 17.52 | 17.52 | 17.48 | 0.3% | 0.3% | open_back | warn → warn → warn |
| pavedome | hollow tile boxes on a 0.6 liner | 7.36 | 7.36 | 7.36 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| scrollband | solid wall 0.75–1.4 | 9.90 | 9.90 | 9.90 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| **sunflower** | openwork filigree | 4.84 | 4.84 | 4.84 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| **mermaid** | open back under the pavé, rails, solid sizing segment | 12.36 | 12.36 | 12.36 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| crossrod | solid Ø2 rods | 24.48 | 24.48 | 24.48 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| earring122 | filigree lace | 1.92 | 1.92 | 1.92 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| glbr0013 | open-gallery line links | 11.62 | 11.62 | 11.62 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| glbr0020 | open frames | 4.07 | 4.07 | 4.07 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| glbr0031 | open-seat tennis links | 35.44 | 35.44 | 35.44 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| gpd0006 | openwork head, open back | 1.31 | 1.31 | 1.31 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| neck10010 | open back | 1.80 | 1.80 | 1.80 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_011 | filigree cocktail | 15.86 | 15.86 | 15.86 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_5_7 | lattice dome | 8.14 | 8.14 | 8.14 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_takim6r | filigree | 5.46 | 5.46 | 5.46 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_1kocanli | filigree | 4.73 | 4.73 | 4.73 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_20 | hollow heads, hollow vented link | 12.14 | 12.14 | 12.14 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_50 | pavé plates 0.40 | 15.52 | 15.52 | 15.52 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| d_51 | pavé plates 0.40 | 15.87 | 15.87 | 15.87 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| d_91 | hollow vented links + rails | 63.37 | 63.37 | 63.37 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn (SOFT_KARAT) → warn (SOFT_KARAT) |
| d_ee1 | hollow bangle, open wrist side | 18.66 | 18.66 | 18.66 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_ee2 | hollow bangle, open wrist side | 17.89 | 17.89 | 17.89 | 0.0% | 0.0% | — (nothing safe to remove) | fail → warn → warn |
| d_takim6 | filigree cuff | 20.53 | 20.53 | 20.53 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |

### 14k: grams per file, % saved, castability verdicts

| file | designer build | designer g | recommended g | lightest g | saved rec → light | saved vs designer file | lightest by | castability: designer → rec → lightest |
|---|---|---|---|---|---|---|---|---|
| rg154 | thin fashion, openwork | 1.35 | 1.35 | 1.35 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| rg158 | thin fashion | 1.44 | 1.44 | 1.44 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg168 | thin fashion | 1.56 | 1.56 | 1.56 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg173 | thin fashion | 1.12 | 1.12 | 1.12 | 0.0% | 0.0% | — (nothing safe to remove) | warn → pass → pass |
| rg180 | thin fashion | 1.67 | 1.67 | 1.67 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg188 | thin fashion | 1.70 | 1.70 | 1.70 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg190 | thin wire | 1.25 | 1.25 | 1.25 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg193 | thin fashion | 1.41 | 1.41 | 1.41 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| rg230 | thin wire | 1.04 | 1.04 | 1.04 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| ring008 | openwork pavé cocktail | 1.15 | 1.15 | 1.15 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| ring021 | solid solitaire shank 3.4 × 2.1 | 7.05 | 7.05 | 6.20 | 12.0% | 12.0% | open_back | warn → warn → warn |
| rg112 | signet, hollow back 1.6 | 6.03 | 6.03 | 5.95 | 1.5% | 1.5% | open_back | warn → warn → warn |
| fivestone | solid bar shank 2.8 × 1.7 | 3.07 | 3.07 | 3.07 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| adcad323 | solid shared-prong blocks | 3.84 | 3.84 | 3.84 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| stark | signet, hollow back 1.65 | 13.05 | 13.05 | 10.74 | 17.7% | 17.7% | open_back | warn → warn → warn |
| r46 | solid tapered shank 5.8 wide | 7.69 | 7.69 | 6.55 | 14.8% | 14.8% | open_back | warn → warn → warn |
| **dragon** | solid core 4–5 mm (not hollowed) | 21.11 | 15.08 | 12.51 | 17.0% | 40.8% | open_back | warn → warn → warn |
| **panther** | open back channel 1.5–2.0 | 12.86 | 12.86 | 12.54 | 2.5% | 2.5% | open_back | warn → warn → warn |
| pavedome | hollow tile boxes on a 0.6 liner | 5.41 | 5.41 | 5.41 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| scrollband | solid wall 0.75–1.4 | 7.27 | 7.27 | 7.27 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| **sunflower** | openwork filigree | 3.55 | 3.55 | 3.55 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| **mermaid** | open back under the pavé, rails, solid sizing segment | 9.08 | 9.08 | 9.04 | 0.4% | 0.4% | open_back | warn → warn → warn |
| crossrod | solid Ø2 rods | 17.97 | 17.97 | 17.95 | 0.1% | 0.1% | open_back | warn → warn → warn |
| earring122 | filigree lace | 1.41 | 1.41 | 1.41 | 0.0% | 0.0% | — (nothing safe to remove) | pass → pass → pass |
| glbr0013 | open-gallery line links | 8.53 | 8.53 | 8.53 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| glbr0020 | open frames | 2.99 | 2.99 | 2.99 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| glbr0031 | open-seat tennis links | 26.02 | 26.02 | 25.99 | 0.1% | 0.1% | open_back | warn → warn → warn |
| gpd0006 | openwork head, open back | 0.96 | 0.96 | 0.96 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| neck10010 | open back | 1.33 | 1.33 | 1.33 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_011 | filigree cocktail | 11.65 | 11.65 | 11.65 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_5_7 | lattice dome | 5.97 | 5.97 | 5.97 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_takim6r | filigree | 4.01 | 4.01 | 4.01 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_1kocanli | filigree | 3.47 | 3.47 | 3.47 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_20 | hollow heads, hollow vented link | 8.92 | 8.92 | 8.92 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_50 | pavé plates 0.40 | 11.40 | 11.40 | 11.40 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_51 | pavé plates 0.40 | 11.65 | 11.65 | 11.65 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_91 | hollow vented links + rails | 46.53 | 46.53 | 46.53 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_ee1 | hollow bangle, open wrist side | 13.70 | 13.70 | 13.70 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |
| d_ee2 | hollow bangle, open wrist side | 13.13 | 13.13 | 13.13 | 0.0% | 0.0% | — (nothing safe to remove) | fail → warn → warn |
| d_takim6 | filigree cuff | 15.07 | 15.07 | 15.07 | 0.0% | 0.0% | — (nothing safe to remove) | warn → warn → warn |

### Summary per karat

| karat | files | mean saved vs designer file | max saved | castability regressions delivered | designer files that already fail castability |
|---|---|---|---|---|---|
| 18k | 40 | 2.2% | 40.8% | 0 | 1 |
| 21k | 40 | 1.5% | 33.2% | 0 | 1 |
| 22k | 40 | 1.1% | 29.4% | 0 | 1 |
| 14k | 40 | 2.2% | 40.8% | 0 | 1 |



## 3. What the calibration shows

**1. Files the designers already lightened stay at their weight.** Thin fashion rings, filigree, lattice,
openwork, open-backed pendants, the hollow bangles and links, and the open backs of the panther and the mermaid
give 0–3 % more. A designer would answer the same: "this is already the light version". Rg112, already hollow
from the back, gives 1.5 % at 18k.

**2. Solid builds: the lightest version is where the gold is saved.**

| file (18k) | designer | recommended | lightest | saved | how |
|---|---|---|---|---|---|
| ring021 solitaire, shank 3.4 × 2.1 | 8.36 g | 8.36 g | 7.35 g | −12.0 % | U-channel under the shank sides, sizing segment kept |
| R46 cocktail, shank 5.8 wide | 9.12 g | 9.12 g | 7.77 g | −14.8 % | U-channel |
| Stark signet, back 1.65 / plate 1.25 | 15.48 g | 15.48 g | 12.74 g | −17.7 % | deeper back to the 0.6 floor |
| **dragon**, 4–5 mm solid core | 25.05 g | 17.89 g | 14.83 g | −40.8 % | back scoop (recommended) + floor walls (lightest) |

- **The dragon** is the case CONVENTIONS §1 and the figurative notes flag: "at about 22 g in 18k it would need
  back-hollowing for production". The recommended version scoops it like a signet, with 1.25 walls. The lightest
  version takes the scales' wall to 0.6.
- **Recommended = the designer's build for every other file.** The recommended scoop only acts on masses ≥ 1.0
  mm deeper than a 1.25 wall, and only the dragon has such a mass.
- **Thin solid builds save nothing** (five-stone, ADCAD-323, scroll band): their walls are already within
  `min_depth` of the floor.

**3. Karat matters.** Soft gold keeps thicker walls, so the same design saves less:

| file | 18k saved | 21k saved | 22k saved | 14k saved |
|---|---|---|---|---|
| Stark | −17.7 % | −11.3 % | −8.3 % | −17.7 % |
| R46 | −14.8 % | −9.7 % | −7.0 % | −14.8 % |
| ring021 | −12.0 % | −6.5 % | 0 % | −12.0 % |
| **dragon** (vs designer) | −40.8 % | −33.2 % | −29.4 % | −40.8 % |

At 22k, ring021's 3.4 × 2.1 shank has no metal left above the 0.85 wall + 1.4 rails, so its lightest = its
recommended. The karat floors are the reason, not a failure.

**4. The complex set (ledger #48).**

| piece | what the designer built | result |
|---|---|---|
| **mermaid** | open back under all the pavé and the centre stone, rails, a solid bottom sizing segment (pairs/mermaid.md) | 10.77 → 10.72 g at 18k (−0.4 %). The engine finds the same construction and only trims the last scraps. Castability WARN, as in the designer file |
| **panther** | open back channel 1.5–2.0 deep, rails 1.0–1.6 | −2.5 % at 18k (−0.7 % at 21k, −0.3 % at 22k): the channel is deepened to the karat wall. WARN → WARN → WARN |
| **dragon** | solid 4–5 mm core under a 0.3 scale skin | 18k: 25.0 → 17.9 g recommended (−29 %) → 14.8 g lightest (−41 %). 22k: 28.8 → 23.2 → 20.3 g. WARN in the designer file and in every version. On the pre-#80 castability.py the dragon FAILed (scale-skin fins 0.12–0.14, 17 hot-spot feeders). There the gate rejected the 22k recommended scoop for a new print failure and delivered the metal as built, which shows the gate works |
| **sunflower** | openwork filigree (genus ≈ 2,300) | unchanged in every karat (already the lightest build). WARN → WARN → WARN (SOFT_KARAT at 21k/22k). Full 2.38 M faces, one karat per process (§2) |

![mermaid](weight_variants/img/mermaid.png)

![dragon](weight_variants/img/dragon.png)

| | |
|---|---|
| ![panther](weight_variants/img/panther.png) | ![sunflower](weight_variants/img/sunflower.png) |
| panther: already open-backed, 2.5 % more | sunflower: filigree, nothing to remove |
| ![stark](weight_variants/img/stark.png) | ![ring021](weight_variants/img/ring021.png) |
| Stark: deeper back, −18 % | ring021: U-channel, sizing segment kept, −12 % |
| ![r46](weight_variants/img/r46.png) | ![rg112](weight_variants/img/rg112.png) |
| R46: −15 % | Rg112: already hollow-backed, −1.5 % |

Each image shows, from left to right, the designer file, the recommended version and the lightest version.
- **Top row:** the front. It is identical in all three: the visible design never changes.
- **Middle row:** the back, the concealed side, where the metal is removed.
- **Bottom row:** sections, with the removed metal in red.

**5. Castability** (main's castability.py, #80: FAIL only beyond every production-proven designer file).
- No delivered version is worse than its designer file, at any karat (`castability_regression` in every row of
  `lighten_results.jsonl`).
- 39 of the 40 designer files rate PASS or WARN, and every version made from them stays PASS or WARN.
- **EE2** fails print in the designer file (filigree scallop webs) and in both versions. Thickening those webs is
  `engine/repair.py`'s job, so lighten leaves that fault as it is.
- A few versions read *better* than the input, for example rg173 WARN → PASS and ring021 21k WARN → PASS.
  Dropping the debris specks of the repaired file, or the thinned shank mass, removes a flow warning.
- SOFT_KARAT warnings (21k/22k) are named in the tables. They come from the designer's own prongs and shank,
  which lightening does not touch.


## 4. Early estimate from the photo (before any 3D)

**Inputs and truth:**
- **Input:** the **blind** photo readings of Phase 2 (`analysis/understanding/readings.json`, PR #30), read from the photos only, plus the size the designer built.
- **Size:**
  - Rings: the ID from the pair files, or from GROUP_figurative for the figurative rings (the mermaid's comes from
    pairs/mermaid.json, 16.56).
  - Pendants and earrings: the largest dimension.
  - Line bracelets: assumed 180 mm, because their STLs are laid out flat.
- **Truth:** the recommended and lightest volumes measured above.
- **Holdout:** H1–H7 are never used.
- **Script:** `weight_variants/calibrate_estimate.py`, which writes `weight_variants/estimate_calibration.json`.

**The model:**
- **Rings (n = 22):** `log V = log(ID) + 2.36 + 0.549·width_class − 0.720·openwork`. It is a ridge regression
  with λ chosen by leave-one-out. The size exponent is fixed at 1 (the band length is ∝ ID).
- **A pavé or tile dome is not openwork** (#238, `weight.is_tile_dome`). Its slits read as openings, but they sit
  over a liner: the dome is a closed tile shell over the finger. Before this rule, pavedome (a1, 6.41 g) was
  predicted at 2.3 g (−64 %). An openwork lattice dome (CB11: `openwork.lattice`) keeps the openwork term.
- **Two ranges:**
  - **The quoted range** is `band`, the 10th–90th percentile of the leave-one-out residuals.
  - **What `verify.check_weight` accepts** is `check_band`, the whole residual range, through
    `weight.check_range`. That way no designer ring fails the check on its own construction, which is how
    castability is calibrated. With the quoted band, 3 of the 22 designer rings failed their own weight check
    (dragon, pavedome, sunflower).
- **Features tried and not kept:** head height, centre-stone size, pavé count, and a "sculpted" flag
  (figurative / heraldic / relief) and a filigree flag. The best combination found by search scored 29–30 %
  leave-one-out. But choosing the features *without* the held-out ring (nested leave-one-out) gives **40 %**.
  That is worse than the fixed 2-feature model, so the extra features only fit noise on 22 rings.
- **Lightest:** recommended × (1 − the mean saving of its construction class), with the range down to the largest
  saving seen. Solid (n = 14): 18k mean 4.8 %, max 17.7 %; 22k max 29.4 %. Light (n = 15): 0.
- **Non-rings:** pendants and earrings V = k·H³; line bracelets V = c·L·(stone + 1.5)²; station bracelets use
  the fixed cast part.

**Error (leave-one-out, recommended volume):**

| | n | median abs. error | p90 abs. error | in the quoted range |
|---|---|---|---|---|
| rings, this model | 22 | **33 %** | 72 % | 73 % (quoted range = 10th–90th percentile of the residuals: −54 % … +72 %; verify accepts the whole range −58 % … +242 %, then ±10 %) |
| rings, before the tile-dome rule (#238) | 22 | 36 % | 145 % | 73 % |
| rings, size only (baseline) | 22 | 67 % | | |
| rings, best searched features (nested LOO) | 22 | 40 % | 123 % | |
| pendants / earrings / bracelets | 7 | 54–590 % per piece | | indicative only |

**What this means:**
- **Rings:** the photo gives the order of magnitude, ±⅓ typically, which is a designer's "about 3–4 g" level.
- **It misses on the heavy sculpted rings:** dragon −71 %, mermaid −59 %, panther −42 %, Stark −41 %. A photo
  cannot show how deep a solid figure goes. pavedome was −64 % before the tile-dome rule; it is now −28 %.
- **It also misses on the wide openwork rings:** sunflower +132 %, scroll band +122 %.
- **Non-rings:** too few pairs, too different in kind.
- **So the web app shows the estimate as a range, and the exact grams of the generated mesh (`weight.exact`)
  replace it** as soon as the 3D exists (Phase 3 job step 10). The spec sheet and the final quote use only the
  exact grams.
- **The next lever is more training pairs**, not more features.

Example quote (very wide signet at US 7, `weight.quote_text(weight.estimate(spec, 7))`):

```
18k: recommended ≈ 14.8 g (6.7–25.5); lightest ≈ 14.1 g (5.5–25.5)
21k: recommended ≈ 16.3 g (7.4–28.1); lightest ≈ 15.8 g (6.4–28.1)
22k: recommended ≈ 17.0 g (7.7–29.3); lightest ≈ 16.6 g (6.8–29.3)
14k: recommended ≈ 12.5 g (5.7–21.5); lightest ≈ 11.9 g (4.7–21.5)
```

### Per pair: early estimate (photo reading + size) vs measured, leave-one-out

| pair | type | class | size mm (source) | true rec 18k g | est. rec 18k g | error | true light 18k g | est. light 18k g | error |
|---|---|---|---|---|---|---|---|---|---|
| rg154 | ring.fashion.motif | light | 17.01 (inscribed bore) | 1.60 | 1.33 | -17% | 1.60 | 1.33 | -17% |
| rg158 | ring.fashion.motif | light | 16.64 (inscribed bore) | 1.71 | 2.38 | +39% | 1.71 | 2.38 | +39% |
| rg168 | ring.halo | light | 17.17 (inscribed bore) | 1.85 | 2.44 | +32% | 1.85 | 2.44 | +32% |
| rg173 | ring.bypass | light | 16.88 (inscribed bore) | 1.33 | 3.14 | +136% | 1.33 | 3.14 | +136% |
| rg180 | ring.cluster | light | 17.17 (inscribed bore) | 1.98 | 2.42 | +23% | 1.98 | 2.42 | +23% |
| rg188 | ring.cluster | light | 17.13 (inscribed bore) | 2.01 | 2.98 | +48% | 2.01 | 2.98 | +48% |
| rg190 | ring.fashion.wire | light | 16.53 (inscribed bore) | 1.48 | 1.30 | -12% | 1.48 | 1.30 | -12% |
| rg193 | ring.fashion.motif | light | 17.16 (inscribed bore) | 1.67 | 1.33 | -20% | 1.67 | 1.33 | -20% |
| rg230 | ring.fashion.wire | light | 17.11 (inscribed bore) | 1.23 | 1.39 | +13% | 1.23 | 1.39 | +13% |
| ring008 | ring.cocktail | light | 18.53 (pair json) | 1.36 | 2.74 | +102% | 1.36 | 2.74 | +102% |
| ring021 | ring.solitaire | solid | 19.81 (pair json) | 8.36 | 5.45 | -35% | 7.35 | 5.19 | -29% |
| rg112 | ring.signet | solid | 18.16 (pair json) | 7.16 | 9.18 | +28% | 7.05 | 8.75 | +24% |
| fivestone | ring.five_stone | light | 17.33 (pair json) | 3.64 | 2.73 | -25% | 3.64 | 2.73 | -25% |
| adcad323 | ring.eternity.half | solid | 18.15 (pair json) | 4.55 | 5.22 | +15% | 4.55 | 4.98 | +9% |
| stark | ring.signet.mens | solid | 19.47 (pair json) | 15.48 | 9.08 | -41% | 12.74 | 8.66 | -32% |
| r46 | ring.cocktail | solid | 17.99 (pair json) | 9.12 | 8.84 | -3% | 7.77 | 8.42 | +8% |
| dragon | ring.signet | solid | 17.32 (GROUP_figurative) | 17.88 | 5.23 | -71% | 14.83 | 4.98 | -66% |
| mermaid | ring.figurative | solid | 16.56 (GROUP_figurative) | 10.77 | 4.39 | -59% | 10.72 | 4.18 | -61% |
| panther | ring.figurative | solid | 18.97 (GROUP_figurative) | 15.26 | 8.84 | -42% | 14.87 | 8.42 | -43% |
| pavedome | ring.cocktail.dome | light | 16.56 (GROUP_figurative) | 6.41 | 4.59 | -28% | 6.41 | 4.59 | -28% |
| scrollband | ring.band.wide | solid | 18.94 (GROUP_figurative) | 8.62 | 19.13 | +122% | 8.62 | 18.23 | +112% |
| sunflower | ring.figurative | light | 18.93 (GROUP_figurative) | 4.21 | 9.79 | +132% | 4.21 | 9.79 | +132% |
| crossrod | pendant.geometric | solid | 29.55 (largest dimension) | 21.31 | 3.96 | -81% | 21.28 | 3.77 | -82% |
| earring122 | earring.drop | light | 31.22 (largest dimension) | 1.67 | 11.52 | +588% | 1.67 | 11.52 | +588% |
| glbr0013 | bracelet.line.bar_link | solid | 180.0 (standard length (assumed)) | 10.11 | 22.09 | +118% | 10.11 | 21.05 | +108% |
| glbr0020 | bracelet.station | solid | 60.21 (largest dimension) | 3.55 | 3.55 | +0% | 3.55 | 3.38 | -5% |
| glbr0031 | bracelet.tennis | solid | 180.0 (standard length (assumed)) | 30.86 | 14.13 | -54% | 30.82 | 13.46 | -56% |
| gpd0006 | pendant.solitaire | solid | 10.96 (largest dimension) | 1.14 | 0.20 | -83% | 1.14 | 0.19 | -83% |
| neck10010 | pendant.charm.key | light | 27.49 (largest dimension) | 1.57 | 7.07 | +350% | 1.57 | 7.07 | +350% |

## 5. Exact weights from meshes

- `weight.exact(rec_mesh, light_mesh)` = the manifold3d **union** volume × the karat density, for every karat.
  Overlapping shells are counted once (CONVENTIONS §7).
- `engine/job.py` step 10 (`step_lighten`) delivers the chosen version and puts `weight.exact` for both versions
  on the spec sheet.
- Every gram in the tables above is exact in this sense: the volume of the delivered mesh × the density.

**Densities** (g/cm³) come from `knowledge/expert/gold_production/engine_defaults.yaml` `metals`, with cited rows
in `alloys_gold.csv`. They are not duplicated in the engine:

| karat | 14k | 18k | 21k (875) | 22k (916) |
|---|---|---|---|---|
| yellow | 13.07 | 15.50 | 17.06 | 17.80 |

- Rose and white use their own row when it exists (18k rose 15.18; white = nickel-free palladium white).
- 21k and 22k are always yellow; any other colour falls back to yellow.

## 6. Limits and follow-ups

- **Castability is not made worse; it is not repaired either.** EE2, which already FAILs, keeps its failure.
  Thickening webs belongs to `engine/repair.py`.
- **Very large meshes.** One `versions()` call on the full 2.38 M-face sunflower peaks at about 9.2 GB (about
  4.5 min, or about 10 min including castability). So the calibration runs heavy files one karat per process
  (`KARATS=`). In a production job, that is one karat per design job, which fits a 15 GB runner. A lighter
  distance field (built from a decimated copy, cutting the full mesh) is still the way to bring that peak down.
- **Castability on dense manifolds (#185).** `castability.prepare` welds vertices at 10 µm. On the sunflower's
  manifold, that fused 671 pinch-point vertex pairs that manifold3d keeps apart, leaving edges shared by 4–6
  faces. The 271.9 mm³ body was then rejected and every version read FAIL. `lighten.castability_verdict` now
  passes its manifold, and castability uses it only when repair-lite's solid differs from it by more than 1 %.
  No other file in these tables was affected.
- **Bracelet 91 (197 mm)** has long, thin rail triangles. Its surface seeds are thinned to one per 0.025 mm cell
  (183 M → 5 M points, 10 GB → 1.7 GB, `lighten._surface_points`). The other 39 files stay below the 20 M-point
  threshold and are computed without thinning.
- **Sculpted figures in production.** Since #123 (#77), `versions()` routes sculpted figures and solid signets
  to `engine/sculpt.py`: open back, vented reverse hollowing and feed-path checks
  (`analysis/SCULPT_LIGHTENING.md`). The tables here measure the `lighten.py` strategies alone, because the
  calibration passes its own field, which skips that routing.
- **Voxel pitch.** At 0.1 mm the cavity floor is faceted by ~0.1 mm. That face is hidden inside the open back.
- **Openwork is never added to a closed design.** `openwork_back` runs only when the reading says the design
  already has openwork.
- **The estimate needs more pairs**, especially heavy sculpted rings and non-rings. Every real job adds one: the
  exact grams of its mesh against its photo reading (regression suite, ledger #49).

## 7. Reproduce (cloud only; never the holdout)

```
# release training-data-v1 (never blind-holdout-v1/holdout_targets.zip); the mermaid .rar unpacked with unar
uv run python analysis/weight_variants/prepare_data.py <data_dir> <repaired>                 # cleaned STLs
WORKERS=2 uv run python analysis/weight_variants/calibrate_lighten.py <repaired> <out>       # all karats
for k in 18k 21k 22k 14k; do KARATS=$k WORKERS=1 uv run python analysis/weight_variants/calibrate_lighten.py \
    <repaired> <out> sunflower; done                       # 2.38 M faces: one karat per process (~9 GB each)
uv run python analysis/weight_variants/calibrate_estimate.py analysis/understanding/readings.json <out> <repaired>
uv run python analysis/weight_variants/report.py <out>                                      # the tables
uv run python analysis/weight_variants/images.py <repaired> <out> analysis/weight_variants/img <keys...>
```

- Per-file, per-karat results (volumes, strategies, all checks, castability verdicts):
  `weight_variants/lighten_results.jsonl`.
- Run time: about 2.5 h on 4 vCPU / 15 GB. Use 2 workers or fewer: three heavy files at once ran out of memory.
