# Night "casting" (claude/night-casting)

## Refused now (each planted, each with a test)
- Even wall under 0.12 mm (`castability.thin_walls`). 0.12 wire, 0.38 ring wall between bores.
- Undeclared thin wall of a bore or cavity (`wall.hollow`), away from a seat; straight narrow holes; corner joints.
- `edge.feather`: under 0.1 mm thick, faces within 25 degrees, 1 mm long or more.
- `hole.blind_deep`: a blind hole deeper than 2 x its width (under a stone 2.25, CD-038). Read on its axis to 0.01 mm.
- `hollow.drain` reads apart only `Expected.castings` and a swivel's bezel; several bodies are read as they lie.

## Refused today on our pieces (`engine/test_known_refused.py`; no piece's record was touched)
| piece | check | measure | where |
|---|---|---|---|
| sunflower | feather | 2.08 long, 0.03 thick | (-5.17, -4.84, 10.47) |
| panther | feather | 2.08, 0.05 | (-4.24, -0.35, 7.61) |
| rehearsal_r2 | feather | 4.23, 0.06 | (-1.40, -23.14, -0.48) |
| met446732 | feather | 1.26, 0.07 | (-25.32, -22.67, -2.02) |
| rg158 | feather | 1.00, 0.01 | (-1.82, 1.71, 9.23) |

`cad/test_shank_designs.py` is red: rg188's swirl has a real 0.08 skin over a cavity at (-1.28, -0.48, 8.74).

## Thin patches, the table behind the 0.12 line (36 designer files, 26 of ours)
| thinner than | designer: >=0.05 / 0.25 / 0.5 / 2 mm2 | ours: >=0.05 / 0.25 / 0.5 / 2 mm2 |
|---|---|---|
| 0.05 | 6 / 2 / 1 / 0 | 6 / 2 / 0 / 0 |
| 0.12 | 13 / 11 / 5 / 1 | 16 / 13 / 9 / 1 |
| 0.25 | 29 / 13 / 7 / 3 | 18 / 14 / 11 / 2 |
No depth-and-area line parts the planted membranes from the designers, so only EVEN walls are judged.

## Traps
- `wall.hollow` on a designer ring refuses many (0.02 to 0.40 at bores). Never point it at one.
- A surface sample rarely lands on a hole's axis or a thin fin: re-centre, and sample fins at 0.05.
- A test hollow must be drained, or `voids` does the refusing. `manifold.ray_cast`: long rays in 0.5 mm steps.
- Manifold's `batch_hull` differs run to run; Qhull for posts that must come out the same (rg154).
- `test_known_refused` rg158 and sunflower fetch photos from the training originals.

## Not covered (thin walls)
- Tapered blades 0.015 to 0.12 mm thick whose faces meet at 13 to 25 degrees and are under 1 mm long (over 1 mm
  and under 0.1 thick, `edge.feather` catches them). Only the sampled reading sees them, and it depends on where the
  samples fall: an ideal 14 degree wedge was found under 1 seed in 10, a 20.7 degree one under none.
- Walls found under every seed: two faces within 13 degrees (planted 0.055 membrane and 11.8 degree blade).

## Not done
- One drain rule with the checks session's cases (`claude/night-checks` `bench/test_drain_as_cast.py`). NEXT.
- Walls at settings (lead's step): warning 0.24 to 0.5 under a seat; judge declared walls by patch, not median;
  lip floor per setting; the table over stored pieces.
- Lead's piece-3 tool faults, items 2 to 5.
- `test_nonring_job_earring` peaks near 6.8 GB (with or without this work): run it alone.
