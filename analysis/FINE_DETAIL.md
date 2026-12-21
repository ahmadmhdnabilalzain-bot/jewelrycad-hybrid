# Fine detail below 0.5 mm: lettering, intaglio, relief engraving (issue #76)

**Answer.** Image-to-3D melts everything under about 0.5 mm, so the engine now rebuilds that layer the way a
designer draws it: in 2D on the face, then cut or embossed. `engine/surface_detail.py` finds the detail face,
registers the photo onto it, takes the motif's layout from the AI mesh's own soft relief, re-sets lettering in a
monoline engraving face on the layout the photo shows, and cuts it at the depths in
`knowledge/expert/design_vocabulary/techniques.yaml`, with every castability rule enforced.

**Exit (#76): met on the three bench signet / engraved pieces.**

| Piece | Detail criterion (vision judge) | Castability |
|---|---|---|
| CB13 "Secret doors" intaglio signet | **2 → 3**, own call partial → **match**; lettering reads SECRET / DOORS off the mesh | WARN → WARN, every check unchanged, 1 body |
| CB14 hand-engraved acanthus signet | 3 → 3 (crisper) | WARN → WARN, print check cleaner, 1 body |
| CB08 mermaid signet, raised monogram | 3 → 3; the letters' walls measure as a step already (0.18–0.20 mm run), so they are kept (§7) | WARN → WARN, 1 body |

Calibration on the designer files, where the answer is known: the head is melted the way image-to-3D melts it,
then the detail is rebuilt from the designer's own photo.
- **Rg112** (cast engraving): rebuilt cuts against the designer's cuts give precision **0.99**, recall **0.91**
  (within 0.15 mm), IoU 0.71. Depth is **0.50 vs 0.50**, with 0.9 mm left under the cut. Castability WARN on both.
- **Stark** (raised lettering WINTER FELL): precision 0.83 / recall 0.78. Both words read back off the rebuilt
  mesh, WINTER sitting on the designer's word, FELL fitted too small (§3). Castability WARN on both.

Credits: **40 of 80** (CB14, generated once through the Tripo cache; every later run was a cache hit). Every
other mesh is cached (`bench-complex-v1`) or a designer file. Nothing touched the blind holdout.

## 1. How it works (`engine/surface_detail.py`)

| Step | What | Reuses |
|---|---|---|
| Face | `find_face` / `top_face`: the outermost surface seen along a direction, within 2 mm of the top, with normals averaged over 0.8 mm so a relief does not break it up. The largest patch wins, scored by area × how squarely it faces the photo's camera. A robust quadric h(u, v) is fitted to it (`Face.refit`: upper envelope for intaglio, field for a relief). | `judge.view_rotation` |
| Pose | `register`: silhouette bank, then Nelder–Mead on view and scale. The photo must show the face (`facing`), because a silhouette cannot tell a ring seen over the head from one seen through the shank. The bank is also matched with the photo turned by 90° steps. | `judge.silhouette_bank` |
| Rectify | Every face cell (0.025 mm) looks up its photo pixel through the pose, with a z-buffer for occlusion. | – |
| Motif | `relief_strokes`: where the AI's soft relief dips (intaglio) or stands (relief). Image-to-3D keeps the layout of a 0.5 cut as a 0.1–0.3 soft dip. `strokes`: dark or bright photo strokes against the local metal. "both" lets the relief say where and the photo sharpen it nearby. | – |
| Lettering | Never traced. The understanding step reads the text; `fit_text` lays it on an arc or line, fitted to the strokes with the font's outline, every orientation refined, then each glyph shifted for hand spacing (±0.35 cap). It is built as a **monoline**: the glyph's centre line swept to a uniform stroke of 0.2 × cap height, between 0.25 and 0.4. An outline font's hairlines would be 0.05–0.1 mm. | matplotlib DejaVu Serif Bold |
| Castable | Stroke floor **0.25**: the designers' own filigree floor, founder rule #23, and the issue's floor. Strokes are thickened, never dropped. Metal webs ≥ **0.35** (`relief_cast`), and the cut is never deeper than the web is wide (aspect 1.0, so letters at 1.2 mm cap are cut 0.21–0.30 deep). Letters are spaced until the web between them is as wide as the cut is deep, and ≥ 0.9 mm of metal stays under every cut (D C12, Stark/Rg112). | `techniques.yaml` |
| Cut / emboss | Stepped V profile (0.12 terraces) as manifold3d prisms warped onto h along the face normal, so there are no undercuts. The flatten step clears the soft face and adds an exact slab 0.01 wider; the engraving is cut last (post-cutters). Zero-volume shells are dropped (`apply`). | `seats.apply_settings`, `seats.Setting` |
| Other layers | `border_groove` (enamel frame), `milgrain_beads` (`lattice.milgrain`; under 0.4 it becomes the note "hand milgrain after casting"), `texture_strokes`: rigato (`lattice.hatch`), scale chasing (`lattice.scales`), hammered, fur, bright-cut lozenges. `post_cast` techniques (hand engraving) are cut as a guide and get a spec-sheet note. | `lattice` |
| Verify | `measure`: a heightmap of the built mesh, giving stroke widths, depths and webs. `read_text`: each glyph slot is compared with the whole alphabet (IoU) and the best match is the reading. | – |

The synthetic acceptance (`engine/test_surface_detail.py`, CI) uses a flat signet whose photo is drawn by PIL's
own TrueType rasteriser, blurred, with noise and a lighting gradient. It must recover the pose (IoU 0.9995), fit
the arc (r 4.32 vs 4.30, cap 1.28 vs 1.25), and cut one watertight body. Measured off the mesh, strokes are
≥ 0.25 (to the 0.025 grid) and 0.26–0.5 deep, and the text read back equals **SECRET DOORS**.

## 2. Bench pieces (cached meshes; `out/<id>_detail.jpg`, `out/<id>_sheet_after.jpg`)

**CB13.**
- Face: the oval table, 16.7 × 15.1 mm with its bezel; photo at 21 px/mm on the face; pose IoU 0.96.
- Reading (`readings.json`): SECRET up the left, DOORS down the right, glyph tops outward. The skull and the two
  crowns are cut, inside a black enamel groove.
- Build: only a 0.35 halo round the re-set words is rebuilt; the AI's skull and crowns already matched (motif 3)
  and are kept.
  - SECRET: cap 1.51, stroke 0.30, cut 0.30.
  - DOORS: cap 1.18, stroke 0.25, cut 0.215 (set by the 0.215 web inside its letters).
  - The groove ring is cut 0.4 × 0.4 from the mesh's own soft ring.
- Read back off the mesh: **SECRET** (glyph IoU 0.78–0.85) and **DOORS** (0.76–0.86).
- Castability: WARN → WARN, with thickness PASS / print PASS / clearance PASS unchanged; p5 thickness 0.93; one body.
- Residual: SECRET was fitted at a larger cap than DOORS (1.51 vs 1.18), so its T runs into the upper crown and
  overwrites part of it. That is the one detail the judge marks different. Next step: one cap height per reading
  for all the words on a face.

**CB14** (generated for this issue, 40 credits).
- Reading: relief engraving, where the background is cut away round the scrolls.
- What failed first: flattening the panel erased the AI's scrolls (run 4). Cutting relative to the frame changed
  nothing (run 6).
- What works: h is fitted over the sunk panel only (`surface_region`, upper envelope = the scroll tops). The
  background the soft relief marks is cut to 0.3 below that, with no flattening, so the scrolls keep their sculpt
  and gain crisp walls.
- Castability: WARN → WARN; the print check went from 37 debris triangles to none; one body.
- Spec-sheet note: "engraving.hand: cast-in guide 0.30 mm deep; finish by hand after casting".
- Still absent: the engraver's shading cuts inside the leaves, so details stay at 3.

**CB08.**
- The face's figure, shell and sea are sculpted and already match (details 3).
- The monogram rebuild was tried twice:
  - As a 0.45 emboss over the field (run 6): the AI's letters already stand 0.5–0.8 proud, so it was invisible.
  - As monoline bars with a flattened halo (run 7): the bars did not follow the letters.
- Neither is shipped (§4), and CB08 is delivered as generated.

**CB11** (openwork lattice with bright-cut bars) is not in this exit.
- Its bars are 0.20 mm (p5), under the casting floor, and #73 / PR #115 rebuilds them at gauge first.
- Bright-cut is `post_cast` in `techniques.yaml`. `texture_strokes(..., "bright_cut")` cuts the lozenge facets
  once the bars are ≥ 0.5 wide.

## 3. Stark: raised lettering WINTER FELL (calibration)

The face finder chose the side cartouche, the part of Stark that carries lettering.
- The designer's letters are raised **0.15** (p50; p90 0.20).
- The melt (closing 0.3, opening 0.24) leaves them as soft bumps.
- The reading records both words running top to bottom in the face frame, glyph tops to the right.

Result (`out/stark_calibrate.jpg`, last run):

| | designer | rebuilt from melted head + photo |
|---|---|---|
| strokes vs designer, within 0.15 mm | – | precision **0.83**, recall **0.78** (IoU 0.34) |
| WINTER | raised serif capitals, ≈ 1.1 cap | cap 1.13, stroke 0.25, raised 0.19; lies on the designer's word; reads back **WINTER** off the mesh |
| FELL | ≈ 1.0 cap | cap **0.66** (fitted too small), raised 0.15; reads back **FELL** |
| stroke width p50 / share under 0.25 | 0.225 / **20 %** | 0.325 / 3.6 % |
| castability | WARN | WARN |

Reading the table:
- The designer's own letters are finer than the casting floor: 20 % of their stroke area is under 0.25. The
  rebuilt monoline is thicker by rule.
- That is why the IoU stays low while precision and recall are ~0.8: the letters are in the right place, a little
  bolder.
- Template-reading the designer's letters through the fitted layout fails (`?N???W`). That read uses the engine's
  monoline glyphs at the fitted size, against thin serif outlines; it is a check of placement, not of legibility.
- Open item: FELL's cap is fitted at 0.66 against a ≈ 1.0 word. The FELL strokes left after melting are faint,
  and the fit shrinks to them. One cap height per reading for all words on a face (as for CB13) fixes both.
- Run history: runs 4–6 placed the words in the wrong column or as the upside-down twin. The fix was the recorded
  reading direction and word boxes measured on the calibration sheet.

## 4. What the engine does not do, and why

- **It never ships a rebuild that does not agree with the piece's own strokes.** CB08's monogram is the example:
  the AI version stays.
- **Multi-word layouts need the reading.** The reader supplies the words and where they sit: a sector or box per
  word, and for a line its reading direction. On soft strokes, text and its upside-down, reversed twin score alike
  (Stark run 6 came out as the twin). The understanding step records these, like the judge readings (ledger #35).
- **Fine hand-engraved shading (CB14's leaf veins, 0.05–0.1 mm) is below the casting floor.** Per
  `techniques.yaml` it is a `post_cast` note, never geometry.
- **Rendered designer photos fool darkness-based segmentation.** Lit walls in Rg112's render read as metal. The
  mesh relief is the robust signal, and the photo only sharpens it.

## 5. Runs and reproduction

- Workflow `fine-detail` (GitHub Actions). A push that changes `analysis/fine_detail/request.json`, or a dispatch, runs
  the stages `generate` / `inspect` / `build` / `calibrate`.
- Results are committed to `analysis/fine_detail/out/`; STLs and the CB14 GLB go to the release `fine-detail`.
- Readings: `analysis/fine_detail/readings.json`. Judge scores: `analysis/fine_detail/judgments.json`. Spend:
  `analysis/fine_detail/credits.json`.
- Local: `uv run python analysis/fine_detail/run.py build <data> --only CB13`. `<data>` holds
  `bench/<id>_repaired.stl` + `<id>.input.png` and `train/` with the named training files.

## 6. Part 2 (PR #182): one cap height per reading, and the OCR round trip

**One cap height per reading (`surface_detail.fit_words`).** A designer sets every word of an inscription at one
cap height. Fitting the words one by one broke that both ways:
- a word whose strokes are faint after the melt fits too small (Stark's FELL, 0.66 against ≈ 1.0);
- a word whose band reaches a motif fits too big (CB13's SECRET at 1.51, Dice 0.26, into the crown; DOORS fitted
  1.18 at Dice 0.40).

`fit_words` first fits each word freely. The shared cap is the free cap of the **anchor**, the word whose fit
is best supported (glyphs × Dice). Since run 11 a second word keeps its free cap when it lies within
`RULES["secondary_cap"]` = 0.8–1.0 × the anchor's (on Stark's designer heightmap FELL is set at ≈ 0.84 × WINTER, so
one cap for all words is not what designers do either); otherwise it is refitted with its cap pinned
(`fit_text(height=)`) to the nearer end of that band. `TextLayout.space_max` caps the total lengthening over every
`space()` call (the build's own spacing pass used to ignore the reading's cap), and a word whose spacing is capped
is cut no deeper than its narrowest inter-letter web (`web_between_letters_mm`).

**On the real pieces it does not help yet, so it is opt-in** (`"shared_cap": true` in a reading; the default
build is run 7's free fit per word, as in §2–3). Two rules were tried on the cached meshes (0 credits):

| run | rule | CB13 | Stark |
|---|---|---|---|
| 7 (free fits, §2–3) | – | SECRET 1.51 / DOORS 1.18; the T of SECRET in the upper crown | WINTER 1.13 / FELL 0.66; P 0.83 / R 0.78; both read back |
| 8 | the cap with the best Σ glyphs × Dice over all words refitted at it | both 1.18; the spacing pass lengthened SECRET by 1.29 mm, over both crowns: worse | both **0.66**, the wrong way; P 0.87 / R 0.77 |
| 9 | the anchor's cap (best glyphs × Dice); CB13 spacing capped | both 1.18 (anchor DOORS); SECRET still lengthened 1.13 mm | both 1.13 (anchor WINTER), but FELL refits at Dice 0.17 and reads back **EELL**; P 0.78 / R 0.77 |
| 10 | free fits (the default again) | reproduces run 7: SECRET 1.51 / DOORS 1.18, both read back | reproduces run 7: P 0.83 / R 0.78, both read back |
| 11 | band 0.8–1.0 × anchor; CB13 spacing capped at 0.3 in total | SECRET 1.18 with spacing held to 0.75: the letters touch (web 0.0, cut 0.15) and it reads back **SECRFM** | FELL 0.91 refits at Dice 0.23 and reads back **FELE**; P 0.79 / R 0.77 |

The committed `out/` files are run 10's (the default build). Run 11's are in commit bf6d512.

What this shows:
- Dice on soft, blurred strokes is biased toward undersized letters. WINTER scores 0.474 at 1.13 and still 0.435
  at 0.66, and CB13's photo letters look larger (≈ 1.4–1.5) than both free fits. The two words of a real piece
  then disagree for a reason the shared cap cannot fix.
- A faint word at the right cap is not placed right by the same score (Stark FELL, run 9).
- On an arc of r ≈ 3.2 mm, letters at 1.18 crowd at their feet, and the 0.3 web spacing pass grows the word past
  its sector. It needs a sector bound on the layout, not a cap on the shift.
- Run 11 confirms both points. Forcing FELL toward its designer size (0.91) halves its Dice, so the photo strokes
  the fit sees are not at the designer's size, and capping SECRET's spacing at a 1.18 cap on that arc leaves no web
  between its letters. Arc words that crowd need a smaller cap or a wider sector, not just less spacing.
- **Next:** a size-unbiased fit score (e.g. min(precision, recall) of the outline raster against the strokes, or
  a chamfer distance), with the word's sector as a hard bound on the layout. Then re-run CB13 and Stark with
  `shared_cap`.

Known answer (`engine/test_fit_words.py`, CI): WINTER over FELL on the flat signet, both cut at cap 1.10; FELL is
drawn faint (strokes thinned, half the contrast).

| | WINTER | FELL | read back off the built mesh |
|---|---|---|---|
| free fits | 1.07 (Dice 0.68) | **4.11** (Dice 0.10) | – |
| shared cap | 1.07 | 1.07 (Dice 0.42) | **WINTER**, **FELL**; one watertight body |
| both words strong | 1.13 (free 1.13 / 1.16, inside the band) | | |
| second line set at 0.85 × cap on purpose | 1.08 | 0.98, its own free cap (band 0.87–1.08) | **WINTER**, **FELL** |

**OCR round trip (`analysis/fine_detail/ocr_roundtrip.py`, `out/ocr_roundtrip.json`).** Known text on the flat
signet → photo (PIL TrueType, blur, noise, lighting gradient) → pose → fit → engrave → measure → read back off the
built mesh. Nine inscriptions: one and two lines, digits and `&`, caps 0.9–1.4 mm (the bench and designer range),
two with a faint word.

| cases read exactly | glyphs right | cap error max / mean | narrowest stroke (p5, 0.025 grid) |
|---|---|---|---|
| **9 / 9** | **61 / 61** | 0.11 / 0.04 mm | 0.225–0.275 |

The limit of this reading: `read_text` compares each glyph slot of the fitted layout with the alphabet, so it
checks that the cut letters are the right letters where the layout puts them. It is not free OCR of an unknown
text. The understanding step supplies the text (§4).

## 7. Part 2, item 1: CB08's raised monogram, measured before it is rebuilt

The coordinator's item 1 asked for a crisp monogram. Runs 6–7 rebuilt the letters without first measuring
whether they were soft. The engine now measures the walls first and rebuilds only the bars that need it
(`engine/surface_detail.py`).

| Step | What |
|---|---|
| `raised_strokes` | Bars standing proud of a sculpted field. The field is the heightmap opened with a 2.5 mm disc, which is wider than any bar but narrower than the sea's swell. Each bar is cut at half its own height, where image-to-3D leaves a melted wall. Thin ribs and texture are removed by a 0.25 mm opening, and pinholes in the heightmap are filled first. |
| `wall_width` | How soft a bar is: the run of its wall from 90 % to 10 % of its height, taken from the median profile against the signed distance to its outline. A cast bar's wall is a step of one or two 0.025 cells. |
| gate | `RULES["soft_wall_min"]` is the 0.25 stroke floor. Only a bar whose wall runs wider than that is rebuilt. |
| `crisp_relief` | A soft bar plus a 0.35 mm halo is cleared. The field under it is a Laplace membrane over the kept surface round the halo, so there is no moat and no pad on a sculpt. The bar is re-set on its own outline (castable: strokes ≥ 0.25, webs ≥ 0.35) with straight walls and a 0.05 mm chamfer, at the height the AI gave it (p75 over its core, never under the 0.45 sigil height). Cutters and slabs are warped onto that field, not onto the face quadric. |

**Known answer (`engine/test_crisp_relief.py`, CI).** The table top is curved (0.015 (x² + z²)). On it are an "H"
1.0 mm proud with its walls melted over 0.45 mm, and a crisp "I".

| | H (soft) | I (crisp) |
|---|---|---|
| found as raised strokes | 15.2 mm² (one monogram) | 4.9 mm² |
| wall before | **0.50 mm** → rebuilt | **0.05 mm** → kept |
| wall after | **0.025 mm**, height 1.003 → 1.003 | unchanged (0.05, 0.799) |
| field in the halo vs the analytic curve | p95 error **0.001 mm** | – |
| everything 1 mm or more from the H | unchanged (p99 < 0.03) | |

The result is one watertight body.

**CB08 (cached mesh, 0 credits).**
- With the 2 mm band, the face cut off the lower letter, so the reading now sets the face band to 4 mm.
- A polygon in the reading holds the three letters and leaves out the shell and the mermaid's arm.
- `raised_strokes` finds exactly the three letters, 10.3, 12.2 and 12.8 mm². Checked against the rectified
  photo, the outlines lie on the photo's bars.

| letter | height above the sea | wall (90 → 10 %) | rebuilt? |
|---|---|---|---|
| lower | 1.47 | **0.175** | no |
| middle | 1.51 | **0.20** | no |
| upper | 1.70 | **0.20** | no |

- The AI kept these letters as steps: 1.2 mm of height falls within 0.2 mm, which is under the casting floor. What
  looks soft in the render is the rounding of the outlines and the top edges, not the walls.
- The build keeps the AI's monogram. Castability is WARN → WARN, thickness p5 0.46 → 0.44, one body, volume change
  0.001 mm³.
- The judge's details stay at 3 (match), as in §2.
- `out/CB08_crisp_forced.jpg` shows the rebuild with the gate bypassed. The letters become flat plates, less
  legible than the AI's, which is why the gate exists.

**Item 1 is closed on a measurement, not a rebuild:** CB08's monogram is already crisp where casting needs it.
The tool stays in the engine for raised bars that are actually melted (a wall over 0.25 mm). It is opt-in through a
`crisp` layer in a reading.

## 8. Part 3, item 2: a fit score that does not follow the stroke width (`CentrelineScore`)

§6 ended on the fit score: every cap rule lost to the free fits because Dice on the stroke mask is biased by how
the strokes came back. Measured on the flat signet (WINTER over FELL, both cut at cap 1.10; `test_fit_words.photo`
with one PIL filter on every word's strokes; free fits, line layouts), the bias goes **the other way** from what §6
assumed for soft strokes: Dice follows the strokes' area, so fat or soft strokes fit too big.

**The new score** (`surface_detail.CentrelineScore`, `fit_text(metric="centreline")`, `fit_words(metric=)`): the
font's centre line (`glyph_centreline`: the outline's skeleton, serif spurs pruned, through each glyph's frame) is
compared with the skeleton of the photo strokes by a truncated two-way chamfer (tau 0.25 mm; the coarse search
uses 2.5 × tau). A dilation or a blur leaves a skeleton where it is. `w_cover` = 0.85 weighs the photo skeleton the
layout leaves uncovered over layout lying on no stroke (a hairline the melt lost).

| strokes (seeds 0, 1, 2) | Dice, WINTER / FELL | centre line, WINTER / FELL |
|---|---|---|
| as cut | 1.10–1.13 / 1.15–1.18 | 1.13–1.14 / 1.11–1.13 |
| thinned (5 px min filter) | 1.04–1.05 / 0.95–1.02 | 1.05–1.09 / 0.94–1.07 |
| thinned (7 px min filter) | 0.99–1.02 / 0.98–1.00 | 1.02–1.11 / **0.82**–1.02 |
| fat (5 px max filter) | **1.28–1.30 / 1.28–1.29** | 1.18–1.19 / 1.17–1.18 |
| soft (3 px Gaussian) | **1.25–1.29 / 1.26–1.30** | 1.20–1.21 / 1.16–1.20 |
| **cap error, 30 fits** | mean 0.118, max 0.204, **15** over 0.12 | mean **0.072**, max 0.284, **2** over 0.12 |

- The centre line wins wherever the strokes are wider or softer than cut, which is how image-to-3D returns relief.
- Where strokes are thinned until a hairline vanishes, both scores lose that letter's size; the centre line has
  the one large miss (FELL 0.82, seed 1, 7 px).
- A word that came back as specks (the faint FELL of `test_fit_words`) has no size for either score to find
  (centre line 3.25, Dice 4.11 free). `fit_words`' anchor band is what covers it.
- Tried and dropped: an equal mix of Dice and the centre line (mean 0.100, 12 over 0.12); a longer spur prune on
  the photo skeleton (0.2 or 0.3 mm, no change).

Known answer (`engine/test_fit_score.py`, CI): as cut, fat and soft photos all fit within 0.12 with the centre
line, which beats Dice on the fat and soft ones; the soft photo's layouts are engraved, the body stays one
watertight solid, and both words read back off the built mesh.

**On the real pieces it loses, so it stays opt-in** (`"fit_metric": "centreline"` in a reading; no reading uses
it). Run 12 (39531339499, cached meshes, 0 credits; its `out/` files are in commit 49174ee, the committed ones are
run 10's again; run 39532080514, the default build on this branch's refactored glyph mapping, reproduces run 10
exactly: the same caps, scores, read-backs and P/R):

| run | CB13 | Stark |
|---|---|---|
| 10, Dice (default) | SECRET 1.51 / DOORS 1.18; both read back (glyph IoU 0.68–0.89) | WINTER 1.13 / FELL 0.66; P 0.831 / R 0.779; both read back; thickness PASS |
| 12, centre line | SECRET **2.03** / DOORS 1.34: deeper into both crowns; both still read back, glyph IoU down to 0.52–0.88 | WINTER **1.43** reads back **EBNTER**; FELL 0.665 (Dice 0.74); P 0.789 / R 0.790; thickness WARN |

Why: on a real face the word's stroke mask is not only the word. CB13's band holds crown and emblem strokes,
Stark's region the motif's edges. Weighting the photo skeleton the layout leaves uncovered (w_cover 0.85) makes
the word grow to cover that clutter. Stark's FELL fits the same size with either score, so 0.66 is what the
melted strokes really say, not a score bias.

**Next for item 2:** the stroke mask per word has to be cleaned before any score can size it: drop strokes that
are not letter-like (crown and emblem components by size and shape, or by the motif mask the build already
keeps), then try the centre line again. A lower w_cover only trades that for the thinned-hairline misses.

## 9. Part 3, item 2: cleaning the word's stroke mask first (`letter_mask`, `fit_metric: "cleaned"`)

§8's next step: drop the strokes in a word's band that are not letters, then let the centre line size the word.

**`surface_detail.letter_mask`** needs no fit first, so clutter that drags a fit cannot drag the cleaning.
Inscriptions are capitals, so nearly every letter (or run of touching letters) is one component, as tall as the
cap and centred on one line. The height is measured across the reading direction for a line, and radially about
the face centre for an arc.
1. Specks (< 0.02 mm²) and dashes (less than 2 × their stroke width tall) are left out.
2. It keeps the heaviest set whose heights lie within 1.45× of one cap and whose mid-heights lie within
   0.35 cap of one line.
3. Of that set it keeps the heaviest run along the reading direction with no gap over 0.9 cap.
4. It then takes back every component wholly inside that run's band (grown by 0.15 cap) and chained to it by
   gaps ≤ 0.9 cap. This covers letters the stroke threshold broke apart: a plain height median kept only 46 % of
   a clean FELL.

`fit_text(metric="cleaned")` runs `letter_mask` and then the centre-line score on what is left.

**Synthetic (`engine/test_letter_mask.py`, CI):** WINTER over FELL at cap 1.10. A 0.25 mm shield border sits
0.85 mm off the words; a crown of spikes sits on a bar past WINTER's end. Both are drawn in the word ink.

| photo | Dice | centre line | cleaned | kept |
|---|---|---|---|---|
| clean, as cut | — | — | — | 100 % / 100 % |
| as cut, border | 2.04 / 2.58 | 2.12 / 3.62 | **1.126 / 1.131** | 57 % / 39 % |
| soft, border + crown | 2.50 / 2.31 | 3.10 / 3.90 | **1.224 / 1.174** | 72 % / 47 % |

On the soft photo the crown fuses with WINTER's R into one component of a letter's height and line, and it still
adds 0.12.

**On the real pieces it loses again, so the readings stay on Dice.** These runs used cached meshes and spent
0 credits.

| run | CB13 | Stark |
|---|---|---|
| 10, Dice (default) | SECRET 1.51 / DOORS 1.18; both read back | WINTER 1.13 / FELL 0.66; P 0.831 / R 0.779; reads back; thickness PASS |
| 14, cleaned (39537151323) | SECRET **0.76** / DOORS 1.10; both read back (glyph IoU 0.80–0.87) | WINTER **1.43** reads **EBNTER**, the same as run 12; FELL 0.665; thickness WARN |

- **Stark:** the cleaning changed nothing. Whatever grows WINTER is joined to the letters or has a letter's
  height and line, for example the shield's inner edge running along the word.
- **CB13:** SECRET went from too big to too small (0.76 against about 1.3–1.5 by eye on the photo). The
  cleaning kept only part of each letter, and the centre line sized the word on those parts.
- Run 13 (39536839644, the first version with a plain height median) gave SECRET 0.754 / DOORS 0.951.

**Run 15** (39537941650) is the default Dice build on this branch, and it reproduces run 10 exactly. It also saved
`out/<pid>_letters.png`: red is the band's strokes, yellow is what `letter_mask` keeps.
- **CB13:** the cleaning does its job. It drops the bezel arcs and the crown pieces and keeps the letters. SECRET
  still sizes at 0.76, so the remaining CB13 problem is the centre-line fit on clean letters, not the mask. It is
  probably the large first S, which the photo cuts taller than the rest and which the mask drops (red, lower end).
- **Stark:** everything is yellow. The shield's '[' (a bar across each end of WINTER and the side along it)
  touches the letters, so the whole band is **one component**, and `letter_mask` returns its input when fewer than
  two components qualify.

**Run 16** (39539164763) added a filter that drops long, nearly empty components (more than 2 × their height
long and under 30 % full; `engine/test_letter_mask.py`'s bracket case). It changed nothing on the real pieces,
for the reason above, so the readings are back on Dice and `out/` holds run 15's files.

**Next for item 2:**
- split the band's strokes at thin necks before labelling, for example an opening by the band's median stroke
  half-width, so that Stark's '[' comes off the letters and the frame filter can drop it;
- size CB13's SECRET with the S allowed taller than the cap (`ratio` per position, or the first letter exempt).

## 10. Item 2: the frame fused to the word, and Stark on the cleaned fit (runs 17–20, PR #221)

§9's first next step. On Stark the shield's '[' touched WINTER, so the band was a single component and
`letter_mask` had nothing to separate. Three changes, each found on the real piece. All runs used cached meshes
and spent 0 credits.

1. **`split_thin`**: before labelling, hairlines thinner than 0.5 × the median centre-line stroke are cut off.
   The strokes are opened by a disc of that radius; each removed pixel goes back to the nearest kept component
   only within the disc's reach. A frame's hairline side, or a hairline neck between letters, comes apart.
2. **In-band take-back**: a component that reaches out of the band, with at least half its strokes inside it,
   gives back its in-band part, less the reading positions where its ink leaves the band. A letter fused with a
   frame bar comes back without the bar.
3. **Dash test on the median centre-line stroke** (run 17 → 18). Stark's melted letters are fat blobs whose
   widest stroke is about half the cap, so they failed "height ≥ 2 × the widest stroke", and the shield's bar
   (80 px across against the letters' 42) became the word. The centre line follows `stroke_stats`' rule: the
   skeleton away from the stroke ends. A 3 × 3 local maximum of the distance also takes a soft stroke's ragged
   edge, which lets a blurred border line pass as a letter (the synthetic FELL went to 2.07).

On top of these, `fit_text(metric="cleaned")` falls back to Dice when the fitted cap is under
`RULES["clean_cap_min"]` (0.6) × the height of the letters it kept. That is a word squeezed onto the few letters
a faint photo kept. `fit_words` reports `clean_fallback` for each word.

**Synthetic (`engine/test_letter_mask.py`):**
- Case 5, a frame fused to six letters joined by hairline necks (one component): the old behaviour kept 100 % of
  the frame; the new one keeps 95 % of the letters and 0 % of the frame.
- Case 6, a faint FELL with only its F: it falls back to Dice; the full word does not.
- §9's cases: cleaned 1.124 / 1.130 as cut and **1.188** / 1.177 soft (was 1.224 / 1.174).

**Real pieces:**

| run | Stark (cleaned) | CB13 |
|---|---|---|
| 10, Dice (default) | WINTER 1.13 / FELL 0.66; P 0.831 / R 0.779; both read back; thickness PASS | SECRET 1.51 / DOORS 1.18; both read back |
| 17, split + take-back (39541229585) | WINTER 1.23 reads ?INTER; the bar is still kept (the letters failed the dash test); FELL reads FELE | cleaned: SECRET 0.83 / DOORS 1.10 |
| 18, dash on the centre line (39542410241) | **WINTER 0.805, FELL 0.345; P 0.897 / R 0.792; both read back; thickness PASS** | cleaned: SECRET 0.83 / DOORS 1.10 |
| 19, faint fallback; CB13 on Dice (39543479510) | as run 18: FELL's kept letters measure 0.475 across, so 0.345 is above the 0.6 guard | Dice: reproduces run 10 |
| **20, + `shared_cap` (39544361860)** | **WINTER 0.805 (anchor), FELL 0.644 (held to 0.8–1.0 × WINTER); P 0.869 / R 0.796; both read back; thickness PASS** | (not re-run; Dice) |

- **Stark:** `out/stark_letters.png` now keeps WINTER's letters and drops the bar and the side. Precision rose
  from 0.831 to 0.897 against the designer heightmap, which says WINTER is cut smaller than Dice's 1.13. FELL
  is too faint in the photo for any score to size it: almost nothing of it comes back.
- **CB13** stays on Dice. Cleaned sizes SECRET at 0.83 against about 1.3–1.5 by eye, because the tall first S
  is still dropped.

**Decision:** Stark's reading is `fit_metric: "cleaned"` with `shared_cap: true` (run 20). It beats Dice on
precision and recall, and both words read back. FELL at 0.644 is 0.80 × WINTER, where the designer's ratio is
0.84. The cap band rejected in §6 (runs 9 and 11) failed because Dice anchored WINTER 0.3 mm too big. With the
cleaned anchor it holds the faint word to a plausible size. CB13 stays on Dice (run 10). `out/` holds runs 19
(CB13) and 20 (Stark).

**Next for item 2:** CB13's tall first S. The cleaned mask drops it, so SECRET fits at 0.83. Let a word's first
letter exceed the cap (an exempt position in `letter_mask`), then try CB13 on cleaned + shared_cap.

## 11. Item 2: a word broken into runs, and CB13 on the cleaned fit (run 21, PR #221)

§10 ended on "CB13's tall first S". Dumping CB13's SECRET stroke components (cached mesh, 0 credits) showed a
different cause:
- the run `letter_mask` kept holds 4 of the 6 letters;
- the two dropped letter pieces are faint and sit about 1.2 cap past the rest, beyond the 0.9 × cap gap rule;
- the one tall piece (1.5 cap) is a long radial bar, the ribbon's end, not an S.

So the cleaned fit squeezed SECRET onto 4 letters (0.83).

**`letter_mask(length=)`** takes the word's length in caps at the font's spacing (`word_length(text)`, which
`fit_text(metric="cleaned")` passes). While the kept run is shorter than `fill` (0.8) × the word's length, the
nearer neighbouring run joins it when the gap is ≤ `long_gap` (2) × cap and the joined run stays ≤ `over` (1.15) ×
the word's length. A border segment past the end of a full word therefore stays out.

**Synthetic (`engine/test_letter_mask.py` case 7):** six letter blocks split 1.3 mm after the fourth: 6/6 kept with
the length, 4/6 without. A letter-high bar 1.3 mm past a full six-letter word stays out. Cases 1–6 are unchanged.

**Run 21 (39546968739), cached meshes, 0 credits:**

| | run 10, Dice | run 21, cleaned + `shared_cap` |
|---|---|---|
| CB13 caps | SECRET 1.51 / DOORS 1.18 | SECRET **1.16** / DOORS **1.10** |
| CB13 read back | both; glyph IoU min 0.675 | both; glyph IoU min **0.809** (0.809–0.871) |
| CB13 placement | SECRET's T runs into the crown, its S wraps past the lower crown, both words spill off the ribbons | both words sit inside their ribbons, clear of the crowns and the skull |
| CB13 castability | WARN (flow), thickness pass, 1 body | WARN (flow), thickness pass, 1 body, watertight |
| Stark | — | unchanged from run 20: WINTER 0.805 / FELL 0.644, P 0.869 / R 0.796, both read back |

**Decision:** CB13's reading is now `fit_metric: "cleaned"` with `shared_cap: true`, like Stark's. Both real
lettered pieces now fit on the cleaned mask. Item 2 is done: the fit no longer follows the stroke width (§8) or the
motif strokes in the band (§9–§11).

## 12. The rebuild in the customer job: CB13 delivers (#135)

**Gap.** Sections 1–11 ran only in the research runner (`run.py`). No job step called `surface_detail`, so the
customer job and the launch gate delivered Tripo's melted lettering. CB13's gate blocker was `design_match`
3.50, partial on details and legibility 1.

**What changed:**
- **`engine/fine_detail.py`** takes run.py's analysis and build unchanged; `run.py` now imports them. Its new
  `rebuild()` runs them in `judge.canonical_frame`, the frame the readings were recorded in (a reading's sectors
  are angles on the face's uv axes, and those axes follow the world axes), then maps the result back. The result
  is kept only when:
  - it is one closed body;
  - every re-set word reads back off the built mesh (`read_text`), so wrong letters never ship;
  - the bore holds;
  - castability is no worse.
  Otherwise the job delivers its input unchanged.
- **Job step `fine_detail`** sits on the ring path after the construction steps and before lighten. It runs when
  the job has a fine-detail reading: recorded in development (`readings.json`, ledger #35), the vision reader at
  launch.
- **Gate scope.** The gate passes a recorded reading only for designs marked `"job": true`, which is CB13 alone.
  CB08 and CB14 already pass as generated and are unchanged.
- **Judgment.** `verify.judgment_key` replays `CB13+fine_detail` (`analysis/launch_gate/judgments.json`) only on
  an attempt where the step applied, the same way the escalation regions work (#146).

**CB13 local gate job** (`tools/launch_gate.py run --id CB13`, 0 credits, recorded vision, Blender renders):
**delivered on attempt 1, every check green.**

| check | result |
|---|---|
| design_match | MATCH 3.60/4 (was 3.50, partial: legibility 1 → 3, details 2 → 3) |
| fine_detail step | SECRET / DOORS read back off the mesh; cap 1.06, stroke 0.25, cut 0.16; groove ring 0.4 deep; one body; castability WARN → WARN |
| ring_id | 17.319 (error −0.001) |
| weight | 13.98 g (accepted 3.54–28.57) |
| watertight | 1 body, 902 mm³ |
| castability | WARN (flow only) |
| render_quality | 8/8 catalogue |

**Residual.** SECRET's S and E crowd the small lower crown. The skull and crowns remain the AI's soft relief.

**Test.** `engine/test_fine_detail.py` runs on the synthetic signet. It checks that:
- the rebuild reads back and stays one body;
- a wrong read-back or a reading with no detail layer keeps the input;
- the job step does nothing without a reading;
- the rebuilt-form judgment is replayed only when the step applied;
- the gate's reading scope covers CB13 only.
