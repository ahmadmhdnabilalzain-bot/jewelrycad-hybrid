# merge-b: stone settings, likeness and judging (branch claude/night-merge-b)

## State
- Merged: gaps-b a1cba7a7, audit-10 1bf67f73 and b9cc6092, lead branch up to 811cedf2.
- Folded V claw OFF (`cad/heads.py` FOLDED_V). Lead saw it: stays off. Eternity ring: taken.
- NOT merged: the stone-size warning on the hand-over, saved as handover/night/merge-b-stone-size.patch (its own
  unit tests and a render check passed; hand-over tests not run; `git apply --3way` to take it).

## Done on top of the merges
- Inlays refuse hexagon/kite/trapezoid/halfmoon again. Standing beads are no nicks. Opened claw ends are lofted from
  even points (the "nicks" were sliver triangles). Quick check looks for nicks. A customer job's judges see the
  underside (metal alone, named so). Source lines for audit-10's and gaps-b's pictures (own renders, looked at).

## Tests and numbers
- Merge 1: 191 of 191 run; reds fixed and rerun. audit-10 b9cc6092: 12 of 12 green (test_jeweller, test_render).
- On e3266ea9: test_pieces, bench/test_crevices, cad/test_bracelet_line, cad/test_bracelet_station green with
  render/.venv set up.
- Red: tools/test_ci_shards, "a shard needs 1500 s", same on the lead's tip (test_nonring_job_earring alone).
- Red: test_handed_over, identical on the lead's tip 811cedf2 alone: "OPEN: camera not proven ... 1.3% ... 1.3% allowed",
  so the report is finalizing, not done.
- Not run here: the rest of the ~356 files that reach a file both sides changed. The lead's full run covers them.
- test_v_claw volumes renewed since 4d781fa8 (claws, places, diameter, height same; arc within sampling noise).

## Open
- V claw: from the side a solid folded plate over the whole head; a goldsmith's is a slim wedge narrowing downward.
  Sizes in agent/skills/heads.md.
- fix-10: the closing judge offers no ACCEPT in a job; false-pass rate on real photos unmeasured; step 4 (bezel
  px statement), step 5 (reading marks unreadable parts), step 7 (new case set) not done.
- Stone size against the photo: stones_rim is not wired; threshold 3 % never tried on a real photo.
- `claw_head(band_w=)` is not passed by the end_heads, pendant and shank_star callers.

## Traps
- A worktree needs `cp -al render/.venv`, never a symlink. Test files run from their own folder with `python -P`.
- test_jeweller takes over 75 min under load; the runner scripts lived in the scratchpad only.

## Bracelets (line GLBR-0013, station GLBR-0020, tennis GLBR-0031), 1 January
- All three SIGN at 18k on 585a0db6: castable, 0 failing. Line 17.58 g, light saves 0.19 g (1.0 %). Tennis 29.43 g,
  light saves 0.76 g (2.4 %). Station 5.955 g, no light version.
- Merged lead tip (b43e2103): all six cast meshes and stones bit-identical, new held.gold_refusal [] on all six, so not
  re-signed. There: test_claws, test_shown_loss, test_sign_record, test_bracelet_line and _station exit 0.
- Thin under 0.25 mm: line standard one spot, 0.021 mm2 at (104.92, -1.02, -0.06); the other five files none.
- Stones at 170 mm: tennis 28 at 5.30 mm (photo 28). Line 21 at 7.48 mm (photo read 26: unproven). Clasp: none, said
  on the sheet.
- Builder: hinge axis lowered 0.33 (tennis) / 0.40 (line), frame lip wider, blunt corner under a hinge, basket seats
  at 0.023 (seat.py BASKET_FIT: at 0.02 they lay on claws' drop path, 17 pegs; at 0.025 facet turn 5.02 deg > 5).
- Why so light versions save little: station, `Design.light` is read by line.py only. Line, the marquise and princess
  links must stay whole (shown_loss sees the metal gone) and the rest gives 0.19 g.
- Coring: at 0.8 mm walls nothing (0.00 g both). At 0.5 mm walls an upper bound of 0.63 g line, 0.16 g station, in
  separate pockets of 7 mm3 at most, each needing an opening; not built.
- Box clasp per karat DONE (50d17d50): 18k cast as before (cast meshes bit-identical); 14k/21k/22k the tongue spring
  is made of 0.5 mm cold worked sheet in a slot of its cast plate, laser soldered, box 10 % over the shortest.
  Nine test files exit 0. Line signed at 14k: 14.48 g cast + 1.49 g made or bought, tongue "holds"; ONE failing:
  stones.count 20, needs 21 (photo 26 +-5). 21k, 22k not signed.
- OPEN: the longer box costs links at 170 mm. Line 14k/18k/21k/22k: 20/21/19/19 stones (needs 21). Tennis
  28/28/26/24 (photo 28, +-5). Stones on the clasp box would give room back; not built. Check not loosened.
- The hinged bangle still casts its tongue at every karat (box_clasp made=False).

## Thin bands on old builder outputs (scan, not looked at in a render)
- Real skin, small (holes <= 0.04 mm3): rg173 end_a (0.00), rg188 culet (0.03-0.08), H2 culet (0.04-0.06).
- Mostly covered by metal round it: rg173 end_b (size 4 partly bare), H6 seats (0.31-0.49), rg190 (0.36-0.45),
  rg230 (size 12 an exposed speck of 0.22, hole 0.00 mm3).

## Also
- Hinged bangle: two casting files, 0.3 inside each, 0.1 fit (our judgement). parts.pave_link's loose bottom eye mended.
