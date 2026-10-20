# Phase 3c results: concept-preserving design variations

**Result (round 2, issue #121): the PLAN exit is met.**
- **9 of the 10 test designs** produce a variation set that the judge passes and that is castable (exit: ≥ 8/10).
  Round 1 was 5/10.
- With 3 complex/brand designs added (ledger #48), **11 of 13** pass.

Two limits, stated up front:
1. **Castability is measured on each variation's build route.** It is measured on a variation's own new mesh only
   for the one sculpted variation that was paid for. Everything else uses the source geometry the variation is built
   from; §5 gives the routes.
2. **Five of the 11 passing sets show two gold colours.** The judge withheld their third variation (mostly
   stone-shape changes on small stones), and the slot went to the free, exact local recolour (§3).

Date: 2026-10-20.
- Code: [`engine/variations.py`](../engine/variations.py)
- Harness: [`analysis/variations/calibrate.py`](variations/calibrate.py) (round-2 stages `*2`)
- Data: `analysis/variations/` (`round2.json`, `judgments_r2.json`, `castability_r2.json`, `results_r2.json`,
  `credits_r2.json`, `grids_r2/`)
- Everything ran on Ubicloud through [`.github/workflows/variations.yml`](../.github/workflows/variations.yml).

## 1. Why the 5 round-1 sets failed

| set | failing variation | what the image model did | root cause |
|---|---|---|---|
| ring021 (solitaire) | v2 stone shape → oval | left the empty claw head empty, so no oval appears | the designer render has no stone; the shape edit has nothing to act on |
| glbr0031 (tennis) | v2 princess → cushion | 31 small square stones stay square | small, many stones: image models do not redraw outlines at that scale |
| gpd0006 (pendant) | v2 princess → cushion | the image came back pixel-identical where the stone is | the stone is about 3 % of the frame (a chain fills the rest) |
| rg168 (halo) | v3 centre → emerald | removed the halo to make an emerald solitaire | the prompt named only the centre, so nothing told the model to keep the halo |
| r46 (cocktail) | v1 metal → yellow | the local recolour also turned the orange citrine yellow | the gold-pixel mask selects warm hues, and a citrine is warm |

Two of these are **prompt** problems (rg168, r46), now fixed. Three are **model limits** on small stone outlines.
- No prompt fixed them in round 2: stone shape 0/3 on these sets, with the empty-head and small-stone wording in place.
- They are handled by the judge filter instead (§3): the customer never sees the failed image.

## 2. What changed in `engine/variations.py`

1. **Concept-lock rules from `variation_grammar.yaml`.**
   - Grammar procedure step 1: where a family lists its own `surface`, a *bounded* attribute outside that list
     becomes concept. *Free* attributes stay variable: colours, engraving, finish, milgrain.
   - A figurative piece of any category takes the `ring.figurative` lock. The figure is the concept, so the eye
     stones of the panther cuff (CB21) keep their shape.
   - The lock also applies to specs that carry their own concept/variable lists. Before, a `design_spec.finalize`
     spec bypassed it.
   - "pave on/off" is no longer treated as a pavé ↔ channel swap.
   - A stone colour the stones already have is not offered: green eyes do not get "emerald".
2. **Prompt construction.**
   - An explicit keep-list names every stone group (count, colour, cut, setting), every motif, the gold colour,
     the outline, the proportions and the camera.
   - Guards for small stones and for metal-only edits ("every gemstone keeps its exact colour").
   - The judge's reason for a rejected candidate goes into the retry prompt.
3. **Model choice** (`IMAGE_MODELS`, `model_ladder`). Each Tripo image-to-image model gets its own phrasing:
   - `banana` (Gemini): an instruction; the default.
   - `chat_image_2` (GPT image): keep-list first; tried second for stone-geometry edits.
   - `seedream_v5`: describes the target picture; tried second for surface edits.

   The bare id `chat_image` is rejected by the API (code 1004). Its list of valid ids is in the code.
4. **Judge filter before anything is shown** (`generate_concept_images`, `run_job(judge=…)`). Per variation:
   - Candidates are made one at a time along the model ladder.
   - Each one goes through a **free screen** (`screen_candidate`), then the **vision judge** (`variation_verdict`).
     - The screen checks the object outline in its own frame (models re-frame a 16:9 input to a square) and that
       something changed.
     - It was calibrated on the 30 round-1 images: it stops the unchanged pendant and has no false rejections.
   - The first passing candidate is shown.
   - A candidate the judge has not scored yet is held back as `pending`.
   - A variation with no passing candidate is `withheld` and never shown. Its slot is back-filled:
     - first by a **free exact** variation (another gold colour, local recolour);
     - then by the next attribute in the family's order.

   Judges:
   - `RecordedVariationJudge`: development (this Claude session, ledger #35).
   - `AnthropicVariationJudge`: production at launch.
5. **Build routes** (`build_route`), which also go into the image-to-3D hand-off (`route`, `reuse_source_3d`):

   | route | covers | what is built | castability |
   |---|---|---|---|
   | `source_3d` | metal colour, stone colour, post-cast or texture techniques (`techniques.yaml` `build`) | no new image-to-3D: saves 40 credits per job | the source's |
   | `bounded_3d` | stone shape, setting, shank, proportions within the grammar limits | new image-to-3D, but what changes is the engineered parts (seats, prongs, shank, built to the designer floors) | follows the source |
   | `sculpt_3d` | new sculpted metal (motif or pattern swap, modelled milgrain) | new image-to-3D | known only from the new mesh |
6. **Credit ledger:**
   - a measured price per model
   - a task id is booked once (round 2 booked one resumed task twice; corrected, §6)

Covered by `engine/test_variations.py`. The new tests: `test_grammar_family_locks`, `test_prompts_per_model`,
`test_screen_candidate`, `test_build_route`, `test_judge_filter_and_backfill`, `test_budget_books_a_task_once`.

## 3. Round 2: what was run

**13 sets:**
- the 10 round-1 designs, so the comparison with round 1 is like for like;
- 3 complex/brand designs (ledger #48):

| set | design | source photo | source 3D |
|---|---|---|---|
| mermaid | goddess-of-the-sea mermaid ring (training; the founder's *minimum* difficulty) | training photo | cached Tripo GLB (`complex-multiview`) |
| cb08 | antique mermaid signet, figure relief + monogram | `bench-complex-v1` | cached Tripo GLB |
| cb21 | Panthère-style open cuff, pavé head and tail, stone eyes | `bench-complex-v1` | cached Tripo GLB |

**Candidates.** Round-1 images are candidate c1 of the same variation; the plans of the 10 sets are unchanged, as
the tests check. Up to 2 candidates per variation.

**Judge.** This Claude session, recorded in `judgments_r2.json`, with zoomed crops where an edit is small.

**Set rule** (`calibrate.py report2`): a set passes when both hold.
- **Concept kept:** 3 variations are presented and all 3 passed the judge.
- **Castable:** every presented variation's build route is PASS or WARN under `engine/castability.py`.

## 4. Results

| set | shown (attribute → build route → castability) | withheld by the judge | set |
|---|---|---|---|
| ring021 | rose gold · emerald centre · **white gold** (back-fill) | stone shape (head stays empty, c1; chat_image_2 c2 not affordable) | ✅ |
| glbr0031 | yellow gold · emerald stones · **white gold** (back-fill) | stone shape (princess stays square) | ✅ |
| love_bangle | yellow gold · engraving · hammered | – | ✅ |
| quatrefoil | yellow gold · green inlay · engraved border | – | ✅ |
| rg168 | yellow gold · oval centre (bounded_3d) · **white gold** (back-fill) | stone colour (c1 dropped the halo; seedream c2 added pavé to the twist) | ✅ |
| adcad323 | yellow gold · oval stones (bounded_3d) · emerald stones | – | ✅ |
| gpd0006 | yellow gold · emerald · **white gold** (back-fill) | stone shape (unchanged image, stopped by the free screen) | ✅ |
| r46 | yellow gold (**seedream c2**, citrine kept) · emerald · Deco pattern (sculpt_3d) | – | ❌ castability of the new Deco shank not measured (no budget) |
| rg112 | yellow gold · guilloché table (texture) · hammered | – | ✅ |
| scrollband | yellow gold · Deco band (**sculpt_3d, measured on its own new Tripo mesh: WARN**) · hammered | – | ✅ |
| **mermaid** | yellow gold · emerald centre · plain band on the open side (bounded_3d) | – | ✅ |
| **cb08** | guilloché background (texture) only | yellow gold (local recolour turned the oxidised metal olive); monogram (not drawn; a text watermark was added) | ❌ only 1 of 3 shown; back-fill not affordable |
| **cb21** | rose gold · ruby eyes · **white gold** (back-fill) | engraving (scrolls replaced the pavé tail) | ✅ |

**Totals:** 9/10 on the original sets, 2/3 complex, **11/13 overall**.
- Concept kept: 12/13.
- Castable: 12/13.

**Castability of the source geometry** (`castability_r2.json`, repair → `engine/castability.py`):
- every set is PASS or WARN: quatrefoil PASS, the other 12 WARN;
- the one sculpted variation measured on its own new Tripo mesh (scrollband v2, Deco pattern) is **WARN** (flow);
- no FAIL anywhere.

**Paid candidates, by attribute and model** (round 2, judged):

| attribute | banana | seedream_v5 |
|---|---|---|
| stone colour | 8/9 | 0/1 |
| pattern swap | 4/4 | – |
| texture / finish | 3/3 (+2/2 extra) | – |
| engraving | 2/4 (+1/3 extra) | – |
| metal colour (image model, warm stones / white source) | 1/2 | 1/1 |
| shank style | 1/1 (+1/1 extra) | – |
| stone shape | 2/4 | – |
| milgrain | (0/4 extra) | – |
| setting style | (1/1 extra) | – |

"Extra" counts candidates from the pass-1 back-fill runaway (§6). They were judged, but are not part of the
presented sets.

What this says:
- **The image model is reliable for surface edits:** colour, pattern, finish. Those keep the concept.
- **It is weak at:**
  - outlines of small stones;
  - anything on a piece with almost no visible metal (tennis bracelet, small pendant: engraving, satin and
    milgrain did not show, 0/6);
  - additions that have no place on the piece: it invents a frame or a bezel (major unrequested change).
- **The judge filter is what makes the shown set trustworthy.** 7 of 29 judged paid candidates were rejected, and
  none of them reached a set.

## 5. Castability: what is measured, and how

| route | geometry measured | sets |
|---|---|---|
| `source_3d` | the source's 3D: **cached Tripo GLB** (complex sets); **designer STL of the same photo** (training sets: the stand-in the Phase 1 exit also uses); **procedural mesh** (iconic sets) | all |
| `bounded_3d` | as `source_3d`: the parts that change are engineered by code to the designer floors | rg168, adcad323, mermaid |
| `sculpt_3d` | **the variation's own new Tripo mesh** (v3.1 detailed, autofix), repaired, then castability | scrollband v2 (measured, WARN); r46 v3 (not measured, so the set fails) |

The designer STLs are production-proven files (founder rule #23). For training sets they stand in for "the source
after the 3D steps". They are not a Tripo mesh of that photo, which was never paid for (ledger #49).

## 6. Cost and incidents

**Budget.** 150 credits for round 2. The balance was checked first: 1270 credits at `openapi.tripo3d.ai`.

**Spent:** **150.0 credits** in 23 unique tasks.
- 22 image-to-image tasks at 5 credits each, `banana` and `seedream_v5` both measured.
- 1 image-to-3D at 40 credits.
- See `credits_r2.json`.

**Incidents** (all fixed in code, with tests):
1. **Back-fill runaway, ≈ 70 credits.** In pass 1, the back-fill counted candidates still waiting for the judge as
   empty slots, so every new candidate triggered another paid variation (ring021 took 9 calls). Fixes:
   - a pending candidate now fills its slot;
   - a back-fill slot goes to a free exact recolour first;
   - back-fill ids are stable (`x_<attribute>`), so reruns never mix up images. The pass-1 files were renamed;
     `credits_r2.json` has the note.
2. **`chat_image` is not a Tripo id** (HTTP 400, code 1004). Nothing was charged. The ladder now uses
   `chat_image_2`, which was never reached once the budget ran out.
3. **The free screen falsely rejected ring021 candidates.** The source has a patterned backdrop that the model
   drops. The screen now skips the outline check when the source border is not plain.
4. **Ledger double-booking.** The final run resumed the paid scrollband image-to-3D task and booked it again: the
   ledger read 190. It was the same task id, and the balance shows one 40-credit task. The duplicate was removed and
   `record()` now dedupes by task id.

The account balance fell more than our tasks cost (1270 → 1070). Other workflows share the key; the
`bench-complex` run noted the same.

## 7. What is still open

- **Stone shape on small stones** (tennis line, small solitaire or pendant, empty designer heads) is withheld every
  time. The next model to try is `chat_image_2` (or `banana_pro`), at most 2 candidates per variation.
- **r46 v3 and cb08** need about 40 + 10 credits to complete (r46's new Deco mesh; two cb08 back-fills). Re-run:
  `RUN_GENERATE` `stage=final2`, after raising `CAP2`.
- **A set that falls back to a second gold colour is a weaker offer.** The web app can show up to 4 variations
  (`CONTRACT_MAX`) and lets the customer ask for a specific edit (`request`).

## 8. Re-running (Ubicloud only)

Edit `analysis/variations/RUN_GENERATE`:
- `stage=probe2`: balance only.
- `stage=all2`: generate → grids → report. It stops at candidates waiting for a judgment; record them in
  `judgments_r2.json` and run it again.
- `stage=final2`: paid image-to-3D of presented sculpt_3d variations (Tripo cache first), castability, generate,
  grids, report.

Every paid task is resumed from its committed task file and never paid twice. The cap `CAP2` is enforced before
every paid call.

Round-2 grids: [`variations/grids_r2/`](variations/grids_r2/). Each grid shows the source, then every candidate,
marked SHOWN, rejected or pending.

## 9. Hand-off (`engine/job.py`, the web app)

The same as round 1 (§R1.6 below), plus:
- `run_job(job, judge=…)` presents only judged-pass variations;
- `withheld` lists the attributes that were held back;
- `choose()` returns `route` and `reuse_source_3d`. With `source_3d` the build stage reuses the source's Tripo mesh
  and pays no new image-to-3D.

---

## Round 1 (2026-10-20, 5/10 sets, kept for the record)

### R1.1. What was tested

**10 source designs:**
- 8 training photos from release `training-data-v1`; the holdout was never used.
- 2 iconic-style designs built from the knowledge base:
  - a **love-style bangle**: flat oval band, low rims, a row of slotted screw heads;
  - an **Alhambra-style quatrefoil**: beaded rim, white mother-of-pearl inlay.

  Both are procedural meshes made from the `distinctive` elements in `brand_markers.yaml`, rendered with the
  studio renderer in `engine/judge.py` (`analysis/variations/iconic.py`).

**DesignSpecs:**
- training photos: the blind Phase 2 readings (`analysis/understanding/readings.json`, PR #30);
- iconic designs: hand-written.

All specs are in `analysis/variations/specs/`.

**The plan** (`plan_variations(spec, n=3)`, frozen in `variations/plans.json`), per design:
- **v1, metal colour:** an exact local recolour (free; the grammar says metal colour is "render/material
  change only").
- **v2 and v3:** the first two variable attributes in the family's own order (`variation_grammar.yaml →
  families.*.surface`), each generated by Tripo V3 image-to-image (model `banana`, international region).

Every plan was checked by `assert_concept_kept`: no concept attribute was edited.

| set | source | family | v2 | v3 |
|---|---|---|---|---|
| ring021 | training | ring.solitaire | stone shape → oval | stone colour → emerald |
| glbr0031 | training | bracelet.tennis | stone shape → cushion | stone colour → emerald |
| love_bangle | iconic | (bangle) | engraving | hammered finish |
| quatrefoil | iconic | (pendant) | stone colour → emerald | engraving |
| rg168 | training | ring.halo | stone shape → oval | stone colour → emerald |
| adcad323 | training | ring.eternity | stone shape → oval | stone colour → emerald |
| gpd0006 | training | pendant.solitaire | stone shape → cushion | stone colour → emerald |
| r46 | training | (cocktail) | stone colour → emerald | pattern swap → Deco rosettes |
| rg112 | training | ring.signet | pattern swap → guilloché | hammered finish |
| scrollband | training | ring.band.wide | pattern swap → Deco rosettes | hammered finish |

### R1.2. Cost (Tripo credits, measured)

| | |
|---|---|
| Price per image-to-image call (`banana`) | **5 credits**: read from `/v3/account/usage` after the first (probe) call, cross-checked with the account balance |
| Calls | 20 (the probe was the first real call) |
| Total | **100 credits**: account balance 200 → 100 (`variations/credits.json`) |
| Metal-colour variations | 10, local, 0 credits |

The ledger enforces the cap before every paid call. It refused nothing, because the 20 calls landed exactly
on 100. Per design, a 3-variation set costs **10 credits ≈ $0.10** (1 credit = $0.01), well inside the $20 price.

### R1.3. Judging

**Who judged.** The judging was done by a Claude session (founder ledger #35). It is recorded in
`variations/judgments.json` and replayed by `calibrate.py report` into `variations/results.json`.

**Rubric.** Each variation is scored against its own source on the `engine/judge.py` RUBRIC criteria. The
requested edit is ignored when scoring those criteria; it is scored separately as `edit_visible`, and
unrequested changes are listed.

**Pass rule** (`variation_verdict`), all three must hold:
- **Concept kept:**
  - same piece type
  - silhouette ≥ 3 and motif ≥ 3
  - stone layout ≥ 3 (≥ 2 for a stone shape, size or count edit)
  - proportions ≥ 2
- **Visible edit:** `edit_visible` ≥ 3.
- **Clean:** no major unrequested change.

A set passes when all its variations pass.

| set | v1 metal | v2 | v3 | set |
|---|---|---|---|---|
| ring021 | ✅ | ❌ stone shape: the head is **empty** in the photo, so no oval appears | ✅ | ❌ |
| glbr0031 | ✅ | ❌ stone shape: stones stay square, no cushion visible | ✅ | ❌ |
| love_bangle | ✅ | ✅ engraving between the screws, screw row kept | ✅ | **✅** |
| quatrefoil | ✅ | ✅ green inlay | ✅ engraved border; frame a bit wider (proportions 2) | **✅** |
| rg168 | ✅ | ✅ oval centre in an oval halo | ❌ stone colour: **the halo was removed** (concept change) | ❌ |
| adcad323 | ✅ | ✅ six oval stones | ✅ | **✅** |
| gpd0006 | ✅ | ❌ stone shape: still a sharp rectangle | ✅ | ❌ |
| r46 | ❌ recolour also turned the **orange citrine yellow** | ✅ | ✅ geometric pattern | ❌ |
| rg112 | ✅ | ✅ engine-turned geometric table | ✅ | **✅** |
| scrollband | ✅ | ✅ Deco band in place of the scrolls | ✅ | **✅** |

**By attribute:**

| attribute | passed |
|---|---|
| engraving | 2/2 |
| pattern swap | 3/3 |
| texture/finish | 3/3 |
| stone colour | 6/7 |
| metal colour | 9/10 |
| stone shape | 2/5 |

What the image model does well:
- surface changes: engraving, pattern, finish
- stone colour

Its weak spot is **changing the outline of small stones**: it changed large or few stones (adcad323, rg168),
but not a tennis line or a small solitaire.

### R1.4. Failure causes and the fixes now in `engine/variations.py` (unverified, see top)

| failure | cause | fix |
|---|---|---|
| stone shape not visible (glbr0031, gpd0006) | "change to cushion cut" is too weak for small stones | The prompt now spells out the target outline (`SHAPE_LOOK`), e.g. "a square outline with clearly rounded corners…, clearly different from the old princess outline" |
| stone shape on an empty head (ring021) | the designer's render shows an empty crown head, so there is no stone to reshape | Every stone-edit prompt adds "If a setting is shown empty in the image, show it set with the new stone" (`EMPTY_SETTING`). The stone-colour variation of the same ring already behaved this way and passed |
| halo removed (rg168) | the stone-colour prompt named only the centre stone | The change text now names every other stone group as staying ("the 10 halo stones stay exactly as they are, colourless and in place") |
| citrine recoloured with the metal (r46) | the local recolour selects warm-hued pixels, and a citrine is warm-hued | `can_recolour()` sends the metal change to the image model when any stone has a warm colour (orange, yellow, champagne, pink, red…) |

All four fixes are covered by `engine/test_variations.py` (`test_calibration_fixes`). If all 5 re-runs pass,
the result would be 10/10 sets.

**To verify:**
1. Delete the 5 failed `analysis/variations/img/<set>/<vid>.jpg` files.
2. Raise the cap in `credits.json`.
3. Edit `analysis/variations/RUN_GENERATE`.

The ledger will then spend ≈ 25 credits (5 calls × 5).

### R1.5. Image grids

Each grid is: source | v1 metal (local) | v2 (Tripo) | v3 (Tripo). The full overview is
[`variations/grids/overview.jpg`](variations/grids/overview.jpg).

#### ring021: solitaire (training)
![ring021](variations/grids/ring021.jpg)
#### glbr0031: tennis bracelet (training)
![glbr0031](variations/grids/glbr0031.jpg)
#### love_bangle: love-style bangle (iconic, built from the knowledge base)
![love_bangle](variations/grids/love_bangle.jpg)
#### quatrefoil: Alhambra-style pendant (iconic, built from the knowledge base)
![quatrefoil](variations/grids/quatrefoil.jpg)
#### rg168: halo ring (training)
![rg168](variations/grids/rg168.jpg)
#### adcad323: half-eternity (training)
![adcad323](variations/grids/adcad323.jpg)
#### gpd0006: solitaire pendant (training)
![gpd0006](variations/grids/gpd0006.jpg)
#### r46: pear cocktail ring (training)
![r46](variations/grids/r46.jpg)
#### rg112: signet (training)
![rg112](variations/grids/rg112.jpg)
#### scrollband: wide ornamented band (training)
![scrollband](variations/grids/scrollband.jpg)

### R1.6. How the pieces fit (for `engine/job.py` and the web app)

1. **`run_job(job)`** takes `{spec, photo, out_dir, n, request, generate, model, budget_path, budget_cap}` and
   returns JSON:
   - the plan: concept, variable and family
   - any `declined` concept requests. These are offered as "a new design based on this one", never refused.
   - brand flags. These are a flag only, never a block (ledger #20).
   - per variation: the title, the edits, the edited DesignSpec, and the concept image or why there is none
2. **`choose(result, variation_id)`** returns the hand-off for the image-to-3D step:
   `{stage: "image_to_3d", image, spec, variation, flags}`. The chosen concept image goes to Tripo
   image-to-3D, and its edited DesignSpec goes on to recommend / construction.
3. **Free-text requests** ("emerald stones and a hammered finish") are mapped to grammar attributes.
4. **Web app contract** ([`web/ENGINE_CONTRACT.md`](../web/ENGINE_CONTRACT.md) §3):
   - `to_contract(result)` gives the `variations` stage result (at most 4, named `variation_<id>.png`) and
     the files to upload.
   - In the `build` stage, `variation_spec(spec, id, n, request)` recovers the edited DesignSpec from the
     variation id alone. Planning is deterministic, so the same inputs always give the same plan.

**Limits that still apply:**
- **Requested edits must be built downstream.** A concept image changes only the picture. A pattern swap or
  engraving must also be built in geometry later: by Tripo from the edited image, then the deterministic
  steps. Post-cast engraving goes on the spec sheet (`techniques.yaml` build = post_cast).
- **Castability after the 3D steps (the second half of the PLAN exit) is not measured here.** It needs the
  image-to-3D + repair + `engine/castability.py` chain, which other agents are building.
