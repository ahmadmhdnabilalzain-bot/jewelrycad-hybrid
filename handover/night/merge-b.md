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
- Merges: 191 of 191, reds fixed; audit-10 b9cc6092 12 of 12. Red then also on the lead's tip: test_ci_shards,
  test_handed_over (camera 1.3 %).
- test_v_claw volumes renewed since 4d781fa8 (arc within sampling noise).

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
- Light saves little: line marquise and princess links stay whole (shown_loss); no coring (lead: too little).
- Station: no lighter build. An unchanged piece, where the checker's hollowing finds nothing either, now gives the
  standard's own files in lightweight/ with "nothing to take out without it being seen or too thin" (54872cb8).
  Station order run: castable, 0 failing. test_bench_versions, sign_record, judge_pack, handed_over, jeweller_handover 0.
- Box clasp per karat (50d17d50): 18k cast as before; 14k/21k/22k the tongue spring is made of 0.5 mm cold worked
  sheet in a slot of its cast plate, laser soldered, box 10 % over the shortest.
- The box carries stones of the row below 18k, on a solid deck, drilled under each culet, a casting wall past the end
  stones. Line 21 stones at 14k, 21k, 22k (the order's). Tennis 28 at 14k, 21k; 27 at 22k (links too far apart at
  170 mm; said on the sheet). 18k cast meshes and stones bit-identical to the signed ones.
- Signed: line 14k castable, 0 failing, 16.86 g, light saves 0.16 g. Tennis 22k castable, 0 failing, 54.51 g, light saves 0.22 g.
- Rest by test only: 21k both, 22k line, 14k tennis.
- ff24ff92: end stones that reach into the clasp get a seat there (test_box_clasp_signoff, red since 31d67615, green).
- Both signed before the last lead merge (6ddcea03), whose judge changed; tests rerun after it, not the sign-offs.
- The hinged bangle still casts its tongue at every karat (box_clasp made=False); two casting files, 0.1 fit.
## Split seams and test times, 2 January (merged tree 63fc1efc)
- bench.split.seam: a part that turns 15 deg either way about its pin meets no metal = "free to turn: set by eye";
  facing from the casting's mesh.metadata['faces'], else "not stated". Open: a square post (fits 4 ways) reads located.
- Line test split in three (577, 273, 806 s alone). box clasp sign-off 803 s, test_split 832 s, split_rest 6 s: green.
## Thin bands on old builder outputs (scan, not looked at in a render)
- Small real skin: rg173 end_a, rg188 culet, H2 culet. Mostly covered: rg173 end_b, H6 seats, rg190, rg230 (speck 0.22).
- cad/test_bangle_signoff was red on the lead tip d93f8ea2 itself; the lead says reds mended it since.
