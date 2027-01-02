# Next: gold kada met446732 (written 2027-01-02, 00:50 UTC)

**What stands.** Signed in both weights, b33cf4f7, built on the lead's tip 5409f8ba: 56.65 and 50.45 g, nothing failing. Casters 10 of 10. Printers: halves 9 and 9 of 10, light 10 and 5. Proven on the written files, both weights: one closed body each, a straight 0.8 mm wire passes the hinge, 90 degrees free, mouth 69.1 mm, pin keyed, ball unscrews. No hole where the photo has metal. Details: NOTES.md; how it is made: making.yaml.

**Judges on b33cf4f7 (2027-01-02): judge-5 and judge-3 both say, for both weights, SAME PIECE yes, LUXURY not yet. One joint list (from the lead).** Left/right = the build, seen from the front (the front museum photo 15_95_33_2 is mirrored against it).

MUST
1. CROWN, both heads: fields upside down. Photo: fine scales in the upper hollow right under the long leaf, loose diamond punch marks low near the lower leaf; ours the other way round: swap. (Judge-5 accepts the forehead scales, judge-3 wants the fields swapped: the lead decides, swap.)
2. NET: four-pointed stars with soft scallops; ours narrower with small teeth that run through the whole thickness: walls smooth, scallops fewer and softer, hole body back to about 0.95 (now 0.80, bars 0.81, open 48 %). Judge-5: length 2.6 to 2.7 and the 0.7 between neighbours match; the two long ends still blunt and round, taper them to a narrow tip; walls fluted all the way through, as if milled: smooth them.
3. MUZZLES: the rolled comma as a round proud boss of its own above the plate, both heads.
4. HORN about twice as wide as the photo's narrow S-roll, hides the brow: halve its width on both heads.
5. Light: 0.39 mm at (-2.3, 29.5, 0.7), left mouth's edge by the clasp, 0.47 mm2 under 0.4: to 0.5 (standard 0.44 near there). Clasp tube wall 0.49 all round: to 0.55.

SHOULD
- Left long leaf's tip cut off sharply. Square nick of 0.6 at the end of the left lower leaf filled. Wavy edge at the left snout gap. Left nose ring small, round, raised like the right one.
- Point of the hinge dish broken. Hinge side scoops (both outer sides) closed, as in the photo. Nostril deeper.
- Sheet: break 4 mm of 80 to 100 degree edge at the hinge dish and 6.6 mm on the wrist side by the hinge with a file.

GONE: pin turning with its ball, ringed disc, ear rays, hinge width, pegs, V cut. ACCEPT: scale size, net up to the hinge gap, clasp and hinge sound (75 degrees, 90 by judge-5). Hoop under 0.5: 3 mm2, was 48. Gaps 0.30 at clasp and hinge a little loose: fit at the bench.

**Open**
1. The joint list above. A first reading by judge-7 may follow, on the lead's page.
2. A corner of about 0.3 mm where the dish of the hinge's pin cuts the tube's skin (closure.jpg, right, left of the pin's head). Place: `hinge_sides`, the dish.
3. In close-ups the openings' walls look ribbed: the drawing's sides are 0.045 mm (`SIDE` in build.py), turning 8 degrees in the middle case. I took them for too fine to stand in the metal; judge-5 reads them as a fault, and that counts. Smaller sides cost facets (2.7 million now).
4. Light weight: a detail of 0.11 mm at (20.1, 22.5, 3.4) keeps 4 printers away. Not looked at.
5. 36 of 688 openings have a neck under 0.4 mm (4 under 0.35): a narrow gap is warned.
6. making.yaml is read by no tool yet: the guide (claude/night-how-made, engine/bench/how_made.py) has to take it.

**Commands** (repository's root; photos: addresses in NOTES.md)
- Sign, both weights: `python tools/sign_record.py sign met446732=view1.jpg`. 84 minutes alone, 8.5 GB; beside another heavy job it is killed (exit -9) and starts again.
- Proofs on the written files: `python handover/night/piece-3-tools/kada_written_files.py` (2 minutes). Every casting before signing: `kada_castings.py` (40 minutes). Close-ups: `kada_closeups.py` (4 minutes; its photo's path is written inside). Sheet and customer pictures: pictures.py (5 minutes).

**Traps.** After any change of the net: `bench.break_through.check` on the built metal in both weights; moving one opening closes one hole and opens the next, and its bars must stay 0.50. `GROOVE` is measured for this hinge; change `HINGE_MM` or `KNUCKLE` and look at the section. A clockwise outline makes an empty solid without a word.
