# Seat fill before/after (#194, PR #199)

What it compares: main's `seat_stones.detect_seats` against this branch's, which adds `_no_overlap` and the
gap rule that only looks beside the pit. The same render code is used on both sides
(`render.render_job`, preset `preview`, with_stones, hero + top) and a stone goes into every detected seat, as
`analysis/render/gold_gate.py` does for designer STLs. The designer files come from release `training-data-v1`.
Everything ran in-session at 0 credits.

| design | seats before → after | claw stones before → after | what changes |
|---|---|---|---|
| mermaid | 101 → 107 | 7 (2.43–3.29 mm) → 1 (2.43 mm) | false 2.4–3.3 mm claw stones over the 1 mm scale cells drop out; the cells get their own seats |
| panther_bracelet | 122 → 160 | 25 (1.31–3.76 mm) → 22 (1.14–1.78 mm) | the 3–3.8 mm false link/loop stones go and the heads are fully paved; one loop stone is still left at the right end |
| rg154 | 10 → 10 | 1 (1.82 mm) → 1 (1.82 mm) | unchanged: the real claw-set centre is kept |

Sheets: `mermaid.jpg`, `panther_bracelet.jpg`, `rg154.jpg` (hero before/after, top before/after).
