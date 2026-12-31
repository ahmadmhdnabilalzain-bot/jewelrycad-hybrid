# merge-c, night of 30 December

## State
Branch `claude/night-merge-c`. All four merges are in:
1. master-c library (043fba2a). The lead took it (81ad7442).
2. gaps-a surfaces (b7be3b39). Signet tables rectangle, octagon, shield, marquise stay OFF.
3. bench-b sculpting surface (fcc00893). The lead took a08a4af9.
4. master-e (ac4d37bb): curved channel, flush setting, measured standards, scroll gallery. Merged by hand (1667ecba).
Lead tip ba7f85c6 merged on top (0aacc525).

## Decisions
- Gallery: `scroll` is unchanged; master-e's S-curl came in as `s_scroll`. At sizes both build, `scroll` has 2-3x the
  openings per cm2; `s_scroll` builds low and small walls `scroll` refuses. The trellis versions graded the same.
  `loops`, `arches`, `trellis`, `scroll` build vertex for vertex what they built before the merge.
- Wire skin evening is HELD BACK (81ad7442 removes the `facets.even` call in `wires.solid` and its two tests).

## Traps
- Wire evening with merge-a's camera mend: test_camera green, test_camera_jitter RED: head_deg spread 0.61, limit 0.5.
  Off: green, spread 0.33. To bring it back: `git revert 81ad7442`, then both camera tests must be green (~25 min).
- Git auto-merged master-e's scroll and trellis code into the gallery loop with no conflict mark, and `trellis`
  crashed. After a hand merge, build every style and compare.
- test_shank needs about 10 GB and 26 min. test_gallery takes 35-60 min on a busy 4-core machine.
- A test script stops at its first red: the tests behind it did not run.

## Next steps
- Signet tables: rectangle 14x10, bore 22.2, reads 8.81 deg at (1080, 288) and 4.28 deg at (1600, 416) with 2.5 M
  faces; the limit is 5.0. The bad pairs sit at the 0.2 mm corners: refine the mesh there only, then switch on.
- Bring back the evening once the camera fit holds under it.
- `scroll` and `s_scroll` are both short of the designers' openings per cm2 (agent/LIBRARY.md, grade table).

## Tests on 0aacc525
Green: all part_library (shank, gallery too), test_bench, row_head, facets_thin, seats_policy, bench_standard,
knowledge_pages, proof_jobs, image_sources, knowledge_agrees, findings_fixed; test_bench_brief 37 of 38.
Red, both the lead's: test_bench_brief line 272 (`shank_thickness`, red on ba7f85c6 alone); test_ci_shards (waits
for a new time table).

## Not run
On 0aacc525: test_handed_over and test_bench_exam (stopped unfinished), test_jeweller (GitHub runs it).
The whole suite (the lead runs it).
