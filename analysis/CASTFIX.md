# Castability repair in the job (`engine/castfix.py`, issue #135, launch-gate blocker #6)

## Problem: CB02, the Bulgari Serpenti
CB02 failed `castability` on every attempt of every gate run (run 5: `thickness, flow`; run 39551011507:
`flow` after `region_shank`). This was reproduced locally on the gate's own mesh (`bench-complex-v1/CB02.glb`,
US 7, 18k, recorded reading; 0 Tripo credits).

The AI models each scale as a **hollow tile**: a 1.8 mm pavé top over a 0.35–0.5 mm inner sheet, with a hairline
slit between them. Inner-surface thickness around the band alternates between 1.1–1.6 mm (the scale joints) and
0.35–0.5 mm (under each scale). Castability fails it twice:

| Check | Measured | Floor / limit |
|---|---|---|
| thickness: solid shank (bottom ±30°) | **0.427 mm** | fail < 0.79 (Ring008A1 0.929 proven) |
| flow: hot-spot feeders on one part | **28** (9 grids: 24–30), 27 starved masses | 21.85 (most proven: dragon 19) |

`lattice.widen_necks` was written for this exact case (`analysis/LATTICE_CASTABLE.md`), but no job step called it.

## Fix
A new non-required job step, `castfix`, runs between `lighten` and `castability`. It does nothing unless castability
FAILs, and then only on `thickness` and/or `flow`. It only adds metal.

1. **`shank_pad`.**
   - Every inner-surface sample of the bottom ±40° that is under 1.0 mm (the solid-shank warn floor) gets a Ø 1.0 ball.
   - The ball is centred 0.5 mm *outside* the sample along the radial direction: tangent to the finger circle from
     outside.
   - It fills the hollow under the scales, which is unseen on the finger.
2. **`widen_necks`, on a ladder of (ratio, margin): (1.3, 1.05) → (1.0, 1.0) → (0.8, 1.0).**
   - Castability feeds by modulus (a rod neck feeding a plate mass). The lattice default can therefore leave a piece
     at the limit, so stronger rungs follow.
3. **The finger cylinder is cut out of every candidate.** It comes from `shank.find_finger_hole` (exact axis, centre
   and ID). The spine runs along the band too: on the synthetic tile ring, the bore shrank 8.66 → 8.16 mm without
   the cut.
4. **A repair is kept only if all of these hold:**
   - castability, re-run, fails strictly fewer checks;
   - the ID shrinks by at most 0.01 mm;
   - the added metal is at most 25 %.
5. The job's grams follow the repaired mesh.

## Results on CB02 (local job, `run_job` with the gate's mesh and reading)

| | before | shank_pad | + widen_necks (1.3) = delivered |
|---|---|---|---|
| castability | FAIL (thickness, flow) | FAIL (flow) | **WARN** (flow: 19 feeders, "within the proven range of dragon 19") |
| solid shank | 0.427 mm | 1.37 mm | 1.489 mm |
| hot-spot feeders | 28 | 23 | 19 |
| volume / 18k | 625.3 mm³ / 9.69 g | 632.9 mm³ | 650.2 mm³ / **10.08 g** (predicted 3.9–21.1) |
| ID (target 17.320) | 17.318 | 17.312 | **17.313** (error −0.007, tolerance ±0.05) |

The delivered STL is watertight, one body. The scales are unchanged on the renders; the pad sits inside the hollow
tiles. The castfix step takes 164 s on 4 vCPU.

## What remains on CB02
`design_match` is 3.50/4 (weak: stone_layout) on the recorded judgment of the Tripo form. The seats step sets the
160 pavé stones `cast_in_place` with 0 gems placed, so that is pavé work, not castability.

CB03 (blocker #7): in gate run 39551011507 its best attempt (`region_surface_pave`) failed only `watertight`, with
weight 13.41 g passing. That is #213's `seal_pinches`.

## Self-checks: `engine/test_castfix.py`
1. A 0.45 mm bottom sheet goes to 1.016 mm. The ID is kept and no vertex sits inside the finger circle.
2. 30 tiles on a 1.2 mm band, with the feeder limit scaled to the synthetic ring: the ladder reaches 0.8, flow no
   longer fails, and the ID is kept.
3. A castable band comes back as the same object.
