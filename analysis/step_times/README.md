# What one design needs, every step once

Measured 2026-12-23 on 4 vCPU / 16 GB, one design at a time, code 9857b543. `step_times.py` and the three JSON files.
The "photo" is a picture of the build itself, so photo checks cost what they cost and judge nothing.

## Machine seconds (measured)

| step | simple ring | pavé ring | hinged bangle, sculpted |
|---|---|---|---|
| predicts: kind / stones / castings / faces | ring / 0 / 1 / 154k | ring / 8 / 1 / 242k | bracelet / 4 / 5 / 1.40M |
| design used, weight | wires_ring 3.6 g | rg173 1.4 g | rehearsal_r5 71.6 g |
| build the solid | 5 | 10 | 104 |
| outline against photo | 1 | 1 | 7 |
| sign-off, standard | 33 | 43 | 404 |
| – holes / export+gate / casting / detail / makers / other | 1/13/7/7/5/1 | 2/23/5/7/4/2 | 11/167/68/21/69/68 |
| sheet beside photo (Blender) | 55 | 51 | 82 |
| matt pictures | 13 | 16 | 23 |
| build the light solid | 4 | none | 91 |
| lighter version with its sign-off | 28 | 13 (refused, none to sign) | 412 |
| **sum** | **138 s = 2.3 min** | **134 s = 2.2 min** | **1124 s = 18.7 min** |
| hand-over builds each weight again (estimated = build above) | +0.2 min | +0.2 min | +3.3 min |
| peak memory, GB (resident, summed) | 4.0 | 3.7 | 15.5 to 22 in "makers": wrong, see below |

The summed resident memory counts the pages forked workers share once per worker. Counted once (PSS), the bangle's true
peak was 7.5 GB in the standard sign-off and 11.4 GB in the lighter one (makers' table); since `side_by_side.CEILING_GB`
(10) it is 8.7 GB at most, the lighter table takes 90 s instead of 76, and the table is the same.

## Whole design, straight through

| minutes | simple | pavé | large sculpted | basis |
|---|---|---|---|---|
| machine | 2.5 | 2.4 | 22 | measured, rebuild estimated |
| agent: read, camera, first draft | 8–10 | 10–15 | 20–40 | from rehearsal logs r1, r4, r5, r7; no log is of a plain ring |
| judge (2–3 readers) | 1–4 | 1–4 | 3–5 | not measured (paid call); logs: 4 min a round of three side by side |
| customer picture set (session 26) | 14 | 20 | 39 | their measure, not rerun here: 866 / 1207 / 2345 s |
| **true need** | **26–31** | **33–42** | **84–106** | |

The picture set is 11 shots of the ordered weight at claude/fix-26-pictures 19856df, 4 cores, no GPU, on other pieces
(3-stone ring, 240-stone pavé ring, 3.1M-face lattice as a stand-in for a heavy piece). 16 shots are asked for and not
built, so it gets longer. It is the largest single item of the machine time.

Not in any row: repeats after a fault, and the agent's own sign-off. METHOD has the agent sign off and then hand over;
the hand-over keeps its own check cache, so it computes the same sign-off again: +1 min small, +14 min large.

## Extra model cost of asking the first two readers side by side (#111)

About **$0.12 per try that reaches the judge**, estimated, not measured (no paid call made). Each reader is sent about
15k tokens (the photo, 6 views and 2 matt pictures at 900 px, the card). Asked in turn, the second read the first's
prompt cache ($0.003); side by side it writes its own 1-hour cache ($0.12, `model.py` prices 4 $/M input, write 2x).
Not built: sending the readers without cache marks would cost $0.06 each, the same total as before, and a third
reader, when the two disagree, $0.06 instead of $0.003.

## What can be checked when a part is made

| check | per part, early? |
|---|---|
| thickness, facet width and turn (detail), self-overlap, stone seats and claws | yes: local. Only the joints between parts are new later |
| casting flow and feeding | per casting, not per part of one casting: feeding runs through the whole body |
| one closed body, export gate on STL/3DM, weight, size | no: properties of the whole, and of the written files |
| holes and outline against the photo, likeness, judge | no: need the whole piece |
| printers' table (slits, smallest hole) | slits within a part yes; slits between parts no |

The final file still gets one whole sign-off. Keyed per casting, a mend to one of five bangle castings would rerun about
a fifth of the casting and detail checks (not measured; needs the checks to take one casting at a time).

## Were one after the other (first two rows built since, the rest not)

| pair | saves | memory |
|---|---|---|
| judge's first two readers (`judge.py` asks them in turn) | 1/2 of the judge's wait | none |
| light build and sign-off beside the judge | up to the judge's 1–5 min | fits, the judge holds none |
| hand-over taking over the agent's kept checks (same inputs, same code) | 1 to 14 min | none; the sandbox must not be able to write that cache |
| pictures beside the standard sign-off | ~70 s small, ~100 s large | small 7 GB, fits; large over 16 GB, does not |
| standard and light sign-off | ~35 s small | small 8 GB, fits; large does not |

Largest single costs on the large piece: export + gate 167 s a weight, the build 91–104 s (run twice a weight in an agent
job), makers' table 69–76 s and the memory peak.
