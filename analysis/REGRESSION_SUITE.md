# Regression suite: every hard job becomes a test (ledger #49)

**What goes in.** `engine/retry.py` saves a customer job into the suite when it needed a retry, or when it
ended `needs_attention`. The code is `engine/regression.py record`, called by `guarded_job`.

**What an item holds:**
- the photo and its SHA-256
- the order: size, karat, weight version, stone type, spec key
- the cached Tripo mesh(es), so a re-run never calls Tripo
- the guarded `job_report.json`: every attempt, every check, every reason
- the failing checks at the first and the last attempt, and the strategies tried
- the recorded vision judgment, when the job was judged from recordings

The same photo with the same order overwrites its item and keeps the meshes it already has.

**Where it lives:**
- release **`regression-suite`**: one `<id>.zip` per item, `suite.json` (the index), and `results.json` +
  `RESULTS.md` from the latest re-run
- this file, for the process and the current table

**How it re-runs.** `.github/workflows/regression.yml` runs on GitHub Actions on every engine change on main
(`engine/**`, `tools/**`, dependencies), and on demand. The cost is zero: each item runs through the whole
guarded job on its cached mesh, with `max_tripo_calls = 0`. The outcome of each item:

| outcome | meaning | action |
|---|---|---|
| `ok` | delivered before, delivered now | none |
| `fixed` | needed attention before, delivered now | none (the engine learned it) |
| `still_failing` | needs attention, before and now | a `follow-up` + `regression` issue (one per item, never duplicated) |
| `regressed` | delivered before, fails now | a `follow-up` issue, and the workflow fails |

The vision judge during development replays the recorded judgment, which is the founder's rule #35. At
launch, `--vision anthropic` re-judges the new renders.

**Run it locally:**
```
uv run python engine/regression.py unpack --release-dir <downloaded zips> --suite regression/items
uv run python engine/regression.py run --suite regression/items --out regression/results
uv run python engine/regression.py table --index <suite.json>
```

## Current items

These four items come from the self-verification demo (`analysis/SELF_VERIFICATION.md` §5): the Phase 0b cached
meshes of H1, H2, H3 and H6, run on GitHub Actions by `regression.yml` (stage `demo`) with 0 Tripo calls. The live
index is `suite.json` on the release; regenerate this table with `engine/regression.py table`.

| item | design | order | first failing | strategies | final | meshes |
|---|---|---|---|---|---|---|
| `1ce3a261d206-35eabf` | H6 | 18k recommended cz | castability, weight, render_quality | rebuild_region (unavailable), switch_holder | needs_attention | 1 |
| `757fe83fa565-35eabf` | H2 | 18k recommended cz | weight, stone_seats, watertight, render_quality | rebuild_region (unavailable), switch_holder | needs_attention | 1 |
| `93c04d8280a5-35eabf` | H1 | 18k recommended cz | weight, watertight, render_quality | — | needs_attention | 1 |
| `b629cb1d3244-35eabf` | H3 | 18k recommended cz | castability, weight, render_quality | rebuild_region (unavailable), switch_holder | needs_attention | 1 |

**H1 in this cloud session** gave the same item id. It was first `needs_attention` on weight and render_quality,
with the STL watertight. A re-run of the item gave weight, watertight and render_quality: same mesh, different
result (`SELF_VERIFICATION.md` §5, finding 3).

**When the suite re-runs, all four are expected to stay `still_failing`** until two PRs land: #41 calibrates the
weight model, and Phase 3b supplies real renders. Each then gets one `follow-up` issue.
