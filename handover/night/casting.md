# Night "casting" (claude/night-casting)

## Refused now (each planted, each with a test)
- Even wall under 0.12 mm (`castability.thin_walls`). 0.12 wire, 0.38 ring wall between bores.
- Undeclared thin wall of a bore or cavity (`wall.hollow`), away from a seat; straight narrow holes; corner joints.
- `edge.feather`: under 0.1 mm thick, faces within 25 degrees, 1 mm long or more.
- `hole.blind_deep`: a blind hole deeper than 2 x its width (under a stone 2.25, CD-038). Read on its axis to 0.01 mm.
- `hollow.drain` reads apart only `Expected.castings` and a swivel's bezel.

## Refused today on our pieces (`engine/test_known_refused.py`; no piece's record was touched)
| piece | check | measure | where |
|---|---|---|---|
| sunflower | feather | 2.08 long, 0.03 thick | (-5.17, -4.84, 10.47) |
| panther | feather | 2.08, 0.05 | (-4.24, -0.35, 7.61) |
| rehearsal_r2 | feather | 4.23, 0.06 | (-1.40, -23.14, -0.48) |
| met446732 | feather | 1.26, 0.07 | (-25.32, -22.67, -2.02) |
| rg158 | feather | 1.00, 0.01 | (-1.82, 1.71, 9.23) |

`cad/test_shank_designs.py` is red: rg188's swirl has a real 0.08 skin over a cavity at (-1.28, -0.48, 8.74).
## Since the lead's wall ruling (2026-12-31, mended 2027-01-01)
- REFUSED: metal under 0.25 mm straight across (faces within 20 deg), 0.25 mm2 or more added up; 0.20 at a stone's
  rim (from 0.1 under the girdle up). Designer files: told. Under 0.25 mm2: said. `test_true_walls.py`.
- One answer for any seed: its own samples, no random number (`wall_field`). `test_wall_seeds.py` (rib, N6).
  Costs on a 990k-face file: +50 s and +1.5 GB in `analyse` (4.8 GB peak).
- Table, 34 stored builds: `casting-walls.md`. Designer practice files: 14 of 35 would be refused if judged as ours.
- Mended: the default hinged bangle had 0.17 mm between the knuckles' clearance and the wrist (`bangle_hinge.py`,
  now 0.5). Its light version is refused (0.23 walls, pegs, split). Its sign-off test takes 95 min here.
- Round wire under 0.245 is a wall by this measure; the 0.18 wire floor no longer lets it through.
- `verify.py`'s rerun path passes no stones, so it holds a rim to 0.25: stricter.
- `wall.declared` adds the thinnest straight across when 0.05 under its finger reading. `test_wall_said.py`.
- OPEN: necks under 0.5 are on no sheet. Wanted: one line, the three thinnest carrying a stone, loop or bridge.
- OPEN (asked before): one reading for the wall line, the 6 mm reach cap, the flow check's mass cap.
- r1 signet light (done): the sheet's 0.86 was the largest covering ball over 0.63 straight across (a spot of 0.05
  mm2). The sheet now adds the straight-across figure (`across_lines`, told only; +36 s, 3 GB on 2 M faces).
## Traps
- `wall.hollow` on a designer ring refuses many (0.02 to 0.40 at bores). Never point it at one.
- A surface sample rarely lands on a hole's axis or a thin fin: re-centre, and sample fins at 0.05. A test hollow must be drained, or `voids` does the refusing. `manifold.ray_cast`: long rays in 0.5 mm steps.
- Manifold's `batch_hull` differs run to run; Qhull for posts that must come out the same (rg154).

## Not covered (thin walls)
- Tapered blades 0.015 to 0.12 mm thick whose faces meet at 13 to 25 degrees and are under 1 mm long (over 1 mm
  and under 0.1 thick, `edge.feather` catches them). Only the sampled reading sees them, and it depends on where the
  samples fall (14 degree wedge: 1 seed in 10). Found under every seed: faces within 13 degrees.
### Those tapers on 28 stored meshes (measured only, nothing refuses them; patches are per face, 0.04 mm2 and up)
| piece | under 1 mm, not caught | walls refused / feather now | thinnest patch: mm, angle, long, x,y,z |
|---|---|---|---|
| rehearsal_r7 | 1 | 0 / pass: WOULD NEWLY FALL | 0.058, 25, 0.29, (-16.17, 3.54, -2.15) |
| sunflower | 20 (+8 over 1 mm) | 0 / fail | 0.024, 19, 0.57, (7.28, -3.77, 9.57) |
| rehearsal_r2 | 9 | 0 / fail | 0.030, 18, 0.42, (-2.55, -15.71, -0.01) |
| rehearsal_r5 | 53 | 46 / pass | 0.039, 18, 0.51, (-30.92, 21.89, 5.98) |
| rehearsal_r6 | 8 | 21 / pass | 0.033, 21, 0.61, (-1.76, -4.31, 4.65) |
| met451447 | 8 | 1 / pass | 0.052, 24, 0.69, (5.45, 21.35, 23.13) |
| rehearsal_r4 | 2 | 3 / pass | 0.103, 24, 0.61, (9.30, -31.56, 8.92) |
| met446732 | 2 | 29 / fail | 0.038, 18, 0.32, (-22.92, -24.42, -2.46) |
panther: 2 (feather refuses it). The other 19 meshes have none. Designer files: not measured.

## Not done
- One drain rule with the checks session's cases (`claude/night-checks` `bench/test_drain_as_cast.py`).
- Walls at settings: warning 0.24 to 0.5 under a seat; judge declared walls by patch. Lead's piece-3 faults 2 to 5.
- `test_nonring_job_earring` peaks near 6.8 GB: run it alone. `test_known_refused` fetches photos.
