# Judge calibration: design match and render quality (engine/judge.py)

Run 2026-10-20 in a cloud session. The founder decided there are no human reviewers (README decision log),
so every verdict about "same design" and "catalogue quality" comes from `engine/judge.py`. A judge is trusted
only after it separates cases where the answer is already known. This file is that proof.

Reproduce with `analysis/judge_calibration/calibrate.py` (stages `render`, `sheets`, `geometry`, `rescore`,
`quality`, `report`). The inputs come from releases `training-data-v1` and `phase0-tripo`, plus
`holdout_photos.zip` from `blind-holdout-v1`. **`holdout_targets.zip` was not downloaded.**

The data files are in `analysis/judge_calibration/`:

| File | What it holds |
|---|---|
| `judgments.json` | The 94 recorded vision judgments, one per sheet, scored against the rubric |
| `results.json` | The judgments joined with the key: labels, rule verdicts, silhouette scores |
| `geometry_pairs.json` | The 468 mesh-vs-mesh comparisons |
| `quality_metrics.json` | Render-quality metrics for 96 images |
| `img/` | The example sheets shown below |

## Summary

| Judge | Calibration set | Result | Thresholds |
|---|---|---|---|
| **Vision rubric** (photo vs model renders) | 29 matched + 58 mismatched training pairs (29 same-family hard negatives) | **87/87**: matched 29/29 → MATCH, mismatched 58/58 → PARTIAL or DIFFERENT | MATCH if weighted ≥ **3.0** and motif ≥ 3 and stone layout ≥ 2; DIFFERENT if < **2.0** |
| Geometry features (mesh vs mesh) | 62 same-design pairs (58 degraded self-copies + 4 Stark sizes) and 406 different-design pairs | Same design: 58 MATCH, 3 PARTIAL, 1 DIFFERENT. Different designs: 13 MATCH (3.2%), 66 PARTIAL, 327 DIFFERENT | MATCH ≥ **0.80**, PARTIAL ≥ **0.70** |
| Silhouette search (photo outline vs model) | the same 87 pairs | 70% best accuracy (barely above the 67% of always answering "not a match") | not used for verdicts; picks the render view |
| Render quality | 18 designer studio renders + 42 degraded copies + 36 judge previews + 15 other photos | catalogue 18/18 pass; degraded 41/42 rejected; previews 36/36 rejected | the designers' [min, max] widened by half their spread (§4) |
| **First real use:** Phase 0 Tripo outputs vs holdout photos | 7 designs | **4 MATCH** (H1, H4, H6, H7), **2 PARTIAL** (H2, H3), **1 DIFFERENT** (H5) | the vision thresholds above |

## 1. Vision rubric: is the candidate the same design as the photo?

### Protocol

1. **Candidate renders.** Each designer STL was rendered by `judge.render_points`, a numpy point-splat
   renderer with studio metal shading (Blender comes in Phase 3b). The views are four standard ones (3/4, front,
   top, side) plus one **photo-matched view**: the view-sphere silhouette that best fits the outline of the
   reference photo (`silhouette_match`).
2. **Comparisons.** There were 87 calibration comparisons:
   - **29 matched:** each STL against its own photo.
   - **29 hard negatives:** each STL against the photo of the next design in its own family.
     The families are rose gold, classic, figurative and non-ring, so a rose-gold ring always meets another
     rose-gold ring.
   - **29 cross negatives:** each STL against a photo from another family.
   - The 7 Tripo comparisons were mixed into the same deck, and the 94 sheets were shuffled with seed
     20261020 and named C01–C94.
3. **Blind judging.** This session acted as the vision judge. It looked only at the sheet images, never at
   `key.json`, and scored every criterion of `judge.RUBRIC` (0–4 each) plus its own overall call. All scores
   were recorded before any threshold was chosen.
4. **Verdict rule.** The engine does not use the judge's own overall call. It applies one deterministic rule
   to the per-criterion scores (`rubric_verdict`), so the production provider (`AnthropicVisionProvider`,
   Claude Opus 5.5 with a JSON schema) is held to exactly the same standard.

The rubric criteria and their weights:

| Criterion | Weight |
|---|---|
| piece type | gate: 0 → DIFFERENT |
| silhouette | 0.25 |
| motif | 0.30 |
| stone layout | 0.20 |
| proportions | 0.15 |
| details | 0.10 |

The rubric tells the judge to ignore anything that never changes a design:
- metal colour, lighting, background and watermarks
- missing stones (designer files have none)
- chains and hooks shown only in the photo
- cast parts laid out flat (the bracelets)
- several copies of the piece in one photo

