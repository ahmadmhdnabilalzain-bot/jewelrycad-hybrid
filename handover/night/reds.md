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
- The wall rule too: a thin patch near 0.25 mm2 passes or fails with the sampling. rg230, signed with a cast lip 0.20 high and
  0.285 thick: the same lip on the next form read 0.09 to 0.29 mm2 over shuffled face orders (light), 3 printers refusing in 2 of 6,
  for `medial_class` calls the lip wire here and wall there. At 0.18 high it is rarer, not gone: 1 of 22 samplings (0.295 mm2).
  Shuffle the faces before you sign; the cure is the class, not the lip.
- The bangle tests take 11 and 8 minutes, the box clasp 8.
- Stud 7 of the omega pave field sits at 7.96 % sunk (limit 8): two beads crowd it.
## Later findings (AVX off: `NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR" OPENBLAS_CORETYPE=Haswell
NUMBA_CPU_NAME=haswell`)
- Pendant job red on GitHub: two needles back to back, mended in `export.flip_needles`.
- Shape, weight and verdicts of N6 and rg154 match with AVX-512 on and off. Warnings did not: `trimesh.split` ordered
  faces by CPU. Now one order (`engine/shells.py`). N6's thin patches still vary with the sample seed (0-2 patches,
  0.17-0.25): casting told.
- rg154 drops a sliver under 1e-6 mm3 clear of pegs and stones (it touches the tongue face); shapes unchanged.
- N6 fails `delivery`: it declares no castings (piece-1 adds that at the last re-sign).
- `seats.cabochon_seat` cuts the 0.04 its record claims; `gem_fit` says why a record is refused. `rehearsal_r4`, `r5`
  change shape (0.7 and 0.15 mm3 less), not re-signed.
- The light hinged bangle signs. Two faults: `split._differs` slid a casting off the body it lay on; the scoop's mouth
  was narrower than the scoop (`lighten._carried_out`). It saves only 0.2 % (4.5 mm3, about 0.07 g).
- Flat wells: planted pair in `handover/night/flat_wells_box.py` for the checks session.
- Line clasp: `joints.box_clasp.measured_apart(width, karat)` gives (failing, sheet line). Holds at 18k; at 14k, 21k,
  22k the cast tongue is said not to hold (its spring must be cold worked sheet). The line bracelet casts it.

- rg154's auto band (`shank_star`): the bright cut left the band's corner as a 0.095 fin beside every row stone. Cut off
  along the row (`_edge_cuts`, on the band's solid only); smallest rim 0.179, US 3-13. `cad/test_shank_star_lip`.
  Not a fin, not mended: at US 4 a leaf edge leaves a 0.01 air slit against the band's side.
- Hinged bangle (1 January, not mended, lead's word "no change now"): it casts its box clasp tongue at every karat
  (`box_clasp(made=False)`). `measured_apart` says the cast tongue does not hold at 14k, 21k and 22k; the line and
  tennis bracelets there now get the sheet tongue, the bangle does not.


- `claws.press` on met447021 (tray drawing of night-piece-8): refused, 1.90 mm3 of gold lost over 16 stones. Cause
  not found (a rim stops at the stone now, and a thick wall moves only 0.8 mm beside it). piece-1 is redrawing the
  collar, so not chased. Also open: press leaves small gaps where two stones' rims share a wall (genus 3 to 32).
