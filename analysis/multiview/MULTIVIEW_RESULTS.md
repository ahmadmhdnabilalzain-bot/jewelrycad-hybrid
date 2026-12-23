# Hidden sides: Tripo single-image vs multiview on figurative pieces

Run 2026-10-20 on GitHub Actions, on **training** pairs only (release `training-data-v1`). The blind holdout was not
touched: only the three named photos and STLs were extracted from `training_originals.zip`.

**Question.** For complex figurative pieces, the photo hides the back and the far side. Tripo V3 can first
generate four views from the photo (`image-to-multiview`) and then build the model from those views
(`multiview-to-model`). Does this two-step route reconstruct the hidden side better than plain
`image-to-model`?

**Answer: no, not on these pieces. Keep single-image as the default for complex pieces.**
- **Panther:** multiview is worse on every metric. Chamfer goes from 0.37 to 0.51 mm, and hidden-side recall@0.5
  from 0.73 to 0.59.
- **Mermaid:** the two routes are level overall (chamfer 0.43 vs 0.44 mm).
  - Multiview is slightly better on the hidden side: mean error 0.41 → 0.38 mm, recall@1.0 0.91 → 0.95.
  - It is worse on the visible side and on fine detail: visible recall@0.5 0.85 → 0.75, F@0.2 0.41 → 0.34.
- **Cost:** multiview costs **+10 credits** (50 vs 40) and takes 40–90 s longer.
- **Dragon:** single-image only. The 8-task cap left no room for its multiview pair. The photo shows *two* rings
  side by side, so this is a bad input whatever the route (chamfer 1.41 mm).

## Results

The scorer is `tools/score_multiview.py`, run in workflow run 39408216604. Data:
`analysis/multiview/scores.json`. The GLBs, views, task files and overlays are on release `complex-multiview`.

| Photo | Route | Chamfer mm | F@0.2 | F@0.5 | F@1.0 | Hidden: mean mm | Hidden: recall@0.5 | Hidden: recall@1.0 | Visible: recall@0.5 | Far half: recall@0.5 | Credits | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mermaid | single | **0.430** | **0.412** | **0.757** | 0.895 | 0.414 | 0.734 | 0.906 | **0.845** | **0.730** | 40 | 251 |
| mermaid | multiview | 0.442 | 0.337 | 0.696 | **0.915** | **0.378** | **0.737** | **0.953** | 0.746 | 0.720 | 50 (10 + 40) | 291 (23 + 268) |
| panther | single | **0.366** | **0.340** | **0.774** | **0.955** | **0.389** | **0.731** | **0.960** | **0.886** | **0.735** | 40 | 137 |
| panther | multiview | 0.505 | 0.281 | 0.621 | 0.875 | 0.533 | 0.588 | 0.846 | 0.608 | 0.693 | 50 (10 + 40) | 223 (23 + 200) |
| dragon | single | 1.410 | 0.127 | 0.293 | 0.501 | 1.225 | 0.331 | 0.561 | 0.429 | 0.280 | 40 | 177 |
| dragon | multiview | not run (task cap) | | | | | | | | | | |

For context, the Phase 0b ring holdouts with the same input pipeline averaged 0.39 mm chamfer and F@0.5 0.74.
The two clean figurative pieces land in the same band with the single-image route.

| Generated views: input (left), then front / left / back / right |
|---|
| ![mermaid views](img/mermaid_views.jpg) |
| ![panther views](img/panther_views.jpg) |

![overlays](img/overlays_panther_mermaid.jpg)
*Rows: panther single, panther multiview, mermaid single, mermaid multiview. Orange is the AI mesh, blue the
designer STL.*
- On the panther, multiview adds a protruding lip at the stone row and makes the shank oval.
- On the mermaid, multiview narrows the body and tail where they wrap the shank.

### Reading

1. **The generated views are good pictures, but the model built from them is not better.**
   - The four views are plausible and consistent.
   - Tripo keeps the photo's 3/4 elevation and turns the piece about the vertical axis.
   - `multiview-to-model` then reconstructs from four *generated* images. Those images carry less real detail than
     the photo, which is the only real evidence. The visible side loses the most: visible recall@0.5 falls
     0.85 → 0.75 (mermaid) and 0.89 → 0.61 (panther).
2. **The hidden side is not where single-image fails.**
   - Single-image already reaches hidden recall@1.0 of 0.91–0.96 on the clean pieces.
   - Its hidden error (0.39–0.41 mm) is close to its visible error (0.27–0.31 mm).
   - Tripo's single-image prior already completes ring backs well. Multiview helps the mermaid's hidden side only
     marginally (0.04 mm mean).
