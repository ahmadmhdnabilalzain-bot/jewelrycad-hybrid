# jewelrycad-render on Replicate

`engine/render.py` `render_job` (and `tools/proof_sheets.py`'s proof set) on a Replicate L40S, behind
`JEWELRYCAD_RENDER=replicate`. The local default is unchanged.

| file | role |
|---|---|
| `render/remote.py` | the client: bundle zip in, Replicate HTTP API, results back at `render_job`'s own paths |
| `cog.yaml`, `predict.py` | the Cog model (`BaseRunner.run`: one bundle in, `[timing.json, renders.zip]` out) |
| `render_bundle.py` | what the model runs, with no Cog dependency (tests and local runs use the same code) |
| `stage.py` | lays out the build context (engine/, render/, tools/proof_sheets.py, knowledge YAMLs) |
| `make_bundle.py` | a sample's proof bundle (`--tiny`: the same scene at the verify presets) |
| `verify.py` | the $0 proof of the exact image ([VERIFY.md](VERIFY.md)) |
| `bench.py` | account/model lookups, `push-check`, the ONE prediction, the cost estimate |
| `.github/workflows/replicate_render.yml` | `mode: verify` ($0, default) or `mode: paid` (verify, then push and one prediction) |

## How a private model is billed

From Replicate's billing documentation ([replicate.com/docs/topics/billing](https://replicate.com/docs/topics/billing))
and pricing page ([replicate.com/pricing](https://replicate.com/pricing)). Note: replicate.com is not reachable from
our cloud sessions, so these were read from search excerpts of those two pages on 2026-10-28. Re-read the pages
before relying on them.

- **Private models are billed for all the time their instances are online: setup (boot), idle (waiting for
  requests) and active (processing).** Public models are billed only for active time; their setup and idle time is
  free.
- When nothing is asking for the model, it **scales down to its minimum number of instances, 0 by default**. An
  instance goes idle for **"a few minutes"** before it shuts down. **The exact idle timeout is not published.**
- **Deployments** take a minimum and a maximum instance count. A minimum above 0 keeps instances warm, and that warm
  time is billed as idle.
- **L40S (`gpu-l40s`): $0.000975 per second ($3.51 per hour)**, the same rate for setup, idle and active time.
- Failed predictions are billed for the time they ran. (This one is from a third-party summary, not Replicate's
  pages; it matches how billing by instance time works.)

## What one benchmark costs

`bench.py estimate` (written into the verify report). It's based on run 6 (`40676165086`, H6 proof set: 6 preview views + the
4000 px final hero):

| part | seconds | USD at $0.000975/s |
|---|---|---|
| active (predict_time, measured) | 170.9 | 0.167 |
| setup, upper bound (total_time − predict_time, includes queueing) | 63.9 | 0.062 |
| idle after the run (not published; budgeted at 5 min) | 300 | 0.292 |
| **total, upper bound** | | **≈ 0.52** |

The billed amount is on the account's dashboard. Compare it with this estimate after a paid run.

## Proposed setup (not applied: billing settings are the founder's call)

1. **Use a deployment with `min_instances = 0` and `max_instances = 1`** for the production path: nothing stays warm
   between jobs, and at most one L40S is ever billed at a time. The paid benchmark can stay on the bare private model,
   because its scale-to-zero default is already 0.
2. **Measure the idle tail once.** After the next paid run, compare the dashboard's billed seconds with
   `predict_time + setup`. If the idle tail is large, batch the renders of a session into one prediction per
   bundle (`render_job_remote` already sends one `render_job` call = both options and every view as one prediction).
3. **An explicit shutdown after a run** is only possible for deployments: lowering `max_instances` (or
   deleting the deployment) through the deployments API. Whether a running idle instance stops at once is not
   documented. Test it on the dashboard before relying on it.
4. **Spend guard:** prepaid credit is a hard cap (work stops at zero balance). A small prepaid balance bounds what a
   bug can cost.

## Running it

- `$0` proof of the current head: dispatch `replicate_render.yml` with `mode=verify`. Read the report in the step
  summary or on the release `replicate-verify-<run_id>`.
- Paid (one prediction): `mode=paid`. Every verify step runs first. The push is the same build (from the warm
  cache), proven to have the verified image's layers and to be the model's newest version, before the one
  prediction is created on that version. Results go to the release `replicate-bench-<run_id>`.
- From the engine: `JEWELRYCAD_RENDER=replicate` and `REPLICATE_API_TOKEN` in the environment.
  `render.render_job` then renders on Replicate (`JEWELRYCAD_REPLICATE_MODEL` picks a model/version; the default is the
  token account's `jewelrycad-render` at its latest version).
