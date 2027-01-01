# checks: real faults the judges found and our checks let through
## 1. Setter access: done, in mm to spare
`bench/setter.py` in `sign_off`: per stone set after casting, room on the way in, and per claw or bead for a
pusher (0.5 tip, 2.4 at 8 mm; refuses under 0, warns under 0.1) and a graver (told only). `set_before` makes a note instead.
rg154: old builds miss 2 to 3 beads (bench found 2), e5fae7e flower on 3 (-0.016), flower off 0. ring008, rg173, rg230, rg193 and
the library's claw, bezel and pave pass. Face order (piece-2) fixed. Weak: hangs on the lean (30 deg, our judgement); beads short of 28 at 20 / 30 / 40 deg are
4 / 3 / 2 (question in `open_questions.yaml`). Reach constants tuned, not sourced; no designer file with stone records to try.
## Lead's added work: soldered or laser joint: done
`Order(joint=..)` with `Piece.parts`: each a closed casting, no overlap, adding up to 0.5 %, meeting another, checked singly
(`bench/joint.py`, `test_joint`). `extra['set_before']` names a part. Not done: automatic lightening of a joined piece.
## quick_check's silent thin places: done
Cause: it dropped every patch graded `tip` (under 2 mm2 and nothing hanging on it), so a small blade vanished. Now `thin` is the
sign-off's own lines: `castability.risky_walls` counts places under 0.5 mm, then lists blades, bars and tips, thinnest first
(`bench/test_quick_check.py`). Places under 0.25 mm2 are listed by neither, as before. Not run on the kada itself.
## Windows: done
Cause: `bench.openings.compare` existed and nothing in the sign-off called it. `break_through.check` now does: every opening of the
photo from 0.2 % of the piece's pixels (and 200 px) must be in the build, from the same camera, at 0.75 to 1.33 of its area, all the
build sees through there counted. **rg230 is refused, at 120fcab5 and as signed.** Calibration (build / photo area, finger hole too):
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
| rehearsal_r4; N7 | free to 35; 40 deg | r4's own: 35 |
| rehearsal_r5, each arm with its end clear | free to 15 deg either way | none names an angle |
The jeweller's handover packs hinges and `Piece.parts`. A 0 degree or empty hinge is refused. Not covered: pin grip, keyways.
## Items 4, 13: done
`seats.pave_bead`: one floor, 0.50 / 0.55 (21k / 22k), no 22k micro pave, in `pave_field`, `surface_pave`, `cad.heads`; the job,
escalation and synth pass the order's karat; a refused field is listed as skipped. milgrain 0.35 -> 0.4 (DQ-021). `test_bead_floors`.
Since: `karat` has no default in any head, pave or claw function; `order.json` must say it (`bench/start.karat_of`). `tools/test_undefined_names.py`
and `tools/test_shown_calls.py` (pages' calls and `.py` callers against signatures) keep that true.
Item 13: a turn failure is placed where the facets turn (`bench.facets`), not at the coarsest chord. `cad/test_detail_place`.
## Items 18, 19: `pave_field(mill=False)` opens each sunk stone's pocket, no channel (`test_pave_mill`; default unchanged).
19 not reproduced: `gem_fit._on_metal` now asks only within ON_MM (same answers, 1-4x faster; old worst 0.38 s on rg154).
## Also done: a delivery folder holding stale casting files is refused (`test_delivery_folder`). N7, r4, r5 declare their hinges. `sign_record sign` exits 1 on a refusal. Closures: handed to their session as `closure-from-checks.patch`. Drain change and stray-metal note: taken out again.
## Claws: a shaft under 0.45 (14/18k), 0.52 (21k), 0.55 (22k, both derived rows) refuses (`test_claw_size`); notch and 0.45-0.50 remarks. All 28 stored pieces pass
Per claw on the written file: shaft (clear of the stone, under the tip; 0.45 CD-033, 0.50 CD-034) and what the notch leaves (0.60, SPB-002). A claw first showing over a high rim is read at its widest; a claw-set stone with under two claws read is said. glbr0031 at 535b58aa: shaft 0.41, 112 of 124.
## Paper skins: faces within 14 deg = "film or flap" remark, settle before recording; steeper = "drawn edge" (`test_paper_skin`, `paper_skins.md`). Filmed-hollow flow: `film_case.py`, casting's
## rg173 0.17 mm "inside a stone": mended. The metal is real (0.15 wall between seats); the printed place was the middle of a ring-shaped patch
## Wax floors: tool `handover/night/wax_floors.py`, table beside it; not wired (lead). Flat blind wells: told at sign-off, no refusal (`bench/flat_wells.py`, `flat_wells.md`): r5, r6; floors from 0.6 mm2.
Open, not begun: enamel backing; `machines.py` lines 62/128; 13 vs 20 deg walls; free arms. Done since: wax count (b25180d7). `wall.declared` at a corner (rg193 f3f39e01): already mended here, the same STL reads 0.33 with that branch's check and 0.56 with ours. Item 20: short engraved cuts (half the area) are now told, not refused. CI: 3 slow files halved, 72 to 76 shards (limit 900 s kept). Still slow, one test each: bangle sign-off 878 s here, cuff job 950 s on GitHub. Folder halves not measured (no Blender).
Straight creases 5-20 deg: the facet reading is blind to them; table `creases.md` (r2, r4, r6, r7, met450957), not looked at. Bends to reach: `bends.md` (no pool limit). rg154 short cuts: real, 0.1 deep (`rg154_short_cuts.md`). A piece cast in parts now says each casting's short cuts (`of_parts` has no measures, so it said none).
