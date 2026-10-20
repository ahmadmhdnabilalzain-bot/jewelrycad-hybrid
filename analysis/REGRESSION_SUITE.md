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

**How it re-runs.** `.github/workflows/regression.yml` runs on Ubicloud on every engine change on main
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

The first item comes from the self-verification demo (`analysis/SELF_VERIFICATION.md` §5): H1 on its Phase 0b
cached mesh. The `regression.yml` demo stage adds H2, H3 and H6 on its first Ubicloud run.

| item | design | order | first failing | strategies | final | meshes |
|---|---|---|---|---|---|---|
| `93c04d8280a5-35eabf` | H1 | 18k recommended cz | weight, render_quality | — (none affordable or available) | needs_attention | 1 |

**First re-run** (this cloud session, cached mesh, 0 Tripo calls): `still_failing` on weight, watertight and
render_quality, after `switch_holder` was tried. `rebuild_region` and `rerender` were logged unavailable. The
re-run also showed that the engine is not deterministic on the same mesh (`analysis/SELF_VERIFICATION.md` §5,
finding 3).
