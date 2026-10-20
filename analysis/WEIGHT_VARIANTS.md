# Two weight versions: "recommended" and "lightest possible" (ledger #40, #41)

> **Draft:** the tables below are from the first calibration run (provisional karat floors, castability stub). They are being regenerated with the gold-production floors and `engine/castability.py`.

Gold is expensive, so every design is offered in two builds, each with grams for the karat the customer picks:
- **18k, 21k or 22k** (rarely 14k)
- the way a designer quotes from a photo: "solid about X g; hollow about 3–4 g"

| Version | What it is | Module |
|---|---|---|
| **recommended** | the normal durable build, solid where designers make it solid. Thick masses that designers hollow (signets, big solid heads) get a back scoop with durable walls (1.2–1.4 mm) | `engine/lighten.py` (`versions`, version `"recommended"`) |
| **lightest possible** | gold removed only where it is safe, using only methods the designers' production files use, walls at the karat floor | `engine/lighten.py` (version `"lightest"`) |
| **grams before any 3D** | ranges for both versions from the photo reading (DesignSpec) and the ordered size | `engine/weight.py` `estimate()` |
| **exact grams** | manifold3d union volume × karat density | `engine/weight.py` `exact()`, `weight_g()` |

## 1. How the lightest version removes gold (and why it is safe)

Only the methods found in the designers' production-proven files are used. Sources:
- `CONVENTIONS.md` §1, §2, §4
- `pairs/GROUP_figurative.md` §4.5
- `pairs/GROUP_classic.md`
- `E_earrings_figurative_casting/notes.md` §4 (hollowing table)

| Strategy | What it does | Designer evidence | Used for |
|---|---|---|---|
| `open_back` | U-channel scooped from the concealed side (finger bore / body side). A wall stays under every visible face and rails stay along the side faces; the ring's bottom **sizing segment** (60°) stays solid. The channel must have a straight line of sight to the concealed side (no undercuts: investment fills it, a polisher reaches it) and must be ≥ `min_depth` deep | panther open back channel 1.5–2.0, rails 1.0–1.6; signets hollowed from the back (Rg112 1.6 / plate 1.4, Stark 1.65 / 1.25); mermaid sizing segment + rails; pendants with open backs | rings, pendants, earrings |
| `hollow_vented` | sealed-profile core with ≥ 2 vents (Ø 0.8) drilled out through the concealed side, at opposite ends of each cavity. A cavity that cannot be vented is not cut | hollow links: 91 (0.25 wall + vents), 20 (0.31–0.40 wall, genus 18); CONVENTIONS §4 resin floor: vents ≥ 0.8 | links (chain/curb/link piece types) |
| `openwork_back` | cavity behind a 0.6 liner on the concealed side, with Ø 1.6 windows pierced **only through that liner** (visible faces are never pierced) | pavedome boxes on a 0.6 liner vented by holes; open windows under stones (ADCAD-323) | alternative when a back liner is wanted |
| thinning to the karat floor | the wall left under visible faces **is** the karat floor, so every scoop thins heads, walls and shank sides down to that floor and no further. Parts thinner than floor + `min_depth` (prongs, beads, filigree, fashion shanks ≤ 1.4) are never touched. For the parametric shank, `shank_floor(karat, style)` gives `engine/shank.py` its lightest section | CONVENTIONS §2 (shank ≥ 1.0 fashion, 1.7 classic), §4 (floors) | all |

**Karat floors (PROVISIONAL** until `knowledge/expert/gold_production/` lands; the gold-production agent is adding the
karat tables). Higher karat means softer gold, so walls are thicker:

| karat | lightest: wall under visible faces | lightest: rails | recommended: wall / rails |
|---|---|---|---|
| 14k | 0.60 | 0.80 | 1.20 / 1.20 |
| 18k | 0.70 | 0.90 | 1.25 / 1.25 |
| 21k | 0.85 | 1.00 | 1.35 / 1.30 |
| 22k | 1.00 | 1.10 | 1.40 / 1.40 |

The range is the brief's "wall about 0.6–1.2 by karat":
- 0.6 = the a1 pavé tiles in 18k
- 1.0–1.2 = the CONVENTIONS policy for big figures
- the recommended walls = signet plates 1.25–1.4