3. **Fine detail is still not there on either route.** F@0.2 is 0.28–0.41, and pavé and scales stay melted.
   As in Phase 0, code makes the stones, seats and exact shank. Neither route changes that.
4. **One sample per photo and route.** Phase 0b showed Tripo run-to-run variation of several hundredths of a mm.
   - The mermaid difference (0.43 vs 0.44 mm) is within that.
   - The panther difference (0.37 vs 0.51 mm) is not.

### Verdict: when to use multiview for complex pieces

- **Default: single-image** (`image-to-model`, preprocessed input + autofix). It is better or level on all three
  measures that matter for the engine: overall shape, the visible design and fine detail, at 40 credits.
- **Do not use generated multiview to recover hidden sides.** It costs +25% credits for no gain on these
  pieces, and it can degrade the visible design (panther).
- **Multiview is worth testing again only with *real* extra views.**
  - The endpoint also accepts real images per view (`inputs: [{"front": token}, {"back": token}, ...]`), for
    example a customer's second photo of the back.
  - That would add real information; generated views add none.
  - Not wired yet: `multiview_model_body` sends the `task_id` form only.
- **Hidden construction stays rule-based** (PLAN §2): the shank, the back and the gallery come from
  `CONVENTIONS.md` and code, not from the AI mesh.

## Method

**Same input on both routes.** Each photo went through `engine/preprocess.py` (`auto` → BiRefNet, transparent
square crop: `<name>.input.png` on the release). The routes then used the same settings:
- `enable_image_autofix: true`
- model `v3.1-20260211`
- `geometry_quality: detailed`
- `texture: false`, `pbr: false`

**Only the route differs.**
- **single:** `POST /v3/generation/image-to-model`
- **multiview:**
  1. `POST /v3/generation/image-to-multiview {"input": <file_token>}`
  2. `POST /v3/generation/multiview-to-model {"inputs": [{"task_id": <step-1 task id>}], ...same options}`

`multiview-to-model` accepted `enable_image_autofix`. The code would have retried once without it on a `1004`.

**Scoring (`tools/score_multiview.py`).** The metric code is reused from `tools/score_phase0.py` (`align`,
`score`, `overlay`).
1. **Scale.** Three candidates are tried:
   - the target/AI ratio of RMS radius
   - the target/AI ratio of bounding-box diagonal
   - the target/AI ratio of finger-hole diameter (`engine/shank.find_finger_hole`)

   Each candidate is aligned, and the lowest chamfer is kept. The candidates agree within 0.01 mm chamfer on
   the mermaid. On the panther the finger-hole scale is worse, because its AI shank is slightly oval. All
   candidates are in `scale_tried`.
2. **Align.** PCA frames × 24 axis flips, then ICP, on 100k area-weighted samples per mesh.
3. **Overall metrics:** chamfer, Hausdorff-95 and F@0.2/0.5/1.0 in mm.
4. **Photo direction.** It is found on the single-image GLB of the same photo, so both routes share one split:
   - Search 400 directions × camera rolls of ±30° for the orthographic silhouette that best matches the input
     mask. The silhouette is never mirrored, so front and back differ.
   - Best silhouette IoU: 0.86 (mermaid), 0.86 (panther), 0.91 (dragon). The opposite direction scores 0.69–0.71.
   - **Independent check:** the *designer STL* seen from that direction matches the photo mask at IoU 0.82 / 0.86 /
     0.81. So the direction is right in the target frame, not just on the AI mesh.
5. **Hidden side.**
   - A target sample is *visible* if it faces the camera and survives a 0.1 mm z-buffer of the target seen
     from that direction. Everything else is *hidden*: 76–85% of the surface, including the ring's inside and
     the pavé flanks.
   - Per part, we report the target→AI distance (mean and recall@0.2/0.5/1.0).
   - Also reported: the *far half*, which is target samples behind the centre along the view direction.

**Limits.**
- The visibility model is orthographic; the photos have mild perspective.
- One generation per photo and route.
- Three pieces, and only two of them with both routes.
- The dragon photo shows two rings. The AI mesh contains both, and the score is against one designer ring. In
  production that photo needs a single-piece crop first, which is a preprocessing follow-up.

## Credits, budget and runs

