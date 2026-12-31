# checks: real faults the judges found and our checks let through

Branch `claude/night-checks` (from `claude/eloquent-mccarthy-i5h0l3` at 368ba76c).
## 1. Setter access: done, in mm to spare
`engine/bench/setter.py` in `checklist.sign_off`: per stone set after casting, room on the way in, and per claw or bead for a
pusher (0.5 tip, 2.4 at 8 mm; refuses under 0, warns under 0.1) and a graver (told only). `set_before` makes a note instead.
rg154: old builds miss 2 to 3 beads (bench found 2), e5fae7e flower on 3 (-0.016), flower off 0. ring008, rg173, rg230, rg193 and
the library's claw, bezel and pave pass. Weak: hangs on the lean (30 deg, our judgement); beads short of 28 at 20 / 30 / 40 deg are
4 / 3 / 2 (question in `open_questions.yaml`). Reach constants tuned, not sourced; no designer file with stone records to try.
## Lead's added work: soldered or laser-welded joint: done
`Order(joint='soldered' | 'laser welded')`, `bodies` stays the finished piece's; `Piece.parts` = ((name, mesh), ..) in place, `metal` the
joined body. `engine/bench/joint.py`: each part one closed casting, no overlap, adds up to the signed piece within 0.5 %, meets
another (faces within 0.03 mm, told on the sheet with mm2; no size floor, none sourced). Each part gets its own STL, casting analysis
and nick search. A stone with `extra['set_before'] = <part>` is read by the setter check without that part, as a real refusal.
Test `engine/bench/test_joint.py` (5). Not done: a lightened version of a joined piece must be the builder's own (automatic lighten
leaves `parts` stale and is refused as "do not add up"); each part has its machines table (`part_machines` in the
report; a part nobody makes is refused).
## quick_check's silent thin places: done
Cause: it dropped every patch graded `tip` (under 2 mm2 and nothing hanging on it), so a small blade vanished. Now `thin` is the
sign-off's own lines: `castability.risky_walls` counts the places under 0.5 mm, then lists blades, bars and tips (under 1 mm long)
apart, thinnest first. Test in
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
## Hinge: done
`engine/bench/hinge.py`, from piece-3's two `opens.py`: a piece declares `model.Piece.hinges=[model.Hinge(motion, moves,
removed=, pressed=, mouth_at=, mouth_mm=)]`; the sign-off turns it (every degree to 10, then every 5) and refuses halves that
meet shut or on the way, or a mouth narrower than asked. A `bangle_hinged` piece declaring none is **not signed**: N7,
rehearsal_r4, rehearsal_r5, met446732, met451447 must declare (builders' files, not touched); the cad bangle does.
| real case | check says | builder's opens.py |
|---|---|---|
| kada met446732, rebuilt | 90 deg, mouth 69.2 mm; other way jams at 1 | 90, 69.2 |
| armlet met451447 rebuilt | 25 deg, mouth 23.5 mm | 25, 23 |
| armlet 060936ae (3 of 3 readers) | jams within 1 deg, 2.4 mm3 | 2.5 mm3 |
Not covered: that the pin holds is the assembly's links; taking a pin out along its keyway (armlet) stays in its opens.py;
earring hoops, pin backs and rehearsal_r7's drop are not bangle_hinged and are not asked for a hinge.
## Open
Items 2, 4, 5 (3 done: facets.thin). The printers' note went to the second session.
## Seen, not mine
`tools/test_ci_shards.py::test_the_shards_are_balanced` fails on the untouched tip too (a shard needs 1500 s, limit 900).
Lead tip cd896b81, without this branch's code: `test_bench_versions` heavy band (open_back lighter refused by wall.declared) and
`test_bench_brief` (the pave brief lacks #pave_bead/#pave_gap) fail. Every other test function in both files passes here.
