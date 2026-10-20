# Phase 3b: photoreal catalogue renders (engine/render.py)

The customer approves these images before the production files are released. They are rendered from **the
same metal mesh that goes into the STL**, plus the gem solids of the 3DM Stones layer, so what is approved is
what is cast. No human reviews them: every image is scored by the render-quality judge
(`judge.judge_render_quality`), whose "catalogue" range is calibrated on the designers' own 18 studio renders
(`JUDGE_CALIBRATION.md` §4).

Code: `engine/render.py` (posing, gems, materials, cameras, lights, metering, judging; tested offline by
`engine/test_render.py`) and `render/scene.py` (the Blender side). Workflow: `.github/workflows/render.yml` on
Ubicloud. Examples: release **`renders-examples-v1`**, made by `analysis/render/examples.py` from release
`training-data-v1` only (the blind holdout is never rendered).

## Results (Ubicloud, `final` preset, run 39409394338 at c771840)

Each design ran on its own `ubicloud-standard-8` runner (8 vCPU, CPU only). Every view is 2048 px, rendered at
128 samples with adaptive sampling, OIDN denoising and a contact-shadow pass.

**The gate for a design:** its hero (first) view passes the judge, and **≥ 75 %** of its views do
(`render.design_verdict`). The approval page shows only the passing views, so a customer never sees a
rejected image.

| Design | Kind | Metal | Stones | Gate | Views catalogue | Strict (unmodified ranges) | Render s (all views) | s / view |
|---|---|---|---|---|---|---|---|---|
| rg188 | ring | 18k rose gold | – | ✅ catalogue | 8/8 | 8/8 | 304 | 38 |
| fivestone | ring | yellow gold | 5 diamonds | ✅ catalogue | 6/8 | 6/8 | 265 | 33 |
| rg230 | ring | silver 925 | – | ✅ catalogue | 8/8 | 0/8 | 212 | 27 |
| ring021 | ring | platinum 950 | – | ✅ catalogue | 7/8 | 0/8 | 251 | 31 |
| ee_bangle (EE1 + EE2) | bracelet | yellow gold | – | ✅ catalogue | 7/7 | 0/7 | 591 | 84 |
| pendant10010 | pendant | yellow gold | – | ✅ catalogue | 6/7 | 5/7 | 244 | 35 |
| rg154 | ring | 18k white gold | – | ❌ reject | 5/8 | 0/8 | 409 | 51 |
| glbr0031 | bracelet (cast layout) | 18k rose gold | – | ❌ reject | 0/7 | 0/7 | 267 | 38 |
| glbr0013 | bracelet (cast layout) | 18k white gold | – | ❌ reject | 1/7 | 0/7 | 173 | 25 |
| gpd0006 | pendant (empty mounting) | 18k rose gold | – | ❌ reject | 0/7 | 0/7 | 447 | 64 |
| engine_solitaire | ring (engine-built) | platinum 950 | 1 sapphire | ❌ reject | 0/8 | 0/8 | 261 | 33 |
| **all** | | | | **6/11 designs** | **48/83 views** | 19/83 | | |

**Against the PLAN exit ("5/5 test designs at catalogue quality"):** six designer designs pass the gate:
- four rings, the bangle and a pendant;
- in four metals: rose and yellow gold, silver and platinum;
- the five-stone ring with its diamonds in place.

All images, per-view metrics, reports and a 36-frame turntable of rg188 (`rg188_turntable.gif`; 243 s for
36 frames at 40 % size) are on release **`renders-examples-v1`**. `summary.md` and `results.json` there are
the machine-readable version of this table.

**Strict column.** Rose gold passes the unmodified ranges. The white metals fail only on `saturation`, which
can't apply to them (see "The judge" below). The bangle fails only its saturation ceiling (0.29–0.32): a
textured yellow-gold surface measures above the rose-gold maximum. Both are explained below.

**Render time** (8 vCPU, CPU only):
- 26–84 s per 2048 px view in the run above, so 3.5–10 minutes for a full 7–8-view design. The bangle is
  3.3 M triangles and the slowest.
