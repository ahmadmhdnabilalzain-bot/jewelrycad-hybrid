# Launch gate: current numbers

**Verdict: FAIL (partial in-session run dry3: 1 shard bundle(s), 3 designs reported).** `tools/launch_gate_local.py` in Claude sessions (4 cores, 15.7 GB; address-space cap 13.0 GB, kill at 14.0 GB), engine `0a25e73`, `6b57704`, `893708e`, 2026-10-27T20:55:10Z. Construction: mesh path. Judge: recorded. Cached meshes only: 0 Tripo calls, 0 credits. Total design time 6.4 h, peak memory 13.3 GB.

| Part | Designs | Pass | Escalated | Not runnable | Failures | Verdict |
|---|---|---|---|---|---|---|
| A: stratified hard benchmark | 3 | **0** | 1 | 0 | **3** | FAIL |
| B: fresh never-seen set (0/15 assembled) | 0 | **0** | 0 | 0 | **0** | FAIL |

**Passed (delivered, every check green):** none. Crashed: CB18, rg154.

## What blocks it, largest first

| # | Blocker | Designs | What it means |
|---|---|---|---|
| 1 | **`crashed`** | 2: CB18, rg154 | the run was killed before it finished (memory or time); killed in-session: wall time > 18000 s |
| 2 | **`castability`** | 1: CB04 | castability FAIL (flow) |
| 3 | **`ring_id`** | 1: CB04 | ID 17.058 mm is -0.262 mm off the ordered 17.320 (±0.05) |
| 4 | **`stone_seats`** | 1: CB04 | accent seats: median skin 1.73 outside 0.55-0.95; plate ≥ 0.4 under only 0% of the seats; median skin nan outside 0.55-0.95; pitch p50 nan outside stone + (0.05 |
| 5 | **`watertight`** | 1: CB04 | the delivered STL is not watertight |

## Per design

| Design | Part | Piece | Outcome | First failing | Final failing | Escalation run | Attempts | Wall s | Peak GB |
|---|---|---|---|---|---|---|---|---|---|
| CB04 | A | ring | escalated | castability, ring_id, stone_seats, watertight | castability, ring_id, stone_seats, watertight | — | 1 | 4683.9 | 9.77 |
| CB18 | A | other | crashed | — | the run was killed before it finished (memory or time) | — | — | 400.4 | 13.28 |
| rg154 | A | ring | crashed | — | killed in-session: wall time > 18000 s | — | — | 18000.4 | 8.63 |
