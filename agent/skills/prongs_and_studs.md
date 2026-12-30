# Skill: prong heads, baskets and stud earrings from a photo

Tools: `bench.rods` for the bars, `cad.heads.seat_cutter` for the seat, `bench.checklist` with `bodies=2` for a pair.
Worked example: `pieces/N6/build.py` (diamond studs).

1. **The camera from the piece's own points.** A prong head gives them for free: the prong tips sit on a known square or
   circle round the stone, the post lies on the axis, the stone's edge is a circle. Solve rotation, middle and scale by
   least squares from their pixels. A pair in one photo is solved together with one shared shape: two views of the same
   object fix heights that one view leaves open. Check: both scales agree within a few percent, no point off by more than
   0.1 mm.
2. **The size.** Without an ordered size, use the trade part in the photo: an ear post is 0.8 to 0.9 mm, a screw post
   0.9 to 1.0. Then snap to a stone size that exists (6.5 mm = 1 ct round). Write it down as a decision.
3. **Draw circles, not lines, over the photo:** the bar's true diameter at five places along each prong. The bar must fill
   them edge to edge. A thin middle line hides a prong that is 20 % too slim, and slim prongs make a cheap-looking stud.
4. **Rails:** two unknowns each (radius, height), two views, two equations. A rail seen only from the front looks
   right at any height.
5. **Behind the stone** (never in the photo): each claw runs on under the basket as one bar, bending in from its foot to a
   round button (a ball of 1.7 mm with a rim) that holds the bought post in a blind hole 1.2 mm deep. Keep it 0.4 mm
   clear of the stone's tip: a round diamond reaches 0.43 of its diameter below the girdle.
6. **Post, screw back and butterfly are bought**, shown in the 3DM on the findings layer, never in the STL.
7. **Order of work:** all bars as one filleted solid, then the seat cut with the stone's own shape, then the post hole.
8. **Draw closed, cast open** (stones set after casting): draw the claws or beads pushed over, as the photo shows them,
   then `bench.claws.open_claws(metal, stones)` for the file and `Piece(cast, .., as_set=metal)`, so the pictures keep
   the closed look and the sign-off weighs the cast one.

9. **Square posts with bars between them** (a box head, `pieces/N5/build.py::frame`): lay posts, bars and seat ring as one distance
   field (`bench.rods._join`), not bar by bar with a fillet each: those end in small Vs at every rolled edge, where no wheel
   reaches. Name every joint and its ends to `bench.fillets.check`.

Mistakes already made: front rail as wide as the stone, so that it showed as a gold ring round it (it sits just inside
the edge); post ball touching the diamond's tip (rule 5, found by the sign-off). Claws drawn as one
even arc where the photo has an elbow at the stone and a straight leg below it; arms laid over the claws' feet as extra
bars, which made four different lumps: one bar per claw from tip to button. Post without its thread
(`rods.threaded_post`, pitch measured on the photo). All found by a judge who had not built the pair.

Clip-on back for an ear that is not pierced: `worn.clip_back`, in `agent/skills/clasps.md`.

## Hinged closure on a sculpted hoop

Tool: `bench.hoop_closure` (its first page shows the run and names the source of every number). `cad.earring_hoop` is for
flat bands. Test: `python engine/bench/test_hoop_closure.py`.

1. **Build the tube first**, solid at both ends over `dims['solid_mm']`, then `closure(...)`, then `fit(host)`. Ornament
   goes on before `failures(hoop)`: it turns the arm to 90 degrees and names the angle at which something is in the way.
2. **Which end hinges.** Hinge and slot open at the back; `normal` is the front. Put the hinge at the end that is hidden.
3. **Room.** An ear lobe needs 3.6 mm of bare post. The tool refuses a gap that leaves less and says how many degrees are
   missing. A tube under about 2.7 to 3 mm thick has no room for the slot's walls: use a bought hinged hoop or a back post.
4. **Two castings and two bought parts an earring**: hoop, arm, drawn-wire post, pin. Say in the remarks: solder the post
   into the arm, rivet the pin, break the sharp edges, fit the snap by hand and do not polish the slot's neck (it is
   0.3 mm under the wire, joints.base.MIN_ENGAGE, and finishing can take 0.2 of it).
5. **Bought instead.** A bought hinged hoop brings its own tested snap; no row of `findings.csv` gives a snap alone to
   solder into a sculpted tube. Rows: `earring_findings.csv` `hoop_hinged_stuller`, `hoop_hinged_tube_stuller`,
   `huggie_stuller_20120`; they do not say whether the diameter is inside or outside.

**Cut or buy the closure.** Buy the hinged hoop when it is a plain round tube of 9.5, 12 or 15 mm whose tube is 2.25 or 3 mm wide; else cut it (`bench.hoop_closure` from a 2.7 mm tube, `cad.earring_hoop` for a flat band).
