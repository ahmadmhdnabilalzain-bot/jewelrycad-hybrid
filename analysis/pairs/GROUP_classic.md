# GROUP classic: photo + ring size → STL playbook (classic, solitaire, signet, row rings)

Seven decoded pairs: `ring008`, `ring021`, `rg112`, `fivestone`, `adcad323`, `stark`, `r46`. Each has `<id>.json` and `<id>.md`.

Measurements:
- Scripts are in `scripts_classic/`, outputs in `scripts_classic/out/`:
  - `pair_measure.py`: ID, section profile, top and underside height maps, see-through holes, peaks.
  - `blobs.py`: pins, beads and prong tips.
  - `levels.py`: plate, engraving and cavity levels.
  - `shells.py`, `adcad_pitch.py`: per-shell roles and angular pitch.
  - `json2md.py`: renders the `.md` from the `.json`.
- All values are in mm. "Above finger" means radial distance above the bore at the top of the ring.

## 1. The procedure the designers follow (inferred from 7 pairs)

1. **Classify the archetype from the photo.** The archetype fixes the shank template, the head template and the hidden construction. See the table in section 2.
2. **Bore first.** ID = 11.63 + 0.8128·US. The bore is a flat cylinder in 7/7 files: comfort dome is 0.00–0.11, so it is never a comfort fit.
3. **Find the scale anchor:**
   - **If the stones are calibrated** (Five-Stone 1.5 rounds, ADCAD 3.6×2.6 emeralds), the stone sets the head: head W = stone W + 2 × (0.45–0.6), and stone pitch = stone + 0.4 (rounds) or stone + 0 (shared prongs).
   - **If there are no stones, or the stone is huge**, every dimension is a proportion of the ID (section 3), read off the photo against the visible bore.
4. **Shank:** sweep a section around the bore. Then either keep it constant (Ring021, Five-Stone) or loft it wider and thicker toward the head (ADCAD 1.7×, R46 1.45×, Stark 2.3×, Rg112 6×).
5. **Head:** build it from primitives at the top, aligned to the head axis (radial). Lay the long axis of a fancy stone **along the band** for a row (ADCAD) and **along the finger** for a big solitaire (R46).
6. **Add the hidden construction the photo can't show:** signet hollow back, see-through windows or blind seats, gallery clearance, and a collet flush with the bore.
7. **Remove the stones.** No stone is modelled in any of the 7 files. Only seats, cradles, prongs and beads remain.
8. **Union and check thin features:**
   - ADCAD: 12 shells left un-booleaned.
   - Stark: 26 crenel boxes left un-booleaned.
   - R46: two separate files.
   - Ring008: 0.2 necks.
   - Stark: 0.25 crenels.

## 2. Archetype table (measured)

| pair | archetype | ID | bottom W × T | head (circumf × axial) | head top above finger | hidden construction |
|---|---|---|---|---|---|---|
| ring008 | wire ring with an open eye frame and a pin grid | 18.53 | 1.00 × 1.10 D | 10.0 × 8.83 eye | 1.37 | 36 radial pins Ø0.70 (pitch 0.92) from the bore outward; 2 tie bars; 23 see-through gaps |
| ring021 | flat band with a tulip/claw head (no stone) | 19.81 | 3.39 × 2.09 rect, constant | 8.56 × 8.56 | 8.45 | shoulders leave the bore at ±30°, open arch; gallery ring Ø1.1 wire 0.55 above the finger; 4 inner posts would block a stone |
| rg112 | oval signet, engraved | 18.16 | 1.66 × 1.70 (pinch 1.45 at 30°) | table 12.5 × 10.0 | 3.0 at the table centre | hollow back 11.6 × 5.8 × 1.6 deep; plate 1.4; engraving recessed 0.5 (not pierced); bore relief channel |
| fivestone | straight bar, 5 bead-set rounds | 17.33 | 2.80 × 1.70 constant | bar 10.7 × 2.80 | 1.83 rail, 2.1 beads | blind seats, 1.2 metal under the stones; waist T 0.89 beside the bar |
| adcad323 | shared-prong half-eternity, 6 emerald cuts | 18.15 | 2.07 × 1.76 → 3.55 | 104° arc × 3.55 | 3.97 | 6 seat units (17.4° pitch) with a window under each stone + 5 U prong bars; open C-shank ends = end prongs |
| stark | men's signet with crenels and relief | 19.47 | 5.01 × 1.58 → 11.75 | 11.7 × 10.0 crenel ring | ~3.5 crenels (4.56 at the corners) | hollow back 8.6 × 1.65; plate 1.25; uniform-scale size series |
| r46 | split shank + pear filigree basket | 17.99 | 4.0 × 1.74 → 5.78 | 15.5 × 20.8 (pear along the finger) | 7.95 | separate head file; collet bottom flush with the bore in a 45° gap; 2 scroll tiers |

## 3. Proportions for recovering mm from a photo with no ruler

