# The older automatic pipeline: what stays, what goes when the agent takes over

The app still starts the older pipeline (`engine/contract.py`, mode `run`), so nothing here is removed or changed yet.
`calls.md` (one row a module) and `uncalled.md` (functions nothing reaches) are written by `tools/call_table.py`; this
page is by hand, from those two on 2026-12-23.

## Stays

- **Everything the agent uses**: `engine/jeweller`, `engine/bench`, `engine/joints`, `engine/cad` as its library, and the
  engine modules they import (the "agent" column of `calls.md`).
- **Of the app's way, what the agent's way needs too**: `contract.py`, `handed_over.py`, `saved_work.py`,
  `field_report.py`, `photo_gate.py`, `changes.read`, `variations.run_job`, `understand.py`, and for the analyze stage
  `job.step_recommend` / `policy_input` / `target_id_mm`, with `tripo_cache` and `tripo_settings` (finding JB-11).
  `deadline.py` and `retry.Budget` stay.

## Goes, after the switch and not before

One change with its tests (JB-11): `retry.guarded_job` and its ladder, `escalate.py` and what only it calls, `job.run_job`'s
mesh and CAD build steps, `verify` as the delivery gate, `changes.settle`. Before it: move the three `job.py` helpers of
the analyze stage into `recommend.py`, and point `regression.py` at the agent (it calls `guarded_job`). The modules that
only the app's column reaches are the candidates; check each against the list above.

## Not on the way to a customer already

| what | state |
|---|---|
| `petals.py` | no caller but its test (SP-10): removed on session 08's branch |
| `synth.py` | makes test pictures: keep with its tests |
| `pipeline.build_ring` | only `tools/symmetry_calibration.py` and `tools/phase1_exit.py` |
| `retry.callback_body`, `variations.to_image_to_3d` / `choose` / `variation_spec` | tests only |
| `cad/shanks.build` and its styles | tests and `tools/shank_bar.py` only; `cad.plan` uses its path helpers |
| `cad/ornaments` `engrave`, `milgrain`, `textured_mesh`, `lattice_panel` | the agent's library only, `cad.plan` does not place them |
| `cad/shank_loop`, `shank_wire`, `shank_star`, `shank_types_bands` | built for one or two training photos (FF-09): no claim beyond them |

## The 69 files with unreached code, in three (TD-16 ends here: nothing is deleted now)

The number after a file is its unreached lines. Dead files cost the agent nothing: they are on none of its pages.

**Kept** (38 files, 6122 lines): run by hand, by tests or by the proof. `engine/synth.py` 1376, `tools/scoreboard.py` 444, `tools/photo_bank.py` 404, `tools/bench_complex.py` 398, `engine/cad/shanks.py` 387, `tools/proof_score.py` 299, `tools/head_to_head.py` 268, `tools/evaluate_inlays_hidden.py` 246, `tools/call_table.py` 239, `engine/bracelet.py` 170, `tools/proof_score_check.py` 164, `tools/score_multiview.py` 163, `tools/measure_stl.py` 156, `tools/complex_multiview.py` 140, `tools/inlays_hidden.py` 139, `tools/freeform_bench.py` 136, `tools/photo_bank_sources.py` 135, `tools/phase1_exit.py` 134, `tools/contract_loopback.py` 124, `engine/cad/relief.py` 99, `tools/design_grammar_learn.py` 99, `tools/ci_shards.py` 58, `engine/lettering.py` 58, `tools/proof_score_piece.py` 58, `tools/score_phase0.py` 51, `tools/holdout.py` 31, `engine/handed_over.py` 26, `engine/pendant.py` 22, `tools/proof_score_build.py` 21, `engine/render_judge.py` 17, `engine/surface_pave.py` 14, `engine/tripo_cache.py` 14, `engine/cad/types.py` 10, `tools/launch_gate_c.py` 8, `engine/cad/freeform.py` 5, `engine/stone_count.py` 4, `engine/cad/earring_item.py` 3, `engine/surface_fit.py` 2

