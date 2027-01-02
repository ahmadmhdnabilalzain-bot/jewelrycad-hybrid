# fix-06: general body and shanks (branch claude/audit-06-cad-freeform, draft PR #553)

## Branch and hashes
- Last finished: `6aba2245` (code). Tested only as the table below says; sign-off tests are older than its last checklist
  changes. The lead had taken `1392fe1e` for the third tip and asked for the designers' files run before anything later.
- WIP: none. Commits after `6aba2245` are this handover only.
- `e5d0e183` split shank (rg154), `31dc51be` named plain band must declare its arc, then long wave and report wording.
- Base **not** merged since `1392fe1e`: the lead asked for `f58dbb43` (claude/eloquent-mccarthy-i5h0l3) before any
  all-pieces run counts.

## Tests
`PYTHONPATH=engine .venv/bin/python -P -W ignore engine/<test>.py`. CI not run.

| Test | Green at |
|---|---|
| cad/test_freeform | 6aba2245 |
| bench/test_ripple | code of 6aba2245 |
| cad: test_freeform_function, test_freeform_blemish, test_pendant_build, test_shank_designs; test_seats, bench/test_general, test_bench_brief | e5d0e183 content (then a `pairwise` lint edit; 4 split tests re-run) |
| test_bench, bench/test_stone_count, test_bench_side_by_side, bench: quick_check, swivel, pave, stone_gap, flat_camera; tools/test_freeform_bench | 1392fe1e |

Not run after `31dc51be`: test_bench, bench/test_stone_count and the other sign-off tests.

## Done
Photo stone count required at sign-off (bd8ffebf); exact lower shank, with taper (e1d22922, 599fffaf); ripple check
(1761442e); declared added band (058d692e); split shank kept open (e5d0e183); plain arc and long wave (31dc51be on).

## Wrong or weak
### All pieces, at e5d0e183 (41 sketches, 2 at a time)
Solid (9), blemish mm2: CB03 0.309, CB05 0.218, CB18 0.114, CB19 0.0, CB21 0.336, CB22 0.397, N1 0.395, N3 0.276, N6 0.0.
The other 32 are refused or stop. Before/after on 1392fe1e: only CB01, CB02, CB04 finished (unchanged); the rest not finished.

### Reds, last line
- rg154: refused, 3.602 mm2 at e5d0e183 (2.239 at b7004b53). See below.
- CB02, CB12: `less than 1.0 mm of metal stays around the hole` (CB02 the same before the split change).
- CB01 2.038, CB04 1.494: refused, the same before and after the split change.
- pavedome: `the body has no band over 76 degrees around the 17.3...`
- CB08: `no finger hole found in the sketch`; CB10, N5, neck10010, rg230: `walls of 0.35 mm would add ...` (these stop before
  the changed step).
- Refused, blemish mm2, **before-figure not finished**: CB07 34.744, CB09 7.082, CB11 6.056, CB13 0.615, CB14 24.886, CB16 0.892,
  CB17 1.504, CB20 3.674, CB23 3.543, N2 0.817, N4 3.038, N7 0.976, N8 12.842, fivestone 0.653, glbr0031 0.493, rg112 0.23,
  rg168 7.06, rg173 1.506, rg193 0.619, ring008 1.772, scrollband 0.608.

### rg154: what is known
- Its two rails' split is real design and must stay open. Now open 286-332 deg (it was filled 286-318: the far rail lay outside
  the hoop's width and the opening was dropped), open down to 0.4 mm, round end, then a groove fading over 1.5 mm
  (`engine/cad/freeform_function.py`: `_open_slots`, `_run_outs`, `SLOT_MM`, `RUN_OUT_MM`).
- Where the sketch's gap is 0.2-0.4 mm the lead's ruling puts metal and a groove; the blemish gate counts that as not in the
  sketch. Hence 3.60 against 2.24. No gate was changed. Open question: grade the run-out as a declared body, or leave it red.
- Also seen in cross-section: a ragged sloped face in the added band where the opening starts (inner side). Not looked into.
- The old "4.0 mm2 gap under the curl" was not a design gap: the sketch's shank stands 0.5-0.8 mm off the finger there.

