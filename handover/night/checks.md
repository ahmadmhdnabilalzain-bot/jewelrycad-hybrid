# checks: real faults the judges found and our checks let through

Branch `claude/night-checks` (from `claude/eloquent-mccarthy-i5h0l3` at 368ba76c).
## 1. Setter access: done, now in millimetres to spare
`engine/bench/setter.py`, called by `checklist.sign_off` on the written STL. Per stone set after casting: room on every side of
the girdle's disc on its way in, and per claw or bead the room round a pusher (0.5 tip, 2.4 at 8 mm; refuses under 0) and a
graver (0.3, 2.0; told only). Rows in `sign_off.json` `setter`, the tightest on the sheet's notes.
`Stone.extra['set_before'] = 'the flower'` turns a refusal into a note. Test `engine/bench/test_setter.py` (9).

| rg154 | stones short | beads the pusher misses | tightest pusher room |
|---|---|---|---|
| 9815d36a (posts beside beads; bench: 1 stone, 2 beads) | 0 (one is 0.029 short, inside the 0.03 tip) | 2 of 28 | -0.07 |
| 79c9ebc3 | 0 | 3 of 28 | -0.013 |
| e5fae7e, flower on (builder: 0.02 to 0.13 at four beads; judge-2: 10 of 28 missed) | 0 | 3 of 28 | -0.016 |
| e5fae7e, flower off | 0 | 0 of 28 | 0.126 |
ring008, rg173, rg230, rg193: pass. The library's claw, bezel and pave settings pass.
Weak, said plainly:
- The answer hangs on the lean (30 degrees, our judgement): at 45 the old faults vanish, at 25 a stone of e5fae7e flower-on is
  refused too. Judge-2's 10 of 28 is not reproduced.
- Metal within 0.3 mm of a bead and under 0.5 mm over the girdle counts as the bead itself. These reaches are tuned on the pieces
  above, not sourced.
- Lean, blade widening and both tools are no pool rows. Claws are read with the pusher.
- Not tried on a designer file: training_originals holds no file with stone records (STL and pictures only).
## Lead's added work: soldered or laser-welded joint: done
`Order(joint='soldered' | 'laser welded')`, `bodies` stays the finished piece's; `Piece.parts` = ((name, mesh), ..) in place, `metal` the
joined body. `engine/bench/joint.py`: each part one closed casting, no overlap, adds up to the signed piece within 0.5 %, meets
another (faces within 0.03 mm, told on the sheet with mm2; no size floor, none sourced). Each part gets its own STL, casting analysis
and nick search. A stone with `extra['set_before'] = <part>` is read by the setter check without that part, as a real refusal.
Test `engine/bench/test_joint.py` (5). Not done: a lightened version of a joined piece must be the builder's own (automatic lighten
leaves `parts` stale and is refused as "do not add up"); each part has its machines table (`part_machines` in the
report; a part nobody makes is refused).
## Setter: the lean decides (for a setter to settle)
rg154, pusher 0.5 / 2.4; beads short of 28 flower beads at a lean of 20 / 30 / 40 degrees (under 0.1 mm but passing in brackets):
e5fae7e joined 4 (0) / 3 (0) / 2 (1), flower off 0 / 0 / 0 (tightest 0.103 / 0.126 / 0.162). With the 3 centre claws (31): 9815d36a
2 (3) / 2 (3) / 1 (4); 79c9ebc3 3 (1) / 3 (0) / 1 (2). At 20 degrees 2 stones also cannot be got in. Judge-2's 10 of 28 is not
reproduced. Question in `knowledge/open_questions.yaml` (who: setter). Passing under 0.1 mm is now a warning with the place.
## quick_check's silent thin places: done
Cause: it dropped every patch graded `tip` (under 2 mm2 and nothing hanging on it), so a small blade vanished. Now `thin` is the
sign-off's own lines: `castability.risky_walls` counts the places under 0.5 mm, then lists blades, bars and tips (under 1 mm long)
apart, thinnest first, 12 each. Blade or bar: whether the centres of the thickness balls lie on a sheet or a line. Test in
`engine/bench/test_quick_check.py`. Places under 0.25 mm2 are listed by neither, as before. Not run on the kada itself.
## Windows: done
Cause: `bench.openings.compare` existed and nothing in the sign-off called it. `break_through.check` now does: every opening of the
photo from 0.2 % of the piece's pixels (and 200 px) must be in the build, from the same camera, at 0.75 to 1.33 of its area, all the
build sees through there counted. Photo px / build: rg154 (passed) 1.00 to 1.02 on five; N5, N6 have none that large.
**rg230 is refused, at 120fcab5 and as signed now**: four windows at 0.72, 0.44, 0.60, 0.28. Its builder has to open them.
0.75 and 1.33 have no recorded measurement (from rehearsal_r3's case); on real pieces here rg154 alone speaks for them.
A photo opening under 0.4 mm is refused saying so. Proposal, not built: the reading declares it widened; then 0.4 mm passes,
no wider, and the spec sheet tells the customer.
Face order (piece-2's find): a point of a bead between two samples stood in its tool's way, 0.19 mm swing. The bead's body is
now told by place. Left: about 0.03 near zero (0.06 elsewhere); e5fae7e joined refused (2 to 3 beads) in 6 orders, flower off free.
## Open
One hinge check. Then items 2, 4, 5 (3 done: facets.thin). The printers' note went to the second session.
## Seen, not mine
`tools/test_ci_shards.py::test_the_shards_are_balanced` fails on the untouched tip too (a shard needs 1500 s, limit 900).
Lead tip cd896b81, without this branch's code: `test_bench_versions` heavy band (open_back lighter refused by wall.declared) and
`test_bench_brief` (the pave brief lacks #pave_bead/#pave_gap) fail. Every other test function in both files passes here.
