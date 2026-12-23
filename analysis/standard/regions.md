# Our openwork areas against the designers' own file of the same design

Each area is seen flat from the front: openings are enclosed holes of 0.05 mm2 or more, beads are
`finish_metrics.caps`, per cm2 of the area's convex footprint. Script: `measure_regions.py`. Builds: this branch,
2026-12-23. met pieces left out; rg154 left out (the designer's file of it is weak).

| area | openings | median opening mm2 | open share | beads | bead size spread (cv) |
|---|---|---|---|---|---|
| rg193 head, ours / designer | 16 / 17 | **0.34 / 0.93** | 0.16 / 0.19 | 20 / 18 | **0.18 / 0.03** |
| rg230 spray, ours / designer | 6 / 7 | **0.76 / 2.18** | 0.19 / 0.19 | 12 / 10 | 0.17 / 0.37 |
| neck10010 star, ours / designer | 25 / 18 | 0.99 / 0.54 | 0.34 / 0.25 | 19 / 8 | 0.24 / 0.05 |

Furthest first: **rg193 head** (same counts, but the lattice is irregular where the designer's is a repeated cell, and
the beads vary in size), then **rg230 spray** (same openness, broken into small gaps), then neck10010 (not short of
anything counted; ours is 39.1 mm long, the designer's 27.5).

What the photo shows that the build lacks:

- rg230: ball ends on the curl tips; ours end in plain rounded wire, and two strands on the left stop short of joining.
- neck10010: nothing of the star's layout; only the small beads at its joints read more distinctly in the photo.

The whole-piece "openings per cm2" in `our_pieces.md` ranked rg230 worst only because its plain band was counted: in
its own area it has about the designer's (11.3 against 11.8 per cm2).
