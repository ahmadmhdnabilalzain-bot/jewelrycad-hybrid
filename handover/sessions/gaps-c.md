# Gaps C (follow-the-size, worn parts). Stopped on the lead's hard stop.

Branch claude/gaps-c-follow-and-worn. No pull request.

## Finished
- f67edc09: the last finished commit. test_joints_worn passed on it.
- b9e620c5 (joint-line ruler): test_jeweller 42/42, exit 0, 1818 s. Later commits did not rerun it.
- 9a6aee07 (hook refused on a bracelet), dbfb46ca (page): worn and brief tests passed.
- e125299c: merge of f58dbb43 (second tip), clean. test_jeweller NOT run on it.

## Unfinished: d7c44a9b "WIP, not for merging"
1. Box clasp: STRAIN_LIMIT 0.0025 (was 0.006), box about 11.5 mm at 18k (was 8.4); joints/check.py refuses a tongue over it.
   Green: test_joints_{clasp,fold_ear,hinge,links,worn}, cad/test_bracelet_{bangle,job}, test_bracelet, test_parts, test_shank,
   test_bench, cad/test_locket, cad/test_earrings.
   RED test_findings.py: "AssertionError: box length: 11.7 vs 11.1936 (±0.001)" (it pins 1.76 x width; decide which holds).
2. Ruler compares the order with the pulled-straight length and the sheet says "N mm pulled straight; P mm play"
   (engine/bench/checklist.py: worn_length, play_line). test_length_ruler green.
   test_sign_off_complete: not finished (cut at 590 s with other runs beside it); it has one new test for the sheet line.
   test_sign_off_written, test_follow, test_jeweller, test_bench_brief: not rerun on the final form.

## Reds
- cad/test_bracelet_line.py, also without my WIP: "faceting not proven: 23 creases of 40 to 80 deg ..."
- cad/test_bracelet_station.py, also without my WIP: "stone charms: ['faceting not proven: 6 creases ...']" (line seen with WIP)
- cad/test_bracelet_chain.py: passed without the WIP, exit 1 once with it, no error line kept; a rerun printed no error. Check.

## Wrong or open
- cad tennis, line, station bracelets read "length not measured" (old and new ruler): straight_length cannot read their joints.
- agent/pieces/glbr0031 reads "not measured"; rebuild to 180 mm pulled straight: state model.Piece.joints (engine/cad/bracelets/model.py).
- Jump ring floor not started (engine/findings.py jump_ring): soldered shut, refuse open 0.4 on bracelets. By beam sum, ID 1.6,
  20 N: 18k hard 0.65 wire just holds, 0.7 gives 25 N; soft 18k needs about 1.1; hard 22k 0.9. 20 N is our assumption. Grade C.
  The row for it is clasp_tongue_and_end_ring on claude/knowledge-pool (knowledge/decisions/workshop.yaml).
- No museum photo compared (Met 429): worn parts stay "not compared with a real piece".

## Next
test_findings decision; chain check; test_sign_off_complete and test_jeweller alone; then the jump ring floor.