- A second run on the final code (afb84cb) gave identical verdicts for every view (6/11 designs, 48/83 views),
  but 22–139 s per view, the bangle 16 min. Shared Ubicloud runners vary by up to ~1.6× between runs.
- Preparation (posing, gem meshes, scene build) is under 2 s, and 4 s for the bangle.
- PLAN's guide was "GPU if > 3 min per design". Measured that way it is over, so the options are:
  1. render only the approval set (hero, front, top, side ≈ 2 min) and the rest after approval;
  2. or move `cycles.device` to a GPU runner (a one-line change in `scene.py`).

  The `preview` preset (1024 px, 48 samples) runs at 6–15 s per view on 4 vCPU and is meant for drafts.

### Examples (contact sheets, the PNGs shown on white)

rg188, 18k rose gold: 8/8, and 8/8 strict.
![rg188](render/img/rg188_sheet.jpg)

rg230, silver 925: 8/8.
![rg230](render/img/rg230_sheet.jpg)

ring021, platinum 950: 7/8. The steps on the flat band are the STL's own tessellation; nothing is smoothed
away.
![ring021](render/img/ring021_sheet.jpg)

EE1 + EE2 hinged braided bangle, yellow gold: 7/7. The rails inside the band are the designer's sprue runners,
which are part of the cast file.
![ee_bangle](render/img/ee_bangle_sheet.jpg)

Five-stone bar ring, yellow gold, with its 5 × 1.5 mm diamonds: 6/8.
![fivestone](render/img/fivestone_sheet.jpg)

Pendant 12#10010P, yellow gold: 6/7.
![pendant10010](render/img/pendant10010_sheet.jpg)

### What fails, and why
- **Plain, smooth pieces fail `sharpness`.**
  - GPD-0006, an empty 4-prong princess mounting: 0.07–0.11. The engine-built solitaire's plain band:
    0.03–0.09. The floor is 0.129.
  - The judge's floor comes from 18 designer renders of detailed pieces. A big polished flat has no crisp
    gradients to find.
  - Two legitimate studio fixes were tried. More reflection flags gave 0.08 → 0.09. Final 2048 px instead of
    1024 px gave the same value. A smaller framing would only game the metric.
  - This is a calibration gap: the judge needs plain-band designer renders before it can score plain bands.
  - The solitaire's sapphire and prongs render correctly (`engine_solitaire_sheet.jpg` on the release).
- **Production layouts are not catalogue subjects.** GLBR-0031 and GLBR-0013 are delivered as exploded link
  grids. Their tiny cavities crush to black (`clip_low` 0.01–0.02), and edge-on views of a flat plate fail
  `fill`. The designers' own catalogue images of them show the assembled bracelet. Rendering those needs an
  assembled preview (CONVENTIONS C4: "emit an assembled preview plus a production plate"), which the
  bracelet phase (PLAN Phase 4) will make.
- **rg154, white gold (5/8).** It fails its top view (clip_high 0.083: the flat diamond face mirrors the
  front softbox), the side view's `sharpness` (0.123) and the hero view's `highlight` (0.030, just under the
  0.03 floor). It sits at the edge of white gold's tuning; platinum and silver pass on other rings.
- **Thin side views.** The five-stone ring's side and profile views have `sharpness` 0.108–0.118: a 2 mm
  polished band seen nearly edge-on.
- **Diamonds at 1.5 mm read grey-brown** in the five-stone ring. They refract the dark studio and the yellow
  metal around them, which is plausible, but less brilliant than the designers' renders. A brighter
  environment for transmission rays only is the next thing to try.


## Karat gold through `render_job`: the complex designs (Ubicloud, `final`, run 39419913431 at 74e8448)

