# integration-3 (session 12: tools and docs audit, integrator of the first tip, then of checks and tools)

## Branch and hashes
- Branch `claude/audit-12-tools-docs`.
- **Take `fb01e295`** (safe to merge as far as tested below). Do NOT merge the branch tip: its history holds `5af53f95`.
  Its files are exactly those of `fb01e295`, plus this page.
- WIP: none.
- `fb01e295` = the published second tip `f58dbb43`, then one merge each:
  - `af7dcb53` 11 `0daccb3f`, `31e155b1` D `991eebae`, `ec47f248` 26 `68be5ed` (each a smaller stopping point)
  - `a6e0feb7` 08 `4c240554`, `c24c99ad` 27 `3c6578f4`, `fb01e295` 04 `9cba76cd`

## Left out, in the order I would take them
1. 08 `5af53f95`: `engine/cad/test_quality.py` fails on it alone ("stone 0 and 2 (round 1 pave): held at 2 places,
   3 are needed"). It carries work `4c240554` does not (`bead_choice`, pave and head changes).
2. 24: waits for its new hash on `f58dbb43` with the floor-reflection mend (not `19c4a518`, not `4d4d89ca`).
3. 03 from `68279200` on: the setting record is lost at the `solids.npz` reload.
4. Gaps A `b540fd69` / `95763498`: sharp signet tables, red under the 5-degree turn.
5. 10, 05, 06, B, the rest of gaps A/B, C, sculptors: not offered to this integration.

Check: `4c240554`'s history holds `63a1f61`, `18205cb`, `fbcf3a1` (kept out of the first tip) and three commits
titled "WIP red, not for merge". Taken on the lead's word and on the tests below.

### Conflicts resolved
- `engine/bench/checklist.py`, 11: kept both `facets.unfinished()` and `nicks.find`.
- `agent/pieces/scrollband/build.py`, D: `solids.only_body(man - finger_face(), ...)`.
- `tools/round_trip.py`, D: `drawable(mesh)` from D, `preprocess.open_photo` from ours.
- `engine/jeweller/__main__.py`, 27 and 04: kept the newer list of wishes; `chain_bought_mm` moved into `order_of`.
- `engine/bench/checklist.py`, 04: both new `Order` fields; `count_failures` added to the stone checks.

## Tests
On `fb01e295`, green: tools/test_ci_shards, test_findings_fixed, test_knowledge_agrees; engine/cad/test_quality,
engine/test_gate_reading, test_thin_wall, test_hair_wire, test_bench_finished, test_jeweller_handover,
test_jeweller_play, test_render_schedule, test_render, test_job_gate; bench/test_hollow, test_sign_off_written.

Red, and identically red on `f58dbb43`: engine/cad/test_bracelet_line ("faceting not proven: 23 creases", piece
'line'). Not mended here.

Then run to the end on a clean `fb01e295`, all green: engine/test_handed_over (1786 s), test_job (1660 s),
test_bench, bench/test_nicks, test_flow_steady (1906 s).

Not run on `fb01e295`: cad/test_nonring (about 64 min), the other test_nonring files, web tests, the whole suite.

Earlier, on `31e155b1` (11 + D), green: bench/test_nicks, test_writing, test_bench, test_bench_finished,
test_bench_brief, test_jeweller_handover, scrollband/test_parts, round_trip and round_trip_local (1729 s / 393 s),
findings_fixed, knowledge_agrees, knowledge_all, ci_shards.

## Done
- Audit of slice 12 (`analysis/audit_2026-12-23/findings/12_tools_docs.yaml`, TD-01..16) and its fixes.
- First tip built (groups 6, 7, 8, parts library, guards, pave layout); published by the lead.
- Final-suite plan: `analysis/ci/final_run.py` (15 shards, long and memory-heavy files alone), `measured_seconds.json`.
- `tools/test_launch_gate_c.py` ends now (208 s): it judges sheets, order and report only, so it draws small.

## Wrong or weak
- `fb01e295` has NOT had a whole-suite run.
- `final_run.py`: about 73 files have no measured time (estimated 2.8 x CI time), so a shared shard can run long.
- `tools/test_round_trip.py` took 1729 s on the merge of D, against 591 s on `23814dd1`; it ran beside other tests. Not looked into.
- Two timing tables disagree (`analysis/ci/timings.json` is stale for grown files).

## Pending, in order
1. Run the whole suite on the final hash: `uv run python analysis/ci/final_run.py check`, then `run N` per machine, then `sum`. Done when `sum` prints GREEN.
2. One timing table: rebuild `analysis/ci/timings.json` from measured times, delete `measured_seconds.json`, have `final_run.seconds` and `tools/ci_shards.py` read the one file, reset the shard count until `tools/test_ci_shards.py` passes.
3. `engine/test_jeweller*.py`, `test_an_unusable_answer_of_a_reader_is_asked_again_and_never_ends_the_job`: 978 s; build a smaller piece, keep every assertion.
4. New test under `tools/`: no module name is used twice across `engine/`, `engine/bench`, `engine/cad` or shadows the standard library (a known list aside), and documented commands for `cad` and `bench` use `python -P`.
5. `engine/bench/test_sign_off_complete.py`: split in two or more files (15 to 25 min as one).
6. TD-08 (CI would fail as it is) and TD-09 (HANDOVER.md and RULES.md name an old branch): re-check against the final tip.

## Decisions and numbers
- CI shard budget used: 900 s by `timings.json`; final run: no shared shard over 75 measured minutes, per-file limit max(3 h, 3 x measured).
- `engine/test_fine_detail.py` and `test_texture_geometry.py` need over 15 GB together: run alone.
- The stone gate samples at 0.01 mm (08): at 0.02 a bead's shallow bite was hit or missed by chance.

## Traps
- Never put `engine/cad` on `sys.path`: `cad/coverage.py` hides the `coverage` package numba imports. Run single cad test functions with `runpy` under `python -P`.
- A test that never ends hides stale assertions behind it (`test_launch_gate_c` still probed the one-hour limit).
- A sampling or tolerance change in `cad/quality.py` reaches `verify`, `final_check`, `job` and about twenty tests.

## Lost with this machine
- Nothing needed. Scratch runners only repeated `tools/ci_shards.command` over a list of files, three at a time.
