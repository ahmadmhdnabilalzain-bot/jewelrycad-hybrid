# Brief 03: Bracelets, bangles, cuffs

**Why:** the planner refuses every bracelet. The CAD for them is written on `claude/track-k-bracelets`
(pull request 387, 34 files) and was never merged.

**Do:**
1. Port that branch onto the base: `engine/cad/bracelets.py`, its tests, and the smallest call lines in the shared files.
2. Fix from `packages/D.md`: SURFACE-03 (closed bangle without an opening), SURFACE-06 (wrong number, size and shape of
   stones), SURFACE-26.
3. Cover: line and tennis bracelets, station bracelets, link bracelets (curb, cable, bar), charm bracelets, hinged bangles,
   closed slip-on bangles (a real, valid type: the hand must pass), open cuffs, braided and twisted bangles.
4. Size: wrist length or inner diameter from the order, including the clasp, so the closed bracelet has the ordered length.
5. Joints (hinges, clasps, links) come from brief 15. Use what is on the base now, keep your calls to one place, and switch
   when brief 15 lands.

**Test on** readings glbr0013, glbr0020, glbr0031, H4 (reading and photo only) and the bracelets and bangles of the benchmark.

**Ends when** each type above is built from a reading to a solid at the right length, with stones seated and counted.

**Handed over from the packages (2026-12-22):** `engine/cad/categories.py` is where a kind of piece plugs in: one row,
a `design` and a `build` function; copy the toy pendant in `engine/cad/test_categories.py`. An articulated piece declares
its number of cast solids (`cast_bodies`); `plan.to_mesh` drops pieces under 1 mm3, so small links need that rule per
declared body. `engine/final_check.py` has no inside size for bangles and no length for bracelets: add both. Hinges,
clasps and tennis links come from `engine/joints/` (brief 15). `engine/complex_seats.py` looks for the main stone at the
top of a ring head only: see brief 04.
`engine/nonring.py` `bracelet_target` (about line 227) takes the usual oval for every bangle and never reads the order:
the app sends "around the hand" in `length_mm`; the bangle must be that size.
