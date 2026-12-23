# The render library: renders at Matrix Gold / Rhino quality (issue #296, ledger #58/#60)

The founder judged our customer renders "like a picture from Windows 98". They must be at least as good as a Matrix
Gold or Rhino (V-Ray / KeyShot) catalogue render, without paying for either package. This is track R of
`analysis/FULL_CAD.md`. It builds the equivalent of their material and studio libraries from free and legal sources,
and calibrates the render judge on their public renders. Those renders are used as a reference only and are never
reused.

Code:
- `render/library.py`: measured gold, gems, studios, CC0 HDRIs.
- `render/scene.py`: the Blender side.
- `engine/render.py`: studio `matrix`, now the default; `JOB_RENDER_STUDIO=catalogue` / `legacy` keep the old ones.
- `engine/render_judge.py`: `look_metrics`, `MATRIX_RANGES`, `matrix_check`.

Run it: workflow `render`, `what: library`, `mesh: <design id>` (two views per runner); `what: calibrate` measures the
public references and our heroes.

## 1. Why our renders looked like "Windows 98" (measured, not guessed)

| Cause | Measured | Fix |
|---|---|---|
| **Wrong gold colour.** 18k F0 came from mixing the pure metals' optical constants by mass fraction | F0 (0.946, 0.789, 0.462): green/red **0.83**, a lemon-olive gold | F0 from the **measured CIELAB** of the standard gold colours (3N-18: green/red 0.75) |
| **AgX's path to white** greys every bright colour | 18k gold at a normal exposure → (189, 168, 125), saturation **0.34**: khaki beige | AgX's curve on the max-RGB norm, so hue and chroma survive. A catalogue saturation curve is then applied on the display values, and the path to white only in the softbox cores: 18k → (196, 156, 88), sat 0.55 |
| **A grey, evenly lit studio** | The old world was a grey gradient. Polished gold mirroring mid-grey is dark yellow, i.e. olive. The old renders' gold mid-tones measured sat 0.25–0.42 (H1 0.25) | A light-tent environment of bright softboxes and black gaps: the white/dark bands of polished metal |
| **Post-render patches** fighting the above (`deepen`, `keep_hue`, `catalogue_tone`, `catalogue_levels`) | — | Not used by the matrix studio: the colour is the alloy's, the contrast is the studio's |
| **No real floor**: a shadow-catcher pass composited over a flat grey | Contact shadow 0.02–0.04 | A real seamless sweep with a faint clear coat, lit by lamps the metal never sees: a real contact shadow (0.04–0.15) |

## 2. The library (free and legal sources only)

### Gold: every karat and colour we sell (always gold, ledger #38/#40)
Normal-incidence reflectance F0 = CIELAB → linear sRGB (D65). At grazing angles the renderer follows Schlick's curve
times an edge tint, and the tint is how far the real metal falls below that curve at 82°: Au, or Rh for white gold
(Johnson & Christy 1972, Weaver 1981). The model then stays within 0.03 of the real metal at every angle
(engine/test_render_library.py). Before RENDER-12 the wanted reflectance itself was passed as the tint and multiplied in
twice: 18k yellow reflected 0.80 / 0.57 / 0.38 at 82° instead of 0.91 / 0.80 / 0.63, a brown rim on every edge. Rendered
with Blender's Metallic BSDF in F82 mode at GGX roughness 0.025, a mirror polish.

The finish is drawn in the shader, never in the geometry (`FINISH`): edges mirror as if broken by 0.05 mm, and the surface
waves by 2.5 µm. `TENT_MM` gives the reflections the parallax of a tent 12 cm away, so a flat band shows a gradient
instead of one even tone. `engine/render_normals.py` computes the shading normals: without them a polished bore mirrors its
own triangles as a ragged highlight.

| Gold | L\* a\* b\* | F0 (linear) | Source |
|---|---|---|---|
| 14k yellow | 86.0 1.0 23.5 | (0.823, 0.665, 0.406) | German et al. 1980 colour map (14k casting alloy) |
| 18k yellow (3N) | 85.0 3.0 28.5 | (0.851, 0.635, 0.346) | ISO 8654 3N-18 box centre |
| 21k yellow | 85.0 4.5 32.0 | (0.887, 0.627, 0.315) | German et al. map, 87.5 Au / 3.75 Ag / 8.75 Cu |
| 22k yellow | 84.5 5.0 34.0 | (0.890, 0.615, 0.292) | German et al. map, 91.6 / 5.0 / 3.4 |
| 18k rose (5N) | 83.0 9.0 19.0 | (0.846, 0.576, 0.410) | ISO 8654 5N-18 box centre |
| white gold (rhodium plated) | 89.0 0.0 1.5 | (0.752, 0.741, 0.721) | rhodium plate |

