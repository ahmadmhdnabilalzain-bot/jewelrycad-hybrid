# Phase 4 results: non-ring categories (pendants, earrings, bracelets, bangles)

Run 2026-10-20 in a Claude Code cloud session (4 vCPU, 15 GB). Everything below is reproducible:

| step | command | output |
|---|---|---|
| calibration | `uv run python analysis/phase4/calibrate.py --orig <training_originals> --designer <training_designer_stl>` | `analysis/phase4/calibration.json` |
| blind, generate | `uv run python analysis/phase4/holdout_generate.py --tripo <phase0-tripo GLBs> --out <dir> --repair-dir <engine/repair.py>` | release `phase4-nonring`: `H*_cast.stl`, `H*_manifest.json`, packages |
| blind, reveal + score | Actions → `phase0` → stage `score-parts` (GitHub Actions) → `tools/score_parts.py` | release `phase4-nonring`: `H*.json`, `H*_parts_overlay.png` |
| self-checks | `engine/test_findings.py`, `test_bracelet.py`, `test_pendant.py`, `test_earring.py`, `tools/test_score_parts.py` | CI |

## 1. What was built

| module | what it makes | rules from |
|---|---|---|
| `engine/findings.py` | **bails:** rabbit-ear (V), flat ring on lugs, hidden tube, drop eye · **jump rings** (OD = ID + 2 × wire, aspect ≥ 1.43) · **ear posts** with 1–2 notches 2 mm from the tip + cast post seat · **French hook**, **lever-back** · **hinge knuckles** (odd count, pin hole, axial gap ≥ 0.3, clearance cutter for the other half) · **box clasp** (box + tongue, blade clears ≥ 0.3, stone-row frames on top) | CONVENTIONS §5, GROUP_nonring §3, `sizing_findings/` (vs_designer_files, earring_findings, findings.csv), `gold_production/engine_defaults.yaml` |
| `engine/bracelet.py` | **line bracelets:** one link repeated N = round((L − clasp) / pitch) times, never scaled; tab-in-eye hinge with ≥ 0.3 on every side; mixed shape cycles; flat grid layout for casting (3 columns like GLBR-0031, 5 like 0013) · **station bars:** fixed bar, groups of 3 on rivet pivots, terminal pins, chain per side = (L − bar − clasp) / 2 · **bangles/cuffs:** exact inner oval (medium 60.3 × 50.8, S/M/L by wrist), cuff gap 27.8, hinged halves with knuckles + box clasp, all gaps ≥ 0.3 | glbr0013/0020/0031, EE1/EE2, TAKIM 6, 91 |
| `engine/pendant.py` | attaches a bail to a repaired mesh (top of the piece, 0.3 overlap, one body); extra eyes for connectors; chain only on the spec sheet | gpd0006, neck10010, KOCANLı |
| `engine/earring.py` | cast drop eye + bought hook / lever-back, or cast post seat + bought post and back; **pairs**: mirrored when the piece is not self-symmetric, copied when it is; laid flat 3 mm apart | earring122, cast_vs_bought |

**Karat (ledger #38–42).** Structural parts the engine generates are max(designer value, designer value × karat
multiplier), rounded up to 0.05 (engine_defaults.yaml): at 22k a 0.80 ear post becomes 1.0, the 1.0 × 0.80
tennis tab 1.25 × 1.0 (the eye and the frame gap follow, so the 0.3 clearance holds), the 0.9 knuckle wall 1.25
and the 2.0 hinge pin 2.75. Filigree, pavé plates and decorative wire are never scaled. Spring parts (box-clasp
tongue, lever-back) carry the 21k/22k "not cast in conventional 22k" note.

**Cast or bought.** Bails, eyes, knuckles, box clasps, links and bars are cast (in the metal STL). Chains,
jump rings between parts, posts, backs, hooks, lever-backs and hinge pins are bought: built only for the 3DM
Findings layer and listed on the spec sheet with sizes and karat.

