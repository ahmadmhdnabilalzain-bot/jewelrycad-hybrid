# Whole-figure pavé on an AI figure ring (CB02 Serpenti, #136 / PR #234)

The photo's pavé covers the whole figure: 160 stones read, 60 visible, one pavé field on every scale. The
escalation's `surface_pave` region used to pave one 4 mm patch at the head top, so the delivered ring had
**0 measured seat pits**, and `judge.compare_pave_seats` vetoed the recorded vision MATCH (DIFFERENT: under 1/3
of the read count).

## Change (`engine/escalate.py`)
- `covers_piece(group)`: a `pave_field` of ≥ 40 stones with no field size covers the figure.
- `cover_regions(mesh, finger_id)`: the outward tiles of the canonical ring.
  - Faces are within 60° of radial and off the finger side.
  - The bottom 100° stays plain: the sizing arc, as in `lighten`'s sculpt step.
  - Tiles split at 35° creases (the grooves between scales), each at least 3 mm².
- Each tile is paved by `surface_pave` with `back='keep'` and stones ≥ D/2 + 0.6 from the tile edge.
- `cut_finger`: the finger cylinder is cut back out after the pavé.
- Castability reads the valid paved solid:
  - `job.step_castability` and `sculpt.flow_report` pass their manifold;
  - `castability.exact_solid` covers callers with bare triangles, e.g. the delivered STL read from disk.

## What each guard fixed (CB02 gate mesh, US 7, 18k, 0 credits)

| Step | Measured |
|---|---|
| Paved figure read by castability | "no closed solid": repair-lite's weld kept 0.012 of a valid 412.7 mm³ manifold |
| Pavé without `cut_finger` | bore 17.32 → **15.79 mm** (skins and beads inside the finger hole) |
| Pavé on the bottom of the shank | solid shank 0.39 mm (floor 0.79), shank web 0.12 mm |
| Open back, stones D/2 + 0.35 from the edge, 60° arc | 0.09–0.11 mm wire webs at the scale grooves and on the lower flanks |
| **This PR + #232 castfix, full `run_job`** | **castability WARN**: shank 1.38 mm, 14 hot feeders, no web under the fail floor; ID 17.317 (order 17.32) |

On the delivered STL from the full job:
- **Stones:** 67 placed.
- **Pavé seat check:** 78 pits measured against 160 read. This is PARTIAL, which does not cap the recorded vision MATCH (`analysis/bench_complex/judgments.json`), so `design_match` no longer fails on the seat floor.
- **Weight:** 8.44 g at 18k, 9.69 g at 22k.
- **Castability, read from the file:** WARN. It reads through `exact_solid`; repair-lite alone keeps 0.002 of 544 mm³.
- **Watertight:** the STL has 302 four-face pinch edges and no open boundary. That is the case #213's `export.seal_pinches` seals at delivery.

## Honest residuals
- **Sparse pavé.** The pavé is sparser than the photo: 67 stones against 160 read. Several scale tiles carry 3-stone clusters, and the plain AI tile surfaces stay lumpy. Graded smaller fill sizes on the small tiles (as `petals.graded_size` does on CB09) would add stones.
- **Narrow flow margin.** Castability is at the WARN edge on flow, with 14–21 hot feeders against the 21.85 limit.
