# The $0 verify: what it proves before anything is billed

`replicate_render.yml` with `mode=verify` (the default) builds the exact image that a paid run would push and proves it
on the runner's CPU. No billed Replicate endpoint is called: the only Replicate calls are `GET /v1/account`,
`GET /v1/models/<owner>/jewelrycad-render` and `docker login r8.im`. `mode=paid` runs every verify step first. It
pushes only when all of them pass, and only that same build (`bench.py push-check`).

## Steps

| step | what it runs | what it proves |
|---|---|---|
| Verify 1 | `engine/test_remote.py` | bundle and result zip round trips, the HTTP client against a fake Replicate (one create, no retry, timeout cancels), `push-check`, and a real CPU render where `render_bundle.run` equals `render_job` pixel for pixel |
| Verify 2 | the sample's bundle (job built on the runner, or a release bundle), then `verify.py tiny` | the job builds and the bundle is readable; the tiny twin is the same mesh, stones, views, options and final hero at `TINY` presets (256/384 px, 4 samples) |
| Verify 3 | account, read-only model lookup, `docker login r8.im` with the API token | the token works for the API and for the registry |
| Verify 4 | `cog build -t jewelrycad-render:verify` from `stage.py`'s context | Cog's build, including its static schema/type check of `predict.py`; records the image id and layers |
| Verify 5 | **that image** with `docker run` (coglet HTTP server, `JEWELRY_CYCLES_DEVICE=CPU`), one tiny prediction | the setup self-check passes (`import bpy` through the TBB pin, or setup fails), the prediction succeeds, its outputs come back |
| Verify 6 | the same tiny bundle through `render_bundle.run` outside Docker | the reference render of this checkout |
| Verify 7 | `verify.py report` | every expected view is present at its pixel size in both trees, `timing.json` is complete, and each view matches within **mean \|diff\| ≤ 2/255 and SSIM ≥ 0.98**; exit 1 otherwise |
| release | `replicate-verify-<run_id>` | report.json/.md, container log, cost estimate, side-by-side images (container \| local \| \|diff\|×8) |

## Every failure we paid or waited for, and the check that now catches it for $0

| run | failure | where it happened | caught now by |
|---|---|---|---|
| 1 (40668743510) | `proof_sheets.pending` crashed on a skipped step's string report | Bundle | **Verify 2** builds the real bundle before anything else (fixed in 82b55a9) |
| 2 (40669846746) | `cog login` refuses an API token | Build and push | **Verify 3** logs in to r8.im with `docker login` (the method that works, 321c593) |
| 3 (40670820136) | `cog build`: "unsupported type: CogPath" (import alias in the signature) | Build and push | **Verify 4** runs `cog build`, which does the same static check (fixed in ce6f178/7ef9664) |
| 4 (40671772062) | `scene.py` exit 1 in the container, with no stderr | the paid prediction (~$0.03) | **Verify 5** runs the image and renders, and a failure carries scene.py's stderr (3e1ad49) |
| 5 (40674233716) | `import bpy`: libopenvdb undefined TBB symbol (an older libtbb.so.12 on the image's LD_LIBRARY_PATH) | the paid prediction (~$0.05) | **Verify 5**: the image's own setup self-check imports bpy and fails setup if it can't; bpy's lib/ is pinned first (367ddda, 85b76ae) |
| — | the pushed image differs from the verified one, or another push lands in between | (never happened) | **Paid 1** `push-check`: same filesystem layers as the verified image, and the model's newest version is the pushed manifest digest; the prediction is pinned to that version |

Locally (2026-10-28) the same chain ran against Cog 0.23.1's own coglet server on the staged context: it passed with
all 7 views identical (0/255, SSIM 1.0). With an old `libtbb.so.12` forced in by `LD_PRELOAD`, setup failed with
"bpy does not import" before any prediction. With a view removed or corrupted, the report failed.

## What verify cannot catch, and what happens if it breaks

The runner has no GPU, so these paths run only on Replicate:

| GPU-only path | proven by | if it breaks on Replicate |
|---|---|---|
| Cycles device enumeration (OptiX on the L40S, else CUDA) | run 6 (`x1ds1z03m9rmt0d1g8sv9zr394`), and the setup self-check prints the OptiX/CUDA device lists | `setup_device` catches any error, falls back OptiX → CUDA → CPU, and records it in `timing.json` |
| the OptiX/CUDA render and the GPU OIDN denoiser | run 6 rendered the full H6 set in 170.9 s | `render_still` retries the view with the CPU denoiser, then on the CPU, and records the fallback; it never silently drops a view |
| driver/library loading only present on Replicate's hosts (e.g. the TBB clash) | run 6 | the setup self-check (`import bpy` in a subprocess) fails the **setup**, before any render; Replicate bills setup time for a private model, so this is not quite $0, but no prediction renders |

The GPU result is still the cost to watch: a CPU fallback in a paid run renders correctly, but slowly. `bench.py run`
prints `device`, `compute`, `gpu` and any `fallbacks` to the job log, so it is visible at once.
