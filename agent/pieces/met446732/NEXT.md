# Next: gold kada met446732 (written 2027-01-02, 00:50 UTC)

**What stands.** Signed in both weights, b33cf4f7, built on the lead's tip 5409f8ba: 56.65 and 50.45 g, nothing failing. Casters 10 of 10. Printers: halves 9 and 9 of 10, light 10 and 5. Proven on the written files, both weights: one closed body each, a straight 0.8 mm wire passes the hinge, 90 degrees free, mouth 69.1 mm, pin keyed, ball unscrews. No hole where the photo has metal. Details: NOTES.md; how it is made: making.yaml.

**Open**
1. Likeness: no reader has graded THIS form. Show sheet.jpg, heads.jpg, closure.jpg, whole.jpg. The judges' earlier points are all drawn.
2. A corner of about 0.3 mm where the dish of the hinge's pin cuts the tube's skin (closure.jpg, right, left of the pin's head). Place: `hinge_sides`, the dish.
3. In close-ups the openings' walls look ribbed: the drawing's sides are 0.045 mm (`SIDE` in build.py), turning 8 degrees in the middle case. Not in the metal. Smaller sides cost facets (2.7 million now).
4. Light weight: a detail of 0.11 mm at (20.1, 22.5, 3.4) keeps 4 printers away. Not looked at.
5. 36 of 688 openings have a neck under 0.4 mm (4 under 0.35): a narrow gap is warned.
6. making.yaml is read by no tool yet: the guide (claude/night-how-made, engine/bench/how_made.py) has to take it.

**Commands** (repository's root; photos: addresses in NOTES.md)
- Sign, both weights: `python tools/sign_record.py sign met446732=view1.jpg`. 84 minutes alone, 8.5 GB; beside another heavy job it is killed (exit -9) and starts again.
- Proofs on the written files: `python handover/night/piece-3-tools/kada_written_files.py` (2 minutes). Every casting before signing: `kada_castings.py` (40 minutes). Close-ups: `kada_closeups.py` (4 minutes; its photo's path is written inside). Sheet and customer pictures: pictures.py (5 minutes).

**Traps.** After any change of the net: `bench.break_through.check` on the built metal in both weights; moving one opening closes one hole and opens the next, and its bars must stay 0.50. `GROOVE` is measured for this hinge; change `HINGE_MM` or `KNUCKLE` and look at the section. A clockwise outline makes an empty solid without a word.