### CB03
36.1 -> 0.11 (band declared, 058d692e; planted 0.05 step refused) -> 0.309 at e5d0e183. Still under 0.40; cause of the rise not
looked into. The report line now says the hidden underside is our choice. The photo shows a groove on the inner face the band
does not have.

### Rippled band
`engine/bench/ripple.py`, limit 0.03 mm: honest bands 0.000-0.006, a planted 0.05 wave reads 0.050-0.059. A wave longer than
about a third of the arc passes (0.1 over half the arc reads 0.030, three quarters 0.011): caught only with
`Order.plain_section`. Where the reading names `shank.plain`, a missing `plain_arc_deg` fails sign-off (31dc51be). **No finished
piece declares either field and no build passes `elements`, so on our rings the check still guards nothing.** Designers' files
(training_originals.zip) not run.

### Stone counts
Sign-off refuses a piece without `photo_stones` (`[]` when none are seen): bd8ffebf, callers fixed. Bench drafts writing
`photo_stones=None` is session 02's change.


## Pending, in order
1. Before/after: the 24 unfinished pieces on `1392fe1e` (`tools/freeform_bench.py one <sketches> <out> <id>`); done when
   no piece solid there is refused or stopped now.
2. Merge `f58dbb43`, re-run the tests above; done when all green on the merge.
3. Designers' files through the ripple check (release training-data-v1, `training_originals.zip` only; clean plain bands
   and arcs); done when "11 of 11 unchanged" (the lead's words) and the noisiest honest reading are reported.
4. rg154, the lead's ruling, in `engine/cad/freeform_function.py` (`_run_outs`) and `freeform_blemish.check`: declare the
   run-out as the CB03 band is declared. (a) zone only where the sketch's own gap is under 0.4 mm along the split line,
   computed from the sketch, never typed; 0.40 mm2 unchanged elsewhere. (b) in the zone, measure against: groove on the
   line within 0.1 mm, as deep as wide, fading 1-2 mm, no skin over a gap. (c) red tests: split filled flat refused; groove
   0.3 mm beside the line refused; zone stretched to a 0.6 mm gap refused. (d) sheet: "the split is closed below 0.4 mm
   opening, runs on as a groove; the photo shows it open to ... mm". Then its sign-off and five views (photo beside, split
   enlarged) to the lead. Still refused: the reason in one line.
5. `plain_arc_deg` and `plain_section` filled by the shared band builder, computed from the build where the band is really
   plain; only hand-built rings state them. Done when finished rings pass with them and say which arcs.
6. Fillet radius read from the photo (workshop rounding stays 0.15-0.3 mm), tested on rendered shapes of known radius.
7. FF-06 coarse draft: coarse and full give the same verdict on all pieces, or coarse only says "not yet", never "yes".
8. NOT rg193: session C is rebuilding it.

## Decisions and numbers
- Lead: split open down to 0.4 mm, round end, groove as deep as wide fading over 1-2 mm; inside follows the ordered size.
- `ripple.LIMIT_MM` 0.03, `STEP_MM` 0.035 / `STEP_MM2` 0.30, `RUN_OUT_MM` 1.5 (our pick within the lead's 1-2).

## Traps
- A foreground command stops at 10 min; bench/test_general alone takes 7-9 min. Run long things in the background.
- Parallel `sleep` calls overlap: wait with one loop at a time.
- Cached `*_placed.stl` files go stale; export a fresh one before drawing sections.
- Two bench builds fit in 15 GB (about 6 GB each); 41 pieces took about 1.7 h two at a time.

## Lost with this machine
Scratchpad only: sketches (`tools/freeform_bench.py fetch <dir>`), before/after JSON and renders (re-run `one`), the
cross-section script (section sketch and build in planes through the bore axis). rg154 views were **not pushed**: the
repo rules forbid committing renders; `one <sketches> <out> rg154` writes `<out>/rg154.jpg`. It is not the five views
the lead asked for, and no photo comparison was made.
