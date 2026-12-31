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
build sees through there counted.
**rg230 is refused, at 120fcab5 and as signed now.** Calibration, build / photo area of every opening counted (finger hole too):
| piece | judges | openings |
|---|---|---|
| rg154 | passed | 1.00 1.00 1.00 1.02 1.01 |
| rg173; N5, N6 | passed | 1.02; none large enough |
| rg193 before its windows were opened | wrong | 1.01 1.07 **0.70** 1.00 **0.48 0.09** 0.88 (bold: the three its builder then opened) |
| rg230 as signed | wrong | 0.99 0.72 0.79 0.44 0.60 0.28 |
| kada met446732 6b5ec8c0 | wrong | 1.07 only: the tube's piercings are not counted, the check is blind to them |
| rg193 signed now (not judged) | - | 1.01 1.07 0.78 1.00 1.14 0.79 0.88 |
Any lower line from 0.73 to 1.00 parts passed from refused; 0.75 stays (a higher one would refuse today's rg193 with no verdict
on it). No judged piece shows one too large, so 1.33 has no number against it and stays.
Under 0.4 mm on the photo (lead's decision): a reading element with `widened: yes` passes at 0.4 to 0.5 mm (+0.1, a wax
printer's accuracy) and the sheet tells the customer; a longer, wider or undeclared one is refused. `test_break_through`.
Face order (piece-2's find), fixed: a bead's own point stood in its tool's way; its body is now told by place (0.03 left).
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
The jeweller's handover now packs hinges, and `Piece.parts` (lost since the joint work). A 0 degree or empty hinge is refused.
Not covered: that the pin holds is the assembly's links; taking a pin out along its keyway (armlet) stays in its opens.py;
earring hoops, pin backs and rehearsal_r7's drop are not bangle_hinged and are not asked for a hinge.
## Open
Items 2, 4, 5 (3 done: facets.thin). The printers' note went to the second session.
## Seen, not mine
`test_ci_shards` balanced fails on the untouched tip too.
Lead tip without this branch's code, same numbers: `test_bench_brief` (pave brief lacks #pave_bead/#pave_gap), `test_locket`
(wall.hollow 0.44 at the caster's file), `test_jeweller_handover` two weights (lighter shows 41.63 mm2 gone). Each file's other
tests pass here (jeweller_handover: up to that test, and the one after it).