### Confusion matrix (rule verdicts)

| Truth \ verdict | match | partial | different |
|---|---|---|---|
| matched (29) | **29** | 0 | 0 |
| hard negative, same family (29) | 0 | 2 | 27 |
| cross negative (29) | 0 | 1 | 28 |

**Accuracy (MATCH vs not MATCH): 87/87 = 100%.** The binary question PLAN Phase 3 needs is "same design or
not", and it was answered correctly for every pair. The rule also agreed with the judge's own three-way call
on 85 of 87 pairs:
- C06: two bracelets; the rule says DIFFERENT, the judge said PARTIAL.
- C22: two signets; the rule says PARTIAL, the judge said DIFFERENT.

### Threshold choice

The weighted score (0–4) of matched pairs ranges from 3.50 to 4.00, with a median of 4.0. The highest mismatched
pair scored 2.70: the rg180 STL against the rg188 photo, two 7-stone cluster rings with different framing.

| MATCH threshold | matched → MATCH | mismatched → MATCH |
|---|---|---|
| 2.00 | 29/29 | 3/58 |
| 2.50 | 29/29 | 1/58 |
| 2.75–3.50 | 29/29 | **0/58** |
| 3.75 | 25/29 | 0/58 |

- **The MATCH threshold is 3.0**, the middle of the error-free band 2.75–3.50. The margins are 0.5 to the
  lowest match and 0.3 to the highest negative.
- **Two extra MATCH conditions:**
  - motif ≥ 3 (a right outline with the wrong motif is not the same design)
  - stone layout ≥ 2
- **The DIFFERENT threshold is 2.0.** Below 2.0 is DIFFERENT; between 2.0 and 3.0 is PARTIAL. This value
  agreed best with the judge's own PARTIAL/DIFFERENT calls (85/87).

### Examples

Matched: the rg188 STL against its own photo (C02, 3.9 → MATCH).
![C02](judge_calibration/img/C02_matched_rg188.jpg)

The hardest negative: the rg180 STL against the rg188 photo (C61, 2.7 → PARTIAL). The 7-stone hex cluster and
thin shank are the same; the crescent swirl and the teardrop shoulders are not.
![C61](judge_calibration/img/C61_hardneg_rg180_vs_rg188photo.jpg)

Hard negative: the Five-Stone bar ring against the ADCAD-323 emerald row (C48, 2.15 → PARTIAL).
![C48](judge_calibration/img/C48_hardneg_fivestone_vs_adcad323photo.jpg)

Hard negative: the panther against the pavé-dome photo (C08, 0.6 → DIFFERENT).
![C08](judge_calibration/img/C08_hardneg_panther_vs_pavedomephoto.jpg)

### Caveats (honest limits)

- **The judge was this session, not yet the API.** It had read the pair decodings in `analysis/pairs/`
  before judging. The shuffle and blinding stop it from knowing which sheet is which pair, but it still
  recognises the designs.
  **Blind re-run done:** [`JUDGE_BLIND_RERUN.md`](JUDGE_BLIND_RERUN.md). It gave 86/87, still with 0/58
  false matches, but a narrower margin, and Tripo H2/H3 flipped to MATCH. It proposes rubric fixes.
- **Re-run once a key exists.** When `ANTHROPIC_API_KEY` is added, re-run all 94 sheets with
  `AnthropicVisionProvider`. Accept that provider only if it also reaches 87/87, or say what it misses.
  The judgments are stored per sheet, so the comparison is mechanical.
- **Small set, one main designer.** 29 designs, 9 of them from one rose-gold family. The thresholds have
  margin, but they are not yet proven on other styles.

## 2. Geometry features: mesh vs mesh

`geometry_features` gives scale-free features. `compare_features` scores them in [0, 1].

**Ring detection.** The engine looks for the largest round through-hole along a PCA axis that contains the
centroid. It counts as a ring when ID is 12–25 mm, or for AI meshes in arbitrary units, when the bore is
wider than 0.45 of the piece.

**Canonical pose.** z is the finger axis. +y is the head, taken as the tallest metal from a smoothed angular
profile of the 95th-percentile radius.

**Features compared:**
- silhouettes in 3 canonical views, with a ±20° spin and axis-flip search
- the pairwise-distance (D2) shape distribution
- ID-relative proportions: head height, width and span; bottom width and thickness
- openwork: the see-through share of the head/top silhouette
- mirror symmetry (measured, but given no weight)

