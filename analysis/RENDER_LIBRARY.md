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

Proof run: `.github/workflows/render.yml`, library job, started by a push of `analysis/render/RUN`.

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
Normal-incidence reflectance F0 = CIELAB → linear sRGB (D65). The grazing-angle colour (F82) comes from the conductor
Fresnel curve of Au, or of Rh for white gold (Johnson & Christy 1972, Weaver 1981). Rendered with Blender's Metallic
BSDF in F82 mode at GGX roughness 0.045, a mirror polish.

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
| pink CZ, amethyst, citrine, aquamarine, peridot | … | … | … | `render/library.py` GEMS |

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
- **Frame:** square 4000 × 4000 px, the piece filling 76 % of the frame (#296: 70–80 %).
- **Depth of field:** a slight one, about 1.6 px of blur at the piece's near and far ends.
- **Exposure:** set on the white sweep, as a photographer exposes a light tent; the sweep's unshadowed median
  displays at 0.945.
- **Noise:** OIDN with albedo and normal passes, and adaptive sampling to a 0.01 noise floor.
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

### Local proofs (2000 px, `final` sampling, the hero view in both options)
The Namespace queue was saturated for hours: about 30 runs from other branches were ahead of this one. So the first
proofs were rendered in the cloud session itself, at no Namespace cost:
- 2000 px instead of 4000 px; the samples, adaptive threshold, denoiser and studio are those of `final`;
- the hero view, in both options from the same camera;
- before = the same view on release `rebuild-194` (the #194 catalogue studio).

The mermaid is rendered only on the runner: its source is a RAR the session cannot unpack.

These sheets are tuning rev 3; rev 5 is what the runner renders: a crisper polish (roughness 0.045 → 0.025, harder softbox
edges) and a richer rose (chroma 1.9 → 2.3). Each sheet ends with a 100 % detail crop.

![H1](render_library/img/H1_sheet.jpg)
![dragon](render_library/img/dragon_sheet.jpg)
![panther ring](render_library/img/panther_ring_sheet.jpg)
![rg188](render_library/img/rg188_sheet.jpg)
![rg154](render_library/img/rg154_sheet.jpg)

**Measured on the with-stones hero** (`render_judge.look_metrics`, piece mask from the posed meshes):

| Design | Gold | Stones in seats | Gold mid-tone hue / sat | Contrast | Dark / white bands | Contact shadow | s / view (4 vCPU, 2000 px) |
|---|---|---|---|---|---|---|---|
| H1 | 18k yellow | 33/33 | 36.8° / 0.50 | 0.65 | 0.13 / 0.37 | 0.16 | 421 |
| dragon | 21k yellow | 5/5 | 36.5° / 0.52 | 0.67 | 0.09 / 0.22 | 0.19 | 436 |
| panther ring | 22k yellow | 12/12 | 36.7° / 0.53 | 0.67 | 0.10 / 0.27 | 0.16 | 388 |
| rg188 | 18k rose | 8/8 | 24.8° / 0.38 | 0.67 | 0.09 / 0.40 | 0.10 | 412 |
| rg154 | 18k white (rhodium) | 10/10 | neutral (sat 0.02) | 0.67 | 0.16 / 0.28 | 0.06 | 390 |

For comparison, the old H1 render measured gold mid-tone saturation 0.25 (khaki), and the old mermaid 0.42.

### Honest notes (I looked at every image)
- **H1: clearly better.**
  - The gold reads as 18k yellow, not khaki.
  - The centre stone and halo are white with black/white facets and fire; before they were champagne-brown.
  - Real contact shadow; no grain at 100 %; metal-only seats are clean and empty.
- **rg154 (white gold): at least as good.** Clean, neutral rhodium white.
  - Two flat facets of the bow still mirror a dark band, as polished white metal does.
- **Dragon (21k): better.**
  - The scales are crisper and the gold richer than the old pale brass.
  - Its deep cavities (the emblem, inside the shank) still take a peach/pink tint from gold mirrored in gold. Less
    than in rev 1–2, but visible.
- **Panther ring (22k): the colour is right; the polish was not.** In rev 3 the smooth flank read satin next to the
  old render's crisp highlights. Rev 4 fixes it in a preview test, with roughness 0.025 and harder softbox edges.
  The runner proof will show whether it holds at 4000 px.
- **rg188 (18k rose): truer rose, but softer.** It is truer rose gold than the old one and has a real shadow, but it
  is softer and lower in punch than the old render: pastel where the old one had richer darks. That was rev 3. In
  rev 5 (the rev 4 polish plus rose chroma 1.9 → 2.3), a preview test matches the old render's depth in a truer rose;
  the runner proof will confirm it.
- **Not proven yet:** "indistinguishable from Matrix Gold / V-Ray". That needs the reference calibration (section 3),
  which runs on the runner after the renders. Until it does, `MATRIX_RANGES` are provisional.

RESULTS_PLACEHOLDER
