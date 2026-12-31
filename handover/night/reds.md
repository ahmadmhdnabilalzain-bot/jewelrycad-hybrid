# reds: the red tests, then finished-piece sign-offs

## State
- Five red files mended: categories `0c91125`, faceting `35748bd`, crevices `ad8cbe9` + `ca3ad92`.
- Locket knuckle wall 0.55 `86cfe1ef`. A test file with no measured CI time is refused `be413831`.
- Hoops/huggies can be signed (stub and knuckle walls, ball and eye facets) `4ff78a8f`, `507516da`.
- Default 18k hinged bangle signs, 32.08 g `ae502fc1`: five builder faults, no limit moved.
- Sign-off tests: `cad/test_hoop_signoff`, `test_fitting_signoff` (lever back, omega), `test_bangle_signoff(+_faults)`.

## Not done / found (not mine to mend)
- A job must declare a bangle's halves (`bench.piece.Piece(castings=...)`), else `bench.split` refuses them: 0.11 mm.
- No light bangle: `versions.lighter_piece` passes no declared castings on.
- `split._laid_out` names equal parts by volume only: a pressed left hinge is told as "hoop_l and arm_r".
- Omega post boss at 0.25 mm wall signs: the hole is shallower than wide, so `check_hollow_walls` calls it no bore.
- Box clasp: no sign-off test. Its line bracelet fails "stone 0 and 32 sits higher" (0.008 mm) and "stones: open"
  (needs a judge). Omega melee pave stud fails facet turn 12.7 deg (`seats.py`). `cad/earring_post.py` boss: 48
  segments, likely coarse, untested. Sculpted hoop closure (`earring.py`) has no sign-off test.
- Hollow ram (`night-ram`, `metal.py OUT`, no detail field): `locks.finish` ENDS, 627 s, 11.8 GB peak, then refuses:
  156447 saw teeth. Solid: 140 s, 0 teeth. With the detail field: not run.
- web/: no cufflinks or tie bar in its list. `bench/start.py` `ASSUMED_MM` lacks both.
- Crevices: 5 of 27 gap/rotation cases reach x 0.102 to 0.125 past the test's window.

## Traps
- Do not put `engine/cad` on `sys.path` (numba takes `cad/coverage.py` for `coverage`).
- Swept bracelet facets each carry their own `face_id`: without it the kernel merges and recuts them into nicks.
- `too_fine` samples the skin: a sliver right under the limit is found on one mesh and missed on the next.
- The bangle tests take 11 and 8 minutes.

## Next
- Carry declared castings into the light version, then assert the light bangle signs.
