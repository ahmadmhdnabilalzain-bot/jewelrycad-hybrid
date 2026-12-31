# Phase 0b results: a clean input removes Tripo's floor sheets

Run 2026-10-20 on GitHub Actions. This is PLAN.md Phase 0, next experiment 1 (`PHASE0_RESULTS.md`).

**Question.** In Phase 0, H2 and H3 came back from Tripo with the photo's reflective studio floor fused to the
ring as a flat sheet, and the first judge rated both PARTIAL. Does cleaning the input fix that, and does
Tripo's `enable_image_autofix` add anything?

**Answer.**
- **Yes, the floor sheets are gone.** The largest flat sheet fell from 37.5% to 3.6–4.3% of the surface on H2, and from
  22.4% to 8.2–8.6% on H3. Both are now at or below the clean rings, whose flat band sides measure 7.5–12%.
- **Every ring metric improved:**
  - mean chamfer fell from 0.60 mm to 0.39 mm
  - mean F@0.5 rose from 0.52 to 0.74
  - mean F@1.0 rose from 0.81 to 0.94
  - H3 went from 0.69 mm to **0.20 mm** chamfer (F@0.5 0.96), the best AI mesh in the project so far
- **The design judge now rates all 4 rings MATCH in both cleaned variants.** The baseline gets 3/4 in this run.
- **New default: `pre-autofix`.** That is the preprocessed photo plus `enable_image_autofix: true`. It has the best mean
  chamfer, F@0.5, F@1.0 and Hausdorff-95, and costs the same 40 credits per run.

| Run | Variant | Workflow run | Release |
|---|---|---|---|
| probe: balance 520, need 160 | pre | 39392612201 | – |
| preprocess (no credits) | pre | 39392623629 | `phase0b-tripo-pre` (`H*.input.png`, `H*.preprocess.json`) |
| generate H1, H2, H3, H6 | pre | 39393152706 | `phase0b-tripo-pre` |
| generate H1, H2, H3, H6 | pre-autofix | 39394363043 | `phase0b-tripo-pre-autofix` |
| score | pre / pre-autofix | 39396013755 / 39396019538 | same releases (`H*.json`, `H*_overlay.png`) |

**Credits.** 8 runs at 40 credits each, so **320 spent**, exactly the budget. The balance went 520 → 200.
- Autofix costs nothing extra: `credits_consumed` was 40 for every task.
- Before each paid task, the generator re-reads the balance and stops if the balance is below what the
  remaining tasks need, or if the run would exceed `--budget`.

Settings were unchanged from Phase 0: `v3.1-20260211`, `geometry_quality: detailed`, no texture. Only the input
image (and, in variant b, autofix) changed. The baseline is the Phase 0 release `phase0-tripo`, which was not
overwritten.

**Blind protocol.**
- The 8 generations were made from photos only.
- The vision judgments were scored and committed (`3a14760`) before the sheet key or any score was opened.
- The targets were revealed only inside the workflow's `score` stage, after its SHA-256 check passed.
- `holdout_targets.zip` was never downloaded in this session.

---

## 1. Why the floor leaked, and the preprocessing (`engine/preprocess.py`)

The holdout photos H2 and H3 are the designer's own studio renders, saved as RGBA. Their alpha is not a clean
cut-out:
- **The piece is fully opaque:** alpha is exactly 1.0 in every designer render.
- **Around it sits a translucent halo:** the floor reflection (alpha below 0.75) and a contact shadow (0.75–0.9),
  covering 10–40% of the frame.

Tripo took that halo as an object and built a sheet from it. H1 has a patterned paper background and an "Arion"
logo. H6 sits on black.

![inputs](phase0b/img/before_after_inputs.jpg)
*Top row: the original photos, with transparency shown as magenta (note the glow around H2/H3). Bottom row: the
exact images uploaded to Tripo.*

`preprocess(photo)` works in three steps:
1. **Mask.**
   - With a meaningful alpha (`alpha`): keep the opaque core (alpha ≥ 0.97) plus a 1-px anti-aliased edge.
     The halo goes to 0.
   - Without alpha (`auto` → `birefnet`): BiRefNet-general on CPU via onnxruntime. The weights are rembg's MIT ONNX
     export, downloaded once and pinned by SHA-256.
   - The mask is then cleaned: specks under 5% of the largest component are dropped (dust, logos), and pinholes
     are filled. Ring bores and openwork stay open.
