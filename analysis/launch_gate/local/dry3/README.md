# Launch gate in-session dry run (27 Oct, #361)

`tools/launch_gate_local.py` on 3 part-A pieces, one Claude session (4 cores, 15 GB), cached meshes, recorded judge,
0 Tripo credits. Bundles: `subset-rg154-CB18.json`, `subset-CB04-one-attempt.json`, `subset-CB18-nocap.json`; the
merged report (`merge --allow-mixed --only rg154,CB18,CB04`: the pieces ran on three commits of #361) is `RESULTS.md`.

| Piece | Engine | What ran | Wall | Peak RSS | Outcome |
|---|---|---|---|---|---|
| rg154 (ring, cylindrical pavé) | `893708e` | attempt 0: geometry 1,025 s (canonicalise 331, shank 471, seats 23 s); then 16 Cycles renders (2 options × 8 views, `final` 4000 px) 16,705 s, 907–1,391 s per view | 18,000 s (killed at the old `max_seconds` + 30 min limit, after the renders) | 8.63 GB | no verdict (crashed by the limit; now `--kill-after`, default `max_seconds` + 3 h) |
| CB04 (ring, 1.96 M-face sculpted, pavé) | `6b57704` | attempt 0 only (`--max-seconds 60`): repair 43, canonicalise 158, shank 384, seat_detect 75, **seats 2,737**, lighten 247, castfix 906 s; **render skipped** (castability failed first: `retry._verify_then_render`) | 4,684 s | 9.77 GB | escalated: castability, ring_id, stone_seats, watertight |
| CB18 (non-ring, 4.2 M faces after texture) | `893708e` / `0a25e73` | crashes in `lighten` → `castability.analyse` → `manifold3d.Manifold` | 389–400 s | 12.0 GB (13 GB cap: SIGSEGV); ≥ 13.3 GB uncapped (kernel OOM kill) | crashed, issue #376 |

`step_seats` on CB04 before #361 (main `911cecb`): still running after 86 min, in the first field's shell patch.
With #361's compiled surface fit: 3,885 s on a loaded box, 2,737 s idle.

**Per piece, in-session (plan on this):** a piece that passes ≈ geometry (17 min – 1.5 h per attempt) + 16 renders
× ~17 min ≈ 4.6 h, so 5–5.5 h; a failing attempt costs its geometry only. 49 pieces ≈ 250–260 session-hours:
about 50 h of wall time on 5 sessions, about 25 h on 10 (`plan --shards 10`).
