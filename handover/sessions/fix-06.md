# fix-06: general body and shanks (branch claude/audit-06-cad-freeform, draft PR #553)

Stopped on the lead's hard stop, 2026-12-23. No test or build of mine is running; nothing is uncommitted.

## Finished hash and its tests
Code head `6aba2245`. Run with `PYTHONPATH=engine .venv/bin/python -P -W ignore engine/<test>.py`.

| Test | Last green at |
|---|---|
| cad/test_freeform | 6aba2245 |
| bench/test_ripple | 6aba2245 (code of its last change) |
| cad/test_freeform_function, test_freeform_blemish, test_pendant_build, test_shank_designs, test_seats, bench/test_general, test_bench_brief | e5d0e183 content (after it only a `pairwise` lint edit there; 4 split tests re-run) |
| test_bench, bench/test_stone_count, test_bench_side_by_side, quick_check, swivel, pave, stone_gap, flat_camera, tools/test_freeform_bench | 1392fe1e |

Not re-run after the sign-off changes `31dc51be` and after: test_bench, test_stone_count and the other sign-off tests. CI not run.

## All pieces, at e5d0e183 (41 sketches, 2 at a time)
Solid (9), blemish mm2: CB03 0.309, CB05 0.218, CB18 0.114, CB19 0.0, CB21 0.336, CB22 0.397, N1 0.395, N3 0.276, N6 0.0.
The other 32 are refused or stop. Before/after on 1392fe1e: only CB01, CB02, CB04 finished (unchanged); the rest not finished.

## Reds, last line
- rg154: refused, 3.602 mm2 at e5d0e183 (2.239 at b7004b53). See below.
- CB02, CB12: `less than 1.0 mm of metal stays around the hole` (CB02 the same before the split change).
- CB01 2.038, CB04 1.494: refused, the same before and after the split change.
- pavedome: `the body has no band over 76 degrees around the 17.3...`
- CB08: `no finger hole found in the sketch`; CB10, N5, neck10010, rg230: `walls of 0.35 mm would add ...` (these stop before
  the changed step).
- Refused, blemish mm2, **before-figure not finished**: CB07 34.744, CB09 7.082, CB11 6.056, CB13 0.615, CB14 24.886, CB16 0.892,
  CB17 1.504, CB20 3.674, CB23 3.543, N2 0.817, N4 3.038, N7 0.976, N8 12.842, fivestone 0.653, glbr0031 0.493, rg112 0.23,
  rg168 7.06, rg173 1.506, rg193 0.619, ring008 1.772, scrollband 0.608.

## rg154: what is known
- Its two rails' split is real design and must stay open. Now open 286-332 deg (it was filled 286-318: the far rail lay outside
  the hoop's width and the opening was dropped), open down to 0.4 mm, round end, then a groove fading over 1.5 mm
  (`engine/cad/freeform_function.py`: `_open_slots`, `_run_outs`, `SLOT_MM`, `RUN_OUT_MM`).
- Where the sketch's gap is 0.2-0.4 mm the lead's ruling puts metal and a groove; the blemish gate counts that as not in the
  sketch. Hence 3.60 against 2.24. No gate was changed. Open question: grade the run-out as a declared body, or leave it red.
- Also seen in cross-section: a ragged sloped face in the added band where the opening starts (inner side). Not looked into.
- The old "4.0 mm2 gap under the curl" was not a design gap: the sketch's shank stands 0.5-0.8 mm off the finger there.

## CB03
36.1 -> 0.11 (band declared, 058d692e; planted 0.05 step refused) -> 0.309 at e5d0e183. Still under 0.40; cause of the rise not
looked into. The report line now says the hidden underside is our choice. The photo shows a groove on the inner face the band
does not have.

## Rippled band
`engine/bench/ripple.py`, limit 0.03 mm: honest bands 0.000-0.006, a planted 0.05 wave reads 0.050-0.059. A wave longer than
about a third of the arc passes (0.1 over half the arc reads 0.030, three quarters 0.011): caught only with
`Order.plain_section`. Where the reading names `shank.plain`, a missing `plain_arc_deg` fails sign-off (31dc51be). **No finished
piece declares either field and no build passes `elements`, so on our rings the check still guards nothing.** Designers' files
(training_originals.zip) not run.

## Stone counts
Sign-off refuses a piece without `photo_stones` (`[]` when none are seen): bd8ffebf, callers fixed. Bench drafts writing
`photo_stones=None` is session 02's change.

## Next steps
1. Finish the before/after: run the 24 "not finished" pieces (rg154, CB12, pavedome among them) at 1392fe1e (`tools/freeform_bench.py one <sketches> <out> <id>`).
2. Re-run the sign-off tests (`engine/test_bench.py`, `engine/bench/test_stone_count.py`).
3. rg154: rule on the run-out; then the small patches under the head.
4. Put `plain_arc_deg` / `plain_section` into agent/pieces/rg230, rg193 `build.py` after looking at which arc is plain.
5. Fillet radius from the photo; rg193 rebuilt with the exact shank; FF-06 coarse draft. None started.
