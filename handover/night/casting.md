# Night "casting" (claude/night-casting)

## Refused now (each planted, each with a test)
- Even wall under 0.12 mm (`castability.thin_walls`). 0.12 wire, 0.38 ring wall between bores.
- Undeclared thin wall of a bore or cavity (`wall.hollow`), away from a seat; straight narrow holes; corner joints.
- `edge.feather`: under 0.1 mm thick, faces within 25 degrees, 1 mm long or more.
- `hole.blind_deep`: a blind hole deeper than 2 x its width (under a stone 2.25, CD-038). Read on its axis to 0.01 mm.
- `hollow.drain` reads apart only `Expected.castings` and a swivel's bezel.

## Refused on our pieces before the wall ruling (`engine/test_known_refused.py` lists them)
sunflower, panther, rehearsal_r2, met446732, rg158 (`edge.feather`, 0.01 to 0.07 thick); rg188 (0.08 skin).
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
## 2027-01-01, later
- OPEN, after Wednesday (lead): a 0.06 neck between two cuts' inner corners PASSES (`box(8,6,6)` less
  `box(10,2,3)` at [-1,1,-1] and [-1,3.04,2.04]). Then: feeder count, necks on the sheet, designer list.
- `bench/nicks`: a name needs the faces all round to read the depth (`test_nicks.py`).
- `bench/machines`: a wall or wire some machine could refuse is sampled again, 8 times as closely round it
  (`test_second_look.py`). rg230 with its old .20 lip: .33 in 20 shuffles of 20 (once: .54 in 5 of 6).
  The sheet's `spot` and grooves, and `check_thickness`'s patches, are still read once.
- FOR THE LEAD: met238030 light is REFUSED by the straight-across rule (merged code): 0.83 mm2 at 0.22, centre
  (-17.76, -12.41, 1.12), 1.6 x 5.3 mm. Its notes say nothing fails. Piece not touched; standard weight not read.

- `quick_check` now runs the sign-off's wall and hole checks last and names every failing place (`Result.places`);
  the command checks the light version too. rg154 +6 s on 44; met446732 +87 s on 583; light 109 s.
  Most of the time is `thin metal` (406 to 481 s on 2.6 to 3.4 M faces).
- TODO (lead, after nicks and re-measure): earrings: say the sideways turn on the post too, as a remark over ~5 deg.

## Handed over 2027-01-02 (work moved to another account)
- OPEN: second look takes 165-190 s on met238030 light (limit asked: 20 s); its answers checked 3 times, not 20.
- `test_known_refused`: sunflower now passes edge.feather on the merged tip (its line has since left the list).
- Flat 36 mm plate 0.2 thick: analyse peaks 5.65 GB (294 s); the second look adds 81 s, no higher peak.

## Traps
- `test_ci_shards` and other `tools/` tests must run without `-P`.
- `wall.hollow` on a designer ring refuses many (0.02 to 0.40 at bores). Never point it at one.
- A surface sample rarely lands on a hole's axis or a thin fin: re-centre, and sample fins at 0.05. A test hollow must be drained, or `voids` does the refusing. `manifold.ray_cast`: long rays in 0.5 mm steps.
- Manifold's `batch_hull` differs run to run; Qhull for posts that must come out the same (rg154).

## Not covered (thin walls)
- Tapered blades 0.015 to 0.12 mm thick whose faces meet at 13 to 25 degrees and are under 1 mm long (over 1 mm
  and under 0.1 thick, `edge.feather` catches them). The sampled reading is luck (14 degrees: 1 seed
  in 10); faces within 13 degrees are always found.
On 28 stored meshes only rehearsal_r7 would newly fall (one taper, 0.058, 25 degrees, at -16.17, 3.54, -2.15).

## Not done
- One drain rule with the checks session's cases (`claude/night-checks` `bench/test_drain_as_cast.py`).
- Walls at settings: warning 0.24 to 0.5 under a seat; judge declared walls by patch. Lead's piece-3 faults 2 to 5.
- `test_nonring_job_earring` peaks near 6.8 GB: run it alone. `test_known_refused` fetches photos.
