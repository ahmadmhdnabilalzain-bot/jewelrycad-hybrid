# shank.thin (#144): local gate results

Launch-gate building block `shank.thin` = H2, ring008, rg168, rg173. The last full gate run (engine 79c5bfe) lost
ring008, rg168 and rg173 when their runners were lost ("crashed"); H2 passed partial run 12 (#209).

## What failed on main once the runners were back
rg168 (rose-gold crossover band, illusion halo: 1 centre + 10 halo melee) escalated on every attempt: only
`design_match`, because the pavé-seat floor check (`judge.compare_pave_seats`, #188) read **DIFFERENT: 3 seat pits
measured vs 10 seat-set stones read**. `job.step_seats` cut the centre only; the halo melee were listed for the
factory and left as the AI form's bumps.

## Fix (#303)
`job._halo_seats`: a read halo row (round melee, count >= 6) round a cut round centre is seated on one ring:
`seats.halo_head`'s radius ((centre + halo) / 2 + 0.05, + the bezel wall round a bezel centre), widened until the
n stones fit 0.05 mm apart. Each seat is cut at the top of the metal under it (a ray down the head axis) with the
stone type's pavé rules, and the gems go to the 3DM and the renders. The ring is kept only when the piece stays
one closed solid and castability's thin area does not grow (the centre seat's guard), else the next standard
size down; none fits → listed only, as before. Self-check: `engine/test_job_halo.py`.

## Local guarded gate jobs (recorded judgments, cached meshes, 0 Tripo credits, 4 cores)

| Design | Result | design_match | Castability | ID | Weight 18k | Renders |
|---|---|---|---|---|---|---|
| rg168 | **delivered**, attempt 1 (before: escalated) | MATCH 3.55; 14 seat pits for 10 read | WARN (1 patch under the engine floor, above fail) | 17.320 | 2.08 g | 8 catalogue |
| ring008 | **delivered**, attempt 1 | MATCH 3.80 | WARN (flow: 1 feeder) | 17.320 | 2.04 g | 7 catalogue |
| rg173 | **delivered**, attempt 1 | MATCH 3.70 | WARN (solid shank 0.892 < 1.0, above fail) | 17.319 | 2.49 g | 7 catalogue |

Other gate designs with a halo row: H1 (round bezel centre, 18 halo) — the guard declines the ring (it would thin
the head), so H1 is unchanged; H4 (no centre) and CB05 (cabochon centre) are not touched.