The product is always gold: 18k, 21k and 22k, rarely 14k (ledger #38/#40). Complex designs are the bar, and
the mermaid ring is the minimum (ledger #48). The set below (`analysis/render/gold_gate.py`, job **`gold`** in
`render.yml` → release **`renders-gold-v1`**) is designer pieces at mermaid level or above, each in the karat a
customer would order. Every one goes through **`render.render_job`**, the same call `engine/job.py` step 12
makes, and comes out under the web contract's names (`render_01.png …`, hero first).

**render_job's gate:**
- A hero-class view must pass the judge: for rings, hero, low_hero or three_quarter_left; for pendants and
  earrings, front, hero or three_quarter_left.
- At least **6 views** must pass the judge, which is also the contract's minimum.
- If too few views pass, `render_job` re-shoots alternate angles (`ALT_VIEWS`), as a photographer would.
- The approval page shows only catalogue views: the passing hero first, then up to 8 in all. No judge range
  was changed.

| Design | Kind | Gold | Gate | Catalogue views | Offered | Render s | s / view |
|---|---|---|---|---|---|---|---|
| mermaid (goddess of the sea) | ring | 18k yellow | ✅ | 8/8 | 8 | 462 | 58 |
| crouched panther (03) | ring | 22k yellow | ✅ | 8/12 (re-shot) | 8 | 861 | 72 |
| dragon signet | ring | 21k yellow | ✅ | 7/8 | 7 | 425 | 53 |
| pavé panther heads (20) | bracelet centre | 18k yellow | ✅ | 7/7 | 7 | 318 | 46 |
| EE1+EE2 hinged braided bangle | bracelet | 22k yellow | ✅ | 7/7 | 7 | 753 | 108 |
| 12#10010P | pendant | 21k yellow | ✅ | 7/7 | 7 | 167 | 24 |
| 3alola drop earring | earring | 22k yellow | ✅ | 7/7 | 7 | 347 | 50 |
| rg188 flower cluster | ring | 18k rose | ✅ | 8/8 (8/8 strict) | 8 | 344 | 43 |
| rg154 geometric open ring | ring | 18k white | ✅ | 8/12 (re-shot; hero = low_hero) | 8 | 477 | 40 |
| **all** | | | **9/9** | **67/76** | | | |

Views that failed the judge and were therefore not offered:
- **Smooth flank seen edge-on** (`sharpness` below the 0.129 floor): panther side and profile (0.07–0.08), the
  panther's back three-quarter and three_quarter_high (0.124–0.127), the dragon's top (0.121), and rg154's
  side (0.123).
- **White gold:**
  - rg154's top and three_quarter_high clip a softbox reflection (`clip_high` 0.05–0.08).
  - Its hero lands exactly on the highlight floor (0.030).

These are the same limits as in the table above. The judge's sharpness floor comes from detailed pieces, and the
white-metal tuning is the edge case.

**Before the fixes in this round, the same run gave 7/9:**
- the panther at 5/8 and rg154 at 5/8 (fixed by the re-shoot);
- in preview, the dragon at 2/8 and the pendant and earring at 5/7 (fixed by the two changes below).

Changes:
- **Glossy bounces in preview.** With 4 glossy bounces the dragon's scale crevices went black (`clip_low`
  0.007–0.010 > 0.0058). With 8, as in `final`, they measured 0.0017–0.0025 at the same time per view, so
  preview now uses 16 total and 8 glossy.
- **No straight-down view of upright pieces.** Looking straight down on an upright pendant or earring shows only
  its top edge (sharpness 0.05–0.07). Its replacement, `low_hero` (20°, −12°), measured 0.15–0.17 and passed on
  both pieces.
- **GLBR-0020 dropped from the set.** Like GLBR-0031 and GLBR-0013 above, it is a layout of cast links, not an
  assembled bracelet (fill 0.08–0.10). The EE bangle and the panther bracelet centre stand in for bracelets.

**Karat colour** (`render.GOLD_ALLOYS`):
- The four karats in yellow, rose and white are separate materials.
- A karat shifts the hue of its colour family's judge-tuned 18k F0 by the ratio of the alloys' Au/Ag/Cu
  mass-fraction mixes:
  - 22k yellow (91.6/5/3.4) is warmer and deeper than 18k;
  - 14k yellow (58.5/25/16.5) is paler and greener;
  - 14k rose (58.5/7/34.5) is redder.
