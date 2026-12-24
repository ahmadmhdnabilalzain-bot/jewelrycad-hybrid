# Craft session: handover, 2026-12-23 20:52 UTC (lead's hard stop)

Branch `claude/knowledge-craft`, no pull request.

## Finished: 3f2428f3
Green: test_lettering, test_lettering_scripts, test_lettering_cut, test_knowledge_pages, test_know,
tools/test_knowledge_agrees, tools/test_knowledge_all, test_bench_words, cad.test_necklaces.
Red: engine/test_bench_brief.py, assertion at line 266, on the merged pool tree (pool's, reported; not rerun).

## Unfinished: 4f3e3d06 "WIP, not for merging"
The lead's newest direction (dots and letters touch, no stalks, rear bar only without a natural contact, calm
underside, no saw-tooth). Files: engine/lettering.py, engine/test_lettering_cut.py.
- Green: the 11 tests of test_lettering_cut.py, each called one by one (5 min); not run as the script itself.
- Not run on this commit: test_lettering, test_lettering_scripts, cad.test_necklaces, knowledge tests, ruff.
- No renders, grams or bending number for this design. The head-on sheet the lead asked for is not made.
- Not compared with a real piece.

## What is wrong or unchecked
- Seen on flat masks only. Several names still have rear bars (two letter gaps, some dot groups).
- `_calm` (fills baseline notches) has no test of its own and the scalloped underside was not re-judged.
- Edge test (< 0.03 mm) runs on one name, on the front section only.
- agent/skills/lettering.md still describes the 3f2428f3 construction.
- Checks replaced because the spec changed (review before merging): "dots apart" -> dots rest on own letter;
  "no false joins" -> neck of 0.8 or an eye of air, no new loop; rings "outside the word" -> at the word's end,
  hole open, held; back test accepts no back at all; planted faults rewritten to match.

## Open decision: a wider hidden bar
Estimate, not measured: 5 mm free bar, pushed sideways in the plate, yield 90 MPa (search excerpt).

| bar (wide x deep) | yields at | 18k per 5 mm of bar | bar / letter stroke (~1.15) |
|---|---|---|---|
| 0.65 x 1.0 (now) | ~1.3 N | ~50 mg | 0.57 |
| 1.0 x 1.0 | ~3.0 N | ~78 mg | 0.87 |

The lead asked for a bar of at most half the stroke; both exceed it (0.65 slightly).

## Next steps
1. engine/lettering.py: render flat, judge `_touching`, `_onto_letters`, `_calm`, `_rings_on`.
2. Run all tests above and ruff; rewrite agent/skills/lettering.md.
3. Head-on renders of the lead's seven names, 3000 px straight and angled with chain, grams, bending number.
4. After the lead's look: two readers, seven new names; the key goes to the lead by message only.

## Also
Rows of knowledge/expert/sizing_findings changed by this session (now the workshop's): lobe_thickness in
earring_findings.csv; FCW-027, -067, -068, -110 in findings.csv, marked "C: measure".