Minimum depth to cut is 0.5 (lightest) or 1.0 (recommended, so only real masses, like the designers' 1.55–1.65
signet cavities).

**How it works (deterministic):**
1. Classify every face as visible or concealed:
   - **Ring:** a face is concealed if it faces the axis within 0.3 mm of the *local* bore radius (per 2°; bores
     are not round), or if metal hides it along the finger axis on both sides (the inside of an existing open
     back).
   - **Flat piece:** a face is concealed if it faces the body (the flatter side of the thinnest axis).
2. Voxelise the solid (pitch 0.1 mm, ≤ 30 M voxels). Compute the Euclidean distance to densely sampled visible
   faces.
3. The cavity is every voxel farther than wall (+ one voxel of margin) from every visible face. It then gets the
   line-of-sight filter, a morphological opening (ball Ø = `min_depth`), and the drop of cavities that are tiny
   or don't open.
4. Cavity → manifold (`Manifold.level_set`), then `metal − cavity`. Outside the cavity the surface is the
   input's own triangles, so **the visible design is bit-identical**.
5. Checks; any failure falls back to the unchanged metal:
   - every new wall is ≥ the floor from the visible faces (measured off the cavity vertices)
   - manifold, no new bodies, no new sealed void
   - castability not made worse: `engine/castability.py` when it is merged; until then a stub that checks
     manifoldness and sealed voids only

## 2. Calibration on the training designer STLs (release `training-data-v1`)

Method:
- **Files:** 38 of 39 STLs (29 photo pairs and 10 designer files without photos). Not included:
  - the mermaid: it ships as a `.rar`, and no unrar tool is in the container
  - d_91 (the 197 mm hollow-link bracelet): see §5
- **Cleaning:** each file was cleaned by `engine/repair.py` (the draft in the repair PR), then `versions()` ran per
  karat.
- **Scripts:** `weight_variants/calibrate_lighten.py`, then `weight_variants/report.py`.
- **"Designer build"** is how the analysts found the file was built (`*/notes.md`, `pairs/GROUP_*.md`).

### Per file: grams per karat (recommended → lightest), 18k saving, strategy, checks