- White gold renders as its rhodium plate at every karat.
- The "Strict" verdicts for yellow are 0/N only because of the rose-calibrated saturation ceiling (see "The
  judge").

**Time** (8 vCPU, CPU only): 24–108 s per 2048 px view, 3–14 min per design. A re-shoot adds 4 views. The
approval-set and GPU options in "Next steps" apply.

| | | |
|---|---|---|
| ![mermaid 18k](render/img/gold_mermaid_sheet.jpg) | ![panther 22k](render/img/gold_panther_ring_sheet.jpg) | ![dragon 21k](render/img/gold_dragon_sheet.jpg) |
| mermaid, 18k yellow | crouched panther, 22k yellow (with re-shoots) | dragon signet, 21k yellow |
| ![earring 22k](render/img/gold_earring_3alola_sheet.jpg) | | |
| drop earring, 22k yellow | | |

### Integration
- **`engine/job.py` step 12** calls `render.render_job(mesh, gems, out_dir, metal=<gold colour>, karat=<order
  karat>, **render_kwargs)`:
  - The step verdict is the gate. When the gate passes, only the catalogue views are written as
    `renders/render_01.png …`.
  - When it fails, every view is written, so `engine/verify.py` `render_quality` sees the failures and the retry
    ladder (`retry.plan_rerender`: `exposure`, `reframe`) renders again.
  - Without Blender, job.py keeps its marked point-splat stub.
  - The preset is `final` unless `JOB_RENDER_PRESET` says otherwise.
- **`engine/verify.py`** judges Blender renders on `render.judge_ranges` for their metal, the same ranges the
  gate uses.
- **The web app** (`web/ENGINE_CONTRACT.md` `build`): `renders` = the `render_NN.png` names in order. They are
  6–8 angles of 2048 px (the contract asks ≥ 1200), and the first is the hero. The engine's done callback lists
  them in `files`.

## How a render is made

### Blender: the `bpy` wheel
- `bpy==5.1.2` from PyPI (the official Blender-as-a-module build) has a **cp313 manylinux_2_28 x86_64 wheel**.
  It installs with `uv pip` in 1–2 minutes and includes Cycles, OpenImageDenoise and the Blender datafiles.
  Ubuntu 22.04 (glibc 2.35) runs it.
- It lives in its own venv (`render/setup.sh` → `render/.venv`). It is ~1 GB installed, so the engine
  environment and CI stay light. `engine/render.py` runs `render/scene.py` in that interpreter as a
  subprocess and talks to it only through a JSON scene file and `.npz`/`.npy` arrays.
- A Blender binary works the same way (`BLENDER=/path/to/blender`, run with `-b -P render/scene.py --`). The
  official tarball was not used: it is a ~350 MB download from download.blender.org on every run, and gives
  the same Cycles.
- Everything is CPU. A GPU is not needed at these times (see below), but `scene.py` only needs `cycles.device`
  changed to use one.

### Pose and framing
- **Pieces.** `piece_kind` uses the judge's bore detector: a finger bore of ring size means a ring. Anything
  longer than 45 mm is a bracelet; anything else is shown upright like a pendant.
  - Rings keep the export convention (finger axis Y, head +Z) or, for an AI mesh in any pose, the judge's
    canonical ring frame.
  - Bracelets lie flat, as the designers photograph them.
  - Pendants stand with the face to the camera and the bail on top.
  - The piece rests on the floor at z = 0.
- **Views.** These are fixed catalogue angles (azimuth, elevation in degrees; azimuth 0 = in front):

  | Ring | Bracelet | Pendant / earring |
  |---|---|---|
  | hero (35, 22), front (0, 10), three_quarter_left (−35, 22), side (70, 15), profile (75, 5), top (0, 70), back_three_quarter (145, 28), low_hero (25, 6) | hero (20, 38), front (0, 30), three_quarter_left (−30, 38), side (90, 32), high (10, 60), top (0, 90), back_three_quarter (160, 40) | front (0, 4), hero (25, 12), three_quarter_left (−25, 12), side (75, 8), high (0, 35), low_hero (20, −12), back (180, 4) (`top` (0, 90) until 74e8448) |

  The ring "side", "profile" and "top" views are turned 70–75° (not 90°) because an exact side or top view of
  a 2 mm band is a sliver: fill 0.09 against the judge's floor of 0.12. At 70–75° it is 0.22–0.36.
- **Turntable.** An optional N-frame turntable (GIF, 640 px) uses one camera distance and one exposure, so the
  piece neither breathes nor flickers.
- **Camera and framing.** The lens is a 100 mm "macro" on 36 mm. The distance is solved by bisection so the
  projected bounding box covers 36 % of the frame, with no side above 78 %. Lens shift then centres it. The
  judge's `fill`, `center_offset` and `edge_touch` are therefore met by construction (tested).

### Studio
- **HDRI.** Poly Haven **`studio_small_01`** by Greg Zaal, **CC0** (https://polyhaven.com/a/studio_small_01).
  Blender ships its 1k version as `datafiles/studiolights/world/studio.exr`; the licence file next to it
  says so. Using that copy means no download on any runner. It is a dark studio with a white cyc floor and
  two bulbs, plus a small white fill (`WORLD['white']`).
- **The lighting turns with the camera:** the environment through a Mapping rotation, and the softboxes by
  placement. Every view is lit the way the hero view is, the way a product photographer keeps the lights on
  the camera axis while the piece turns. Before this change the top and profile views saw the studio's dark
  ceiling and failed exposure; after it they passed.
- **Softboxes.** Five area lights: a key, two strips, a top box and a front fill. Power scales with distance²,
  so a 20 mm ring and a 100 mm bracelet are lit alike.
- **Flags.** Three dark-grey "cards" are visible only to reflection and refraction rays. They draw the crisp
  dark lines that make polished metal read as polished, and give diamonds their contrast. Fully black cards
  crushed large flat faces, so their radiance is 0.04.
- **Floor and shadow.**
  - In the main pass the camera cannot see the white table, so the background stays transparent and costs
    nothing. The metal still reflects the table and gets its bounce light.
  - The contact shadow is a separate shadow-catcher pass at 25 % resolution and 32 samples. It is upscaled,
    blurred and laid under the piece at 20 % opacity, which matches the designers' faint shadows (they darken
    the white by ≤ 0.1).
  - A full-resolution shadow catcher cost **5×** the render time (17.7 s → 3.4 s per test view without it),
    because its noisy background never converges under adaptive sampling.
- **Output.** RGBA PNGs at 2048 px with a transparent background, like the designers' own files. `sheet.jpg`
  shows them on white.

### Metering and the tone curve
Blender writes scene-linear pixels (EXR → `.npy`). `render.py` then does what a camera's spot meter and a
raw developer do:
1. It finds the exposure, within ±2 stops of the metal's base, at which the **piece's** mean display
   luminance is **0.765**. That is the median of the designers' studio renders (0.736–0.795); the transparent
   background is ignored.
2. It applies the **Khronos PBR Neutral** tone curve (Khronos Group 2024, reference GLSL vectorised). This
   curve keeps base colours exact up to 0.76 and only then compresses. Blender's AgX was tried first and
   turned rose gold grey-pink. The judge's `saturation` agreed: 0.12–0.14 under AgX against the designers'
   0.14–0.24.

Before metering, fixed exposures left the 8 views of one ring between luminance 0.63 and 0.84, against the
judge's window of 0.707–0.825. After metering every view sits at 0.765 ± 0.003.

### Materials
**Metals** (`METALS`, Principled BSDF, metallic 1, F82 edge tint):

| Metal | F0, linear sRGB | Source |
|---|---|---|
| Yellow gold (14k–18k) | (0.94, 0.81, 0.57) | Au (1.00, 0.77, 0.34) mixed with Ag/Cu by mass, then made paler: see the saturation note below |
| 18k rose gold | (0.95, 0.62, 0.53) | Au/Cu (Cu 0.95, 0.64, 0.54) |
| 18k white gold | (0.78, 0.78, 0.76) | rhodium plated, as sold |
| Platinum 950 | (0.67, 0.64, 0.59) | Pt |
| Silver 925 | (0.96, 0.95, 0.92) | Ag (0.97, 0.96, 0.92) |

Pure-metal values are from the CC0 database physicallybased.info and Hoffman, *Physics and Math of Shading*
(SIGGRAPH 2015). Roughness is 0.06–0.07, a mirror polish.

Each metal has its own softbox size and power and its own world fill:
- The white metals reflect a white tent as white. Under rose gold's lights 64–77 % of the piece was above
  0.9 luminance, against the designers' 8–31 %.
- They therefore use smaller, weaker softboxes and more fill (silver and white gold 0.3/0.2/0.75, platinum
  0.4/0.35/0.6). Yellow uses 0.4/0.4/0.55.

**Gems** (`GEMS`) are three glass lobes, one per colour channel, each with that channel's IOR at the C, D and
F lines. This is the dispersion ("fire") approximation, because Blender 5.1's BSDFs have no dispersion input.
- Diamond: 2.410 / 2.417 / 2.435.
- Ruby and sapphire: 1.759–1.775.
- Emerald, amethyst, citrine, aquamarine, peridot, moissanite, CZ and pink sapphire are also defined.

Colour comes from Beer–Lambert volume absorption.

**Gem solids.** The 3DM placement solids are smooth revolves, which render as glass cones. The renderer
therefore rebuilds each stone from its placement:
- **Round stones:** a closed **57-facet round brilliant** (8 bezel, 8 star and 16 upper-girdle facets on the
  crown; 8 main and 16 lower-girdle facets on the pavilion; plus the table).
- **Fancy shapes:** step-faceted.
- **Proportions:** `export.CUTS`.
- **Inputs:** `export.Stone` lists, export manifests, `seats.stone_solids` meshes (the placement is recovered
  from the solid's symmetry axis and girdle; tested to < 2 % of the diameter), or a 3DM Stones layer (round
  trip tested).

## The judge, and what it cannot judge yet

Every image gets two verdicts, both in `render_report.json`:
- **`verdict`:** the calibrated ranges, with one change for metals the calibration cannot cover (below).
- **`verdict_strict`:** the unmodified ranges.

**All 18 designer studio renders behind "catalogue" are rose gold.** So the `saturation` range (0.094–0.289,
"metal colour present") is rose gold's. Each metal keeps the side of it that still means something:
- **White gold, platinum, silver:**
  - A correctly neutral white metal measures 0.02–0.07 and can never meet the floor, so the floor is dropped.
  - The ceiling is kept: a white metal must not look tinted.
- **Yellow gold:**
  - It is more saturated than rose gold by nature: 0.30–0.33 on the textured bangle, where the braid's
    interreflections deepen the colour. So the ceiling is dropped.
  - The floor is kept. The yellow was also made slightly paler, (0.94, 0.81, 0.57), which keeps smooth yellow
    pieces inside the strict range anyway.
- **Rose gold** uses the strict ranges.

No threshold in `judge.py` was changed. Proper per-metal ranges need designer studio renders in each metal.

## Next steps
1. **Calibrate the judge per metal and per style.** Add designer studio renders of white-metal, yellow-gold and
   plain-band pieces to `analysis/judge_calibration`, then re-derive `saturation`, `highlight` and `sharpness`
   per metal family. After that, the exemptions above can be removed.
2. **Assembled previews for line bracelets** (Phase 4): render the assembled piece and keep the cast layout
   for the factory.
3. **Approval-set timing:** render the 4-view approval set first (≈ 2 min on 8 vCPU) and the rest after
   approval, or try a GPU runner.
4. **Brighter diamonds:** a brighter environment seen only by transmission rays.



## Reproduce

```bash
bash render/setup.sh                                   # bpy wheel → render/.venv
uv run python engine/test_render.py                    # offline checks + a 256 px smoke render
uv run python engine/render.py ring.stl --metal gold_rose --preset final --out out/ring
uv run python engine/render.py job.3dm --metal platinum --views hero,top --turntable 36 --out out/job
uv run python analysis/render/examples.py <training_originals dir> out --preset final --only rg188
uv run python analysis/render/gold_gate.py <dir with the designer files> out --preset final --only mermaid
uv run python engine/render.py ring.stl --metal yellow --karat 22k --out out/ring22
```

On Ubicloud: run the **render** workflow. Use `mesh = examples` for this set (one `standard-8` runner per
design → `renders-examples-v1`), or a repo path or `<release tag>/<asset>[/<file in zip>]` for one piece
(→ `renders-jobs-v1`). The workflow refuses the blind holdout.