2. **Crop and pad.** The crop is the piece's box plus an 8% margin, padded to a square at the original resolution,
   with no resampling unless the image exceeds 4096 px.
3. **Output.** A transparent RGBA, with white under the transparent pixels, so the engine's own background
   removal has nothing to misread. A white RGB output is available as an option.

No paid API is used. BiRefNet needs about 22 s and 8 GB of RAM per image on a 4-core runner. The ONNX memory arena
is off, because with it the peak was 14 GB.

### Method comparison (`analysis/phase0b/compare_preprocess.py`)

The ground truth comes from the 14 training studio renders (not the holdout):
- **Truth:** the cleaned alpha.
- **Input:** each render flattened onto a white or a light-grey backdrop with its halo, the way a screenshot of the
  product page would look.
- **IoU:** overlap of the predicted mask with the truth.
- **Halo leak:** the share of the floor-halo zone that the mask wrongly keeps.

Data: `analysis/phase0b/preprocess_comparison.json`, 28 images per method.

| Method | IoU median | IoU min | Halo leak, mean | Halo leak, max | s/image (1024 px, 4 CPU) |
|---|---|---|---|---|---|
| classical (border model + shadow test) | 0.872 | 0.707 | 0.099 | 0.326 | 0.2 |
| U²-Net (rembg `u2net`) | 0.740 | 0.305 | 0.162 | 0.587 | 0.3 |
| IS-Net (`isnet-general-use`) | 0.956 | 0.774 | 0.043 | 0.229 | 0.8 |
| BiRefNet-lite (Swin-T) | 0.976 | 0.809 | 0.022 | 0.252 | 14.5 |
| **BiRefNet-general** | **0.978** | **0.813** | **0.021** | 0.256 | 21.8 |

What the comparison shows:
- **BiRefNet is the best open model here.** It is the default for photos without alpha.
- **U²-Net is not good enough for jewellery.** It keeps the reflections and cuts thin shanks.
- **The classical method is a fallback only.** It handles flat backdrops and drop shadows, which the synthetic
  self-check covers, but not mirror reflections.
- **Every method's worst cases are the two pendants.** On GPD-0006 and 12-10010P, the chain and the bail fade into
  the halo. Rings and bracelets score IoU ≥ 0.92 with BiRefNet.
- **For studio renders that carry alpha, the `alpha` method is exact** (by construction it is the truth). That is what
  H2 and H3 used.

`engine/test_preprocess.py` builds synthetic photos with a known mask and runs on CI, offline:
- an RGBA ring with a mirrored floor reflection and a 0.85 contact shadow: IoU 0.999, halo leak 0
- an opaque ring on a vignetted backdrop with a drop shadow, on the classical fallback: IoU 0.97
- dust removal, a white background, an open bore and a filled pinhole

**Known limit.** H1's photo has dashed lines from the background printed across the metal. Masking cannot remove
them, and Tripo turned them into extra beading on the shank (§3, H1).

### A clear stone is no opening (`fill_stones`, 31 Dec 2026)