**Repair and castability.** `engine/repair.py` (PR #25) and `engine/castability.py` (PR #36) are not merged yet.
`pendant.py` / `earring.py` import them when present and refuse a non-manifold mesh otherwise; the blind run below
used `engine/repair.py` from PR #25 unchanged (`--repair-dir`). Nothing was re-implemented.

## 2. Calibration on the designer training files

Rules regenerated from scratch and compared with the designer files (release `training-data-v1`). "measured" =
measured here on the STL with manifold3d; otherwise the value comes from the analysts' notes (`analysis/pairs/`,
A1/A2/C notes). ✅/⚠️ = inside/outside the tolerance set for that row.

| design | what | designer | engine (regenerated) | Δ | note |
|---|---|---|---|---|---|
| GLBR-0031 | link volume (union) | 57.17 mm3 | 55.74 mm3 | -2.5 % | engine link carries a 1.81 trimmed tab; designer ships the 6.93 stock tab |
| GLBR-0031 | link across (Y) | 6.06 | 6.19 | +2.1 % ✅ |  |
| GLBR-0031 | link height (Z) | 6.17 | 6.2 | +0.5 % ✅ |  |
| GLBR-0031 | top frame along × across | 5.07 × 5.85 | 5.07 × 5.85 |  |  |
| GLBR-0031 | tab section | 1.00 × 0.80 | 1.00 × 0.80 |  |  |
| GLBR-0031 | eye hole | 1.00 × 0.80 (line-to-line) | 1.60 × 1.40 |  | engine adds 0.3 per side (CONVENTIONS §5) |
| GLBR-0031 | pitch | 5.3 | 5.37 | +1.3 % ✅ | engine ≥ frame + 0.3 so links never touch |
| GLBR-0031 | link-to-link gap, assembled | 0 | 0.3 |  | designer 0 (bench fit) |
| GLBR-0031 | links for a 165 mm order | 28 count | 28 count | +0.0 % | designer 28 links + 3-station clasp |
| GLBR-0031 | achieved length for 165 | 165 | 162.95 | -1.2 % ✅ |  |
| GLBR-0031 | 18k weight, whole bracelet | 30.86 g | 28.09 g | -9.0 % | engine clasp is one box + tongue; the designer's is a double + single box |
| GLBR-0031 | 22k weight, whole bracelet | — | 45.15 g |  | 22k: tab, posts, frames karat-scaled |
| GLBR-0013 | link volume, round 4.0 (+ stock bar) | 26.76 mm3 | 29.75 mm3 | +11.2 % | family width 3.70 |
| GLBR-0013 | link volume, emerald 4×3 (+ stock bar) | 14.39 mm3 | 20.61 mm3 | +43.2 % | family width 2.98 |
| GLBR-0013 | link volume, oval 5×3.5 (+ stock bar) | 25.17 mm3 | 23.88 mm3 | -5.1 % | family width 3.23 |
| GLBR-0013 | link volume, pear 5.5×3.5 (+ stock bar) | families 22.7 / 23.1 / 25.2 | 24.31 mm3 |  | pear / heart family not told apart by width |
| GLBR-0013 | links for a 180 mm order (photo C ≈ 170–180) | 25 count | 25 count | +0.0 % | 5-shape cycle; heart built as a round 4.0 |
| GLBR-0013 | 18k weight, whole bracelet | 10.25 g | 10.18 g | -0.7 % ✅ |  |
| GLBR-0013 | bar section | 0.70 × 0.65 | 0.70 × 0.65 |  |  |
| GLBR-0013 | hinge blocks from the setting centre | 1.7 | 1.7 | +0.0 % ✅ |  |
| GLBR-0013 | pitch (round 4.0) | 6.9 | 6.9 | +0.0 % ✅ | designer 6.5–7.3 from the photo |
| GLBR-0013 | link-to-link gap, assembled | 0 | 0.3 |  |  |
| GLBR-0020 | bar length | 60.2 | 62.03 | +3.0 % ✅ | engine spaces the groups so every non-rivet gap is ≥ 0.3 ([4.29] between groups) |
| GLBR-0020 | union volume | 228.9 mm3 | 236.7 mm3 | +3.4 % |  |
| GLBR-0020 | rivet pin Ø / eye waist | 0.80 / 0.90 | 0.80 / 0.90 |  |  |
| GLBR-0020 | non-rivet gaps between segments | touching | 0.3 |  |  |
| GLBR-0020 | chain per side for 177.8 + 10.25 lobster | — | 52.76 |  | bought chain |
| GPD-0006 | bail volume (2 ears + block) | 26.56 mm3 | 25.24 mm3 | -5.0 % | census: ears 12.149 each, block 2.263 |
| GPD-0006 | bail void front-back × height | 2.8 × 3.6 | 2.8 × 3.6 |  |  |
| GPD-0006 | ear wire | 1.1 × 0.91 (eq. Ø 1.0) | Ø 1.07 |  |  |
| GPD-0006 | bail top above the block centre | 5.22 | 4.87 | -6.7 % ⚠️ | census: block centre y 2.27, bail top y 7.49 |
| GPD-0006 | ear wire at 22k | — | 1.35 |  | round multiplier 1.23 |
| 12#10010P | flat ring OD / ID / thick | 2.2 / 1.0 / 0.7 | 2.2 / 1.0 / 0.7 |  |  |
| 12#10010P | gap when cast in place | 0.039 | 0.304 | +679.5 % | both rings opened to ID 1.6 to reach ≥ 0.3 |
| 12#10010P | gap as designed (bought jump ring) | 0.039 | 0.005 | -87.2 % | not cast together: the jump ring is bought |
| 122 | top eye OD / ID / wire | 3.1 / 1.6 / 0.8 | 3.2 / 1.6 / 0.8 |  | designer OD 3.1 vs ID + 2 × wire = 3.2: the eye is slightly flattened |
| KOCANLı | hanging loop OD / ID / wire | 3.4 / 2.1 / 0.65 | 3.40 / 2.10 / 0.65 |  |  |
| 50/51 | connection eye hole | 0.7–1.0 (holes in the piece) | 1.6 (cast eye ring, 122) |  | CONFLICT kept: the engine adds a ring eye; the designer drilled holes for 0.6–0.7 jump rings |
| 91 | length reproduced by N × 6.0 + clasp 17.5 | 197.6 | 197.5 | -0.1 % ✅ | N = 30 links |
| EE1/EE2 | hinge pin hole | 2.21 | 2.21 | +0.0 % ✅ |  |
| EE1/EE2 | wall around the pin | 0.9 | 0.9 | +0.0 % ✅ |  |
| EE1/EE2 | knuckle OD (4.0 × 5.1 block) | 4 | 4.01 | +0.2 % ✅ |  |
| EE1/EE2 | halves gap (split, hinge, clasp) | 0 | 0.3 |  | designer halves overlap 3 mm at the hinge |
| EE1/EE2 | inner oval major | 60.3 | 60.3 | +0.0 % ✅ |  |
| EE1/EE2 | inner oval minor | 50.8 | 50.8 | +0.0 % ✅ |  |
| TAKIM 6 | cuff gap | 27.8 | 27.8 | +0.0 % ✅ |  |
| bangle sizes | medium oval fits wrist | 165 | 165 | +0.0 % | S / M / L = (58.11, 48.95) / (60.3, 50.8) / (62.49, 52.65) |

