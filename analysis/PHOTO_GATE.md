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

The calibration ran on GitHub Actions, in 6 shards with BiRefNet masks, and needed no Tripo credits.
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
- **Real photos:** 43/43 pass.
- **Degradations:** 251/252 caught with the right reason. Every degradation is 36/36 except cropped, at 35/36.
- **Margins:** each limit sits between the worst real photo and the least damaged copy.

  | check | limit | worst real photo | least damaged copy |
  |---|---|---|---|
  | resolution (px) | ≥ 240 | 362 | 175 |
  | blur σ (px) | ≤ 2.6 | 0.53 | 2.86 |
  | mean lum | ≥ 0.10 | 0.35 | 0.049 |
  | white share | ≤ 0.30 | 0.157 | 0.402 |
  | skin over hull | ≤ 0.50 | 0.246 (yellow gold on black, `Inked{E9B2…}`) | 0.587 |
  | objects | ≤ 4 | 3 (a screenshot showing several views) | 6 |
  | edge share / widest cut | ≤ 0.04 / ≤ 0.20 | 0.026 / 0.046 (`present.png`: a chain leaving the frame) | caught 35/36 |

- **The one miss:** the H5 lariat necklace (`12-10013P`).
  - The crop cut through its heart and butterfly drops; the image was checked by eye.
  - The long oblique chain makes the piece's outline and extent so large that the cut is only 2.3% of the outline
    and 4.3% of the extent. The real photo `present.png` reaches 2.6% / 4.6%, so no threshold on those two
    measures separates them.
- **Fix in the gate:** a third framing measure, `framing_cut`.
  - It compares how thick the piece is where the frame cuts it with the piece's median stroke width, both read
    from the distance transform, with the mask extended past the frame by edge replication.
  - The measure doesn't depend on orientation: a chain leaving the frame at any angle reads ≈ 1 stroke.
  - Measured locally with BiRefNet, the 4 real photos whose chain leaves the frame read 0.63–0.81. Their cropped
    copies read 2.55–7.5, the miss included.
  - The limit is 1.8.
- **Fix in the test:** the crop is area-weighted, cutting 45% of the piece's area, so on a necklace it always goes
  through the pendant.
- **Workflow fix:** the report commit is now rebased onto the branch before pushing. In run 2 the branch had
  moved while the shards ran, so the commit was rejected; this table is taken from the job log.

### Run 3 (area-weighted crop + `framing_cut`; workflow run 39416503946, `analysis/photo_gate/report.md`): **PASS**
- **Real photos:** **43/43 pass** (36 training images and the 7 holdout photos).
- **Degradations:** **252/252 caught with the right reason.** Every one of the 7 degradations scores 36/36.
- **Margins** (worst real photo vs the least damaged copy that check alone catches; every crop is caught by at
  least one of the three framing measures):

  | check | limit | worst real photo | least damaged copy |
  |---|---|---|---|
  | resolution (px) | ≥ 240 | 362 | 175 |
  | blur σ (px) | ≤ 2.6 | 0.53 | 2.86 |
  | mean lum | ≥ 0.10 | 0.35 | 0.049 |
  | white share | ≤ 0.30 | 0.157 | 0.402 |
  | skin over hull | ≤ 0.50 | 0.246 | 0.587 |
  | objects | ≤ 4 | 3 | 6 |
  | edge share | ≤ 0.04 | 0.026 | 0.034 |
  | widest edge run | ≤ 0.20 | 0.046 | 0.060 |
  | framing_cut (strokes) | ≤ 1.8 | 0.81 | 1.26 |

- **Known limits:**
  - **Framing:** the thinnest margins are in the framing measures, since a chain leaving the frame and a cut
    through a thin piece look alike at the edge.
  - **Skin:** detection reads up to 0.25 on yellow gold. A hand that covers part of a ring, rather than most of
    it, therefore relies on the understanding step's `occluded_fraction`.
  - **Separate items:** pixels cannot tell several views of one piece from several different items, so
    `distinct_items` from the view reading decides that.
  - **Next:** fresh real customer photos, especially worn and occluded ones, become regression cases as they
    arrive (ledger #49).

## Detail on the piece (founder #115)

`check(photo, size_mm=…)`: the piece's long side in resolved pixels over its largest dimension in mm, refused under
32. Resolved pixels are halved while halving the picture loses next to nothing, so a picture enlarged twice gains
nothing; enlarged 1.5 or 3 times it can still gain up to 1.5 times. Without a size the check is left out. Not yet
passed in by the engine: the customer has not chosen a size when the photo is gated.

The limit rests on one ruling on one object, the Met 15.95.33 bracelet (25 and 30 px/mm, refused). It cannot tell a
soft photo from a clean small one. Judged on the classical mask (no BiRefNet here), sizes from our own sign-offs:

| | px/mm |
|---|---|
| asked to be refused: Met 15.95.33, two photos | 25, 30 |
| asked to pass: Met 547771 (3), DP139144, Met 324171 (4) | 38–40, 56, 71–92 |
| our pieces passing | CB07 33, CB08 33, CB09 33, met450957 33, sunflower 38, N6 41, CB11 42, glbr0031 47, rehearsal_r2 52, neck10010 63, H5 68, rg154 76, N5 81, rg193 85, rg173 88, rg230 93, rg158 96 |
| our pieces refused | N7 10, CB23 11, CB21 11, CB19 14, CB17 17, CB04 18, met451447 20, CB22 21, scrollband 22, CB10 23, CB05 24, panther 24, ring008 26, CB13 28, CB02 29, CB14 32 |
| not judged (no size or no photo) | CB03, CB06, CB15, CB16, CB18, met238030, rehearsal_r1, r3, r5 |

Many of the refused ones are clean web pictures of 600–850 px, clear to look at. Whether they are too unclear to
judge small detail on is the founder's call before the limit is switched on.

## Integration

- **`engine/job.py`: wired in this PR.** Step 0 `photo_gate` runs `check_many` on the customer's 1–3 photos
  (`run_job(..., extra_photos=[...], views=[...])`, CLI `job.py photo [extra photos …]`).
  1. A fail ends the job with status `declined` and `requests`, before any Tripo spend. That is the only decline the
     job has.
  2. On a pass the best passing photo becomes the main input, and preprocess reuses the gate's mask
     (`report.from = photo_gate`). The other passing photos are listed in `extra_views` for the Tripo multi-view
     route.
  3. Without the module, the step is `skipped` and the job is `partial`, never declined.
- **`engine/retry.py` (`guarded_job`):** a declined photo stops at attempt 0. There is no verify, no retry, no Tripo
  call and no regression item. The callback is the no-charge `needs_attention` shape, with the request as
  `message` and `result.needs_attention.photo = true` (`web/ENGINE_CONTRACT.md`).
- **`engine/understand.py` (PR #30):** add `distinct_items`, `occluded_fraction` and `hidden_key_sides` to the
  `view` reading. Until then the gate uses the pixel checks alone.
- **Web app:** show the requests verbatim, and let the customer add a second or third photo.
