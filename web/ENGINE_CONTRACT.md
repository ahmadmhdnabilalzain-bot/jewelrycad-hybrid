# Web app ⇄ engine job contract

How the web app (`web/`, on Vercel) runs the heavy engine job (`.github/workflows/engine.yml`, on Ubicloud) and
gets the results back. The engine side is `engine/contract.py` (issue #132; self-check `engine/test_contract.py`).
`.github/workflows/job.yml` stays the operator workflow (probe, single jobs, the Phase 3 blind test). If you need
to change this contract, change this file, `web/lib/engine.ts` and `engine/contract.py` in the same PR.

Until `engine.yml` is on `main`, the app runs a built-in mock engine (`ENGINE_MODE=mock`) that follows the same
contract (`web/lib/mock.ts`), so the whole flow works and is tested end to end.

## 1. The app starts a stage: `workflow_dispatch`

`POST /repos/{GITHUB_REPO}/actions/workflows/engine.yml/dispatches`, `ref: ENGINE_REF` (default `main`).

| Input | Type | Meaning |
|---|---|---|
| `job_id` | string (UUID) | The design job |
| `stage` | `analyze` \| `variations` \| `build` | What to do (see §3) |
| `photo_url` | https URL | Signed, time-limited (6 h) download of the customer's photo. Plain `GET`, no headers |
| `params` | JSON string | Everything else, below |
| `callback_url` | https URL | Where to POST progress and results (§2) |

`engine.yml` declares exactly these five inputs (all `type: string`, required) and use
`concurrency: job-${{ inputs.job_id }}`.

`params` (JSON):

```json
{
  "stage": "build",
  "attempt": 3,
  "piece_type": "ring",                       // ring | bracelet | bangle | necklace | pendant | earrings | auto (analyze only)
  "size": {"kind": "ring", "system": "EU", "value": "56", "inner_diameter_mm": 17.83, "us_size": 7.75},
                                              // or {"kind": "length", "value": 18, "unit": "cm", "length_mm": 180}
                                              // or {"kind": "none"}
  "karat": "18k",                             // 18k | 21k | 22k | 14k (ledger #42)
  "weight_version": "recommended",            // recommended | lightest (ledger #41)
  "stone_type": "moissanite",                 // a stone_type from the analyze options, or null (ledger #43)
  "variation": {"id": "v2", "title": "Twisted band", "image_url": "https://…signed…"},   // or null
  "change_requests": ["Make the band a little thinner"]   // every change the customer asked for, oldest first
}
```

`attempt` must be echoed back in every callback. The app ignores callbacks whose `attempt` or `stage` is not
the current one, so a re-run or a change request makes older runs harmless.

## 2. The engine reports back: callback

`POST {callback_url}` with `Authorization: Bearer $ENGINE_CALLBACK_SECRET` and a JSON body:

```json
{
  "job_id": "…", "stage": "build", "attempt": 3,
  "status": "running",                        // running | done | failed | finalizing | needs_attention
  "progress": 0.4,                            // 0..1, optional
  "step": "Adding stone holders",             // plain language, shown to the customer (≤ 140 chars)
  "message": "…",                             // failed, finalizing, needs_attention: plain language
  "result": { … },                            // done only, per stage (§3)
  "files": [ {"name": "render_01.png", "url": "https://…"} ]   // done only
}
```

- Send `running` callbacks as often as useful (each pipeline step). Send exactly one `done`, `failed`,
  `finalizing` or `needs_attention`; after `finalizing`, a later `done` for the same attempt is expected.
- **The customer never sees a failure** (ledger #50). When the engine's self-check (`engine/verify.py`: design
  match, castability, ring ID, weight, stone seats, watertight, render quality) has not passed after its automatic
  retries, the build becomes an internal escalation and the engine sends **`finalizing`**
  (`engine/retry.py callback_body`):
  `{"status": "finalizing", "message": "Your design is being finalized. …", "result": {"finalizing":
  {"eta_minutes": 240, "attempts": 9}}}`.
  - No `files`. The app shows "Your design is being finalized" with the expected time (`eta_minutes`, clamped to
    1..10080, default 240), keeps no deliverables and never asks for payment.
  - When the escalation delivers verified files, send the normal build `done` callback **for the same attempt**;
    it is accepted while the job is `finalizing` and moves it to review as usual. `running` and `failed` for the
    same attempt are accepted too.
  - The customer cannot restart a finalizing build until a day after its expected time.
  - A `done` build whose `checks.castable` is `false` is treated as `finalizing`, never offered for payment.
  - The engine never sends `done` with draft renders (the 1024 px `preview` preset, `checks.renders_deliverable`
    false); it answers `finalizing` and re-renders at the final preset (#348).
  - A legacy `needs_attention` without `result.needs_attention.photo: true` is treated as `finalizing`.
- **`needs_attention` is only the photo request**: a photo too poor to use (ledger #50, `engine/photo_gate.py`;
  the only reason a photo is declined). No files, never charged.
  - `message` is the plain-language request, e.g. "Please upload a sharper photo…".
  - `result.needs_attention.photo` is `true`, and its `reasons` are the requests:
    `{"status": "needs_attention", "message": "Please upload a sharper photo…", "result": {"needs_attention":
    {"photo": true, "reasons": ["a sharper photo, in focus"]}}}`.
  - The app asks for a clearer photo (up to 3 per order).
- **Payment happens only after a verified `done`**: the customer reviews the renders, approves, then pays. Checkout
  is refused in every other status, including `finalizing` and `needs_attention`.
- `files[].name`: `[A-Za-z0-9._-]`, max 120 chars. Each file gives either `url` or `data_base64` (small files
  only; the callback body must stay under 4 MB).
- `url`: any https URL the app can `GET`. For **release assets** of this (private) repo, use the API asset
  URL `https://api.github.com/repos/{repo}/releases/assets/{id}`; the app downloads it with its
  `GITHUB_TOKEN` (`Accept: application/octet-stream`). Suggested: one release per job, tag `job-<job_id>`.
- The app copies every file into Vercel Blob (private) when the `done` callback arrives, so release
  assets can be deleted afterwards.
- Response: `200 {"ok": true}`; `200 {"ok": true, "ignored": …}` for stale attempts; `401` bad secret;
  `422` a file could not be fetched (retry the callback).

## 3. Stages

### `analyze` (fast, target < 1 min): read the photo
`result`:
```json
{
  "piece_type": "ring",
  "summary": "A ring with one round centre stone in a four-prong setting…",   // one plain sentence
  "has_stones": true,
  "stone_options": [ …engine/stone_policy.options_for(spec, karat) items… ],
  "weights": { "18k": {"recommended": {"g": 5.1, "lo": 3.9, "hi": 6.6}, "lightest": {…}}, "21k": {…}, "22k": {…}, "14k": {…} },
  "needs_size": true
}
```
`weights` is `engine/weight.py estimate(spec, size)` as is. Of each stone option, the app shows `stone_type`,
`name`, `recommended`, `price_tier` (`$`…`$$$$`), `pros`, `cons`; the rest is kept. No files are needed.

### `variations` (optional, Phase 3c): concept images
`result`: `{"variations": [{"id": "v1", "title": "Pavé shoulders", "description": "…", "image": "variation_v1.png"}]}`,
with each `image` in `files`. 2–4 variations.

### `build`: 3D, construction, repair, renders, deliverables
Uses `karat`, `weight_version`, `stone_type`, `variation` (re-enters the pipeline at step 3 with its image),
and `change_requests`.
```json
{
  "renders": ["with_stones_render_01.png", "…"],          // 6–8 angles, ≥ 1200 px, first = hero view, stones set
  "renders_metal_only": ["metal_only_render_01.png", "…"], // the same cameras, metal only, seats empty by design (ledger #53)
  "weights": { "18k": {"recommended": {"g": 5.43}, "lightest": {"g": 4.02}}, … },   // exact, from the mesh
  "deliverables": {"stl": "design_metal.stl", "3dm": "design.3dm", "pdf": "spec_sheet.pdf"},
  "checks": {"castable": true, "notes": ["…"], "renders_deliverable": true}
}
```
All render and deliverable names must be in `files`. Deliverables are only downloadable after payment.

## 4. Minimal `engine.yml` skeleton (the real one: `.github/workflows/engine.yml`)

```yaml
on:
  workflow_dispatch:
    inputs:
      job_id: {type: string, required: true}
      stage: {type: string, required: true}
      photo_url: {type: string, required: true}
      params: {type: string, required: true}
      callback_url: {type: string, required: true}
concurrency: job-${{ inputs.job_id }}
jobs:
  run:
    runs-on: ubicloud-standard-4-ubuntu-2204
    steps:
      # … checkout, uv sync, then e.g.:
      # uv run python engine/job.py --stage "$STAGE" --params "$PARAMS" --photo-url "$PHOTO_URL" \
      #   --callback "$CALLBACK_URL"   (with ENGINE_CALLBACK_SECRET from secrets)
      # on any failure: POST status=failed with a plain message
```

Pass inputs to scripts through `env:`, never by `${{ }}` inside `run:` (script injection).
