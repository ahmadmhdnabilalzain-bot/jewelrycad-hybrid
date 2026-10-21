# Render-quality judge: calibration and the Phase 3b exit run (issue #63)

The customer approves the renders before the piece is cast, so a render must look like a catalogue photograph.
No human reviews them (ledger #31). `engine/render_judge.py` gives every render one verdict:
**CATALOGUE / ACCEPTABLE / REJECT**.

How the verdict is made:

1. **Deterministic pre-checks** (no vision). Any failure is a REJECT:
   - resolution ≥ 1200 px on the long side;
   - the frame is not empty;
   - clipped highlights;
   - background and object noise;
   - when the renderer hands over masks: gem pixels inside the metal silhouette (a floating gem).
2. **Calibrated metric ranges.** `judge.judge_render_quality`, from `JUDGE_CALIBRATION.md` §4.
3. **A vision rubric**, scored 1–5 on seven criteria: metal realism *of the ordered metal*, gem realism, lighting,
   background, framing, sharpness and artefacts.
   - Verdict rules: CATALOGUE needs every score ≥ 4 and a mean ≥ 4.3. Any score ≤ 2 is a REJECT.
   - CATALOGUE also needs the metric ranges; when they fail, the verdict is capped at ACCEPTABLE.
   - **Without a vision judgment, the best possible verdict is ACCEPTABLE.** The table below shows why: the
     deterministic checks alone pass 6 of the 36 degraded images.

During development the vision judgments are made by a Claude session and recorded as data (ledger #35,
`RecordedRenderProvider`). At launch, `AnthropicRenderProvider` sends the same rubric to the API, with a JSON
schema for the output.

Reproduce with `analysis/render_judge/calibrate.py` (stages `make`, `sheets`, `exit`, `report`). The data comes
from releases `training-data-v1` and `renders-gold-v1`; the holdout targets are never used. Recorded
judgments, results and keys are in `analysis/render_judge/`.

## Protocol

- **Positives:** the designers' 18 `*@R-viwe*` studio renders from `training-data-v1`. They are 18k rose gold
  with diamonds: 11 rings, 4 bracelets and 3 pendants. Each is composited on white at 2048 px.
- **Negatives:** two degraded copies of each positive, 36 in all. There are nine kinds, four of each, chosen to be
  what a broken Blender render looks like:
  - `flat_lighting`: the shading squashed to 30 % around its mean;
  - `wrong_metal`: rose gold rendered as a white metal, while the order still says rose gold;
  - `missing_gems`: the gem pixels filled with flat metal, so the seats look empty;
  - `noise`: grain and fireflies;
  - `blur`;
  - `cropped`: a third of the piece outside the frame;
  - `black_faces`: inverted-normal triangles;
  - `floating_gem`: a faceted gem drawn off the piece;
  - `zfight`: stripes over the metal.
- **Blind:** all 54 images were shuffled into R01..R54 and judged on review sheets, two images per sheet. Each
  sheet shows only what the production provider is told: the ordered metal and whether there are stones. The
  key (`key.json`) was opened only after every judgment had been recorded.

![one image of each kind](render_judge/img/examples.jpg)

## Results

| Set | n | CATALOGUE | ACCEPTABLE | REJECT | Deterministic checks alone pass it (pre-checks + metric ranges) |
|---|---|---|---|---|---|
| designer studio renders | 18 | **18** | 0 | 0 | 18 |
| degraded: flat lighting | 4 | 0 | 0 | 4 | 0 |
| degraded: wrong metal | 4 | 0 | 0 | 4 | 0 |
| degraded: missing gems | 4 | 0 | 0 | 4 | 0 |
| degraded: noise | 4 | 0 | 0 | 4 | 0 (pre-check: object noise) |
| degraded: blur | 4 | 0 | 0 | 4 | 0 |
| degraded: cropped | 4 | 0 | 0 | 4 | 0 |
| degraded: black faces | 4 | 0 | 0 | 4 | **3** |
| degraded: floating gem | 4 | 0 | 0 | 4 | **3** |
| degraded: z-fighting | 4 | 0 | 0 | 4 | 0 |
| **all negatives** | 36 | **0** | 0 | 36 | 6 |

**Done-criteria (issue #63):**
- ≥ 95 % of the positives rated ACCEPTABLE or better: **18/18** (all of them CATALOGUE).
- No degraded negative rated CATALOGUE: **0/36**, and all 36 are REJECT.

`test_render_judge.test_recorded_calibration` re-checks both criteria in CI from the recorded results.

**Why vision is required:** the deterministic checks alone pass 6 of the 36 degraded images:
- 3 of the 4 black-face images;
- 3 of the 4 floating gems.

These defects are small in area, so exposure, sharpness and framing barely move. The vision rubric catches all
of them (artefacts 1–2). Without the object-noise pre-check, the metric ranges also passed 3 of the 4 grainy
images; the pre-check now rejects all 4.

**Pre-check thresholds** (`render_judge.py`), measured on the calibration set and the 66 Blender renders of
`renders-gold-v1`:

| Check | Designer renders | Blender gold renders | Degraded | Threshold |
|---|---|---|---|---|
| object noise (MAD of image − 3×3 median) | ≤ 0.023 (fine chains) | ≤ 0.011 | grain ≥ 0.031 | 0.027 |
| background noise | ≤ 0.003 | ≤ 0.014 (bangle contact shadows) | grain ≈ 0.010 | 0.02, a gross-failure guard only |
| resolution | 2048+ | 2048 | – | 1200 px |

**Limits of the pre-checks:**
- **Clipped highlights** can only be measured with an alpha channel. On a flat white image, blown metal merges
  into the background mask. The renderer's PNGs are RGBA, so the check works on real renders; on these
  composited calibration images it reads 0.
- **Gem containment** needs gem and metal masks. Since #162, `render.object_masks` projects them from the posed
  meshes, and a gem that touches the metal counts as held (a crown above its claws is not inside the filled
  silhouette). Floating gems are also caught by the vision rubric (4/4 here).

## Exit run: 5 complex gold designs (`renders-gold-v1`)

The PLAN exit asks for "5/5 test designs at catalogue quality". The test set is 5 complex designs from
`renders-gold-v1` (ledger #48), each in the karat a customer would order. For each design, the first 4 offered
views (`render_01..04`, the approval page's order) were judged blind on review sheets. The metric ranges are
metal-aware (`render.judge_ranges`).

**Design rule:**
- REJECT views are never offered to the customer.
- CATALOGUE needs a CATALOGUE hero and ≥ 75 % CATALOGUE views.
- ACCEPTABLE when some views can be offered.

| Design | Gold | Views 01–04 | Design verdict | What the judge saw |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | crisp scales and beads; gold slightly pale; the empty claw head reads as a semi-mount |
| dragon signet | 21k yellow | C A C C | **CATALOGUE** | front view (02): a thin vertical seam line down the face |
| crouched panther ring | 22k yellow | A C C A | ACCEPTABLE | hero (01): the big smooth flank mirrors a khaki/olive grey, so the gold reads brassy; top view (04): a fold line on the smooth back |
| key pendant 12#10010P | 21k yellow | C C A **R** | ACCEPTABLE | view 03 just misses the sharpness floor (0.128 vs 0.1287); **view 04 (side): a jagged dark reflection on the head band and near-black flat faces on the bit**, confirmed on a full-resolution crop |
| 3alola drop earring | 22k yellow | A A A A | ACCEPTABLE | flat, low-contrast light; pale beige gold; the bars barely modelled |

![exit views](render_judge/img/exit.jpg)

**Exit score: 2/5 designs at catalogue quality** (mermaid, dragon). All 5 are presentable, and 13 of the 20
views are CATALOGUE.

**The PLAN exit is not met yet.** The metric gate in `RENDER_RESULTS.md` passed all 9 designs. The calibrated
vision judge finds three faults that the metrics cannot see:

1. **Flat studio light on simple, smooth forms:** the earring, and the panther's flank. The Blender scene needs
   stronger key/rim contrast and darker reflection cards, so that large polished faces show the black-and-white
   gradients the designers' renders have.
2. **Large flat faces that mirror a dark part of the studio:** the pendant bit's end faces. That is a lighting fix
   (a fill card behind the camera).
3. **Tessellation visible in mirror reflections:** the jagged mark on the pendant head band and the panther's fold
   line. The fix is smooth shading with auto-smooth, or a subdivision pass on flat polished bands.

**`render_04` of the pendant was offered to the customer by `render_job` today. With this judge it would not be.**

## Renderer fixes and re-judging (#162)

Root causes found by look-dev with Blender 5.1.2:

| Fault (round 1) | Root cause | Fix |
|---|---|---|
| pale beige/khaki gold on smooth forms (earring, panther flank) | the yellow-gold base colour was a cream (0.94, 0.81, 0.57) much paler than the alloy; textured pieces only looked right because interreflection deepened it | colour (0.97, 0.81, 0.45): the 18k alloy's saturation (blue/red 0.46) with green/red 0.835 |
| near-black flat faces (pendant bit) | they mirror the low dark flag (`card_low`) whole | `card_low` mid-grey (level 0.15); a bright card around the camera |
| jagged dark mark (pendant head band) | a hard flag edge mirrored by tessellated normals | wider flags with soft edges (`render/scene.py`) |
| seam line (dragon front) | geometry: the textured outer shell of `dragon.stl` is open along the front, the inner body shows through | none in the renderer (the cast mesh is not changed) |

Round 2 used the alloy F0 itself (0.99, 0.78, 0.44). It fixed the smooth forms, but the textured 18k mermaid turned
peach-pink, because deep texture compounds the low green/red over several bounces. That is a wrong metal for the
order, and the colour moved to the value above. A second Claude session judged round 2 blind on its own
(`E2_xx`, `exit2_key.json`). Its score was 3/5: the mermaid ACCEPTABLE for the rose cast, the panther hero
ACCEPTABLE, the other three CATALOGUE.

**Round 3** (render.yml run 39468403912, `renders-gold-v1`). The 20 views were judged blind with shuffled ids
(`calibrate.py exit --round 3`, keys `E3_xx`, `exit3_key.json`):

| Design | Gold | Views 01–04 | Design verdict | Remaining faults |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | none |
| crouched panther ring | 22k yellow | A C C A | ACCEPTABLE | the hero passes vision but its sharpness is 0.121, under the calibrated floor 0.1287 (the soft flag edges lowered the strongest gradients on the smooth flank); low_hero: an olive flank between highlights |
| dragon signet | 21k yellow | C A C C | **CATALOGUE** | the front seam (geometry) |
| key pendant 12#10010P | 21k yellow | C C C A | **CATALOGUE** | side view: the bit faces are dull olive-gold, no longer black; the head band reflection still has a wavy edge at full size |
| 3alola drop earring | 22k yellow | C C C C | **CATALOGUE** | none |

**Round 3: 4/5** (round 1: 2/5). The panther hero's sharpness depends on how it is measured. Flattened on
white, as the calibration's designer renders are (`calibrate.py`), it is 0.121. As the RGBA PNG that `render_job`
judges, it is 0.135: the alpha mask keeps the near-white highlight edges that thresholding against the white
background drops. The like-for-like number is the on-white one, so the exit uses it. The renderer gate is
therefore slightly more lenient than the calibration on sharpness; that is a follow-up. Round 1's panther hero was
0.123 on white, so the shortfall predates the #162 changes. The calibration still holds after the judge changes: 18/18 positives
CATALOGUE, 0/36 negatives at CATALOGUE.

**After round 3** (roughness, not yet a scored round):
- Yellow-gold roughness 0.07 → 0.04. This lifts the panther hero's on-white sharpness to 0.130, over the 0.1287
  floor. At 0.03 the dragon's inner shank mirrored its own contact shadow as crushed black, and clip_low
  (0.006–0.011) failed the metric gate.
- Render run 39482255072 (roughness 0.04): every design passes the gate, with 6–8 catalogue views each.
- A full-resolution check of the panther hero shows the same olive-tan mid-tones on the big upper flank as round 3.
  At the production judge's size (1568 px) that is metal realism 3, so the panther stays ACCEPTABLE.
- This review was not blind for the panther: its rows of `exit4_key` were opened mid-review. It is therefore
  recorded here as look-dev, not as a scored round.
- A warm-tinted studio (world × (1.0, 0.88, 0.68)) turns that flank amber-tan instead of olive. It costs sharpness,
  though (0.1266, below the floor), so it was not adopted.

**Round 4, scored blind** (the same run 39482255072, roughness 0.04). A separate builder-b session judged it. The
renders were downloaded from `renders-gold-v1` and turned into shuffled sheets with `calibrate.py exit --round 4`
(`E4_xx`, `exit4_key.json`). All 20 views were judged before the key was opened.

| Design | Gold | Views 01–04 | Design verdict | Remaining faults |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | none |
| crouched panther ring | 22k yellow | A C C A | ACCEPTABLE | hero (01) and top (04): the large smooth flank is olive/khaki between highlights (metal realism 3). The sharpness metric now passes |
| dragon signet | 21k yellow | C C C C | **CATALOGUE** | the front view now passes as well |
| key pendant 12#10010P | 21k yellow | C C C C | **CATALOGUE** | side: the bit faces are slightly dull but not dark |
| 3alola drop earring | 22k yellow | C C C C | **CATALOGUE** | the gold is a touch pale |

**Round 4: 4/5, with 18/20 views CATALOGUE.** The blind verdict agrees with the look-dev note above: the panther's
olive flank is the only blocker left.

**Round 5, scored blind** (render.yml run 39501210013, 64daceb: a warm, darker studio for yellow gold, world tint
(1.0, 0.82, 0.55) at white 0.2, light power 0.22). Sheets from `calibrate.py exit --round 5` (`E5_xx`,
`exit5_key.json`); all 20 views were judged before the key was opened.

| Design | Gold | Views 01–04 | Design verdict | Remaining faults |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | none |
| crouched panther ring | 22k yellow | A A C A | ACCEPTABLE | the smooth flank is still olive/khaki (metal realism 3) |
| dragon signet | 21k yellow | C A C C | **CATALOGUE** | front: clip_low 0.006 (limit 0.0058) |
| key pendant 12#10010P | 21k yellow | A A A A | ACCEPTABLE | object_luma 0.59–0.62, under the 0.707 floor: the darker studio needs more than the meter's ±2 stops |
| 3alola drop earring | 22k yellow | A A A A | ACCEPTABLE | the smooth bars read pale cream/khaki (metal realism 3) |

**Round 5: 2/5, a regression from round 4.** The darker studio is reverted.

**The measured cause of the olive/khaki flank** is display saturation. These are the median HSV saturations of the
mid-tones (value 0.5–0.9) of each round-5 hero view:

| design | mid-tone saturation | hue | judged |
|---|---|---|---|
| panther (smooth) | 0.29 | 44° | olive/khaki |
| earring (smooth bars) | 0.28 | 45° | cream/khaki |
| mermaid (beads, scales) | 0.54 | 41° | catalogue |
| dragon (scales) | 0.59 | 42° | catalogue |
| pendant (openwork) | 0.59 | 42° | catalogue gold (luma too low) |

0.28 is exactly one bounce of the base colour (0.97, 0.81, 0.45) off a white studio. Smooth surfaces show one
bounce, while texture compounds the alloy's F0 over several and reads as rich gold. No studio setting fixes both
kinds of piece: a warmer world barely reaches a flank that mostly mirrors the white area lights.

**Fix (after round 5): colour depth in development** (`render.deepen`, `deepen_meter`, the metal's `deepen_sat`).
- The fix adds the missing bounces: the linear metal pixels are multiplied by (F0 / max F0) ** t.
- t is metered per view, in the same way as the exposure, so the median mid-tone saturation reaches 0.48. That is
  under the textured pieces' 0.54–0.59, which are left alone (t = 0).
- Extra bounces move the hue towards orange gold (41°), like real texture does, not towards lemon.
- Only the metal mask is changed, so stones keep their colour. Neutral metals have no `deepen_sat`.
- The studio is back at the round-4 setting (white 0.4, light power 0.4, no world tint).

**Round 6, scored blind** (render.yml run 39508453626, ebc0e3a: colour depth). Sheets from `calibrate.py exit
--round 6` (`E6_xx`, `exit6_key.json`). All 20 views were judged before the key was opened; the smooth-flank views
were also inspected at full resolution, still blind. The calibration re-ran unchanged: 18/18 positives
CATALOGUE, 0/36 negatives.

| Design | Gold | Views 01–04 | Design verdict | Remaining faults |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | none |
| crouched panther ring | 22k yellow | A C C A | ACCEPTABLE | hero (01): vision CATALOGUE (the flank now reads yellow gold), but on-white sharpness 0.120 < 0.1287 (round 4: 0.130; the gate's RGBA measure is 0.143). Top (04): the wide flat flank is still pale cream/khaki (metal realism 3) |
| dragon signet | 21k yellow | C C C C | **CATALOGUE** | none |
| key pendant 12#10010P | 21k yellow | C C C C | **CATALOGUE** | luma back in range |
| 3alola drop earring | 22k yellow | C C C C | **CATALOGUE** | the bars now read yellow gold, not cream |

**Round 6: 4/5, with 18/20 views CATALOGUE.** Colour depth fixed the earring and the panther's olive cast, and every
view's mid-tone saturation measures 0.47–0.49. Deepening multiplies the highlights by F0^t too, so the metered
exposure compresses the luma gradients, and the panther hero lost sharpness on white.

A second builder-b session judged the same sheets blind and independently, and also found 4/5: all 20 views
passed vision, the panther failed only on sharpness, and the earring was "a touch lemon". The two judges disagreed
on one view, the panther top (04): metal realism 4 there, 3 here. `judgments.json` keeps the judgments above,
which were pushed first.

**After round 6: highlight protection** (`DEEPEN_KNEE`). Deepening also tinted the specular cores, and at the
same metered luma a saturated colour has less display contrast, so the highlight edges softened. The filter now
fades out between display luma 0.4 and 0.8, measured at the view's undeepened exposure, so the white lights' cores
stay near-white, as on real gold. Look-dev on a local render of the panther 22k (bpy 5.1.2, final preset, on-white,
as `calibrate.py` measures it):

| variant | hero sharpness | top sharpness | mid-tone saturation |
|---|---|---|---|
| no deepen | 0.1339 | 0.1329 | 0.38 |
| deepen everywhere (round 6) | 0.1278 | 0.1262 | 0.48 |
| deepen at constant luminance | 0.1282 | 0.1268 | 0.48 |
| **deepen with highlight knee (pushed)** | **0.1339** | **0.1335** | **0.48** |

Risk for round 7: the knee also leaves the wide flat flank of the panther top view less deepened where it is
bright (the view judged cream above). It measures a little paler than full deepening, but still yellow, in the
local look-dev.


**Round 7, scored blind** (render.yml run 39513769609, af6c87a: highlight knee). Sheets from `calibrate.py exit
--round 7` (`E7_xx`, `exit7_key.json`); the assets' timestamps all fall inside that run, so no other branch raced
it. All 20 views were judged before the key was opened; the panther views were also inspected at full resolution,
still blind.

| Design | Gold | Views 01–04 | Design verdict | Remaining faults |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | none |
| crouched panther ring | 22k yellow | A C C A | ACCEPTABLE | hero (01): the big upper flank's mid-tones and dark reflections read olive/khaki (metal realism 3); its on-white sharpness now passes. Top (04): vision CATALOGUE, but on-white sharpness 0.125 < 0.1287 |
| dragon signet | 21k yellow | C C C C | **CATALOGUE** | small stair-stepped silhouette edges (artefacts 4) |
| key pendant 12#10010P | 21k yellow | C C C C | **CATALOGUE** | profile: bit end faces a little dark olive (artefacts 4) |
| 3alola drop earring | 22k yellow | C C C C | **CATALOGUE** | none |

**Round 7: 4/5, with 18/20 views CATALOGUE.** The knee gave the hero back its sharpness, but it also left the
bright half of the flank less deepened, and the hero's olive cast returned (round 6, deepened everywhere, passed
vision). The top view still misses the floor on the published PNG (shadow included), as predicted in the round-6
notes. Mid-tone statistics (median hue 45–46°, saturation 0.48 in display value 0.65–0.85) are the same on every
design: what separates the panther is how much of its area sits in that band (9–13 % against 0.6 % for the
earring), a broad mustard field instead of a gradient from bright highlights into rich recesses.

A second builder-b session judged round 7 independently and blind. It agreed on 18 of the 20 views, but it scored
the panther hero metal realism 4 ("mid-tones lean mustard, dark reflections olive") and the top view 3. That
would make the panther CATALOGUE (C C C A). The two judges see the same cast and disagree only on its grade, so
the hero is borderline. The conservative record above stands: **round 7 is 4/5**.

**What is left to fix: hue, not saturation.** The smooth flanks' mid-tone hue is 45.5°, while the textured pieces
that read as rich gold sit at 41–42° (rounds 5–7). The per-channel F0 filter raises saturation, but after the
Khronos tone mapper it does not move the hue towards orange. Two ways to warm it: meter a hue target next to
`deepen_sat`, or use a warmer filter colour, e.g. F0 with more copper. Keep the highlight knee, because it is
what holds sharpness. The top view's 0.125 also needs about 0.004 more edge contrast.
**After round 7: output sharpening** (`render.sharpen`, METALS gold_yellow `"sharpen": 0.6`, inherited by every
yellow karat). This is a luminance unsharp mask in development: σ = 1.5 px at 2048 px, inside the opaque piece only, with
one equal RGB offset so the hue is kept. Look-dev: the panther 22k hero and top views rendered locally (bpy 5.1.2, final preset),
reproducing round 7 exactly (deepen 0.419/0.575, RGBA sharpness 0.1523/0.1424). They were re-developed from the kept linear
images and measured the way the exit score does: the published PNG with the contact shadow, composited on white.

| variant | hero on white | top on white | look |
|---|---|---|---|
| round 7 (knee 0.8) | 0.1307 | 0.1251 ✗ | flank khaki |
| no knee (round 6) | 0.1199 ✗ | 0.1167 ✗ | same |
| no knee + sharpen 0.6 | 0.1370 | 0.1333 | same |
| **knee 0.8 + sharpen 0.6 (pushed)** | **0.1510** | **0.1440** | same; clip_high ≤ 0.0017, no halo at 100 % |
| no knee + sharpen 0.8 | 0.1426 | 0.1388 | dark reflections start to get outlined |

Colour experiments for the flank, all rejected:
- deepen_sat 0.52/0.56 reads more mustard; top sharpness falls to 0.127 at 0.56.
- Extra bounces in the shadows only (linear luma < 0.2) turn the dark bands brown, but the broad flank stays khaki.
- A display hue rotation of 3–6° towards orange tips the whole piece rose, the round-2 failure.

The flank's colour sits at the metal-realism 3/4 boundary (round 6: vision CATALOGUE on the hero; round 7: 3 and 4 from the two judges). Sharpen covers the top view's missing ~0.004 of edge contrast noted above; a hue target is still open. If
round 8 still scores it 3, the lever left is the light, not development: a large bright card placed where the
upper flank mirrors it, so that area becomes a bright gold gradient instead of a mid-value field.

**Round 8, scored blind** (render.yml run 39519358670, 8e50837: sharpen 0.6 on every view; every asset's timestamp
falls inside the run; `E8_xx`, all 20 views judged before the key was opened). **3/5, a regression.**

| Design | Gold | Views 01–04 | Design verdict | Remaining faults |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | none |
| crouched panther ring | 22k yellow | A C C A | ACCEPTABLE | hero: the flank is still olive/khaki (metal 3; same colour as round 7, only crisper). The 4th offered view is now back_three_quarter, at 0.112 on white |
| dragon signet | 21k yellow | A A A A | ACCEPTABLE | sharpening pushed the dark inner-shank reflections to black: clip_low 0.007–0.010 on 7/8 views, so the render gate failed; the front also shows the known geometry seam (artefacts 3) |
| key pendant 12#10010P | 21k yellow | C C C C | **CATALOGUE** | none |
| 3alola drop earring | 22k yellow | C C C C | **CATALOGUE** | none |

**After round 8: metered sharpening** (`render.sharpen_meter`, `SHARPEN_TARGET = 0.145` on white before the
shadow). A fixed amount on every view was the mistake: the textured pieces were already crisp (0.19–0.23), and the
mask crushed their dark reflections and pushed the pendant over the sharpness ceiling. Now each view is sharpened only
up to the target, with at most the metal's `sharpen` (0.6). The offset also never pushes a pixel under display luma
0.03 or over 0.97. I re-checked on the round-7 published PNGs: every dragon, mermaid and earring view and the crisp pendant
views get 0 and are unchanged. The panther hero gets 0.39, top 0.58, and back_three_quarter and low_hero 0.6; the
pendant's back_three_quarter gets 0.54. Local panther render, with the shadow, as the exit score measures it: hero 0.142, top 0.136
(floor 0.1287).

**After round 9: hue** (`render.keep_hue`, METALS gold_yellow `"keep_hue": 42.0`, 3cfd833). The smooth flank had the
catalogue saturation, but its mid-tones sat at HSV hue 45.5°, greener than the 18k F0's 41.5°. `keep_hue` lowers G
on the metal's mid-tones and shadows towards 42°, keeping each pixel's luma. It does nothing to highlight cores or to
pixels that are already warmer, so it cannot tip the piece to rose. Locally the panther hero went from 45.5° to 42.7°,
with sharpness unchanged. Round 9 (run 39522401817) was never scored: a look-dev session had already seen its
panther hero, and its assets were overwritten before a blind judge could take them.

**Round 10 had to be rendered twice.** The first render (run 39524788955) was overwritten on `renders-gold-v1` by
run 39526939369 from another branch, which carries the render path without keep_hue. Since fccced0, `render.yml`
publishes to `renders-gold-v1` only from main; every other branch publishes to its own release,
`renders-gold-<branch>`. Round 10 is run 39528826139, published to `renders-gold-claude-builder-b-render-fixes`.

**Round 10, scored blind** (keys `E10_xx`, `exit10_key.json`; all 20 views were judged and recorded before the
key was opened). **5/5 CATALOGUE: the Phase 3b exit is met.**

| Design | Gold | Views 01–04 | Design verdict | Remaining faults |
|---|---|---|---|---|
| mermaid ring | 18k yellow | C C C C | **CATALOGUE** | none |
| crouched panther ring | 22k yellow | C C C A | **CATALOGUE** | hero: warm yellow flank, no olive cast (metal 4, the first CATALOGUE hero since round 6). View 04 (high view): the wide flat flank still reads pale beige/khaki and low in contrast (metal 3, lighting 3) |
| dragon signet | 21k yellow | C C C C | **CATALOGUE** | the known small geometry seam (artefacts 4) |
| key pendant 12#10010P | 21k yellow | C C C C | **CATALOGUE** | side view: the bit's end faces read dark brass (metal 4) |
| 3alola drop earring | 22k yellow | C C C C | **CATALOGUE** | none |

The calibration re-ran unchanged: 18/18 positives CATALOGUE, 0/36 negatives CATALOGUE (all 36 REJECT). The metric gate
for the same run (`gold_summary.md`): 9/9 designs and 65/75 views catalogue.

**Still open (not exit blockers; carried into #194's raised bar, ledger #53):**
- The panther's high-view flank reads pale (above). The lever left is light, not development: a large bright card
  that the upper flank mirrors.
- The dragon's inner shank clips low on 5 views (0.007–0.009 > 0.0058). A floor glow in the main pass, switched off
  in the shadow pass, is the measured fix (23:25Z note on #162).

## How the engine should use it

```python
import render_judge as RJ, render as RD
vj = provider.judge_render(img, metal="21k yellow gold", has_stones=False, key=...)  # recorded or Anthropic
v = RJ.judge_render(png_path, vj, ranges=RD.judge_ranges(metal_key)[0], gem_mask=..., metal_mask=...)
design = RJ.design_render_verdict([v1, v2, ...])  # offer only non-REJECT views; CATALOGUE is the approval bar
```

`render.render_job` does this itself since #162. Every view goes through `render_judge.judge_render`:
- gem and metal masks come from the posed meshes (`render.object_masks`, the same camera as Blender), so gem
  containment runs whenever the piece has stones;
- a REJECT view is never offered;
- with a vision provider (`vision=` or `$JOB_RENDER_VISION`: a recorded-judgments JSON, or `anthropic` at launch)
  only CATALOGUE views count.