The designer values the calibration relies on were re-measured on the STLs first, to make sure the comparison
reads the files correctly:

| design | what | analysis notes | re-measured here | note |
|---|---|---|---|---|
| GLBR-0031 | identical links in the file | 28 count | 29 count |  |
| GLBR-0031 | union volume, whole file | 1990.8 mm3 | 1990.7 mm3 | pair note union 1990.8; open shells skipped: 0 |
| GLBR-0013 | bodies ≥ 8 mm³ (links + clasp parts) | 25 count | 28 count | 25 links in 5 families; clasp parts are smaller or larger |
| GLBR-0013 | union volume, whole file | 661.3 mm3 | 661.3 mm3 |  |
| GLBR-0020 | segments | 5 count | 5 count |  |
| GPD-0006 | union volume, whole pendant | 73.8 mm3 | 73.8 mm3 |  |
| 12#10010P | flat ring ↔ jump ring gap (designer file) | 0.039 | 0.038 | 2 ring-sized shells found |
| 122 | bodies (hoops) volumes | 2 hoops | [67.15, 40.88] |  |
| 122 | hoop interlock gap | 0.62 | 0.614 |  |
| KOCANLı | union volume | 265.5 mm3 | 265.5 mm3 |  |
| 50 | separate station bodies | 6 count | 6 count | kept separate, never unioned (CONVENTIONS §7.9) |
| 51 | separate station bodies | 5 count | 5 count | kept separate, never unioned (CONVENTIONS §7.9) |
| EE1/EE2 | volume per half incl. runner | 1048.5 / 1004.9 | 1048.5 / 1004.9 | engine bangle here is a plain 1.6 band: the visible braid comes from the AI mesh |