**Goes when the agent takes over** (7 files, 365 lines): the old pipeline's own. `engine/pipeline.py` 189, `engine/variations.py` 54, `engine/retry.py` 47, `engine/render_schedule.py` 29, `engine/verify.py` 22, `engine/ab_judge.py` 19, `engine/seat_detect.py` 5

**No use left** (24 files, 3673 unreached lines): one-time bars, calibrations and sheets whose result is written down.
No test imports them (but `petals.py`, whose own test goes with it). Notes are under `analysis/`.

| file | unreached | lines | last change | last record |
|---|---|---|---|---|
| `tools/track_f_bar.py` | 572 | 709 | 2026-12-22 | audit findings/12 only |
| `tools/multipart_bench.py` | 555 | 661 | 2026-12-22 | MULTIPART.md |
| `engine/petals.py` | 390 | 549 | 2026-10-26 | LATTICE_CASTABLE.md (removed on session 08's branch, not merged here) |
| `tools/track_b_bar.py` | 371 | 494 | 2026-12-22 | cad_heads/TRACK_B_BAR.md |
| `tools/track_j_bar.py` | 272 | 352 | 2026-12-22 | track_j/README.md |
| `tools/proof_sheets.py` | 194 | 252 | 2026-12-22 | none found |
| `tools/ornaments_bar.py` | 178 | 270 | 2026-12-22 | ORNAMENTS.md |
| `tools/symmetry_calibration.py` | 172 | 243 | 2026-10-20 | SYMMETRY.md |
| `tools/seat_width_calibration.py` | 142 | 203 | 2026-10-25 | SEAT_WIDTH.md |
| `tools/intent_sheet.py` | 106 | 141 | 2026-10-22 | none found |
| `tools/texture_bench.py` | 106 | 145 | 2026-10-22 | TEXTURE_RESULTS.md |
| `tools/cad_samples.py` | 70 | 104 | 2026-10-27 | w1_memory/README.md |
| `tools/cad_compare.py` | 63 | 93 | 2026-10-28 | JUDGE_INDEPENDENT.md |
| `tools/shank_bar.py` | 62 | 120 | 2026-12-22 | none found |
| `tools/ornaments_catalogue.py` | 59 | 127 | 2026-10-22 | ORNAMENTS.md |
| `tools/track_j_proofs.py` | 59 | 101 | 2026-12-22 | track_j/README.md |
| `tools/proof_sheet.py` | 52 | 77 | 2026-10-27 | none found |
| `tools/units_audit.py` | 48 | 72 | 2026-10-20 | UNITS.md |
| `tools/design_intent_run.py` | 46 | 82 | 2026-10-27 | designer_vs_ours/README.md |
| `tools/cluster_pack_proof.py` | 45 | 70 | 2026-10-27 | none found |
| `tools/design_intent_report.py` | 39 | 58 | 2026-10-22 | none found |
| `tools/quality_gate_samples.py` | 36 | 61 | 2026-10-27 | CONTENT_GATE.md |
| `tools/repair_phase0.py` | 27 | 78 | 2026-10-20 | REPAIR_RESULTS.md |
| `tools/before_after.py` | 9 | 40 | 2026-10-27 | FINISH_RESULTS.md |

## What the tests of the "goes" group cost

24 test files named for a module that goes: **1,859 s of the suite's 15,863 s (12 %)**, from `analysis/ci/timings.json`
(4 cores). `test_job.py` (667 s) is not counted: `job.py` stays in part.

| seconds | test file |
|---|---|
| 383 | `engine/test_fine_detail.py` |
| 278 | `engine/test_pipeline.py` |
| 274 | `engine/test_seat_detect.py` |
| 260 | `engine/test_castfix.py` |
| 192 | `engine/test_escalate.py` |
| 107 | `engine/test_bar_ring.py` |
| 84 | `engine/cad/test_freeform_piece.py` |
| 51 | `engine/test_hidden_sides.py` |
| 39 | `engine/test_fit_section.py` |
| 30 | `engine/test_baked_stones.py` (`test_seat_stones.py` also 30) |
