# Session C: master library (branch claude/master-c-library), stopped 2026-12-23

## Finished hash: 043fba2a
- Green on 043fba2a: engine/test_bench.py (28), engine/bench/test_locks.py.
- Green earlier, not rerun since (19649e73): part_library shank, rope, lace_dome, star_rosette, border; engine/test_bench_patterns.py.
  engine/test_bench_brief.py last green at 13dc7721.
- Not run: the other part_library tests since the last merge, the full suite, CI.
- agent/pieces/rg230 and rg193 sign_off.json were signed BEFORE the wire-skin cherry-pick (043fba2a): sign both again.
- Holds two commits cherry-picked from claude/master-b-sculpting-surface (03e9e641, d6ab7668) plus its
  engine/bench/facets.py (facets.even).

## WIP b5ab02fb: not for merging
- agent/pieces/rg230/build.py: curl ends swell along the wire (no ball dots), F runs into the tube, band 0.8 mm at
  the head, exact sharp-edged band (crisp_band) unioned over the blended one. engine/bench/wires.py: corner option removed.
- Red. tools/sign_record.py sign rg230, last line:
  "rg230: castable False, 1.162 g, lightweight the standard version does not pass the sign-off; it is fixed before gold comes out"
  failing: "detail: less detail: turn p95 27.88 deg > 5.0 ... at (0.78, -4.57, 10.06) mm" (with the band 0.003 proud).
  With it 0.02 proud: turn 32.5 before crevices.close, 28.7 after (not signed). 0.003 proud before close: 14.9.
- The committed sign_off.json in the WIP is that failing one.

## rg193 openwork (at 043fba2a)
- Castable, 1.62-1.64 g. 0.45 mm bars; 0.6 mm open backs under the six outer stones; thinnest wall 0.21.
- Wrong: solid plate between those holes; ragged window edges where the sheet meets the rim and round the cluster;
  edge-wire thickness and corner tips not measured; 10.1 mm2 narrow gaps (0.13) mostly under the stones.
- Claws 0.53: keep, note on the sheet "photo about 0.34, held at the designers' measured floor".
- Why 0.16 passed: the 0.18 floor counts patches of 0.25 mm2 or more (0.23 mm2 in all here), and a small non-bridge
  patch is graded 'tip' = warn (castability.grade_patch). A rule for check owner 04, not changed.

## rg230 scroll ring: still wrong (lead's list at 13dc7721)
- Curl ends and leaf root: swell is built but not yet looked at. Leaf: star of sharp ridges with a pointed knot.
- Stem between tube and band: photo a slim round bar with a rounded shoulder; ours a square block. Not started.
- Band: crisp edge wanted; the blended band only passes at a 0.34 corner. Right hand V/leaf wires melt at the root.
- Band floor: castability.THRESHOLDS['shank'] fails under 0.80, warns under 1.00 (photo 0.75).
- Sheet light: bench/look.py room='tent' (a preview). The customer preset is engine/render.py STUDIO='matrix',
  which cannot take the photo's camera.

## Next steps
1. agent/pieces/rg230/build.py: find why crisp_band raises the turn figure at the curl tips (try without it first,
   to separate the swelled ends), or drop crisp_band and take corner 0.34 as at 13dc7721.
2. Look at the head beside the photo; then the stem, then the leaf. One rebuild, one sign, four views to the lead.
3. rg193: the four items above.
4. Still owed: lattice shank beside a training-data-v1 design (training_originals.zip only, pairs with photo and
   file), and a warning or refusal for cells above 0.9 mm in engine/bench/part_library/shank.py.