**What calibration changed in the rules** (all in the code, with the source next to the number):
- **Fancy prongs** follow the stone *length*: 0.50 / 0.60 / 0.70 (glbr0020 §7); 0.21 × stone was only right for
  rounds and princesses. This brought the GLBR-0020 bar from +30 % to +3.4 % in volume.
- **Bar-link fancy frames** are stone − 0.3 with 0.40–0.45 walls (0013 oval 4.69 → opening 3.88), and the hinge
  blocks are rounded plates (census: 4.1 mm³ in a 1.19 × 2.3 × 2.6 box), not solid boxes.
- **One pitch for every bar-link family:** the blocks sit at ±1.70 for every shape, so the pitch is constant
  (6.9) and a mixed cycle reproduces GLBR-0013: 25 links for a 180 mm order, **10.18 g vs 10.25 g**.
- **Rabbit-ear wire** is Ø 1.07 (a round wire of the same volume as the 1.1 × 0.91 rounded section): bail volume
  −17 % → **−5 %**.
- **Station bridges** are short (1.6), not centre-to-centre bars.
- **Bangle clasp box** sits flush with the inner oval (it had intruded 0.4 into the wrist opening); the inner
  oval is now exact (60.30 × 50.80).

**Where the engine still differs, and why it is accepted:**
- **Joints carry ≥ 0.3 clearance** (designers ship 0 and fit at the bench; CONVENTIONS §5). This adds 0.07 to
  the GLBR-0031 pitch (5.37 vs 5.3, so 162.95 mm instead of 165 for 28 links: inside half a pitch) and opens
  the GLBR-0020 group spacing (bar 62.0 vs 60.2 mm). Rivet pins keep the designer's 0.05 radial play, because
  the segments are cast apart and riveted at the bench.
- **GLBR-0031 weight −9 %:** the engine clasp is one box + tongue; the designer's is a double box + a single box
  carrying 3 stations.
- **GLBR-0013 emerald family +43 % (≈ 6 mm³, 0.1 g per link):** that family's designer frames are lighter than
  the 0.42-wall rule; the whole bracelet still lands within 1 % of the designer weight.
