# Engine contract: the engine side of web/ENGINE_CONTRACT.md (issue #132)

The web app dispatches `.github/workflows/engine.yml` with the five contract inputs (`job_id`, `stage`,
`photo_url`, `params`, `callback_url`). `engine/contract.py` runs the stage and POSTs `running` callbacks, then
exactly one terminal callback. `job.yml` is unchanged; it is still the operator workflow and the Phase 3 blind test.

## What runs, per stage

| Stage | Modules (each called, nothing re-implemented) | Terminal callback |
|---|---|---|
| `analyze` | `photo_gate.check_many` → `understand` → `job.step_recommend` → `stone_policy.options_for` → `weight.estimate` | `done` with piece_type, summary, has_stones, stone_options, weights, needs_size; `needs_attention` (photo: true) when the gate declines |
| `variations` | `understand` → `variations.run_job` → `variations.to_contract` | `done` with 2–4 variations and their images in `files` |
| `build` | `retry.guarded_job` (`job.run_job` → `verify` → retry ladder → escalation) → `retry.callback_body` | `done` with renders, exact weights, deliverables, checks.castable; `finalizing` when verify has not passed (no files, no charge); `needs_attention` on a photo decline |

- **Errors.** Any uncaught exception becomes `failed` with a plain message; the traceback stays in the workflow log.
  If the runner dies before the terminal callback, the workflow's `if: failure() || cancelled()` step sends `failed`.
- **Progress.** A `running` callback is sent before `uv sync`, so the app sees progress at once. During a build, a
  watcher sends one at each pipeline step of each attempt (plain-language `step`, `contract.STEP_PLAIN`).
- **Files.** Files go on the release `job-<job_id>`, linked by the API asset URL (`ReleasePublisher`). A re-run of
  the same attempt replaces its assets.
- **Price tiers.** `stone_policy`'s price words map to the contract's `$`…`$$$$`. The word is kept as `price_label`.
- **Change requests** are carried into `checks.notes`. The engine has no natural-language edit step yet, so they do
  not change the geometry.
- **Non-ring builds** go through as ordered. Until #208 (PR #216) merges, `run_job` refuses them, the guarded job
  escalates, and the app hears `finalizing`.

Development knobs that the app never sends (ledger #35: there is no Anthropic key during development):

| Knob | What it does |
|---|---|
| `spec_key` | Replays a recorded reading. A photo whose sha256 is recorded is replayed without it. |
| `glb_url` | Reuses a Tripo mesh (0 credits). |
| `judgments` + `judgment_key` | Recorded vision judgments for verify's design match. |
| `max_tripo_calls` | Caps the paid Tripo calls (0 for these runs). |

## Self-check (`engine/test_contract.py`, CI `self-checks`)

The check runs offline and spends no credits. A local HTTP server plays the app: it serves the photo, checks the
bearer secret, and ignores stale attempts. It asserts:

- the analyze result shape, from a recorded reading on a synthetic photo with the real photo gate;
- a blurred photo gives `needs_attention` with `photo: true`, with no reading done;
- a delivered build ends in exactly one terminal `done` that echoes attempt 3, with 6 renders hero first, the
  deliverables in `files`, and weights in the contract shape;
- an escalated build gives `finalizing` with no files;
- a stale-attempt echo: the app has moved on to attempt 4, and every callback still carries 3;
- a crash gives `failed` with a plain message;
- variations go through `to_contract`;
- sizes, names, the secret (401) and the 4 MB cap.

## Real runs on Ubicloud

`analysis/engine_contract/run.json` runs analyze and build on rg154 through the `dev` job of `engine.yml`:

- rg154 is a launch-gate ring that delivered in gate run 5.
- The build reuses its cached gate mesh (0 credits), at US 7, 18k, recommended weight, CZ.
- A loopback app (`tools/contract_loopback.py`) serves the photo and records the callbacks.
- The same CLI and env as a dispatch are used. A dispatch needs `engine.yml` on `main`, so it can only run after
  merge.
- Results are on the release `engine-contract-dev`.

| Stage | Wall time | Callbacks | Terminal | Files |
|---|---|---|---|---|
| analyze | pending | pending | pending | — |
| build | pending | pending | pending | pending |
