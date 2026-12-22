# Brief 13: One command from photo to verdict

**Build** `tools/proof_run.py`: `run --set <file> --shard i/n --out <dir>`, `merge <dirs>`, `report`.
1. It calls the same customer path as the app (`engine/retry.py`, `engine/job.py`), not a private copy. Look at
   `tools/launch_gate_local.py`, `tools/launch_gate.py`, `tools/scoreboard.py` first and reuse them.
2. Offline by default: recorded readings and cached sketches; a paid step needs an explicit flag and a budget. Never enable it.
3. Each design in its own process with a one-hour limit and a memory limit; a crash or a time-out is a result, not a gap.
   A design without a result counts as a failure. An unknown outcome counts as a failure. Nothing is overwritten.
4. The report: one table per kind of piece, first failing step, the cause in one line, seconds per step, peak memory; and the
   failures grouped by cause with the number of designs each cause blocks, so that work is chosen by that number.
5. Designs of each shard are fixed by the hash of the id, so that several machines share a set.
6. Resume after an interruption without repeating finished designs of the same engine version (`tools/gate_rules.py`).

Then run it on all 49 benchmark designs plus the recorded readings (offline, no paid call) and commit the small result table
(no meshes, no renders).

**Ends when** the command works end to end, its failure rules are tested, and the first real table is in the pull request.

**Handed over from the packages (2026-12-22):** the launch gate kills a design at 65 minutes (`KILL_SECONDS`), while the job
may draw pictures until 75: judge the hour by `verified_after_s`, or run with `final_render=False`.
