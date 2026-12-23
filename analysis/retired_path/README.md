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
| `petals.py` | no caller but its test (SP-10): one piece's constants |
| `synth.py` | makes test pictures: keep with its tests |
| `pipeline.build_ring` | only `tools/symmetry_calibration.py` and `tools/phase1_exit.py` |
| `retry.callback_body`, `variations.to_image_to_3d` / `choose` / `variation_spec` | tests only |
| `cad/shanks.build` and its styles | tests and `tools/shank_bar.py` only; `cad.plan` uses its path helpers |
| `cad/ornaments` `engrave`, `milgrain`, `textured_mesh`, `lattice_panel` | the agent's library only, `cad.plan` does not place them |
| `cad/shank_loop`, `shank_wire`, `shank_star`, `shank_types_bands` | built for one or two training photos (FF-09): no claim beyond them |
| `tools/` scripts with no workflow (the "nobody" rows) | TD-16: delete after the founder's yes. Keep `ci_shards`, `call_table`, `proof_score*`, `bench_exam`, `photo_bank*`, `sign_record`, `measure_stl`, `lessons` and their tests |