| file | designer build | designer 18k g | 18k rec → light | 21k rec → light | 22k rec → light | 14k rec → light | saved (18k) | lightest by | checks | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| rg154 | thin fashion, openwork | 1.60 | 1.60 → 1.60 | 1.77 → 1.77 | 1.84 → 1.84 | 1.34 → 1.34 | 0.0% | open_back | pass | ≈ lightest ✓ |
| rg158 | thin fashion | 1.71 | 1.71 → 1.71 | 1.89 → 1.89 | 1.96 → 1.96 | 1.43 → 1.43 | 0.0% | open_back | pass | ≈ lightest ✓ |
| rg168 | thin fashion | 1.85 | 1.85 → 1.85 | 2.05 → 2.05 | 2.13 → 2.13 | 1.56 → 1.56 | 0.0% | open_back | pass | ≈ lightest ✓ |
| rg173 | thin fashion | 1.33 | 1.33 → 1.33 | 1.47 → 1.47 | 1.53 → 1.53 | 1.11 → 1.11 | 0.0% | open_back | pass (input already fails stub) | ≈ lightest ✓ |
| rg180 | thin fashion | 1.98 | 1.98 → 1.98 | 2.18 → 2.18 | 2.27 → 2.27 | 1.66 → 1.66 | 0.0% | open_back | pass | ≈ lightest ✓ |
| rg188 | thin fashion | 2.01 | 2.01 → 2.01 | 2.22 → 2.22 | 2.31 → 2.31 | 1.69 → 1.69 | 0.0% | open_back | pass | ≈ lightest ✓ |
| rg190 | thin wire | 1.48 | 1.48 → 1.48 | 1.64 → 1.64 | 1.70 → 1.70 | 1.24 → 1.24 | 0.0% | open_back | pass | ≈ lightest ✓ |
| rg193 | thin fashion | 1.67 | 1.67 → 1.67 | 1.84 → 1.84 | 1.92 → 1.92 | 1.40 → 1.40 | 0.0% | open_back | pass | ≈ lightest ✓ |
| rg230 | thin wire | 1.23 | 1.23 → 1.23 | 1.36 → 1.36 | 1.42 → 1.42 | 1.03 → 1.03 | 0.0% | open_back | pass | ≈ lightest ✓ |
| ring008 | openwork pavé cocktail | 1.36 | 1.36 → 1.36 | 1.50 → 1.50 | 1.56 → 1.56 | 1.14 → 1.14 | 0.0% | open_back | pass | ≈ lightest ✓ |
| ring021 | solid solitaire shank 3.4 × 2.1 | 8.36 | 8.36 → 7.28 | 9.22 → 8.36 | 9.60 → 8.99 | 7.01 → 5.86 | 12.9% | open_back | pass (input already fails stub) | = recommended ✓ |
| rg112 | signet, hollow back 1.6 | 7.16 | 7.16 → 7.14 | 7.90 → 7.90 | 8.22 → 8.22 | 6.00 → 5.87 | 0.2% | open_back | pass | ≈ lightest ✓ |
| fivestone | solid bar shank 2.8 × 1.7 | 3.64 | 3.64 → 3.47 | 4.02 → 4.02 | 4.18 → 4.18 | 3.06 → 2.78 | 4.7% | open_back | pass | = recommended ✓ |
| adcad323 | solid shared-prong blocks | 4.55 | 4.55 → 4.46 | 5.02 → 5.02 | 5.23 → 5.23 | 3.82 → 3.63 | 2.0% | open_back | pass | = recommended ✓ |
| stark | signet, hollow back 1.65 | 15.48 | 15.48 → 12.65 | 17.07 → 14.94 | 17.77 → 16.79 | 12.98 → 9.93 | 18.2% | open_back | pass | designer 18% above lightest |
| r46 | solid tapered shank 5.8 wide | 9.12 | 9.12 → 7.78 | 10.07 → 8.94 | 10.48 → 9.61 | 7.65 → 6.31 | 14.7% | open_back | pass | = recommended ✓ |
| dragon | solid core 4–5 mm (not hollowed) | 25.05 | 17.89 → 14.21 | 20.32 → 16.72 | 21.54 → 18.42 | 14.79 → 11.24 | 20.6% | open_back | pass (input already fails stub) | recommended scoops 29% (designer left solid) |
| panther | open back channel 1.5–2.0 | 15.26 | 15.26 → 14.80 | 16.83 → 16.49 | 17.52 → 17.33 | 12.80 → 12.29 | 3.0% | open_back | pass | ≈ lightest ✓ |
| pavedome | hollow tile boxes on a 0.6 liner | 6.41 | 6.41 → 6.41 | 7.07 → 7.07 | 7.36 → 7.36 | 5.38 → 5.38 | 0.0% | open_back | pass | ≈ lightest ✓ |
| scrollband | solid wall 0.75–1.4 | 8.61 | 8.61 → 8.61 | 9.50 → 9.50 | 9.89 → 9.89 | 7.23 → 7.23 | 0.0% | open_back | pass | = recommended ✓ |
| sunflower | openwork filigree | 4.21 | 4.21 → 4.21 | 4.64 → 4.64 | 4.84 → 4.84 | 3.53 → 3.53 | 0.0% | open_back | pass (input already fails stub) | ≈ lightest ✓ |
| crossrod | solid Ø2 rods | 21.25 | 21.25 → 21.22 | 23.44 → 23.44 | 24.40 → 24.40 | 17.82 → 17.77 | 0.1% | open_back | pass | = recommended ✓ |
| earring122 | filigree lace | 1.67 | 1.67 → 1.67 | 1.85 → 1.85 | 1.92 → 1.92 | 1.40 → 1.40 | 0.0% | open_back | pass | ≈ lightest ✓ |
| glbr0013 | open-gallery line links | 10.11 | 10.11 → 10.11 | 11.16 → 11.16 | 11.62 → 11.62 | 8.48 → 8.48 | 0.0% | hollow_vented | pass | ≈ lightest ✓ |
| glbr0020 | open frames | 3.55 | 3.55 → 3.55 | 3.91 → 3.91 | 4.07 → 4.07 | 2.98 → 2.98 | 0.0% | open_back | pass | ≈ lightest ✓ |
| glbr0031 | open-seat tennis links | 30.86 | 30.86 → 30.83 | 34.04 → 34.04 | 35.44 → 35.44 | 25.88 → 25.81 | 0.1% | open_back | pass | ≈ lightest ✓ |
| gpd0006 | openwork head, open back | 1.14 | 1.14 → 1.14 | 1.26 → 1.26 | 1.31 → 1.31 | 0.96 → 0.96 | 0.0% | open_back | pass | ≈ lightest ✓ |
| neck10010 | open back | 1.57 | 1.57 → 1.57 | 1.73 → 1.73 | 1.80 → 1.80 | 1.32 → 1.32 | 0.0% | open_back | pass | ≈ lightest ✓ |
| d_011 | filigree cocktail | 13.78 | 13.78 → 13.76 | 15.20 → 15.20 | 15.83 → 15.83 | 11.56 → 11.53 | 0.1% | open_back | pass | ≈ lightest ✓ |
| d_5_7 | lattice dome | 7.07 | 7.07 → 7.07 | 7.80 → 7.80 | 8.12 → 8.12 | 5.93 → 5.93 | 0.0% | open_back | pass | ≈ lightest ✓ |
| d_takim6r | filigree | 4.76 | 4.76 → 4.76 | 5.25 → 5.25 | 5.46 → 5.46 | 3.99 → 3.97 | 0.0% | open_back | pass | ≈ lightest ✓ |
| d_1kocanli | filigree | 4.12 | 4.12 → 4.12 | 4.54 → 4.54 | 4.73 → 4.73 | 3.45 → 3.45 | 0.0% | open_back | pass | ≈ lightest ✓ |
| d_20 | hollow heads, hollow vented link | 10.57 | 10.57 → 10.57 | 11.67 → 11.67 | 12.14 → 12.14 | 8.87 → 8.87 | 0.0% | hollow_vented | pass (input already fails stub) | ≈ lightest ✓ |
| d_50 | pavé plates 0.40 | 13.52 | 13.52 → 13.52 | 14.91 → 14.91 | 15.52 → 15.52 | 11.34 → 11.34 | 0.0% | open_back | pass (input already fails stub) | ≈ lightest ✓ |
| d_51 | pavé plates 0.40 | 13.82 | 13.82 → 13.82 | 15.24 → 15.24 | 15.87 → 15.87 | 11.59 → 11.59 | 0.0% | open_back | pass (input already fails stub) | ≈ lightest ✓ |
| d_91 | hollow vented links + rails | 55.2 (A2 notes) | – | – | – | – | – | – | not finished (§5) | – |
| d_ee1 | hollow bangle, open wrist side | 16.19 | 16.19 → 16.19 | 17.86 → 17.86 | 18.59 → 18.59 | 13.58 → 13.58 | 0.0% | open_back | pass | ≈ lightest ✓ |
| d_ee2 | hollow bangle, open wrist side | 15.51 | 15.51 → 15.51 | 17.11 → 17.11 | 17.82 → 17.82 | 13.01 → 13.01 | 0.0% | open_back | pass | ≈ lightest ✓ |
| d_takim6 | filigree cuff | 17.82 | 17.82 → 17.82 | 19.66 → 19.66 | 20.46 → 20.46 | 14.95 → 14.95 | 0.0% | open_back | pass | ≈ lightest ✓ |

