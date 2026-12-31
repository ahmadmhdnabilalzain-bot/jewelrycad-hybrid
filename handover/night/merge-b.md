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

## Bracelets (line GLBR-0013, station GLBR-0020, tennis GLBR-0031)
- All three SIGN in standard weight (castable, 0 failing, 0 open): line 16.681 g, station 5.956 g, tennis 29.53 g.
  Line and tennis on the clasp fix below; station on the lead merge before it (it has no box clasp).
- Box clasp 4.3 to 5.4 mm wide: its thickened base leaf strained 1.0-1.1 % (limit 0.6) and only a note said so. Now
  widened for the guide (line: 4.37 to 5.2). The sign-off still does not REFUSE an over-strained spring.
- Line and tennis set 21 and 23 stones at 170 mm; the photo readings counted 26 and 28.
- No light version of any: no hidden gold to take. Line bars 1.4 x 1.2 cannot hold two 0.8 walls; a trimmed underside
  was seen by shown_loss. Row 122 ("always offered") is NOT met for these.
- Hinged bangle: two casting files (model.Piece.castings); 0.3 inside each, 0.1 fit between (our judgement).
- MIN_GAP = findings.MIN_CLEARANCE. setter way-in follows the cut outline: rehearsal_r6 1 pear and r7 38 wedges go
  fail to pass; nothing goes pass to fail; glbr0031 unchanged.
- parts.pave_link: a slanted link's bottom eye hung free from 3.2 mm wide; mended, planted 2.4 to 4.0.
- Red, also on lead tip 74e26b9e: test_handover_fields "castings did not cross" (bench.Piece.castings is not packed in
  jeweller/handover.py: an agent-built piece loses its declared castings).
- Threaded links: split.py gives only mould-route remarks for these three ("one casting"; rubber mould shaded 22-32 %).