- **50/51 connection eyes:** the designer drilled 0.7–1.0 holes through the piece; the engine adds a ring eye
  (122's 1.6 / 0.8). Kept as a conflict; holes are the lighter option if a factory asks.
- **12#10010P** ships its jump ring 0.039 from the flat ring (it would fuse if cast together). The engine lists
  the jump ring as bought; if the customer wants it cast in place, both rings open to ID 1.6 to reach 0.30.

## 3. Blind check on H4 / H5 / H7: cast parts only

**Protocol** (BLIND_HOLDOUT.md, PHASE0_RESULTS.md §4):
1. The photo readings were written first (`analysis/phase4/holdout_specs.json`: class, cast vs bought parts,
   a scale anchor per photo), from the photos and the Phase 0 Tripo GLBs only.
2. Generation ran on GitHub Actions: phase0 workflow, stage `generate-parts`, run 39407344458. Uploaded to release
   `phase4-nonring` at 10:25 UTC.
3. Only then were the targets revealed: stage `score-parts`, run 39407879613. That stage verifies the target
   SHA-256s and refuses to run unless all three cast-part sets are on the release.

The scorer compares **cast parts only**: the chains, hooks and beads in the photo are bought and are not in the
designer STL.

**What the engine made** (18k; per-karat weights are in the manifests):

| id | engine cast parts | scale anchor (from the photo) | volume mm³ | 18k g | castability (engine/castability.py) |
|---|---|---|---|---|---|
| H4 | 1 station bar: three halo stations fused + 2 engine end eyes (ID 1.6) | default 7 in order → loop Ø = 177.8 / π | 471.1 | 7.30 | fail: p1 wall 0.07 (AI stone-cone edges) |
| H5 | big butterfly (2 wing-tip eyes + 2 eyes under the body) + 2 small butterflies (top eye) | 1.5 mm chain width = 35 px | 460.1 | 7.13 | warn: p1 0.17 |
| H7 | flower drop × 2 (mirrored pair), engine top eye 1.6 / 0.8 | 20 mm French hook = 360 px | 123.9 | 1.92 | fail: lattice p50 0.25, p1 0.06 |

Bought (spec sheet only): H4 chain 2 × 66.9 mm + lobster (177.8 mm order); H5 neck chain, 2 dangle chains, 6 jump rings, lobster;
H7 French hooks, heart beads, jump rings.

**Scores** (main part = the largest cast body on each side). "size ×" is ours / target (RMS radius) at real
scale. The shape scores come after matching that size, so they score shape, not size. Phase 0 compared the
whole AI piece with the target.

| id | parts ours / target | main part ours (mm) | main part target (mm) | size × | volume × | shape chamfer mm | F@0.5 | F@1.0 | Phase 0 chamfer / F@1.0 |
|---|---|---|---|---|---|---|---|---|---|
| H4 | 1 / **3** | 33.7 × 7.7 × 4.4 | 20.5 × 7.6 × 5.5 | 2.16 | 7.2 | 0.72 | 0.45 | 0.68 | 1.81 / 0.33 |
| H5 | **3 / 3** | 18.6 × 15.9 × 4.8 | 10.3 × 9.4 × 2.3 | 1.64 | 6.6 | 0.55 | 0.53 | 0.85 | 2.62 / 0.22 |
| H5 small butterflies | — | 6.8 × 4.7 × 4.9 · 7.9 × 5.1 × 4.9 | (best match) | 1.1–1.3 | 4.6–6.3 | 0.31 / 0.37 | 0.80 / 0.71 | 0.98 / 0.97 | — |
| H7 | 2 drops × 2 bodies / **1** | 17.2 × 14.4 × 8.6 | 17.2 × 15.3 × 5.9 | **1.14** | 0.55 | 0.76 | 0.37 | 0.65 | 0.98 / 0.50 |
| H7 at real size (no rescale) | | | | | | 0.63 | 0.61 | 0.78 | |

Overlays: release `phase4-nonring`, files `H*_parts_overlay.png`. Score and generation JSONs (copied from the release): `analysis/phase4/blind/`.

**What this says:**
1. **Part-level scoring works and is much fairer.** Main-part shape agreement went from F@1.0 0.22–0.50
   (whole piece, Phase 0) to 0.65–0.85; the small H5 butterflies reach 0.97. What remains is mostly size and
   depth, which are the engine's job, not Tripo's.
2. **The class reading and the cast/bought split were right in all three.**
   - H5 has exactly the designer's 3 cast parts. The wing-tip eyes and the two lugs under the body sit where
     the designer put them.
   - The chain, hooks and beads were correctly left out.
3. **Scale anchors: 2 of 3 right.**
   - H4 (ordered length): station height 7.7 vs 7.6 mm (+1 %).
   - H7 (20 mm French hook): face 14.4 × 17.2 vs 15.3 × 17.2 mm (−6 % / 0 %).
   - H5 (chain width) is 1.64× too large: a chain-link width read on an oblique link is not a usable anchor.
     **New rule: anchor a pendant on its pavé melee** (1.0–1.3 mm stones; count them across a wing) **or on the
     connector-eye OD** (designer 2.2–3.2), never on the chain.
4. **Depth from a single front photo is not trustworthy.** Tripo's thickness is ×2.1 (H5), ×1.46 (H7) and
   ×0.79 (H4) of the designer's. **New rule: for face-on pieces, the engine sets the depth from the class**
   (pavé plate pendant ≈ 2.3 mm, as in H5's target; filigree drop ≈ 0.38 × its width, as in H7's target),
   not from the AI mesh.
5. **Volume is 4.6–7× too high on H4/H5:** the AI makes solid bodies where the designer builds open baskets,
   pavé plates and open backs. The real fix is already in the plan:
   - seats/pavé replacement (`engine/seats.py`, Phase 3);
   - open-back lightening (`engine/lighten.py`, ledger #41).

   H7 is lighter than the target (0.55×), because the voxel repair at 0.09 mm thinned the lattice.
6. **H4: the designer casts each halo station as its own part** (3 parts, 60–65 mm³ each, joined by link bars
   with eyes), where the engine fused a rigid bar.
   - The engine's one-bar part is matched against a single station here, which inflates "size ×" and "volume ×"
     for H4; at real size the station itself agrees (7.7 vs 7.6).
   - **New rule (GROUP_nonring §4): station bracelets whose stations only touch are cast as separate stations**
     with a bar-and-eye joint (like GLBR-0020's segments), not one rigid bar.
7. **Castability fails where the AI is thin, which is the expected Phase 0 finding.**
   - H7's lattice wires come out 0.06–0.25 mm; designers ship 0.25–0.30 (CONVENTIONS §4).
   - Each H7 drop also split into 2 bodies (the inner flower lost its 0.1 mm links to the outer lattice).
   - The H7 result is the case for the open Phase 4 item, **procedural filigree at the designer gauge**, which
     is the next step. H4's thin spots are the AI's melted stone seats, which the seats module replaces.
   - The engine is not shipping these files as cast-ready. Castability blocks them, and the spec sheet carries
     its verdict.
8. **Earrings:** the designer ships one earring (122 and H7 both), and the pair is made at order time. The engine
   ships the laid-out pair. The founder asked for pairs, so the engine keeps pairs, mirrored automatically (the
   H7 drop reads as asymmetric, mirror score 0.05).

## 4. Self-checks (CI, offline)

| file | what it proves | time |
|---|---|---|
| `engine/test_findings.py` | karat table, 13 findings watertight and measured back: OD = ID + 2w, flat-ring 2.2/1.0/0.7, rabbit-ear 26.6 mm³ ± 10 %, notch Ø 2 mm from the tip, knuckle gap and cutter ≥ 0.3, box-clasp blade ≥ 0.3, 22k sizes | ~10 s |
| `engine/test_bracelet.py` | identical links (same volume and size) for 150/165/190 mm, length within ½ pitch, 28 links at 165 (GLBR-0031), all gaps ≥ 0.3 incl. 22k, prong rule, station bar fixed while the chain absorbs the length, rivet play 0.05, exact inner oval, cuff gap 27.8, hinged halves ≥ 0.3 | ~10 s |
| `engine/test_pendant.py` | every bail gives one watertight body at the top (hidden bail behind, not above), chain and jump rings only on the bought list, 22k wire, extra eyes | ~5 s |
| `engine/test_earring.py` | hook / lever-back / eye / post, bought lists ×2, mirror vs copy decided by the mirror score, 3 mm layout gap, 22k post Ø 1.0 | ~5 s |
| `tools/test_score_parts.py` | part census after union, size ratio 1.10 read back, shape score ~perfect on itself, blind guard refuses to run without all three cast-part sets | ~3 s |

## 5. Open items (follow-ups)

- **Procedural filigree and lattice** at 0.25–0.30 (PLAN Phase 4, third bullet). H7 shows it is required.
- **Depth and scale rules** from §3 points 3–4. Add the melee or eye anchor to the Phase 2 DesignSpec.
- **Separate-station layout** for touching stations (§3.6). `bracelet.station_bar` already has the joint; it
  needs a mode for AI-made stations.
- **Box clasp with 2–3 stations** (double + single box) to close GLBR-0031's −9 % weight gap.
- **Repair pitch:** a lattice needs ≤ 0.05 mm voxels to keep its links. That needs a worker with more than
  15 GB, or cropping by repaired body instead of by the whole GLB.
