# rehearsal_r1 log (minute 0 = photo on the bench, 2026-12-22 20:04:46 UTC)

- m1 photo fetched, sha256 matches, `uv sync` 16 s
- m2 guess: photo has a full background; `camera.photo_mask` needs alpha and `fit_ring` a plain band (here: swivel bezel, wire wraps, thick foot). No page for a face-on ring photo of this kind: camera built by hand (square-on, finger axis along the view)
- m4 missing page: swivel / pivot bezel. No tool in `engine/joints` for it; decided two castings + two pivot pins
- m6 missing page: what ring size means when the bezel hangs into the opening. Decided: the largest circle that passes (band to bezel underside, bezel flat) is the ordered size; proportions of the photo kept, so the ring is large
- m7 read: swivel signet, cartouche intaglio on top, crocodile intaglio (dark) on the front face, frame lines, two knob ends, wire wrap on both shoulders, plain swelling foot, no stones
- m5 built first solid (2 closed castings, 3002 + 3127 mm3). Tool: relief refuses field/levels one rule at a time (edge+foot, overlap, field off chart, stroke crossing a level), 4 rebuilds of 20 s
- m5 missing step: Blender is not installed by `uv sync`; METHOD/README do not send a hand player to agent/machine/setup.sh or render/setup.sh before look.render
- m10 first sign-off (237 s, 3.3 GB): 95.0 g, NOT castable: flow (heavy solid), detail 0.1018 > 0.1, overlap at the bezel (real: arm tube enters the bezel), band.closed 183 deg + band.width (the ring checks expect a round hole with band all round; a swivel ring's opening is oval and closed by the bezel)
- m16 judge reading 1 (three fresh readers on judge2): 0 of 3. All: crocodile WRONG, scarab WRONG; WEAK: sun discs read as rings, cartouche and bar thin, knob ends pointed, foot without its lengthwise crease
- m16 guess: relief.Level with a round edge does not make a dished disc (flat floor, reads as a ring); cut ellipsoids after `laid` instead
- m21 FIRST FULL RESULT. std 97.1 g, light 45.9 g, both NOT castable; readers 0 of 3 (judge2). Failing: ring.size +0.11 mm, band.closed, band.width, detail p95; light also a loose crumb. Sign-off takes 315 to 330 s per variant with two at once
- m29 judge round 2 (judge3): no reading passes; each has exactly one main WRONG (scarab drawn as two striped ovals), no other WRONG
- m29 root fix: dished hollows are now `bench.relief.dished` with a test; METHOD says to run render/setup.sh before the first look
- m35 judge round 3 (judge4): beetle and zigzag WRONG in two or more readings. Cause: a sunk sign with a bright floor shows only its edges; the photo's cuts carry brown patina. Fix: every sign a solid Level with `recess` antiqued
- m38 judge round 4 (judge5): 1 of 3; all three fault the central sign (smooth keyhole). Fix: hatched wing case, folded head. Fourth sign-off: ring.size now passes
- m50 judge round 5 (judge6): 1 of 3 (scarab in two readings, crocodile in one). Readers for this round ran on a larger model than earlier rounds. Shape frozen; final sign-off of it
- tool a jeweller should have had: a standalone per-casting detail report; the gate's "at" is the coarsest 2 mm cell, not the failing surface, so the detail fail could not be located from it
- m56 final sign-off of the frozen shape (350 s per variant): std 92.01 g, light 44.23 g, both NOT castable (detail, band.closed; light also band.width); notes written

## Rebuild with the three tools

- detail report: the shank was the coarse casting; finer shank mesh (896k faces), `detail` passes in both weights
- rectify: both discs were cutting into the cartouche ring (five judge rounds had not named it); every sign retraced on the flattened faces
- one-sign check (scarab, crocodile): both "weak"; scarab legs cut clear of the body again, as in the photo
- judge round 6 (three fresh readers, one same model in rounds 6 and 7): 3 of 3
- sign-off: std 92.40 g, light 44.61 g; NOT castable: band.closed, band.width (Order.swivel not in the engine yet)
- m145 base with `Order.swivel` merged, swivel declared, judge round 7 on that build: 3 of 3
- m155 sign-off with swivel: std 92.40 g and light 44.61 g, both CASTABLE

## Rebuild of 31 December 2026 (today's rules and engine)

- the old build beside the photo, same camera: faceted knobs, box too high, toothed strokes, black patina, straight identical wires
- camera read again: it looks down 20 degrees (all wires sag alike); shank, knobs and box re-read; outline against the photo's mask 0.94
- light in the photo falls from above and the cuts are dark at the top, bright below: discs, beetle and crocodile are scooped in, not
  raised. Faces cut from one depth map each
- the crocodile's eye was an invention: taken out
- engine fault: `nearest_casting` took the first of several castings whose box holds the point, so the bezel's patina was turned with the
  shank. Mended, with a test in `engine/bench/test_swivel.py` that fails on the old code
- first sign-off refused: finger size +0.33 mm. The foot's visible edge had been read as a point in the ring's plane; it is a round bar
- seen only from below: the foot was lumpy between traced points. One even swell now

## Second look, 31 December 2026: every printer, the box edge, the wire

- The 0.09 mm detail was a crack that closes to nothing between the arm's flat end and the knob's round foot. A low cushion on the arm's end
  fills it. A fill dropped from the knob itself made a sharp corner in front, where the photo is round: taken back.
- Two turns of wire that close on each other, and two cuts that meet on the face, left more cracks of 0.06 to 0.15 mm. Both skins are now
  closed with a ball (wire 0.13 mm, graver's nose 0.12 mm). All ten printers accept both weights; masses wanting a feeder 21 -> 8.
- The patina must follow the real floor of a valley: with the floors raised the old core showed as a dotted line.
- The two faint scratches beside the hooked sign are shallow and round-floored now, not deep V cuts.
- Box: camera 380 mm away instead of 520, edges read again: on the photo's edge within about 0.1 mm. Outline overlap 0.945.
- Wire: turns 0.12 mm (was 0.07) uneven, crowns up to a fifth lower or higher.

## Third build, 31 December 2026: what three judges found on 699397aa

Same piece 3 of 3 for both weights. Luxury: standard 2 of 3, light 0 of 3 (box open underneath, hollow broken into the pin holes).

- The core came through the wire under both knobs because the knob's neck was wider than the wound arm there. The neck is now cut to the
  room over the arm's end; the turns run round up to the knob, with a dark gap.
- Light box: a closed one-piece hollow instead of a plate. A soldered plate costs the same 3.4 g, about 60 mm of seam beside the engraving, and
  still needs a 2 mm way out. The two ways out sit in the end faces over the pins, where the knobs cover them.
- Light shank: the hollow leaves under the pin's bore, 0.67 mm of whole wall all round in both knobs (0.5 at first: the
  sign-off refused it against the wall declared; 0.8 put the way out so low that its rim ran out to a blade). The drain opened in the slanting edge
  of the knob and showed as a notch: the knob's foot now runs down to the wire as a rounded heel, in both weights.
- Wire: real round turns. Measured limit at 0.62 mm pitch: grooves of 0.25 to 0.30 mm all over cost either wires of 0.29 to 0.36 mm or
  valleys of 0.14 mm that one printer refuses. Built: 0.20 to 0.23 mm in the middle, 0.28 at most (was 0.09 to 0.15).
- The valleys looked toothed: the height grid stepped along the winding. Smoothed along the turn, not across it.
- Knob faces rolled over 0.35 mm; the foot's crease is a soft roll that runs in under the wire.
- Signs: tie and ring share one rough floor, snout ends in a point, crocodile's body round with uneven tail, beetle's lines deeper.
- Washers of 0.3 mm take the side play from 0.40 to 0.10 mm.
- The heel's tip ended in a valley and left a crack of 0.05 mm: it now ends on a turn.

## Fourth build, 31 December 2026: judge 4 on 5d1d948f

Same piece yes in both weights, luxury not yet.

- The tongue under each knob was our own heel, added to hide the shank's way out. Heel and hole are both gone: the ways out now lie on the pin's
  axis, the one place a knob covers at every quarter turn, and the bush that closes each carries the pin.
- Without the heel the old neck showed as ridges on the knob's flanks. Dome, foot and face are now one body, blurred by 0.28 mm: no crease.
- The first turn under the right knob pinched on the finger side. Where the winding runs into its level last turn is now set (WRAP_MEETS), on the
  side away from the viewer.
- The way down into the light arm: started too high it cut the pin's outer seat, too low it left a 0.38 mm lip under the bush. Now between.
- Standard: core in the bezel, 92.14 to 79.86 g; masses that want a feeder 7 to 3 (light 5 to 1).
- First signing refused: pin and bush had been given as one bought part, and that part cannot be put in from outside. Right: they are two. The swivel
  check then knew no bush; it does now (`Order.bushes`, the lead's word), each link held as a pin's seat is.
- Tried without a bush: a 2.4 mm pin in a 2.5 mm bore. Its bore left blades of 0.11 to 0.16 mm on the round knob. Taken back.
- Box edges 0.28 to 0.68 mm. Corners shaped apart from the edges kept a small flat; one ball for both has none. The border's groove loses under 0.1 mm at its outer lip.
- Sheet: both walls declared, so no open line; `split.sheet` leaves out the stone steps when a piece has no stones.
- The spec sheet's wall line read 0.61 mm at the light box's sharp solid lower edge; with the edge rolled over it reads 1.0 mm.

## After the judges' yes: papers only (castings unchanged to the last vertex)
- Bezel bushes closed at the inner end, with a vent. Open, they let a loose pin slide into the hollow box and free the bezel.
- The light sheet said the wire lies on a solid core: one sentence served both weights. It now gives the 0.65 to 0.7 mm between wire valley and hollow.
- Ream the holes to the tube (castings shrink); how a repairer opens the ring; only the finger keeps a face up.

## Fifth build, 1 January 2027: judge 5 on 6d9a8dbe

- Waves on the foot's front came from us, twice. The arm's detailed outline was blended into the foot's calm one over 1.5 mm of bare foot: the blend now
  ends under the wire. The lengthwise groove began at full depth within 0.3 mm of the last turn: it now comes up over 6 mm, and the foot sinks under
  the turn over 4 mm (was 1.9). Nothing is filtered. Kink of the surface along the foot, worst line: front 1.24 and 2.06 degrees to 0.26 and 0.29
  (left, right), back 0.52 and 2.77 to 0.21 and 0.09.
- The foot's stations were bunched beside the wire after the turns were leaned: spread evenly, or the spline waves.
- Left arm: the pairs of `SHANK_PX` slid along the outlines already read. Lean at the arm's middle, knob to foot: photo 43 29 25 13 5 -2 -5 -5 -10 -12,
  old 16 11 7 1 -4 -11 -18 -19 -20 -20, first try 37 34 29 20 12 4 0 -2 -4 -8,
  now 37 30 26 16 8 1 -4 -5 -6 -9 degrees. The hand's slow wave in the winding is redrawn when the foot's length changes and moves a reading by up to 5.
- The number of turns is now written down (WRAP_TURNS, 32.5 and 31.5, as before), not worked out from the arm's length.
- Leaning the top turns brought a valley to 0.63 mm from the light right knob's way down, under the 0.65 declared; the gate read 0.90 and passed.
  The way down bends 0.2 mm further out there (KNEE_IN_MM): thinnest 0.68 mm.
- A soft hump stayed right, 3 to 6 mm below the wire, front and back: neither groove nor blend but our traced points; the bar's bend went 3.5, 3.1, 4.4,
  3.1 degrees per mm there. The foot's seven rows are now the calmest run that keeps to the traced outline (least third difference of width, depth and
  middle): bend 3.9 to 3.1 to 3.5. Price: the bare foot's built edge lies 0.08 and 0.10 mm off the traced one on the average, 0.31 at most (was 0.04, 0.21).
- The right band's last turn stands twice in `SHANK_PX`. With it once the foot takes the arm's slope and the hump is back.
- Judge 5, D: the finger bore (radius 9.07) cut an oval 0.14 mm deep into the foot. Lowering only the oval's middle (0.185 mm over 9 mm) left a small hump on its left,
  seen in the stripes; 0.25 mm centred 4 mm further left and faded over 13.7 mm each way runs straight through. The wire is untouched, as the foot's length is.

## Sixth build, 1 January 2027: the fresh judge on 24c28898, and a third way out

- Winding ends: measured again on the photo, the judge is right. The last 9 mm of each arm now dip on the viewer's and the finger side (LAST_DIP_MM) and
  stand out more on the outer side (LAST_PROUD_MM). Upper turns as judge 5 left them: no reading there moved by more than 1 degree on the visible side.
- A plain sine dip squeezed the turns at the back; one-sided it does not. Steeper turns then lost their grooves on the finger side: the
  grid was smoothed along pure angle, across slanting turns. It is now smoothed along each turn as it lies.
- Chin: first try lifted the knob off the arm and bared the cushion; second left a beak. One round curve under the flat disc round the pin does it.
  At the pin the gap stays 0.40 mm: the washer and the bush sit there. It opens below.
- A flat disc of 1.2 mm showed 0.10 mm2 of the light knob's bush; 1.5 mm (the bush's own radius) shows none.
- Engraving: unevenness 0.006 mm over 1.1 mm, and walls drawn along their length; outlines overlap 99.7 % with the old ones, no sign moved over 0.014 mm.
- Foot disc: in the very middle it stood 0.01 to 0.05 mm into the largest circle, for the finger presses there. 21 degrees to the left it does not.
- The way down behind the chin: 2.06 mm round left 0.16 mm of wall. Ovals of 1.75 x 2.2 and 1.67 x 2.1 mm on a shifted knee leave 0.71 and 0.68.
- Right arm, finger side: the last row came out 51 degrees steep, photo 45; the dip turned 36 degrees (was 24) brings it to 48, the next two to 48 and 46 (photo 48, 46).

- First signing of this form refused, rightly: finger size 18.222 mm, ordered 18.14 +-0.05. The blend for D lowered the foot more on the left than the bore asks, and the
  largest circle moved there. Measured before with the nearest point only (18.16), which is not the largest circle: use `final_check.measure_band`.
  The foot's finger line is now the calmest line from wire to wire that stays outside the circle: 18.165 mm, no S-bend in the stripes.
- The same signing: one printer refused a groove of 0.15 mm at the left winding's end. The valley ball works on the unrolled winding; inside the bend the turns lie closer.
  A ball of 0.14 mm there (LAST_BALL_MM): narrowest groove 0.178 mm, all ten printers.
