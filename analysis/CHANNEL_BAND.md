# Channel eternity bands: rebuilt on the main path (#254)

`engine/channel_band.py` (#250, #244) rebuilds a centre-less channel eternity as clean CAD at the exact ID.
Since #254 it runs on the **first attempt**:
- `escalate.main_path_regions(spec)` names the region whenever `channel_band.plan` recognises the reading;
- `job.ring_geometry` adds it to every attempt;
- the escalation ladder skips `region_channel_band`, since it would only repeat attempt 1.

This follows ledger #52: standard parts are rebuilt, not escalated to.

`verify.judgment_key` (ported from #237) replays the recorded judgment of the rebuilt form, `N1+channel_band` or
`N3+channel_band`, on any attempt that rebuilt it.

## Gate runs

Command: `tools/launch_gate.py run --id N1|N3`. Inputs: the cached `gate-meshes`, 0 Tripo credits, US 7, 18k, cz.
Run on 2026-10-21 with engine `4cbc860` (branch `claude/builder-c-channel-main-path`).

| | N1 (full eternity, carré) | N3 (half eternity, baguettes, milgrain) |
|---|---|---|
| attempt 1 strategy | initial (no escalation) | initial (no escalation) |
| design_match | **MATCH 4.00** (`N1+channel_band`) | **MATCH 3.75** (`N3+channel_band`) |
| stones read → placed | 34 → 35 × 1.63 mm (the band closes at the fitted stone) | 11 → 11 × 2.33 × 1.59 mm over 153° |
| band | 2.62 × 1.76 mm | 2.58 × 1.78 mm, 132 milgrain grains |
| castability | WARN (shank 0.993 against 1.0 nominal; proven floor 0.929) | WARN (flow: 26 abrupt steps) |
| ring_id | 17.319 mm (error −0.001) | 17.319 mm (error −0.001) |
| weight 18k | 2.99 g (band 1.25–10.05) | 3.75 g (band 1.25–10.05) |
| stone_seats / watertight | pass / pass (1 body, 192.8 mm³) | pass / pass (1 body, 241.9 mm³) |
| render_quality | fail **locally only** | fail **locally only** |
| total time, 2 attempts | 507 s | 450 s |

`render_quality` fails here because the box has no Blender: the job falls back to preview renders (object_luma
0.42, fill 0.09). The second attempt was `rerender`. The Ubicloud gate runner renders with Cycles. Every other check
passes on attempt 1. Before #254, attempt 1 delivered Tripo's metal blocks: 0 seat pits for N1, and an open C for N3.

## No regression

Of every recorded reading (bench, gate and understanding sets), `main_path_regions` selects only N1, N3 and V18.
V18 is an understanding-calibration channel eternity, not a gate design. No other gate design changes path.
`test_retry`, `test_verify`, `test_channel_band` and all `tools/test_*.py` pass.