- designer-light files: 31; lightest within 10% of the designer file: 30
- designer-solid files: 7; lightest within 10% of the designer file: 4

### What the calibration shows

**1. Files the designers already lightened come out at "lightest" (30 of 31).**
- Thin fashion rings, filigree, lattice and openwork, open-backed pendants, the hollow bangles and links, and the
  panther's open back channel all give 0–3 % more saving.
- The hollow-back signet Rg112 gives 0.2 %.
- **Stark** is the exception (18 % more at 18k). Its back hollow leaves a 1.25 plate. That is the engine's
  *recommended* wall, and the lightest 18k floor (0.7) goes deeper. So Stark ≈ our **recommended**, which is how
  a designer would build the durable version.

**2. Files the designers left solid stay solid in "recommended"** (ring021, five-stone, ADCAD-323, r46, scroll band,
crossrod). The one exception is the **dragon**:
- Its 4–5 mm solid core is the case CONVENTIONS §1 and the figurative notes flag: "at about 22 g in 18k it would
  need back-hollowing for production".
- The recommended version scoops it like a signet: 25.1 → 17.9 g in 18k.
- The lightest goes to 14.2 g in 18k.

**3. Where lightest saves gold on solid builds:** 13–21 % at 18k:
- ring021 −12.9 %
- r46 −14.7 %
- Stark −18.2 %
- dragon −20.6 %

