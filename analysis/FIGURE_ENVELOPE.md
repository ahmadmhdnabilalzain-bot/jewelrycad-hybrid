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

## Closed shanks and the photo guard (#275, PR #277)

### CB05's bore is not invented
CB05 (David Webb tiger, `shank.plain`) stands **1.03 × ID** on Tripo's bore. But its photo looks along the finger,
and the finger hole is clearly visible. Measured on the preprocess mask (`job.photo_figure_rise`):
- the hole is round, with an aspect of 0.99;
- the tiger stands **1.13 × ID** above it, cabochon included, and spans 1.66 × ID across. Tripo's form spans 1.64.

So Tripo's form is faithful to the photo, and the envelope must not shrink it. Forced to 0.8 anyway (local trial):
the bore had to start at the 11 mm floor and stretch ×1.57, the head lifted 5.8 mm, and the finger hole came out
egg-shaped.

**The guard:** the envelope's cap is `max(FIGURE_RISE_MAX, the photo's own rise)`. The photo's rise is measured
against the largest enclosed background hole, and only when that hole is:
- round, aspect ≥ 0.7 (a view within about 45° of the finger axis);
- filled like an ellipse, ≥ 0.8;
- at least 0.3 of the piece's extent.

Measured on the gate photos:

| photo | finger hole | rise used |
|---|---|---|
| CB05 | round, 0.99 | 1.13 → not scaled |
| CB03 | 0.73 | 0.60 (inside the envelope anyway) |
| CB01, CB04 (top view), CB09, CB13 | none | — (the envelope applies: CB04 unchanged) |
| CB02 (an edge-on slit, 0.22), mermaid (0.60) | not round | — |

### Closed shanks with a bore that really is invented
`resize_ring` keeps the head rigid, but it lifts a wide head by more than the bore grows: the head's underside has to
clear the new finger circle.
- Example: CB05 scaled by the plain 0.8 / rise ratio to a 13.5 mm bore needs a 4.39 mm lift for a dr of 1.92 mm. It
  ends at 0.94 × ID, not 0.8.
- `job.closed_figure_goal` solves the bore with the lift included (`shank.rigid_lift`, factored out of `resize_ring`
  unchanged) by bisection.
- A head that is ornament all around (more than 90° a side) is skipped, because `resize_ring` bends the whole ring.
- Synthetic closed ring at 1.0 × ID: it lands at **0.805** after `step_shank`'s real resize. The plain ratio would
  have left it at 0.94.

### Result: CB05 through the full guarded job
Run locally with `tools/launch_gate.py run --id CB05`, 0 credits. The partial Actions runs 16 and 16b were cancelled
during the runner move (ledger #56). There is no Blender on this box, so `render_quality` is stubbed here.

The canonicalise report reads: `figure_rise_over_id` 1.027, `photo_figure_rise_over_id` 1.128, no `figure_envelope`
scale.

| check | result (attempts 00–11, identical) |
|---|---|
| **weight** | **pass: 29.83 g** (accepted 3.19–31.43); was 53 g in run 7 |
| ring_id | pass: 17.319 (−0.001) |
| watertight | pass: 1 body, 1924.7 mm³ |
| stone_seats | pass: 3 rows valid for cz |
| castability | WARN: flow only; thickness passes |
| design_match | fail: PARTIAL 2.70, the recorded Tripo-form judgment (frontal-rosette head, stripes as ridges); a form problem, not this rule's |
| render_quality | stub there (no Blender); **pass with Blender** in a second local run on `6cffee1` (main `47ebb90` merged in): 8 renders at catalogue quality, 18k rose, 1540 s |

The lightest version is 23.01 g. The 53 g of run 7 predates the lightening fixes on main (#253's open-back mouth and
#273's fit at the bore).

The second local run (bpy wheel, same tree plus main `47ebb90`) gave the same attempt 0: weight 29.83 g, ring_id −0.001,
watertight, 3 seat rows, castability WARN (flow only), render_quality pass and design_match PARTIAL 2.70. The escalation
ladder has no region for the form judgment, so attempts 1–4 were "unavailable".