**Calibration set:**
- **Same design (62):**
  - each training STL against 2 degraded copies of itself (40k-face decimation, Taubin smoothing, vertex
    noise, random pose, ±10% scale; strength 1 ≈ the Phase 0 Tripo error on rings)
  - the Stark sizes 175/185/205/215 against 195
- **Different (406):** every pair of distinct training designs; 93 of them are in the same family.

| Feature | median, same design | p10, same design | median, different | p90, different |
|---|---|---|---|---|
| silhouette IoU | 0.92 | 0.80 | 0.52 | 0.68 |
| D2 | 0.94 | 0.71 | 0.86 | 0.92 |
| proportions | 0.88 | 0.70 | 0.71 | 0.87 |
| symmetry | 0.91 | 0.50 | 0.50 | 0.94 |
| openwork | 0.99 | 0.86 | 0.81 | 1.00 |

**Weights.** A grid search for the best balanced accuracy gave silhouette 0.5, openwork 0.3, D2 0.1,
proportions 0.1 and symmetry 0. The MATCH threshold is 0.80; PARTIAL starts at 0.70.

| Truth \ verdict | match | partial | different |
|---|---|---|---|
| same design (62) | **58** | 3 | 1 |
| ↳ Stark size series (4) | 4 (scores 0.999) | 0 | 0 |
| different designs (406) | 13 | 66 | **327** |
| ↳ same family (93) | 7 | 27 | 59 |

**The 13 false matches** are heavy bands and signets whose outlines agree while the decoration differs:
- rg112 vs stark, panther, pavedome and sunflower
- stark vs panther, scrollband and sunflower
- fivestone vs adcad323
- three pairs of rose-gold rings

**How the engine uses this:** geometry may only veto; it never confirms a match alone.
- When geometry says DIFFERENT, it is right in 61/62 cases. `judge_design_match` then caps a vision MATCH
  at PARTIAL.
- A geometry MATCH alone is not enough. Vision decides, or `compare_spec` against the DesignSpec (stone count
  and pattern, motifs, setting types) when one is available.

## 3. Silhouette search (photo outline vs model)

`object_mask` separates the piece from the background:
- by alpha, when the image has a meaningful alpha channel
- otherwise, by its distance from a quadratic background fitted to the border

`silhouette_match` then searches 108 views × 9 rolls of the candidate.

| | matched (29) | mismatched (58) |
|---|---|---|
| IoU median | 0.48 | 0.45 |
| best split 0.70 | 70% accuracy overall | |

**This is not a design judge.** Photos with chains, several copies, velvet or patterned backgrounds and
perspective break it. It is kept for one job only: choosing the candidate view that resembles the photo, so
the vision judge compares like with like. `SIL_MATCH = 0.70` is informational and never decides.

## 4. Render quality: "catalogue quality"

Catalogue quality is defined by the designers' own studio renders, the 18 `*@R-viwe*` images:
- 9 rose-gold rings
- GLBR-0013/0020/0031/0023 (bracelets)
- GPD-0006
- 12-10010P and 12-10013P (pendants)
- the holdout photos 1-165 and 1-240

`render_quality_metrics` measures each image at 1024 px on the long side:

| Metric | What it measures | Designer range | Accepted range |
|---|---|---|---|
| object_luma | exposure: mean luminance on the object | 0.736–0.795 | 0.707–0.825 |
| clip_high / clip_low | blown / crushed object pixels | ≤ 0.021 / ≤ 0.0024 | ≤ 0.043 / ≤ 0.0058 |
| dynamic_range | p98 − p2 on the object (metal contrast) | 0.39–0.79 | 0.19–0.99 |
| sharpness | p95 gradient inside the object | 0.170–0.253 | 0.129–0.294 |
| bg_noise / bg_clutter | background after removing a smooth trend | ≤ 0.0077 / ≤ 0.0014 | ≤ 0.016 / ≤ 0.0038 |
| fill | object bbox / frame (framing) | 0.26–0.85 | 0.12–0.95 (floor set by hand) |
| edge_touch | share of the frame border covered by the object (cropping) | ≤ 0.009 | ≤ 0.020 |
| center_offset | bbox centre distance from the frame centre | ≤ 0.078 | ≤ 0.157 |
| highlight | object pixels > 0.9 (polished-metal cue) | 0.08–0.31 | 0.03–0.42 (floor set by hand) |
| saturation | metal colour present | 0.14–0.24 | 0.09–0.29 |

**The rule:** each range is the designer [min, max] widened by half its spread. One-sided metrics use
[0, 2·max]. Two floors were set by hand: a minimum fill, so a tiny lost piece fails, and a minimum share of
highlights, so a matte render fails.