These are box centres and map readings, accurate to about ±1–2 ΔE. I could not open the ISO 8654 table or the
Gold Bulletin papers from this environment, so the values are from the cited sources as I know them, and a factory
colour chip is the final word. The offline test checks that the CIELAB → F0 conversion round-trips within 0.5 ΔE, and
the karat order: 22k deeper, 14k paler, rose redder, white neutral.

### Gems: refractive index and dispersion per stone type (ledger #43)
Per render channel (610 / 550 / 465 nm), the IOR comes from a two-term Cauchy fit through n_D and the Abbe number.
Colour comes from Beer–Lambert absorption. Diamond n_C/n_D/n_F = 2.410/2.417/2.435 (GIA, V ≈ 55). The other
stones take V from their published B–G dispersion (gemmological tables; C–F ≈ 0.6 × B–G):

| Stone | n_D | Abbe V | B–G | Body colour |
|---|---|---|---|---|
| diamond, lab diamond | 2.417 | 55 | 0.044 | colourless |
| cubic zirconia | 2.17 | 33 | 0.060 | colourless |
| moissanite | 2.648 | 26 | 0.104 | faintly warm |
| sapphire / ruby / pink sapphire | 1.766 | 71 | 0.018 | blue / red / pink |
| emerald, morganite (beryl) | 1.577 / 1.585 | 69 | 0.014 | green / peach-pink |
| every other stone the shop sells, and onyx, pearl, opal, turquoise … | … | … | … | `render/library.py` GEMS |

A stone without a material is an error (RENDER-09); it used to render as a diamond. Opaque stones have a body colour and a
polish instead of refraction. A coloured stone is as deep in colour at 2 mm as at 8 mm, as a setter matches a parcel, and is
photographed through a polarising filter, so the crown's white glare does not cover its colour.

The stones are cut by planes (`engine/render_gems.py`): a round brilliant has its 57 flat facets, and the oval, pear,
marquise, cushion and heart are true brilliants inside the cone of the seat.

Rays leaving a stone see the tent cut into 12 bright and dark sectors, as a jeweller surrounds a diamond with white
and black cards. That is what gives the crisp white/black facet pattern instead of a milky grey. The gold look is
never applied to stones: on a diamond it only turned the fire's sampling noise into purple and green speckle.

### Studio: the light tent (`STUDIOS["tent"]`)
Painted as an equirectangular environment map in the camera's frame, so every view is lit the same way. This is
the way KeyShot's HDRI editor or a V-Ray dome with "Three Panels Tilted" builds a jewellery studio:
- an overhead octabox;
- left and right panels down to the table;
- a rim strip and a softly lit back wall;
- a white card around the lens;
- the white table;
- dark gaps between them.

Only reflections and refractions see it at full strength. The sweep is lit mostly by two lamps the metal never
sees, so the piece casts a real contact shadow.

### CC0 studio HDRIs (Poly Haven, CC0 1.0)
`studio_small_09`, `studio_small_08`, `studio_small_03`, `white_home_studio`. The runner downloads them, and the
log records each file's sha256. They can be added under the tent as a photographic layer (`hdri_weight` in RUN).
The layer is **off** in the proof run: the cloud sessions where the tent was tuned cannot reach polyhaven.com, and
an untested layer would change the look unseen.

