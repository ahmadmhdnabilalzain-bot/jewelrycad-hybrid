# Photo-quality gate (`engine/photo_gate.py`): calibration

**Founder rule (ledger #50).** The engine designs ANY design, however complex. The ONLY allowed reason to decline
a customer photo is its QUALITY. The gate is that one rule in code. It runs first in the job and the web app,
and every fail comes with a plain-language request. A second or third photo can fix a fail
(`check_many`): the job goes ahead if any photo passes, and the other passing photos become extra views for
Tripo multi-view.

**No check looks at design complexity.** Nothing counts stones, motifs, edges or detail. Texture and fine detail
can only make the blur estimate look sharper, never blurrier. The self-check proves that a dense lattice with
fine texture passes.

## The checks

All checks run on the piece mask from `engine/preprocess.py` (BiRefNet; the image's own alpha for studio
renders), in the original photo's pixels.

| check | measure | limit | request on fail |
|---|---|---|---|
| resolution | piece bbox, long × short side (px) | ≥ 240 × 110 | larger or closer photo |
| sharpness | edge blur σ (px, piece's long side at 512 px), from the drop in gradient energy under a known Gaussian probe σp = 1.5: σ = σp / √(r² − 1) | ≤ 2.6 | sharper photo |
| exposure_dark | mean piece luminance; share of crushed-black piece pixels | lum ≥ 0.10; black ≤ 0.45 | brighter photo |
| exposure_bright | share of piece pixels with ≥ 2 channels at 0.98 or above (blown-out gold goes flat yellow, not white); mean lum | ≤ 0.30; lum ≤ 0.94 | less glare |
| single | separate large objects (≥ 15% of the largest, after closing 2% gaps); view reading `distinct_items` | ≤ 4; distinct ≤ 1 | only the piece you want |
| framing | share of the piece outline on the photo edge; widest single cut by one edge relative to the piece's extent along it; piece thickness where the frame cuts it over its median stroke width (distance transform, frame extended by edge replication) | ≤ 0.04; ≤ 0.20; ≤ 1.8 | the whole piece |
| visibility | smooth skin-coloured area (YCbCr skin box plus low texture) over the piece's convex hull; view reading `occluded_fraction`, `hidden_key_sides` | ≤ 0.50; ≤ 0.25; none | not covered, or add a side/back view |

**Several objects.** A pair of earrings, or 2–4 views of one piece, is common and passes. Pixels cannot
tell several views of one piece from several different items; the understanding step can. So
`distinct_items > 1` from the view reading fails the photo, and pixels alone fail only a collection of
more than 4 objects.

**Worn on a body is never a fail by itself.** It fails only when the piece is covered (skin over more
than half its hull, or `occluded_fraction > 0.25`) or its key sides don't show. Hidden key sides are fixed by a
second passing photo.

## Calibration protocol (`analysis/photo_gate/calibrate.py`, `.github/workflows/photo-gate.yml`)

The calibration ran on Ubicloud, in 6 shards with BiRefNet masks, and needed no Tripo credits.
- **Real photos:** every image in `training_originals.zip` and the 7 holdout PHOTOS (`holdout_photos.zip` only;
  the targets are never downloaded). **All must pass.**
  - The training zip holds 36 images: the 29 decoded pairs' photos plus copies of the 7 holdout photos (photos
    only, no STLs).
  - So 43 photos were gated, 36 of them unique.
- **Degradations** of the 36 reference photos (the 29 pairs and the 7 holdouts). **Each must fail with its reason:**

| degradation | how | expected reason |
|---|---|---|
| downscaled | piece long side ≈ 150 px | resolution |
| blurred | Gaussian σ = 6 px at the gate's working scale | sharpness |
| dark | × 0.06 | exposure_dark |
| blown_out | × 2.5 + 0.1, clipped | exposure_bright |
| cropped | the frame cuts the largest object (one earring of a pair) so that 45% of it is outside | framing |
| hand | a smooth, shaded skin ellipse with slight noise over the centre of the piece | visibility |
| six_items | six cut-out copies on a table | single |

## Results

### Run 1 (initial thresholds; `analysis/photo_gate/report_run1.md`)
- **Real photos:** 43/43 pass.
- **Degradations:** 247/252 caught with the right reason. downscaled, blurred, dark, hand and six_items: 36/36
  each. blown_out 34/36. cropped 33/36.
- **Misses and fixes:**
  - Two blown-out copies had white shares of 0.434 and 0.402, under the 0.45 limit, while real photos reach at most
    0.157. **Fix:** white ≤ 0.30.
  - Two earring pairs (`001-3.jpg`, `122-3.jpg`): the crop missed the main earring, so the photo still showed one
    whole earring. That is a fine photo, so the degradation was wrong. **Fix:** cut the largest object.
  - One tall pendant (`12-10013P`): the cut touched only 2.3% of the outline, because the chain makes the bbox
    tall. **Fix:** a second measure, the widest single cut on one edge relative to the piece's extent along it.
    A chain leaving the frame is a thin run; a cut through the piece is a wide one.

### Run 2 (white ≤ 0.30, edge run ≤ 0.20; workflow run 39410438053)
- **Real photos:** 43/43 pass, with wide margins: blur σ ≤ 0.53 (the limit is 2.6), piece ≥ 362 px (240), white
  ≤ 0.157 (0.30), skin ≤ 0.25 (0.50).
- **Degradations:** 251/252 caught. Every set is 36/36 except cropped, at 35/36.
- **The miss:** the tall lariat pendant `12-10013P`. The crop cut its heart and butterfly drops in half, but the
  long oblique chain makes the piece's bbox and outline so large that the cut is only 2.3% of the outline and 4.3%
  of the extent. The real photo `present.png` reaches 2.6% / 4.6%, so no threshold on those two measures separates
  them. **Fix:** a third framing measure, `framing_cut`.
  - It compares how thick the piece is where the frame cuts it with the piece's median stroke width, both read
    from the distance transform, with the mask extended past the frame by edge replication.
  - The measure doesn't depend on orientation: a chain leaving the frame at any angle reads ≈ 1 stroke.
  - Measured locally with BiRefNet, real photos whose chain leaves the frame read 0.63–0.81. Their cropped
    copies read 2.55–7.5, the miss included.
  - The limit is 1.8.

### Run 3 (final thresholds; `analysis/photo_gate/report.md`)

RUN3_RESULTS

## Integration

- **`engine/job.py`: wired in this PR.** Step 0 `photo_gate` runs `check_many` on the customer's 1–3 photos
  (`run_job(..., extra_photos=[...], views=[...])`, CLI `job.py photo [extra photos …]`).
  1. A fail ends the job with status `declined` and `requests`, before any Tripo spend. That is the only decline the
     job has.
  2. On a pass the best passing photo becomes the main input, and preprocess reuses the gate's mask
     (`report.from = photo_gate`). The other passing photos are listed in `extra_views` for the Tripo multi-view
     route.
  3. Without the module, the step is `skipped` and the job is `partial`, never declined.
- **`engine/understand.py` (PR #30):** add `distinct_items`, `occluded_fraction` and `hidden_key_sides` to the
  `view` reading. Until then the gate uses the pixel checks alone.
- **Web app:** show the requests verbatim, and let the customer add a second or third photo.
