# Figure envelope: figurative heads on an invented bore (#135, PR #274)

## The failure
The launch gate's **CB04** (David Webb double lion, bypass) failed only `weight` on every attempt of gate run 9
([39558665442](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39558665442)): 47.98 g
against the accepted 3.4–22.4 g.

## Root cause
Measured on `gate-meshes/CB04.glb`, 0 credits.
- The photo is a near-vertical top view: the finger hole does not show, so Tripo invented it.
- Scaled so that invented bore is the 17.32 mm order, the ring is 33.8 × 21.0 × 46.7 mm. The lions rise **1.46 × ID**
  above the finger and are 1.21 × ID wide along it.
- The designer files stay well inside that (`analysis/pairs`, GROUP_figurative §C):

| file | head top above the ID top / ID |
|---|---|
| dragon | 0.25 |
| pavedome | 0.38 |
| panther | 0.40 |
| sunflower | 0.41 |
| mermaid (10 mm centre in claws) | 0.72 |

  Axial width is at most 1.09 × ID (dragon), and `recommend.HEAD_H_OVER_ID['figurative']` is 0.33.
- `lighten` cannot close a gap of that size: sculpt recommended 51.6 g; lightest 39.5 g at 0.8 mm walls.
- Compressing only the depth (along the head axis) is not photo-neutral. The photo pose is 36° off the head axis, so
  the outline IoU falls from 0.936 to 0.849, beyond `PHOTO_TOL`.
- A uniform scale is photo-neutral: the photo has no scale, and its bore is not visible.

## The rule (`engine/job.py`)
`step_canonicalise` applies it to a `head.figurative` ring on a shank that `step_shank` resizes head-rigid
(`shank.resize_shank`: open or `STYLE_FAMILY`; a `shank.figure` piece keeps its liner).
- When the figure stands above `FIGURE_RISE_MAX = 0.8` × ID, the piece is scaled so the figure meets the envelope.
- The bore is floored at `FIGURE_GOAL_MIN_MM = 11` so the resize still finds it in `RING_ID_RANGE`.
- `step_shank` then resizes the bore to the order.
- The report records `figure_rise_over_id` and `scale_policy: figure_envelope`.

## Head envelopes of the gate's figurative rings
Rise over ID after canonicalise, at the order.

| design | shank | rise / ID | effect |
|---|---|---|---|
| **CB04** | bypass | **1.46** | scaled 0.635× (floored at an 11 mm bore) |
| CB01 | bypass | 0.39 | unchanged |
| CB02 | wire bundle | 0.36 | unchanged |
| CB03 | bypass | 0.55 | unchanged |
| mermaid | pavé (closed) | 0.66 | not in scope (closed shank); inside the envelope anyway |
| CB05 | plain (closed) | 1.03 | not in scope here: `resize_ring` path, follow-up #275 |

## Result: CB04 through the full guarded job
Run locally with `tools/launch_gate.py run --id CB04`, the bpy wheel and 0 credits. The Actions runners were down
(ledger #56).

**Delivered on attempt 1 (2560 s).** Every check:

| check | result |
|---|---|
| design_match | pass: MATCH 3.00 |
| ring_id | pass: 17.316 (−0.004) |
| weight | pass: 19.98 g; was 47.98 g |
| stone_seats | pass: 2 rows valid for cz |
| watertight | pass: 1 body, 1289 mm³ |
| castability | WARN: flow only; was WARN on thickness |
| render_quality | pass: 8 renders at catalogue quality |
