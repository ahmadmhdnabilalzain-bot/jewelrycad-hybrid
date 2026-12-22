# Web app ⇄ engine contract

How the web app (`web/`, on Vercel) runs the heavy engine (`.github/workflows/engine.yml`, on GitHub Actions) and gets
the results back. App side: `web/lib/engine.ts`, `web/lib/engineReports.ts`. Engine side: `engine/contract.py`. Change
this file and both sides in the same pull request. Checks: `web/tests/engine/`, `engine/test_contract.py`, and
`tools/contract_loopback.py` to run one real stage on your own machine.

**The repository is public** (founder's decision), so workflow inputs, logs, artifacts, releases and issues are public
too. None of them ever holds a customer's photo, link, wording, choice, result or file. The one thing that travels
through GitHub is an opaque run id; everything else goes between the engine and the app, with a shared secret.

## 1. A run

1. The app claims the next attempt of the job in one atomic write, stores `run id → job, stage, attempt`, and starts the
   workflow with one input: `run_id`.
2. The engine asks the app for its work (§2), works, and reports (§4). Files go straight to the app's private storage
   (§3).
3. Only the job's current run counts. When the customer moves on, the older run gets `409` and stops, and its late
   reports are answered `200 {"ignored": …}` and change nothing.

The customer's link (`/design/<id>`) opens a paid order, so that id is never sent to the engine, Stripe or a log. Inside,
a job is known by a one-way hash of it (`ref`).

Every request below needs `Authorization: Bearer $ENGINE_CALLBACK_SECRET`; without it, `401`. An unknown run is `404`.

## 2. The work: `GET /api/engine/runs/<run_id>`

`409` = not the current run: stop, and spend nothing.

```jsonc
{
  "run_id": "…", "stage": "build", "attempt": 3,
  "photo_url": "https://…",              // signed, 6 hours, plain GET
  "saved_files": [{"name", "size", "sha256", "url"}],  // only while a build is being finalized: what the last try left
  "params": {
    "piece_type": "ring",                // ring | bracelet | bangle | necklace | pendant | earrings, or auto. Not auto:
                                         //   the customer said it, so the reader is told
    "size": {"kind": "ring", "system": "EU", "value": "56", "inner_diameter_mm": 17.83, "us_size": 7.75},
                                         // or {"kind": "length", "value": 18, "unit": "cm", "length_mm": 180}, or {"kind": "none"}
    "karat": "18k",                      // 18k | 21k | 22k | 14k
    "gold_colour": null,                 // yellow | white | rose, null = as in the photo
    "weight_version": "recommended",     // recommended | lightest
    "stone_type": "moissanite",          // one of stone_types, or null
    "stone_types": ["cz", "moissanite"], // what fits this design (from analyze)
    "spec": {…},                         // the reading `analyze` returned
    "variation": {"id", "title", "description", "spec", "image_url"},   // the chosen one with its edited reading, or null
    "changes": [{"id": "c2", "text": "white gold and a thinner band", "latest": true}],
                                         // the open request in full; of earlier ones, what was made (latest: false),
                                         //   to be made again
    "max_seconds": 2700                  // no new build attempt starts after this
  }
}
```

## 3. Files: `POST /api/engine/runs/<run_id>/files`

Ask with `{"files": [{"name", "size", "sha256"}]}` (names `[A-Za-z0-9][A-Za-z0-9._-]{0,119}`, at most 80 files of 2 GB).
The answer is `{"uploads": [{"name", "url", "headers", "multipart_url"?}]}`: `PUT` each file to its `url` with exactly
those `headers`, within an hour. No file passes through the app itself. Files over 100 MB go to `multipart_url` in 8 MB
parts, as `App._upload_parts` in `engine/contract.py` does.

## 4. Reports: `POST /api/engine/runs/<run_id>/report`

```jsonc
{
  "status": "running",      // running, then exactly one of: done | unchanged | needs_attention | finalizing | failed
  "progress": 0.4,          // 0..1
  "step": "Adding stone holders",   // plain words for the customer, at most 140 characters
  "message": "…",           // needs_attention: shown to the customer. finalizing, failed: for us only
  "result": {…},            // §5
  "files": [{"name", "size", "sha256"}]   // every uploaded file this report is about
}
```

| Answer | Meaning | The engine |
|---|---|---|
| `2xx` | Received (with `ignored`: not needed any more) | is finished |
| `422` | A file is not in storage at that size, or the body is malformed | sends the build to a person |
| `429`, `5xx`, no answer | Try later | sends the same report again for about 10 minutes, then exits with an error; the workflow's last step tries once more |
| `401`, `404` | A setting is wrong | exits with an error |

Sending a report twice does no harm.

- **`running`** at each step, and at least every 4 minutes during a long one. The app calls a run lost after 45 silent
  minutes and only then offers the customer to start it again.
- **`needs_attention`** is only the request for a better photo, the one reason to decline (ledger #50):
  `result.needs_attention = {"photo": true, "reasons": ["…"]}`.
- **`finalizing`**: the build did not pass its checks, ran out of time, or broke. The customer reads "Your design is being
  finalized" with an expected time (`result.finalizing.eta_minutes`, default 240) and pays nothing. `engine.log` and
  `work.zip` (the build folder) are saved with it, and we are alerted (below).
- **`failed`** is for `analyze` and `variations`: the customer may start the stage again. A `failed` build is taken as
  `finalizing`.
- **`unchanged`**: none of the requested changes can be made. Nothing was built, and the customer keeps the design they
  had, with `result.changes` telling them so.

## 5. Results

**`analyze`**: `piece_type`, `summary` (one plain sentence), `has_stones`, `gold_colour`, `stone_options` (from
`stone_policy.options_for`), `weights` (from `weight.estimate`: `{"18k": {"recommended": {"g", "lo", "hi"}, "lightest":
…}, …}`), `needs_size`, `spec` (the reading, handed back unchanged to every later stage).

**`variations`**: `{"variations": [{"id", "title", "description", "image", "spec"}]}`, 2 to 4, each `image` in `files`.
Only pictures the variation judge passed are sent; without a judge, only exact recolours.

**`build`**:

```jsonc
{
  "renders": ["with_stones_render_01.png", …],            // at least 6, the first is the main one
  "renders_metal_only": ["metal_only_render_01.png", …],  // the same cameras, seats empty
  "previews": {"with_stones_render_01.png": "small_with_stones_render_01.webp"},
  "weights": {"18k": {"recommended": {"g": 5.43}, "lightest": {"g": 4.02}}, …},
  "deliverables": {"stl": "design_metal.stl", "3dm": "design.3dm", "pdf": "design_spec.pdf"},
  "checks": {"castable": true, "renders_deliverable": true, "notes": ["…"]},
  "changes": [{"text": "white gold", "applied": true}, {"text": "engrave Sara", "applied": false, "note": "…"}],
  "order": {"gold_colour": "white"}                       // what a request changed in the order itself
}
```

The app offers a build for sale only when `castable` is `true`, the renders are not drafts, at least 6 renders and all
three deliverables are in storage and not empty. Anything else becomes `finalizing`.

### Requested changes

The engine splits a request into single wishes. Gold colour, karat, weight version, stone type and ring size of the whole
piece are changes of the order, and it makes them itself (`plan_changes`). Every other wish is about the design and
belongs to `engine/job.py`:

- `run_job(..., changes=[{"id", "text", "latest"}])` gets them, and writes `"changes": [{"text", "applied", "note"?}]`
  (the same `text`) at the top level of its `job_report.json`. `note` is read by the customer.
- **Until `run_job` has that parameter, these wishes are answered `applied: false`**, and the customer reads that the
  change could not be made. A wish that a report does not mention counts as not made.

## 6. When something needs a person

The app raises an alert once per event: to `ALERT_WEBHOOK_URL` if set, and as a GitHub issue labelled `order-alert`
(casting reports: `field-report`). Both carry a kind and an opaque reference, nothing else.

**Finishing a design by hand** (`design_needs_a_person`; the reference is the run id):

1. `GET /api/engine/runs/<reference>` gives the work, the photo and `saved_files`.
2. After a fix in the engine, start the same run again: `gh workflow run engine.yml -f run_id=<reference>`. It is still the
   current run, so its `done` moves the customer to their renders.
3. Or finish it on your own machine, with `ENGINE_APP_URL` and `ENGINE_CALLBACK_SECRET` set:
   `uv run python engine/contract.py deliver --run-id <reference> --job-dir <delivered guarded job>`. The same checks apply.

**Casting reports** (`casting_report`): the issue holds `{"report_id": "…"}`. `GET /api/engine/reports/<report_id>` gives
the category, karat, part, printer, the factory's text, signed links to its photos, the delivered files and the ring's
target size.