| Image set | n | judged catalogue |
|---|---|---|
| designer studio renders | 18 | **18** |
| degraded copies: blur, under/overexposed, noisy, cluttered background, tiny and off-centre | 36 | **0** |
| degraded copies: cut off | 6 | 1 (GPD-0006: the crop kept the pendant and only cut the chain) |
| the judge's own preview renders (numpy splats, 29 designs + 7 Tripo) | 36 | **0**: too dark and soft for catalogue |
| other training photos (Arion and dark-background renders, lifestyle photos) | 15 | 1 (the white-background panther render) |

![render quality](judge_calibration/img/render_quality_examples.jpg)

**Limit:** "catalogue" here means the white, high-key studio style of these designers. A good render on a
dark background fails `object_luma`. That is intended: the product's renders must look like this
catalogue. The Phase 3b Blender scene has to pass these same checks (5/5 test designs).

## 5. First real use: Phase 0 Tripo outputs vs their holdout photos

The judge was given the 7 Tripo v3.1 GLBs and the holdout **photos** only. The targets stay sealed.

| ID | Piece | Rubric scores (sil / motif / stones / prop / details) | Weighted | Verdict | Photo-silhouette IoU |
|---|---|---|---|---|---|
| H1 | halo solitaire, pavé shank | 4 / 4 / 3 / 4 / 3 | 3.70 | **MATCH** | 0.85 |
| H6 | princess solitaire, pavé shank | 4 / 4 / 4 / 4 / 3 | 3.90 | **MATCH** | 0.68 |
| H7 | flower drop earrings | 4 / 4 / 4 / 3 / 3 | 3.75 | **MATCH** | 0.37 |
| H4 | bracelet, 3 halo stations | 3 / 4 / 3 / 3 / 2 | 3.20 | **MATCH** | 0.26 |
| H2 | wave ring, pavé cluster | 2 / 3 / 2 / 3 / 2 | 2.45 | PARTIAL | 0.46 |
| H3 | open bow ring, pavé | 2 / 3 / 2 / 3 / 2 | 2.45 | PARTIAL | 0.40 |
| H5 | butterfly Y-necklace | 1 / 1 / 0 / 1 / 1 | 0.80 | DIFFERENT | 0.16 |

![H1](judge_calibration/img/C70_tripo_H1.jpg)
![H2](judge_calibration/img/C09_tripo_H2.jpg)
![H5](judge_calibration/img/C10_tripo_H5.jpg)

What it says, in line with `PHASE0_RESULTS.md`:

1. **The solitaires (H1, H6) are already "the same design" at the concept level.** Their stones are solid
   metal and the pavé is melted, which is exactly what the code steps (seats, pavé) replace.
2. **H2 and H3 are only PARTIAL**, because the reflective studio floor became a large flat sheet fused to the
   ring. The motif is right. Background removal before upload (Phase 0 next experiment 1) should move them to
   MATCH.
3. **H5 is DIFFERENT.** The butterfly never formed; a floor disc dominates.
4. **H4 and H7 match visually, although their Phase 0 chamfer was poor.** This confirms the Phase 0 reading:
   that score measured the gap between the assembled photo and the cast-parts layout, not the design.

Against the PLAN Phase 3 exit ("3/4 rings rated same design" on H1, H2, H3 and H6), raw Tripo scores **2/4 MATCH and
2/4 PARTIAL** today, before any repair or background removal.

## How to use the judges in the engine

```python
import judge as J
# Design match: candidate mesh vs the user's photo (production)
prov = J.AnthropicVisionProvider()  # needs ANTHROPIC_API_KEY (GitHub secret)
vision = prov.judge(candidate_renders, reference_photo)
verdict = J.judge_design_match(vision=vision,
                               spec=J.compare_spec(candidate_spec, reference_spec)).verdict
# Mesh vs mesh (e.g. a variation vs its parent, a repaired mesh vs its input)
geo = J.compare_features(J.geometry_features(mesh_a), J.geometry_features(mesh_b))
# Render quality (Phase 3b)
q = J.judge_render_quality("render.png")  # q.verdict in {"catalogue", "reject"}, q.failures
```

## Next steps

1. Add `ANTHROPIC_API_KEY`. Re-run the 94 sheets with `AnthropicVisionProvider` and compare against
   `judgments.json`. Fix the prompt, never the thresholds, until it reaches 87/87.
2. When Blender renders exist (Phase 3b), replace the splat previews in the sheets and re-check the
   matched-pair scores.
3. When new designer files arrive, add them to the calibration before using the judge on them (other
   styles, more hard negatives).
