# reds: the red tests, then finished-piece sign-offs
## State
- Five red files mended: categories `0c91125`, faceting `35748bd`, crevices `ad8cbe9` + `ca3ad92`.
- Locket knuckle wall 0.55 `86cfe1ef`. A test file with no measured CI time is refused `be413831`.
- Hoops/huggies can be signed (stub and knuckle walls, ball and eye facets) `4ff78a8f`, `507516da`.
- Default 18k hinged bangle signs, 32.08 g `ae502fc1`: five builder faults, no limit moved.
- Sign-off tests: `cad/test_hoop_signoff`, `test_fitting_signoff` (lever back, omega), `test_bangle_signoff(+_faults)`,
  `test_box_clasp_signoff` (tennis bracelet: only the judge's "stones: open" line is left, never a pass).
- Lead's second round: rg188 feather edge (open cluster wire over a 1 mm stone's girdle) `ced568dc`; `wall.hollow`
  counts a shallow blind hole as a bore `e99782e4`; omega stud, hoop, huggie pass the turn bar `da21bf4f`; box clasp
  core vent, and `gem_fit` compares seat heights on one-wall rings only `e6fda41a`.
- Third round: step-cut claw tabs lie on the crown (side stones passed on one machine only) and `to_mesh` collapses a
  2.5 um pinch (C0045) `96b28d6f`; box clasp vent 2.0 mm, proved on the written STL files.
- Box clasp seats: all cut at one level; the 0.008 mm was the check reading a hinge root beside the wall.
- Box clasp 4.3-5 mm strain: one sizing, merge-b's `plan()` (wider box with a guide). My lengthening never fired; dropped.
- A guided box (4.3 and up) unvented passes `hole.blind_deep` and `hollow.drain`: the gate does not read flat wells.
  The vent is built at every width and proved by probe at 4.3; the gate itself is not changed.
- `joints.box_clasp.closure()` declares the clasp to `bench.closures`; passes on the written box and tongue.
## Not done / found
- Line bracelet: written laid out flat, so its clasp is never shut in the file and `Closure` cannot be measured there.
  It stays undeclared (a remark). The closure's strain uses the V's equivalent leaf from `flex_v`: calculated.
- Lever back, omega: the fitting is bought and not in the file; no body of ours moves, so nothing to declare.
- A job must declare a bangle's halves (`Piece(castings=...)`), else `bench.split` refuses them: 0.11 mm.
- `split._laid_out` names equal parts by volume only: a pressed left hinge is told as "hoop_l and arm_r".
- Printer turn bar (5 deg) still fails: halo stud 7.5, chandelier 8.45, climber 5.64 (`test_earrings` CASES).
- Sculpted hoop closure (`earring.py`) has no sign-off test.
- Hollow ram: handed to the ram session (saw teeth). **Export pegs:** `export.seal_pinches` fills every point where two skins only kiss with a peg; between twisted wires 0.02 mm into each other three stood 0.08 mm proud of the surface (met451068, its old shape) and the sign-off refused it. Not mended.
- `wall.hollow` table: panther, neck10010, ring008, met446732 not measured (need the real photo). rg154 (cbab8f78)
  passes and rg173 warns 0.43 under old and new rule alike.
- web/: no cufflinks or tie bar in its list. `bench/start.py` `ASSUMED_MM` lacks both.
- Crevices: 5 of 27 gap/rotation cases reach x 0.102 to 0.125 past the test's window.
## Traps
- Do not put `engine/cad` on `sys.path` (numba takes `cad/coverage.py` for `coverage`).
- Swept bracelet facets each carry their own `face_id`: without it the kernel merges and recuts them into nicks.
- `too_fine` samples the skin: a sliver right under the limit is found on one mesh and missed on the next.
- The bangle tests take 11 and 8 minutes, the box clasp 8.
- Stud 7 of the omega pave field sits at 7.96 % sunk (limit 8): two beads crowd it.
## Next
- Declare the closures once the fields land; then the light bangle.
## Pendant job red on GitHub (2 faces without area)
- Depends on the CPU. To reproduce GitHub's machines here:
  `NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR" OPENBLAS_CORETYPE=Haswell NUMBA_CPU_NAME=haswell`.
- Mended in `export.flip_needles` (two needles back to back). Planted case in `test_export.py`.
## Light hinged bangle (tip 6f140ec6)
- Refused with the reason: V cut 0.08 mm and wire 0.20 mm in the scooped `bangle_top` (the lightener's), and `split`
  0.12 mm off at (29.68, -1.22, 4.45) between that part and its casting (parts' `lighter_castings`, not examined).
## Shape value and verdicts, AVX-512 on against off (N6, rg154; head cad15972)
- `shape`, weight, castable, failing and every machine answer: the same. `shape` is rounded measures already.
- Thin-patch warnings differ. N6's STL is byte-identical, yet `trimesh.split` (unstable argsort) orders its faces
  by CPU. With a stable split in `castability._split` (tried in scratch only) both say: 1 patch, 0.35 mm (today:
  3 patches 0.14 mm with AVX-512, none without). So those warnings hang on face order. Change not made.
- rg154 does not build with AVX-512 off: the seam leaves a crumb of 0.0 mm3 and `build.py` counts a second body.
  Dropping bodies under 1e-6 mm3 there lets both weights sign. Not changed.
- N6 fails `delivery` on today's tip on any CPU: signed before the no-castings-declared rule (1cf2afa4).
- The 987,540 / 996,558 faces of the pendant job: not traced.
## Cabochon seat (piece-2)
- `seats.cabochon_seat` now cuts with `flat_seat_cutter`, so FLAT_FIT of room is in the metal as in the record.
- `gem_fit`'s open line names why a seat record was refused. `rehearsal_r4`, `r5` change shape (less metal, 0.7 and
  0.15 mm3); not re-signed.

