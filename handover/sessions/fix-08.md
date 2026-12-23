# fix-08 (audit slice 08: seats, settings, pave, inlays, lattices; ids SP-..)

## Branch and hashes
Branch `claude/audit-08-seats-pave`, draft PR #554 into `claude/eloquent-mccarthy-i5h0l3`.
- **Last finished, safe to merge: `4c240554`.** SP-09 pave holding (`1f10145f`), row check on the finished mesh, gate
  sampling 0.01 mm, the job path judges the written STL before export succeeds (engine/job.py `written_gate`).
- **After it, NOT to merge until the two reds below are mended** (all pushed, head `53c59320` + this file):
  merge of 05's `2dca5910`; `afc5bc1f` three holding places (`cad/quality.hold_places`, `holding_points`, needs 05's
  final hash); `5af53f95`, `2a191c3a`, `53c59320` sign_off reads the written file (bench/checklist.py).
- No uncommitted or WIP work. No security finding.

## Tests
Plain scripts: `PYTHONPATH=engine uv run python engine/test_x.py`; cad and bench: `cd engine/cad` (or bench),
`PYTHONPATH=.. uv run python -P test_x.py`.
- On `afc5bc1f`, green: bench/test_pave, test_pave_groups, test_surface_pave, test_pave_dome, test_seats,
  test_single_seats, test_job, test_job_gate, test_petals, test_parts, test_inlays_claws, test_hold_places,
  test_gate_reading. **Red: cad/test_quality, test_pave_held.**
- On `2a191c3a`, green: bench sign-off files (brooch_signoff, check_cache, claws, dress_kinds, flat_camera,
  quick_check, sign_off_complete, sign_off_written, stone_gap, swivel, pave), cad/test_dress, test_bench,
  test_bench_side_by_side, test_bench_signet, test_bench_versions. Red: cad/test_bracelet_chain (my guard on links,
  removed in `53c59320`), cad/test_locket.
- On `53c59320`: bench/test_sign_off_reads_file and cad/test_bracelet_chain green. The list above was not rerun.
- Not run: bench/test_looks (no Blender). Not rerun on the head: test_seat_detect (last green on `4c240554`).

## Done
- SP-01..SP-11 per analysis/audit_2026-12-23/findings/08_seats_pave.yaml.
- Refused: a stone on two beads, beads on one side, no bead at a stone (bench/fault_bank.py).
- Rebuild work list (refused stones and bare arc per piece) in the findings file.

## Wrong or weak
- cad/test_quality: the sample `heads.pave_field(3.0, 4.0, 1.0)` hangs end stones 0 and 2 on two beads. The rule is
  right to refuse; the field needs a third bead. 05's file, 05 told.
- test_pave_held, flat 0.8: stone 6 "sunk: 9 % of the stone inside metal". Comes with 05's `2dca5910` (fails without
  my commit). 05 told.
- test_locket: `KeyError: '3dm'` in engine/handed_over.py `render`; also at merge-base `def73500`. Not looked into.
- Our finished pave pieces are refused in part (H5, rg173). Designers' files were not measured under the new rule.
- Link clearances are still judged on the built bodies (only the casting count is read on the file); the holes
  check (bench/break_through) also reads the built piece.
- The "05's chooser holds all 54 refused-piece stones" result is optimistic: it saw no standing claws or walls.
- `hold_places` joins holding samples nearer than 0.05 mm into one place: that distance is an assumption.

## Pending, in order
1. engine/cad/heads.py `pave_field` (05): third bead at end stones. Done: cad/test_quality green, unchanged.
2. engine/bench/pave.py `_assigned`/`_hold_all` (05): find why stone 6 of flat 0.8 is buried. Done: test_pave_held
   green. Also `_assigned` raises UnboundLocalError on `stuck` when the first round exceeds MOST_PLACES.
3. engine/bench/pave.py `_bead_options` (05): no place inside standing claw or wall metal; a wall holds its arc.
   Case: rg173's pave stones 2-6 beside its collet. Done: a test with a wall beside a stone.
4. Rebuild H5 and rg173 pave. Done: sign_off refuses no stone.
5. engine/handed_over.py: the `3dm` KeyError. Done: cad/test_locket green.
6. Not begun: seats for cuts that have none (tapered baguette, half moon, true kite; kite has grade L data only);
   where two pave layouts hold all stones, take the one reaching further (a wish, not required).

## Decisions and numbers
- Bare arc limit 150 deg (aim 145), 05's `bare_arc_deg`, edge to edge of metal (lead's ruling).
- Three holding places for a bead-set stone, two only with a wall or channel (lead's ruling).
- Gate credits a bead between 0.060 and 0.063 mm over the girdle; bead placement constants unchanged.
- `checklist.SAME_METAL_MM3 = 0.01`: assumption (under half a 0.35 mm bead); used for claws-as-set only.

## Traps
- At 0.02 mm gate sampling a shallow bead was counted or missed by chance: check at 0.01 before changing a layout.
- A larger bead margin (0.083) left 3 to 6 stones out per field: rejected, do not retry.
- test_job's fake castability needs `bench.pave` imported before it is faked.
- `origin/main` does not exist here; the base is the PR's base branch.
- test_job, test_seat_detect and sign_off_complete take 15 to 45 minutes; run them in worktrees in parallel.

## Lost with this machine
Only throwaway probe scripts and built pieces. To remake the counts: build the piece with its
agent/pieces/<id>/build.py, run `cad.quality.stone_checks` on the metal and stones; for the chooser, call
`bench.pave._bead_options` and `_assigned` per cluster of stones within 2.5 mm.

Unpushed-work check, after the WRAPPED message: no uncommitted files, stashes or unpushed commits. The machine had been re-cloned, so the scratchpad and the local branch `wip/hold-places` (superseded by `afc5bc1f`) are gone. 05 reports `976857fe` mends the three reds (not verified here).