| ratio | values | use |
|---|---|---|
| bottom W / ID | wire 0.054 · signet women's 0.092 · row band 0.114–0.16 · solitaire flat band 0.171 · R46 0.22 · men's signet 0.257 | pick by archetype, then sanity-check against the photo's band-to-bore ratio |
| bottom T / ID | 0.081–0.106 (T 1.10–2.09) | default T 1.7 for women's rings |
| head width (axial) / ID | eye 0.48 · signet 0.55–0.60 · tulip 0.43 · pear basket 1.15 (incl. scrolls) | |
| head height above finger / ID | wire 0.07 · bar 0.11 · signet table 0.15–0.17 · row 0.22 · tulip/pear 0.43–0.44 | |
| stone / band | Five-Stone: stone Ø = 0.54 × band W · ADCAD: stone W = 1.26 × bottom W · R46: stone W ≈ 2.8 × bottom W | count stones in the photo, choose the calibrated size, then derive the band |
| head W / stone W | 1.36 (ADCAD, east-west emerald) · channel 1.07 (Five-Stone) | |

## 4. Rules checked against `CONVENTIONS.md`

Confirmed:
- §1 Stones are never modelled.
- §2 Flat inside.
- §2 Signets are hollowed from the back. Measured depth: 1.6 (Rg112), 1.65 (Stark 195).
- §3 Five-Stone has blind seats.
- §2 Gallery wire under a solitaire is ≈1.1, 0.55 above the finger (Ring021).

**Corrections to earlier group-D notes:**
- **Ring021 has 12 claws, not about 10.** It is a stoneless tulip. Four inner posts reach 4.9 above the finger, so the pavilion of any stone seated at the claw knuckles (Ø≈5.2) would collide with them. Do not learn "girdle seat ≈ 1 ct" from this file.
- **R46 pear is ≈16 × 11.3, not 9 × 13.5.** The round prongs (inner faces ±5.65) and the tip V-plate (+8.2) grip the girdle. The 12.7 × 6.4 collet opening is a light hole, not the stone outline. The pear's long axis runs along the finger axis.
- **ADCAD-323 stones lie along the band (3.6 of arc per 17.4°), with 2.6 across a 3.55 head.** The structure is one seat block per stone, each with a window, plus one U prong bar per joint. The shank ends act as the last prongs.
- **Ring008 pins are Ø0.70 at 0.92 pitch, 36 of them in a 45°-rotated 6×6 grid.** They are radial rods starting at the bore. They have no bores or seats, so they are decorative, not tube settings.
- **Five-Stone adds a concave waist:** T drops to 0.89 at ±45° from the top, beside the straight flat-chord bar. Prefer ≥ 1.0 there.

## 5. Generalisable rules, by archetype

| archetype | shank | head | hidden construction |
|---|---|---|---|
| Wire/eye | 1.0 × 1.1 D wire; fork at ±30° | eye ≈ 0.48 ID wide; infill pins Ø 0.7 × wire, pitch 1.3 × Ø, ≥ 2 ties | pins run from the bore; necks ≥ 0.3 (designer had 0.2) |
| Flat-band solitaire / tulip | 3.4 × 2.1 rect, constant; shoulders leave the bore at ±30° and rise straight to ~3 above the finger | head Ø ≈ height ≈ 0.43 ID; claws Ø1.0 with Ø1.0 balls; 4 singles + 4 pairs = 12 | gallery ring 0.55 above the finger; open underneath |
| Bar / channel row | 2.8 × 1.7 constant | straight chord bar = n × (stone + 0.4) + 1.2; channel = stone + 0.1; rails 0.55; beads Ø 0.37 × stone, 2 per gap | blind seat 1.2 floor for melee ≤ 1.5 |
| Shared-prong row | 2.07 × 1.76 bottom → head W at ±50°; open C | head W = stone W + 0.95; one block per stone at pitch = stone L / r_girdle; one U prong bar per joint; tips ~4 above the finger | window under each stone; culet ≥ 0.8 above the finger |
| Signet (oval / octagon) | W 0.09–0.26 ID, T ≈ 0.09 ID, lofted to head width | table 0.55–0.60 ID wide, 0.15–0.17 ID above the finger; engraving or relief ≤ 0.5 | cavity depth ≈ bottom T (1.6); plate 1.25–1.4; ≥ 0.9 under the engraving |
| Big fancy solitaire | domed 4.0 × 1.74, widening 1.45× to the open ends; gap ≈ 45° | collet wall 0.8, splay 10°, 1.7 tall; 2 round prongs Ø1.5 + a V-plate 1.6; scroll wire Ø0.9 in 2 tiers; tips ≈ 0.44 ID | collet bottom flush with the bore; head can be a separate part |

**Resizing:** regenerate the shank and keep the head rigid for every stone-set archetype. Uniform scale is allowed only for the signet archetype (Stark), within ±2 sizes, and the weight must be re-quoted (∝ k³).

## 6. Confidence

- **High:** IDs, shank sections, head extents, cavity depths and counts (claws 12, pins 36, beads 12, crenels 26, seat units 6). These come from direct measurement, and the PDFs agree to ±0.02.
- **Medium:**
  - Stark heights: the head-axis estimate was ~11° off, so I used the axial cut.
  - Five-Stone waist: the MIC centre is offset 0.5.
  - The role of each ADCAD shell.
- **Low to medium:** the R46 stone size, which has no PDF and is inferred from the prongs.
- **Not established:** whether Ring021 was meant to hold a stone.
- Every proportion is n = 1 per archetype. Treat them as starting priors, not laws.