Thin solid builds save little or nothing (five-stone 4.7 %, ADCAD 2 %, scroll band 0 %), because their walls are
already close to the floor. Savings fall as the karat rises (thicker floors); at 21k/22k the thin solid builds save
nothing.

**4. Castability.**
- Every result passes every check, in every karat. No lightening made the stub verdict worse.
- 7 inputs already fail the stub because the repaired designer file has sealed internal voids (rg173, ring021,
  dragon, sunflower, d_20, d_50, d_51; a repair issue, reported here and left to `engine/repair.py`).
- The stub only checks manifoldness and sealed voids. The full verdict comes when `engine/castability.py` merges.
  `lighten.castability_verdict` already calls it if it exists, and lightening may never make it worse.

### Before / after (18k)

Each image shows designer | recommended | lightest:
- **Row 1:** front ¾, which must not change.
- **Row 2:** back / inside, where gold comes out.
- **Rows 3–4:** two sections, removed gold in red (the result's outline is drawn in black).

| | |
|---|---|
| ![dragon](weight_variants/img/dragon.png) | ![stark](weight_variants/img/stark.png) |
| dragon: designer solid → recommended back scoop → lightest | Stark: designer hollow back = recommended; lightest deepens it |
| ![r46](weight_variants/img/r46.png) | ![ring021](weight_variants/img/ring021.png) |
| r46: U-channel along the shank sides, rails and sizing segment kept | ring021: same on a classic solitaire shank |
| ![panther](weight_variants/img/panther.png) | ![rg112](weight_variants/img/rg112.png) |
| panther: already open-backed, 3 % more | Rg112: already hollow-backed, 0.2 % more |
| ![pavedome](weight_variants/img/pavedome.png) | ![crossrod](weight_variants/img/crossrod.png) |
| pavedome: hollow tiles, nothing more to take | crossrod: solid Ø2 rods stay solid (as the designer built them) |

![fivestone](weight_variants/img/fivestone.png)

## 3. Early estimate from the photo (before any 3D)

The inputs and the truth:
- **Input:** the **blind** photo readings (`analysis/understanding/readings.json`, PR "Phase 2: photo
  understanding"), read from photos only, plus the size the designer built.
- **Size:** ring ID from the pair files / GROUP_figurative; the largest dimension for pendants and earrings.
  Line bracelets are assumed 180 mm, because their STLs are laid out flat and no file records the length.
- **Truth:** the recommended and lightest volumes measured above.
- **Holdout:** H1–H7 are never used.
- **Script:** `weight_variants/calibrate_estimate.py`, which writes `weight_variants/estimate_calibration.json`.

The model:
- **Rings (n = 21):** `log V = log(ID) + 2.25 + 0.561·width_class − 0.543·openwork` (ridge, λ by leave-one-out).
  - The size exponent is fixed at 1: the band length is ∝ ID, and the training sizes are too clustered to fit it.
  - Head height, centre stone size and a solid-mass flag were tried and did **not** lower the leave-one-out error.
- **Lightest:** recommended × (1 − mean saving of its construction class), with the range down to the largest
  saving seen:
  - **solid** (n = 13): 18k mean 5.5 %, max 20.6 %
  - **light** (n = 15): ≈ 0
- **Non-rings:**
  - pendants and earrings: V = k·H³
  - line bracelets: V = c·L·(stone + 1.5)²
  - station bracelets: the fixed cast part

**Error (leave-one-out, recommended volume):**

| | n | median abs. error | p90 abs. error | in the quoted range |
|---|---|---|---|---|
| rings, this model | 21 | **34 %** | 92 % | 81 % (range = 10th–90th percentile of the residuals: −53 % … +92 %) |
| rings, size only (baseline) | 21 | 64 % | | |
| pendants / earrings / bracelets | 7 | 54–590 % per piece | | indicative only |

Reading it honestly:
- **Rings:** the photo gives the order of magnitude, about ±⅓ typically, which is a designer's "about 3–4 g" level.
  It misses big on the heavy figurative/signet rings (dragon −66 %, panther −48 %, Stark −47 %) and on the
  filigree sunflower (+164 %).
- **Non-rings:** too few pairs, too different in kind; the estimate is indicative only.
- **The exact grams always come from the mesh** (`weight.exact`) once the 3D exists, and that is what the spec sheet
  and the customer's final quote use.
- **The next lever is more training pairs**, not more features.

Example quote (very wide signet at US 7, from `weight.quote_text(weight.estimate(spec, 7))`):

```
18k: recommended ≈ 13.7 g (6.5–26.3); lightest ≈ 13.0 g (5.2–26.3)
21k: recommended ≈ 15.1 g (7.2–29.0); lightest ≈ 14.5 g (5.9–29.0)
22k: recommended ≈ 15.8 g (7.5–30.2); lightest ≈ 15.3 g (6.4–30.2)
14k: recommended ≈ 11.5 g (5.5–22.1); lightest ≈ 10.7 g (4.2–22.1)
```

### Early estimate (photo reading + size) vs measured, leave-one-out

| pair | type | class | size mm (source) | true rec 18k g | est. rec 18k g | error | true light 18k g | est. light 18k g | error |
|---|---|---|---|---|---|---|---|---|---|
| rg154 | ring.fashion.motif | light | 17.01 (inscribed bore) | 1.60 | 1.43 | -10% | 1.60 | 1.43 | -11% |
| rg158 | ring.fashion.motif | light | 16.64 (inscribed bore) | 1.71 | 2.58 | +51% | 1.71 | 2.57 | +50% |
| rg168 | ring.halo | light | 17.17 (inscribed bore) | 1.85 | 2.65 | +43% | 1.85 | 2.64 | +42% |
| rg173 | ring.bypass | light | 16.88 (inscribed bore) | 1.33 | 2.80 | +111% | 1.33 | 2.79 | +110% |
| rg180 | ring.cluster | light | 17.17 (inscribed bore) | 1.98 | 2.63 | +33% | 1.98 | 2.63 | +33% |
| rg188 | ring.cluster | light | 17.13 (inscribed bore) | 2.01 | 2.63 | +30% | 2.01 | 2.62 | +30% |
| rg190 | ring.fashion.wire | light | 16.53 (inscribed bore) | 1.48 | 1.40 | -6% | 1.48 | 1.40 | -6% |
| rg193 | ring.fashion.motif | light | 17.16 (inscribed bore) | 1.67 | 1.44 | -14% | 1.67 | 1.43 | -14% |
| rg230 | ring.fashion.wire | light | 17.11 (inscribed bore) | 1.23 | 1.50 | +22% | 1.23 | 1.49 | +21% |
| ring008 | ring.cocktail | light | 18.53 (pair json) | 1.36 | 2.96 | +118% | 1.36 | 2.95 | +117% |
| ring021 | ring.solitaire | solid | 19.81 (pair json) | 8.36 | 4.85 | -42% | 7.28 | 4.58 | -37% |
| rg112 | ring.signet | solid | 18.16 (pair json) | 7.16 | 8.35 | +17% | 7.14 | 7.89 | +10% |
| fivestone | ring.five_stone | light | 17.33 (pair json) | 3.64 | 2.38 | -35% | 3.47 | 2.37 | -32% |
| adcad323 | ring.eternity.half | solid | 18.15 (pair json) | 4.55 | 4.69 | +3% | 4.46 | 4.43 | -1% |
| stark | ring.signet.mens | solid | 19.47 (pair json) | 15.48 | 8.18 | -47% | 12.65 | 7.73 | -39% |
| r46 | ring.cocktail | solid | 17.99 (pair json) | 9.12 | 8.01 | -12% | 7.78 | 7.57 | -3% |
| dragon | ring.signet | solid | 17.32 (GROUP_figurative) | 17.89 | 6.06 | -66% | 14.21 | 5.73 | -60% |
| panther | ring.figurative | solid | 18.97 (GROUP_figurative) | 15.26 | 7.95 | -48% | 14.80 | 7.52 | -49% |
| pavedome | ring.cocktail.dome | light | 16.56 (GROUP_figurative) | 6.41 | 2.27 | -65% | 6.41 | 2.27 | -65% |
| scrollband | ring.band.wide | solid | 18.94 (GROUP_figurative) | 8.61 | 17.54 | +104% | 8.61 | 16.57 | +92% |
| sunflower | ring.figurative | light | 18.93 (GROUP_figurative) | 4.21 | 11.14 | +164% | 4.21 | 11.10 | +164% |
| crossrod | pendant.geometric | solid | 29.55 (largest dimension) | 21.25 | 3.96 | -81% | 21.22 | 3.74 | -82% |
| earring122 | earring.drop | light | 31.22 (largest dimension) | 1.67 | 11.50 | +587% | 1.67 | 11.47 | +585% |
| glbr0013 | bracelet.line.bar_link | solid | 180.0 (standard length (assumed)) | 10.11 | 22.09 | +118% | 10.11 | 20.88 | +106% |
| glbr0020 | bracelet.station | solid | 60.21 (largest dimension) | 3.55 | 3.55 | +0% | 3.55 | 3.35 | -6% |
| glbr0031 | bracelet.tennis | solid | 180.0 (standard length (assumed)) | 30.86 | 14.13 | -54% | 30.83 | 13.35 | -57% |
| gpd0006 | pendant.solitaire | solid | 10.96 (largest dimension) | 1.14 | 0.20 | -83% | 1.14 | 0.19 | -84% |
| neck10010 | pendant.charm.key | light | 27.49 (largest dimension) | 1.57 | 7.06 | +349% | 1.57 | 7.04 | +348% |


## 4. Densities

`knowledge/reference/metal_densities.csv`:
- **18k 15.5, 22k 17.8, 14k 13.0**: as before.
- **21k (875) 17.1**: new row.
  - No supplier sheet with a measured 21k density was found.
  - Derived by the rule of mixtures from element densities (CRC) over the 875 alloys in use, range 16.85–17.26.
    The copper-rich Gulf alloy gives 17.02.
  - The same rule reproduces the table's 18k and 22k rows within 0.3 %.
  - The gold-production agent is adding a full karat/colour table, which supersedes this row.
- **21k and 22k rose/white:** no row exists yet, so `weight.density` falls back to yellow for them.

## 5. Limits and follow-ups

- **Karat floors are provisional** (CONVENTIONS floors) until `knowledge/expert/gold_production/` lands. Update
  `lighten.KARAT_FLOORS` / `RECOMMENDED` from it.
- **Castability is a stub** (manifold + sealed voids) until `engine/castability.py` merges. `castability_verdict`
  calls the real module when it exists; re-run `calibrate_lighten.py` then.
- **d_91** (197 mm hollow-link bracelet, 3,560 mm³, 57.5 g designer 18k): the run did not finish in this session's
  time budget. Its links are already hollow and vented (A2 notes), so the expected result is "≈ lightest".
- **Mermaid:** not run (`.rar` archive; no unrar tool in the container).
- **Voxel pitch.** At 0.1 mm the cavity floor is faceted at ~0.1 mm. It is hidden, inside the open back. Loose
  specks ≪ 0.01 mm³ where a channel mouth meets a curved bore are dropped (reported per run, capped at 0.5 % of
  the volume).
- **Openwork on visible faces is never added.** "Openwork where the design allows" is applied only to concealed
  liners (`openwork_back`). Piercing a visible face would change the design.

## 6. Reproduce

```
# training data: release training-data-v1 (never holdout_targets.zip)
uv run python <repair draft> ...                                    # cleaned STLs → <repaired>/<key>.stl
uv run python analysis/weight_variants/calibrate_lighten.py <repaired> <out>      # lighten, all karats
uv run python analysis/weight_variants/calibrate_estimate.py analysis/understanding/readings.json <out> <repaired>
uv run python analysis/weight_variants/report.py <out>                           # the tables above
uv run python analysis/weight_variants/images.py <repaired> <out> analysis/weight_variants/img <keys...>
```

Ran in a cloud session (4 vCPU), about 2 h for lighten on 38 files.
