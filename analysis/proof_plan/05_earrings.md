# Brief 05: Earrings of every type, as pairs

**Why:** the planner refuses every earring.

**Do:**
1. Take the earring part of `claude/track-l-pendants` (pull request 389) into a new `engine/cad/earrings.py`; brief 04 ports
   the pendant part, so keep the two apart and share helpers by import once it lands.
2. Fix from `packages/D.md`: SURFACE-05 (post boss floats in hoops and hollow studs), SURFACE-20 (left and right of a pair:
   mirror the shape, never the lettering), SURFACE-21 (hoops become drop earrings), and the post part of SURFACE-27.
3. Cover: studs, halo studs, hoops and huggies (with hinge and catch), drops, dangles and chandeliers (jointed parts),
   climbers and cuffs, figure studs. Fittings: post for push or screw back, French hook, lever back, omega.
4. Always a pair (2 castings, or 2 sets of parts), same weight within a stated limit; state the weight of one earring and
   warn above the comfortable limit, with the source of the limit.

**Ends when** every type above is built from a reading to a correct pair, with posts fused to metal in every case.

**Handed over from the packages (2026-12-22):** plug in at `engine/cad/categories.py` (copy the toy pendant in
`engine/cad/test_categories.py`), with two cast solids for a pair. `engine/final_check.py` has no length check for drops
and hoops: add it. The main-stone search on non-rings is fixed in brief 04.