BiRefNet left a hole of 4,363 px where Met 447021 has a clear stone at the lower right. 70 public domain photos of the Met's
jewellery were cut out with it: 152 enclosed holes. The distance between a hole's colour balance and the backdrop's is 0.082 at
most for 150 of them, openings in deep shadow included; 0.234 for one between the jewels of 39456, which shows no backdrop; 0.341
for the stone. Over 0.2 a hole is filled: those two, no other. The 114 largest holes were looked at one by one, the other 38 only measured.
Not solved: a grey stone on a grey backdrop, and the opposite fault (the model closes two dark openings beside 447021's stem).

## 2. Geometry scores (`tools/score_phase0.py`, unchanged scorer)

The scorer is unchanged: scale by RMS radius, then PCA plus 24 flips plus ICP; chamfer and F-score in mm on the
sealed designer STL. It now also reports `sheet_area_frac`: the share of the surface on the largest flat plane
(RANSAC; inliers within 0.4% of the diagonal, normals within about 25°). This needs no target. Data:
`analysis/phase0b/scores.json`.

| Ring | Variant | Chamfer mm | F@0.2 | F@0.5 | F@1.0 | Hausdorff-95 mm | Floor sheet | Shells |
|---|---|---|---|---|---|---|---|---|
| H1 halo solitaire | base | 0.495 | 0.225 | 0.591 | 0.910 | 1.24 | 0.075 | 1551 |
| | pre | 0.476 | 0.225 | 0.644 | 0.921 | 1.27 | 0.109 | 543 |
| | pre-autofix | **0.472** | **0.243** | 0.624 | **0.924** | 1.27 | 0.088 | 799 |
| H2 wave, pavé cluster | base | 0.721 | 0.163 | 0.375 | 0.693 | 1.61 | **0.375** | 777 |
| | pre | 0.614 | 0.254 | 0.523 | 0.772 | 1.66 | 0.043 | 196 |
| | pre-autofix | **0.403** | **0.325** | **0.689** | **0.935** | **1.07** | 0.036 | 248 |
| H3 open bow, pavé | base | 0.691 | 0.199 | 0.412 | 0.746 | 1.61 | **0.224** | 249 |
| | pre | **0.196** | **0.605** | **0.956** | 0.998 | **0.50** | 0.082 | 185 |
| | pre-autofix | 0.230 | 0.530 | 0.911 | **0.999** | 0.60 | 0.086 | 216 |
| H6 princess solitaire | base | 0.475 | 0.353 | 0.681 | 0.903 | 1.87 | 0.115 | 269 |
| | pre | 0.469 | **0.365** | 0.684 | **0.905** | 2.05 | 0.122 | 296 |
| | pre-autofix | **0.461** | 0.316 | **0.715** | 0.893 | **1.64** | 0.097 | 356 |
| **mean of 4** | base | 0.595 | 0.235 | 0.515 | 0.813 | 1.58 | 0.197 | 712 |
| | pre | 0.439 | **0.362** | 0.702 | 0.899 | 1.37 | 0.089 | 305 |
| | pre-autofix | **0.392** | 0.354 | **0.735** | **0.938** | **1.15** | **0.077** | 405 |

![overlays](phase0b/img/overlays_H2_H3.jpg)
*H2 pre (top), H2 pre-autofix (middle), H3 pre (bottom); orange is the AI mesh, blue the designer target. The
floor sheet is gone in all three. H2's remaining error is the shank: an oval loop in `pre`, rounder with autofix.*

Reading:
1. **The floor was the main error on H2 and H3.**
   - H3's chamfer fell 3.5×, and it now overlays the designer file at 0.2 mm.
   - H2's precision@0.5 went from 0.34 to 0.66: the AI mesh no longer has surface where the target has none.
2. **The clean photos (H1, H6) barely change, as expected:** chamfer −0.01 to −0.02 mm. Preprocessing does not hurt
   a photo that was already clean. It also cut H1's shell count from 1551 to 543–799, because the paper background
   no longer feeds spurious bits.
3. **Fine detail is still not there.** F@0.2 is 0.24–0.33 except on H3. Pavé and prongs stay melted. Phase 0's
   conclusion stands: the code makes the seats, prongs, pavé and the exact shank.
4. **Autofix vs no autofix.**
   - Autofix wins H2 by a wide margin (0.40 vs 0.61 mm), mainly a rounder shank.
   - It is level on H1 and H6, and slightly behind on H3 (0.23 vs 0.20 mm).
   - With one sample per design, part of this is Tripo's run-to-run variation.

## 3. Design judge (`engine/judge.py`, calibrated rubric)

**Protocol.** The protocol is the same as `JUDGE_CALIBRATION.md` §5:
- the same point-splat renders and sheet layout (`calibrate.prepare` / `calibrate.sheet`)
- one photo-matched view and 4 standard views, against the holdout **photo**
- 12 sheets (3 variants × 4 rings), shuffled as P01–P12 (seed 20261021)
- scored by this session from the images and `judge.RUBRIC` alone
- verdicts from `judge.rubric_verdict`: MATCH ≥ 3.0 with motif ≥ 3 and stone layout ≥ 2

A floor sheet fused to the mesh counts as candidate geometry, as in the first calibration. Data:
`analysis/phase0b/judgments.json` (recorded), `judge_key.json`, `judge_results.json`. Script:
`analysis/phase0b/judge_phase0b.py`.

| Ring | Variant | sil / motif / stones / prop / details | Weighted | Verdict |
|---|---|---|---|---|
| H1 | base | 4 / 4 / 3 / 4 / 3 | 3.70 | MATCH |
| | pre | 4 / 4 / 3 / 4 / 3 | 3.70 | MATCH |
| | pre-autofix | 4 / 4 / 3 / 4 / 3 | 3.70 | MATCH |
| H2 | base | 2 / 3 / 2 / 2 / 2 | 2.30 | PARTIAL |
| | pre | 3 / 4 / 3 / 3 / 2 | 3.20 | **MATCH** |
| | pre-autofix | 3 / 4 / 3 / 3 / 2 | 3.20 | **MATCH** |
| H3 | base | 2 / 4 / 3 / 3 / 3 | 3.05 | MATCH (marginal) |
| | pre | 4 / 4 / 3 / 4 / 3 | 3.70 | **MATCH** |
| | pre-autofix | 4 / 4 / 3 / 4 / 3 | 3.70 | **MATCH** |
| H6 | base | 4 / 4 / 3 / 4 / 3 | 3.70 | MATCH |
| | pre | 4 / 4 / 3 / 4 / 3 | 3.70 | MATCH |
| | pre-autofix | 4 / 4 / 3 / 4 / 3 | 3.70 | MATCH |

| Phase 0 baseline H2 (P05) | Phase 0b `pre` H2 (P02) |
|---|---|
| ![P05](phase0b/img/P05_base_H2.jpg) | ![P02](phase0b/img/P02_pre_H2.jpg) |

| Phase 0 baseline H3 (P06) | Phase 0b `pre` H3 (P11) |
|---|---|
| ![P06](phase0b/img/P06_base_H3.jpg) | ![P11](phase0b/img/P11_pre_H3.jpg) |

**PLAN Phase 3 exit ("3/4 rings rated same design").**
- The baseline reads 2/4, 3/4 or 4/4 depending on the judge:
  - the first calibration judge: 2/4
  - this run: 3/4, with H3 at 3.05, just over the line
  - the blind re-run, which ignored floor sheets: 4/4
  This is the rubric ambiguity that `JUDGE_BLIND_RERUN.md` flagged.
- **With the cleaned input there is nothing left to disagree about: 4/4 MATCH in both variants**, with every ring at
  3.2 or higher. The ambiguity no longer matters on these rings, because no floor geometry is left to judge.
- H2 is the weakest at 3.20. Its band is slightly D-shaped and its prongs are melted. Both are replaced by the
  exact shank and the procedural seats.

**Limits.**
- The judge is a Claude session, as in the calibration. The sheets are blinded by id, but a floor sheet is
  visible on sight, so the judge could tell baseline sheets apart.
- The baseline H3 score (3.05) is higher than the first calibration's (2.45) on the same mesh. Same-judge
  consistency on floor-damaged meshes is weak; on clean meshes it is not an issue.

## 4. Decision

1. **Default input: `pre-autofix`** (`tools/tripo_generate.py` `DEFAULT_VARIANT`, and the `phase0.yml` default):
   - every photo goes through `engine/preprocess.py` (`auto`: alpha cut, or BiRefNet)
   - the photo is uploaded as a transparent square PNG, with `enable_image_autofix: true`
   - Reasons: the best mean chamfer, F@0.5, F@1.0 and Hausdorff-95; the decisive win on the hardest ring (H2); no
     extra cost.
   - `pre` (without autofix) is kept as a variant; `base` reproduces Phase 0.
2. **The cleanup step that drops large flat sheets (PHASE0_RESULTS item 3) is now a safety net, not a fix.**
   `sheet_area_frac` > 0.2 flags a leaked floor. All 8 Phase 0b meshes are ≤ 0.122.
3. **Next (unchanged order):**
   - feature-level scoring
   - part-level scoring for the non-rings
   - Phase 1, on the designer STLs
   - A re-run of H4, H5 and H7 with `pre-autofix` (120 credits) would tell whether H5's floor disc also goes away.
     It is left for a later budget, since this run was limited to the 4 rings.

## Reproduce

```bash
# no credits
uv run python analysis/phase0b/compare_preprocess.py <training photos dir> <out>
uv run python tools/tripo_generate.py --variant pre --only H1,H2,H3,H6 --preprocess-only
# Actions → phase0: probe → preprocess → generate (variant, only=H1,H2,H3,H6) → score
# judge: put the GLBs in <data>/{base,pre,pre-autofix}/ and the photos in <data>/hph/, then
uv run python analysis/phase0b/judge_phase0b.py sheets --data <data> --out <out>
uv run python analysis/phase0b/judge_phase0b.py report --data <data> --out <out>
```