| | |
|---|---|
| Paid tasks | **7 of the 8 allowed**: 3 × `image-to-model`, 2 × `image-to-multiview`, 2 × `multiview-to-model` |
| Credits spent (sum of `credits_consumed`) | **220 of the 320 allowed**: 3 × 40 + 2 × (10 + 40) |
| Per-task cost, observed | `image-to-model` 40 · `image-to-multiview` **10** · `multiview-to-model` **40** (v3.1, detailed, no texture) |
| Balance | 2020 at the probe (40 frozen by another session), 1940 at this run's first paid step, 1560 at its end |

**Why the balance fell more than 220.** It fell by 380 during the run, more than this run's 220. The account is
shared: other sessions generated at the same time. For example, the balance fell 80 while the 40-credit
`mermaid-single` task ran. For that reason, the budget guard counts only this experiment's own
`credits_consumed` (plus estimates for unfinished tasks), never balance deltas. Every balance read is logged in
`ledger.json` on the release.

**Price lookup.** The Tripo docs publish no per-task price for these endpoints. The billing page and the
migration guide (B.6) say "read `credits_consumed`", so the costs above are observed values. The
`multiview-to-model` P-series is listed at 100 credits, but it was not used.

| Stage | Workflow run | Credits |
|---|---|---|
| docs: Tripo V3 pages saved as `tripo_docs.tgz` (the docs host is unreachable from the session) | 39400558460 | 0 |
| probe: balance 2020, need ≈ 320 for the plan (planning estimates 40/40/60) | 39402049344 | 0 |
| generate: mermaid ×2 routes, panther ×2 routes, dragon single | 39402585806 | 220 |
| score | 39408216604 | 0 |

**Resumability.**
- Every paid step writes its task file (`<id>.task.json`, `<id>.mv.task.json`) before polling.
- The workflow first downloads every existing output from the release.
- A rerun resumes polling instead of paying again, and skips designs whose GLB exists.
- `tools/test_tripo_multiview.py` checks all of this offline.

## API notes

Read from developers.tripo3d.ai: "Image to Multiview", "Multiview to 3D Model — H Series", "Task Query",
"Billing", and the V2→V3 migration guide.
- **`image-to-multiview` input.** It takes only `input` (a file token or URL). It has no `model` field.
- **`image-to-multiview` output.** The docs show `output.{front,left,back,right}_view_url`. The live API returned
  the V2 nesting, `output.generate_multiview_image.{...}_view_url`. `tripo_generate.view_urls` reads both.
- **`multiview-to-model` inputs.** It takes one of three forms, never mixed:
  - view keys `[{"front": ...}, {"back": ...}]`, where front is required and at least 2 views are needed
  - 4 positional strings
  - `[{"task_id": "<multiview task>"}]`, which must refer to a successful multiview task
- **`multiview-to-model` options.** It takes the same geometry options as `image-to-model` (`model`,
  `geometry_quality`, `texture`, `pbr`, `face_limit`, ...). The H-series page does not list
  `enable_image_autofix`, but the API accepted it.
- **Credits are frozen at task creation.** Failed or cancelled tasks are refunded.

## Code

- **`tools/tripo_generate.py`** gains these functions:
  - `generate_multiview`, `multiview_body`, `multiview_model_body` and `view_urls`
  - `wait`, `download` and `upload`, shared by both routes
  - a `before_paid` hook on `generate`

  It also gains a `--route multiview` CLI option. The existing CLI and its behaviour are unchanged, and
  `test_tripo_retry.py` passes.
- **`tools/test_tripo_multiview.py`** is an offline self-check. CI runs it. It covers:
  - the request bodies
  - both output formats
  - resume after each step, so nothing is paid twice
  - the autofix `1004` fallback
  - the budget hook
  - the single route through the shared helpers
  - the experiment's task cap and credit cap
- **`tools/complex_multiview.py`** is the experiment driver (probe / generate / score), with the budget guard.
- **`tools/score_multiview.py`** is the scorer: geometric score plus the hidden-side split.
- **`.github/workflows/complex-multiview.yml`** is now dispatch-only. The push trigger used for these runs was
  removed, so merging cannot spend credits.

## Reproduce

Actions → complex-multiview → Run workflow, with stages `probe`, `generate` and `score`. Because the outputs
exist on the release, `generate` pays nothing. To score locally, put the GLBs and `*.input.png` in `multiview/`
and the three STLs in `data/multiview/` (`mermaid.stl`, `03.stl`, `dragon.stl`), then run
`uv run python tools/complex_multiview.py score`.