### Camera and film
- **Frame:** square, 4000 px for the hero and 2048 px for the other views (`analysis/RENDER_CHECK.md`), the piece filling 76 % of the frame (#296: 70–80 %).
- **Depth of field:** a slight one, about 1.6 px of blur at the piece's near and far ends.
- **Exposure:** set on the white sweep, as a photographer exposes a light tent; the sweep's unshadowed median
  displays at 0.945.
- **Noise:** OIDN with albedo and normal passes, and adaptive sampling to a 0.02 noise floor.
- **Options:** both options from the same cameras: with stones, and metal only.

## 3. The Matrix Gold / Rhino bar (render_judge)

`look_metrics` measures, the same way on our renders and on public Matrix Gold / Rhino + V-Ray / KeyShot renders:
- the fill of the frame;
- the background level and spread;
- the gold's mid-tone hue and saturation;
- metal contrast, and the share of dark and of white bands;
- the contact shadow;
- grain.

`MATRIX_RANGES` holds the bounds a catalogue render must meet. The reference pages are listed in
`analysis/render_library/references.json`. On the runner, `calibrate_refs.py` fetches each page's preview image,
keeps only the numbers (`refs_metrics.json` on the release), and puts side-by-side sheets in a private workflow
artifact that expires. Reference images are never committed, published or reused.

## 4. Proof: the designer files, before and after

### Runner proof: 4000 px, `final`, both options (render.yml run 39710889488, RUN rev 5, release `renders-library-claude-render-296`)
Each design ran on its own runner (8 vCPU, CPU only). The view set was the six of
`analysis/render/RUN`. A design whose gate needed more angles re-shot the alternates, so H1 and the dragon have
8–10 views.

Each sheet shows:
- before = the same hero on release `rebuild-194` (#194 catalogue studio);
- the render library's two options, from the same camera;
- a 100 % crop of the 4000 px with-stones hero.

![H1](render_library/img/H1_sheet.jpg)
![mermaid](render_library/img/mermaid_sheet.jpg)
![dragon](render_library/img/dragon_sheet.jpg)
![panther ring](render_library/img/panther_ring_sheet.jpg)
![rg188](render_library/img/rg188_sheet.jpg)
![rg154](render_library/img/rg154_sheet.jpg)

| Design | Gold | Stones in seats | Gate, with stones | Gate, metal only | Render s (all views, 8 vCPU) | Advisories (provisional bounds) |
|---|---|---|---|---|---|---|
| H1 (rev 6) | 18k yellow | 33/33 | ✅ 10/10 | ✅ 6/6 | — | white bands 0.43–0.47 (> 0.40) on 2–4 views |
| mermaid (rev 6) | 18k yellow | 101/101 | ✅ 6/6 | ✅ 6/6 | — | none |
| dragon | 21k yellow | 5/5 | ✅ 10/10 | ✅ 10/10 | 4767 / 5399 | one top view: white bands 0.63, dark bands 0.04 |
| panther ring | 22k yellow | 12/12 | ✅ 6/6 | ✅ 6/6 | 3310 / 3987 | none |
| rg188 | 18k rose | 8/8 | ✅ 6/6 | ✅ 6/6 | 3572 / 3311 | white bands 0.40–0.56 on 2–3 views |
| rg154 | 18k white | 10/10 | ✅ 6/6 | ✅ 6/6 | 3620 / 3206 | none |

**All 6 designs pass in both options.** No stone seat is empty.

**What blocks a render, and what is only an advisory.** The gate blocks on:
- resolution and the piece's size in pixels;
- floating stones;
- the frame: fill and a light seamless background;
- **a gold-colour floor:** mid-tone saturation ≥ 0.35 for yellow and ≥ 0.25 for rose. This guards against the
  founder's khaki "Windows 98" gold; the old H1 measured 0.25.

**Since RENDER-02 the gate also blocks** on black, flat, grainy, missing and wrongly coloured pictures; the limits and what
they were set between are in `analysis/RENDER_CHECK.md`.

The other look bounds (hue, contrast, the dark and white band shares, grain) are **advisories** until #340
calibrates them. They are recorded with every view, and they never reject a customer's job.

Before that change, the gate also failed on those provisional bounds. The uncalibrated white-band ceiling of 0.40
then failed rg188 (4/6 and 3/6 views) and H1's rev 6 metal-only option (2/6), on views I checked by eye: they are
bright and correct, not blown out. Since `matrix` is the default studio for real jobs, an uncalibrated bound would
have rejected (escalated) good customer jobs.

### Reference calibration: NOT achieved (honest)
`calibrate_refs.py` ran on the runner, but **0 of the 9 reference pages gave a usable render**:
- the 5 CGTrader pages expose no `og:image` to a script;
- the Rhino comparison page is a 404;
- the KeyShot and Novedge pages give a banner or an icon.

So **no ranges were recorded**, `MATRIX_RANGES` remain the provisional bounds, and the side-by-side reference sheets
were empty. **The claim "indistinguishable from Matrix Gold / V-Ray" is therefore NOT proven by numbers.** What
exists is my own side-by-side judgement against the old renders, plus the trade's catalogue look as I know it.

The fix needs a reference set the runner can actually fetch: direct image URLs from pages that state the renderer
(e.g. KeyShot / Chaos gallery image files), chosen by someone who can browse. This session's network policy blocks
those sites, and a web-search agent could not open them either. Follow-up: issue #340.

### Honest notes on the 4000 px renders (I looked at all 12 heroes and two 100 % crops)
- **H1: clearly better than before.**
  - 18k yellow instead of khaki; white stones with black/white facets and fire instead of champagne-brown.
  - A contact shadow; clean empty seats in the metal-only option.
- **Mermaid: better gold, crisper scales.** Two problems in rev 5:
  - At sheet scale its melee read **greyer than the old render's**.
  - At 100 % the melee and the seat crevices show **coloured speckle**: fireflies from the dispersion lobes of
    small stones, which OIDN does not remove. That fails the "zero grain" bar on stones.
  - Fixed in rev 6, below.
- **Dragon (21k): better.** Its deepest cavities still carry a faint peach/pink from gold mirrored in gold.
- **Panther ring (22k): the rev 4 polish holds.** It reads mirror-polished at 4000 px, in the right colour; the
  metal is grain-free at 100 %.
- **rg188 (18k rose): the rev 5 rose has punch now.** It fails the provisional white-band bar on side-on views (above).
- **rg154 (white): clean, neutral, at least as good.**

### Rev 6 (after the runner proof): stones without speckle
- **Firefly clamp:** indirect light clamped at 8, as V-Ray and KeyShot do for jewellery.
- **Clear melee:** stones under 2.5 mm render as clear stones without the per-channel dispersion lobes. Catalogue
  melee read as white sparkle; the fire stays on the larger stones.
- **Brighter dark sectors:** the dark sectors of the stones' tent go 0.01 → 0.08, so small stones no longer average
  to grey.

**Rev 6 test** (H1 halo at 2000 px, magnified 2×): left is rev 5 with the clamp only, right is rev 6. The
coloured speckle in the seats is gone, and the melee are white and crisp. Mermaid and H1 are re-rendered at 4000 px with
rev 6 (RUN rev 6, both options; a subset, as the cost guard asks).

![rev 6 melee](render_library/img/rev6_melee.png)

**Rev 6 at 4000 px on the runner** (mermaid and H1, run 40226756633): the 100 % mermaid crop below shows rev 5 on
the left and rev 6 on the right. The coloured speckle is gone. The melee are crisp and colour-clean, but **some still
read mid-grey rather than bright white**: a small stone deep in a cut seat sees little of the tent. That gap to a
catalogue's sparkling melee remains.

![rev 6 mermaid at 100 %](render_library/img/rev6_mermaid_100.jpg)

### Earlier: local proofs (2000 px, rev 3)
The local proofs were rendered while the runner queue was saturated, at no runner cost. The table below measures
the with-stones hero with `render_judge.look_metrics`, using the piece mask from the posed meshes.

| Design | Gold | Stones in seats | Gold mid-tone hue / sat | Contrast | Dark / white bands | Contact shadow | s / view (4 vCPU, 2000 px) |
|---|---|---|---|---|---|---|---|
| H1 | 18k yellow | 33/33 | 36.8° / 0.50 | 0.65 | 0.13 / 0.37 | 0.16 | 421 |
| dragon | 21k yellow | 5/5 | 36.5° / 0.52 | 0.67 | 0.09 / 0.22 | 0.19 | 436 |
| panther ring | 22k yellow | 12/12 | 36.7° / 0.53 | 0.67 | 0.10 / 0.27 | 0.16 | 388 |
| rg188 | 18k rose | 8/8 | 24.8° / 0.38 | 0.67 | 0.09 / 0.40 | 0.10 | 412 |
| rg154 | 18k white (rhodium) | 10/10 | neutral (sat 0.02) | 0.67 | 0.16 / 0.28 | 0.06 | 390 |

For comparison, the old H1 render measured gold mid-tone saturation 0.25 (khaki).
