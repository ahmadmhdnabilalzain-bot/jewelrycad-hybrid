# rehearsal_r2 log (clock: minute 0 = 20:04:48 UTC, photo on the bench)

- min 0: photo downloaded (first curl gave an empty file: the link is a 302, `curl -L` needed), sha256 matches.
- min 1: read (METHOD step 1): hanging parrot pendant. Elements: top cartouche with round bail, blue enamel collar,
  leaf ornament, three eyes; two belcher chains (side eye -> ring on each wing); two figure-eight links with a small
  oval pearl; parrot: body = one big baroque pearl in a gold mount, neck collar of enamelled feathers, head = a pearl
  with two enamel eyes and the beak; two legs, four-toed feet (two toes seen per foot); perch = blue-striped enamel
  tube with an open cut end; striped enamel tail behind; pear pearl drop on a ring under the perch.
- min 1: no cut stone anywhere on the photo, so no zirconia is set (the order asks zirconia only where cut stones show).
- min 6: needed pictures; Blender missing after `uv sync` (RULES names only that): ran render/setup.sh.
- min 4: the job splits by part; no page says how to split a hand build across sessions/agents: wrote frame.py (one frame, `Parts`).
- min 7: enamel cells: thresholds by hue guessed; first ones cut almost nothing (photo leaves are 0.4 mm). `bench.photo_cells`
  has a mask for black enamel only (`stripe_mask`), none for coloured enamel: wrote one in feathers.py.
- min 8: a domed slab over a traced outline (pearl, mount, collar): `bench.prism` rounds edges only; wrote `Pillow` in body.py.
- min 8: a pearl (baroque, drilled, on its peg): no tool; wrote it from `bench.forms`.
- min 9: hanging group done by a second agent. Repo gaps it named: flat plate with holes and rounded edge, tapered wire
  through 3D points, figure-eight link, drilled pearl, a drape whose end link hooks a ring without cutting it.
- min 9: guessed all depths of the cartouche, chain wire 0.32 / width 1.7, jump ring sizes (not readable from one view).
- min 12: `exact_cells` stops at two webs on the collar's side and only names points: spared two 0.9 mm balls there by hand.
- min 13: trial build without the perch: 4 closed bodies, 168 fills, 55 s. The perch agent is still at work.
- min 14: all parts in; perch agent named: stripe cells on a rod, flat fan slab, oblique tube end, turned pearl: by hand.
- min 1: step "camera": square on, scale from the ordered 73 mm (bench.flat_camera.camera_from_length).
- min 14: step "built": all four part modules in one build.
- min 17 to 23: step "signed off" (first result): built 112 s, sign-off to 459 s. NOT castable: faceting on the cartouche
  (detail), 0.023 mm3 overlap under the belly, two drop pearls "touch no metal" (they hang on bought pins: `fills` needs
  metal and `findings` has no material, so a bought pearl can be neither), one pearl 4 % in metal, perch end wall
  0.30, a 0.11 sliver on the mount's side. Cast 16.429 g, enamel 0.13-0.18 g.
- min 25: step "compared": three fresh readers on the card: 0 of 3 say the same piece. WRONG main: head/beak (3), neck
  feathers (3), mount and belly plumage (2 WRONG, 1 MISSING). WEAK: legs/toes (3), tail stripes (3), cartouche flatter (3).
  FIRST FULL RESULT ends here (minute 26). Elements graded per reader: 13, 13, 14.
- min 26: what I did wrong: did not read skills/scales.md before feathers (it is about snakes; no tool lays raised enamel
  feathers on a sculpted skin): that is the root fix, bench/feathering.py.
- min 30: root fixes in engine/pages with tests (feathering, enamel colour masks, pearls on bought pins); piece: rounded collar,
  beak and brow, thicker legs with knuckled toes, finer perch stripes. Second build started.
- min 37: second build failed at export: closing the STL pinches added 12.5 mm3 (764 pinch rods) on the raised feathers.
- min 38: cause: bench.feathering filled overlapping leaves even-odd, so overlaps cancelled into slivers; fix: leaves layer, cells never meet (test added).
- min 41: overlap fix alone left 475 pinches; stage test shows they come only from the feathering on the curved bird (>2 min search).
- min 46: pinches fixed at the root (bench.feathering: overlaps layer, no offset-minus-body wall; 2 tests fail without it). 475 -> 5 pinches, export clean. Second build restarted.
- min 57: second build signed off: export clean, but walls 0.10-0.11 mm in places and 20 enamel fills reported buried; castable still false.
- min 60 (21:05 UTC): what exists: second build, export clean, castable false (buried cells, walls 0.10-0.11). Continuing past the hour.
- min 61: 0.11 mm wire is the pearl seat's horn on the mount's right edge (there since the first result, I had not traced it); bead wire added.
- min 63: 0.08 mm3 of cells still roofed over where the skin rises above the cell band; such a leaf now stays whole (no void, no enamel), with a test.
- min 64: second build's three readers: 0 of 3 "same piece". All three: plumage WRONG (reads as dots, not long packed feathers); tail WRONG
  (blank plate); feet WRONG for one. Lesson for the page: leaves drawn narrower than pitch and all one direction read as dots.
- min 66: third build stopped: cells cut 0.09 mm3 of thin flange loose by the left thigh; those leaves are now left whole (named spots).
- min 75: third build: castable false on two points only (wire 0.12 mm right side; detail turn 7.3 deg on the tail back).
- min 78: written up; stopped here. Signed off: third build castable false (detail turn, one 0.12 mm wire); readers on second 0 of 3.
- tool missing: flat plate with holes, tapered wire through 3D points, figure-eight link, drilled pearl, stripe cells on a rod (hand code).
- tool missing: no way to run only the failing gates again; each try costs a full 8-10 min sign-off.
- min 81: base merged (bench.flat_plate now exists there; kept both pages' text).
- min 173: round two merged (long lapping feathers, base tools, claws, striped tail, bench.quick_check); quick check run before sign-off.
- min 198: quick check found eye-cup facets (48 segments) and had a false refusal of its own (chain cut off by its crop); both fixed, 7 tests pass. Full build and sign-off started.
- 23 Dec, round two: cartouche facets traced with bench.detail_report: bench.flat_plate (marching cubes) and simplify(0.002) were the cause; exact plates, wire step
  0.03. Tail spare block sheared the back feathers (35 deg): trimmed to the tail's depth. Gate detail 35 -> 5.56 deg (bar 5); not chased further.
- tool limit: detail gate grades only facets over 0.1 mm (650 of 2.4 M faces here): a few junctions decide it, and a casting alone "passes" vacuously.
- 23 Dec, round two: bell profile was straight pieces, kinking over the detail bar (>2 min search); smooth profile: castable,
  18.024 g. Three fresh readers on that build: 3 of 3 same piece (recorded in sign_off.json). Lightweight fails on overlap.
