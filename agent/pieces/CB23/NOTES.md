CB23, diamond floral cluster bracelet, from one 805 px product photo in 3/4 view. No paid call, nothing sculpted.

1. Counted on the photo: clusters of five (one large round, two small rounds, two marquises in a V), 25 round the loop (read through the camera fit; the far side is not countable stone by stone). 125 stones.
2. Camera: one pinhole fit of a flat loop of 25 units to the photo's silhouette (IoU 0.75) and to the stone centres picked on it (median 7 px, worst 20 px on 805). Stone centres alone gave a flattened loop with the wrong far side; the silhouette term fixed it.
3. Read in mm at a length of 180 (17 cm wrist + 10): rounds 4.2 and 2.8, marquises 6 x 3. The middle stone stands 0.7 above its four neighbours; the marquise axis lies 30 deg behind the cross direction; marquise tips reach into the next cluster.
4. Cluster: five open four-claw baskets (cad.bracelets.seat.basket) on flat arms from one narrow spine. Every seat and a setter's opening (0.482 x stone width over the girdle) are cut through the whole cluster, so no neighbour's metal stays in a seat.
5. Links: 23 cluster links on riveted pin hinges (joints.hinge, 5 mm long, three knuckles), axes on the 180 mm circle. A 4.2 mm hinge is too short for three knuckles.
6. Clasp: joints.box_clasp, 5.5 wide and 4 high, box and spring tongue with a safety, under the two clusters that face away from the camera. Those two clusters are cast with the box. Nothing of them goes below the box's top wall, so the spring is free.
7. Setting: cz, set by hand after casting. The stone plan lists tool and seat per size.
8. Versions: one. Standard is 49.9 g cast in 18k white. Lightweight is not delivered: lighten finds "no lighter safe option than recommended" (248 s, peak 5.4 GB).
9. Cost: build 16 s and 2.7 GB; a full sign-off about 35 min.

Traps met, in the order met:
- Claw tips closed over an absent stone are refused ("cut for casting in place"): cut the setter's opening on every stone, after all baskets are joined.
- A moving body's clearance made by shifting it along the three axes leaves slivers on slanted faces and between thin leaves: shift it in 26 directions, half the gap and the whole.
- Each hinge declares (side a, side b) and (side a, pin) in that order, or the holds check reports the links coming apart.
- joints.box_clasp has its mouth at the origin with the box at -Y: get the sign wrong and a hinge side touches nothing.

Still different from the photo (an independent judge: same piece NO, close):
- The inside of the far band shows flat spines, hinge knuckles and the plain clasp box; the photo shows a crowded underside of settings.
- The clasp is a smooth box; the photo's is slimmer, ribbed and lies between stones.
- Claws are longer and sharper than the photo's small beads (shared basket code, not changed here).
- The photo's marquises are a little plumper and their tips rounder.

Not done or not proven:
- Gap box to tongue is 0.13 mm where the clasp is designed with 0.3 (the clusters on the box take some of it). It passes the 0.1 assembly floor; the sign-off notes it.
- The clasp passed joints.failures and safety_failures on its own, at 5.5 mm wide, but not with the clusters on it.
- How the bracelet lies on a wrist was not simulated: the hinge axes lie on the circle, that is all.
- No file has been printed or cast.
- bench.versions.two_versions was killed for memory in one process (cgroup, 9 GB) after the standard sign-off; the two steps were run separately.

## Next (2026-12-22 20:10 UTC)
This section replaces items 3, 8 and the list of differences above, which describe the first build (49.9 g).

**Tally on the judge card (agent/JUDGE.md): 0 of 3**, twice. Round 1 (38.0 g) and round 2 (38.3 g) are both signed
**castable**; round 2: 4 printers and 10 casting machines say yes, thinnest wire 0.33 mm, one feeder-mass warning on the
clasp box. No lightweight: "no lighter safe option than recommended".

**Readers named (main, WRONG):** the loop's opening from the photo's camera (3 of 3 both rounds); band too wide (2 of 3, then
1 of 3); stones spaced apart (2 of 3, then only weak). Weak: claws, a ribbed clasp too bold, far side's open lattice.

**Now:** 125 stones in 25 clusters, length 180; rounds 4.1 and 2.8, marquise 5.9 x 3.1; clasp reeded, shallow. Camera (805 px
photo): turn (0.1486, 0.0784, 0.8093), distance 904.8 mm, 12.00 px/mm, centre (412.8, 406.9); the loop lies as an oval of
long/short 1.417 in the photo. Band at mid-length: claw tip to claw tip 134.8 px against 134.6 in the photo.

**Tried, did not work:** matching "the white opening". The photo's cut-out encloses no background between the strands: what
fills it is the far strand's inner face, soft with depth of field, and readers take it for white. Ratios of the outer
envelope within 5 % did not show the fault either. Region-between-strands IoU went .69, .74, .79 over three builds.

**Running:** one more geometry round (far strand calmer and narrower as seen, clasp flatter); depth of field for the bench's
pictures (`bench/lens.py`, on this branch, unfinished).

**Next step:** judge the new build through the photo's lens (`judging.pack(.., fit_lens=True)`). If two rounds bring no gain,
stop and report.

**Trap:** `bench.piece.as_photographed` gives stones to the neighbouring link on this piece (6 to 8 stones, up to 1.1 mm);
pose each stone with its own link before any picture that is judged.

**21:00 UTC:** third geometry build, 45.1 g (link backs closed; +7 g), not judged; sign-off queued. Far/near fine detail:
photo 0.13, build 0.94; blurring the render 2 px (measurement only) matches the photo's far strand. Region IoU 0.81, band
width and loop length within 0.2 %. To be judged through the lens.

**21:03 UTC:** nothing new judged. Running: CB04 full sign-off of the rebuilt-plate build, then CB23's; the mane and band
re-carving (CB04); the depth-of-field work (its newest edits are not on this branch yet). From the coordinator: record each
card verdict with `bench.judging.record`; done = card pass and a castable lightweight version, or the tool's reason.

**21:35 UTC:** third geometry build signed off: castable, 45.1 g metal cast, 6.7 g stones, printers and casters say yes. Not
judged (waiting for the depth of field). Lightweight run started. **Next:** judge through the fitted lens; it is 7 g heavier
than the build before (closed link backs), so give that back if the readers gain nothing from it.

**Lightweight, third build:** the tool says "no lighter safe option than recommended" (285 s).

## PASSED (2026-12-22): castable, and the card says same piece, 3 of 3 (round 4)

- Third geometry build: castable, 45.1 g metal cast, 6.7 g stones. Lightweight: the tool says "no lighter safe option than
  recommended". Verdict in sign_off.json.
- Picture A was drawn with a fitted lens: "in focus at 637.6 +- 3.9 mm, opening 14.66 +- 1.72 mm, off by 0.73 px of blur,
  even softness 2.0 px". B and C were sharp, as always.
- What the pass rests on, and what it does not show: the lens is calibrated on one other ring with one kind of fault, and
  this build was not read with a sharp A, so the gain of the lens and of the third geometry round are not told apart.
  One of the three readers enlarged crops of picture A, against "open no other file"; the other two alone are enough.
- Still named: backs of the links read as flat plates with drilled collars seen through the opening (2 readers), thin slots
  between clusters on the front, fine claws.
