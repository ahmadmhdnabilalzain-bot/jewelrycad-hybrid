# rehearsal_r1: swivel signet ring

**Both weights signed on 1 January 2027, build e7b95b6e, nothing failing.** It answers judge 5's D and the fresh judge's four remarks, and gives the light shank a third way out; judges have not seen it yet. Cards: see Judging. Pictures ("signed" in them is the build before, 24c28898; "now, not signed" is this one): `own_render.png`,
`arms_photo_old_new.jpg`, `foot_photo_old_new.jpg`, `knobs_photo_old_new.jpg`, `engraving_photo_old_new.jpg`, `knob_before_after.png`, `foot_finger_side_old_new.png`.

Photo (CC0, by Shonagon): [ring of Horemheb, Louvre](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b5/Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg/1280px-Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg),
sha256 `8112d3bb53531dded129cfcab13b3e6e1175ba57a434ce0b531bc8f45fb31203`. The file stays out of git; four comparison pictures hold crops of it.

## What is built

Two castings and bought parts (pins, bushes, washers), all in `build.py` (one builder, `light=True` for the light version):

- **Bezel**: box with edges and corners rolled over at 0.68 mm, hollow in both weights. Upper face: the cartouche and its signs. Front face: the crocodile in its frame. Both are sunk as a
  seal is cut: one depth map per face, each cut a graver's rounded hollow that is shallower where it is narrower, so a line
  ends in a point or in another cut. Depth, floors and tail plates vary slightly (seed 747, the same at every build).
  Upper cuts keep a pale brown patina, the front a dark one, as the photo shows them.
- **Shank**: stirrup hoop, plain crescent foot with its crease, each arm wound with one round wire (0.62 mm pitch, grooves 0.20 to 0.23 mm
  in the middle, up to 0.28; turns falling to the right on the left arm as in the photo, end burnished down) right up to the bent knob at its top.
- **Knobs**: one blended body; the foot draws in to the arm's end and the turns of wire run on to its inner edge, all round.
- **Pins**: 1.2 mm hard 18k wire, left 6.7 mm, right 6.3 mm, 1.3 mm bores, fixed at the outer end only by laser.
- **Bushes**: 18k tube, 3.4 x 1.3 x 2.5 mm in each end of the bezel; light also 3.0 x 1.3 x 2.0 mm in each knob. They close the ways out of
  the hollows and carry the pins; those of the bezel are lasered in and declared (`Order.bushes`). A bezel bush is
  closed at its inner end (0.5 mm floor, 0.5 mm vent so that the hollow is not sealed): a pin whose weld fails goes 0.10 mm inward, not into the box; `build` refuses more.
- **Washers**: 2.4 x 1.3 x 0.3 mm between bezel and knobs: 0.10 mm of play a side instead of 0.40.

## How the photo is read

- The camera looks down 20 degrees and is rolled 1.7: the wires of both arms sag alike, and one knob sits higher.
- Scale, height of the finger axis, turn (26 degrees) and box height are solved from the box's three edges and the ordered size.
  The foot is a round bar, so its middle plus half its thickness is the finger side, not its visible edge in the ring's plane.
- Both engraved faces were pulled flat with `bench.rectify` and traced there.

## What cannot be read, and what is chosen

- The crocodile shows no eye: none is cut (an earlier build had invented one).
- The two faint scratches beside the small hooked sign at the left are cut as they look, as shallow scratches; whether they belong
  to a sign cannot be read. The signs are copied by outline; no reading of the name is claimed.
- The end of each wire is not seen. Depths of the cuts are chosen (0.2 to 0.75 mm). Back, ends and underside are plain.
- **Swivel**: the knobs grip the box's ends and leave no room to fix the arms to it, so it turns.
- **Ring size**: US 8 is the largest circle that passes (18.14 mm, crescent to flat bezel underside). Photo proportions are kept,
  so the ring is large and heavy.
- The border stands 0.36 mm (upper face) and up to 0.72 mm (front) inside the box's edges, 0.1 to 0.2 mm more than traced: the rim
  was thinner than casters take.
- **Standard**: a hidden core in the bezel, walls 2.5 mm, ends 3.4 mm: a solid 48 g block feeds badly. Shank solid.
- **Light**: bezel walls 1.0 to 1.75 mm, ends 1.7 mm; shank hollow, 1.45 mm shell under the plain bar.
- **Ways out**: on the pins' own axis, facing each other: 3.4 mm in the bezel, 3.0 mm in the light knobs (an oval from there into the arm, left 1.75 x 2.2, right 1.67 x 2.1 mm).
  Light shank also 3.0 mm in the foot's finger side, 21 degrees left of the middle, closed by an 18k disc 3 x 1.2 mm, lasered and filed flush.
  The rule asks for two of 2 mm. At 0, 90, 180 and 270 degrees the knob covers a disc of 4.1 mm round the pin, and only there; a bush fills each.
- The light shank's core is held at three points, the bezel's hangs on its two ways out: the caster must agree first.

## Measured on the build

| | 6d9a8dbe | signed before, 24c28898 | **signed now, e7b95b6e** |
|---|---|---|---|
| standard, 18k cast | 79.86 g | 80.49 g | 80.61 g |
| light, 18k cast | 50.67 g | 50.25 g | 50.33 g |
| size | 36.95 x 13.36 x 37.67 mm | 36.92 x 13.36 x 37.56 mm | 36.92 x 13.36 x 37.57 mm |

Castings only; the bought parts add 0.96 g (standard) and 1.30 g (light, 24c28898), 1.40 g now with the foot disc.

- Lower edge of the last turn against the photo's: left up to 0.63 mm too high, right up to 0.89, now within 0.10 and 0.21 mm.
- Light foot at the new hole: section modulus 38.0 mm3 with the hole open, 48.2 with the disc welded in all through, 59.4 in the middle of the foot beside it (standard 71.8).
- Thinnest metal round the light shank's hollow 0.70 mm, straight through, beside the right knob's bush.

- Foot's finger side: up to 0.19 mm lower, the calmest line from wire to wire that stays outside the finger's circle, so the bore cuts nothing; largest circle 18.165 mm (ordered 18.14, +-0.05). Light wall there 0.80 mm at its least (signed 0.82), beside the right winding; 1.14 in the middle (signed 1.08).
- Finger size 18.14 mm. Outline against the photo's: overlap 0.94 (the rest: shadowed inner edges, museum clips).
- Signs against their traces: each separate sign 0.77 to 0.99 overlap, no edge more than 0.04 mm off, nothing cut that is not traced.
  Cuts that run together in the photo (tie and ring, the beetle's parts, the hooked sign and a scratch) run together here.
- Swivel: both weights turned a full round in steps of 15 degrees, smallest gap to the shank 0.40 mm all the way, no overlap. Pins and washers
  0.05 mm free.
- Opening over the foot: 18.1 mm with the name on top, 16.5 mm with the crocodile; the box's edges pass 15.0 mm above it, so the ring comes
  off the finger to turn the box.
- Signs against the judged build: the same 21 and 2 cuts, overlap 100 %, none moved.
- Bezel holes, bush left out: none of the hole shows past the knob up to 40 degrees off the pin's axis, at all four quarter turns (before: 45 %
  straight on at 90 and 270). What shows straight on is the pin's bore, and the pin fills it.
- Pin's seat in the light knob: bush over 2 mm, then 0.6 mm of whole wall round the outer 1 mm.
- Light against standard: the signed form shows no loss. The form of now too, with the foot disc declared as lasered in
  (`Order.closed_by`); with the hole left open the check finds it.

## Rebuild

From the repo root, with the photo saved locally:

```python
import sys; sys.path[:0] = ['engine', 'agent/pieces/rehearsal_r1']
import build
from bench import checklist
pc = build.build('ring.jpg', light=False)
checklist.sign_off(pc.metal, pc.stones, pc.order, 'out', photo_stones=pc.photo_stones,
                   findings=pc.findings, plated=pc.plated, remarks=pc.remarks)
```

Run `bash render/setup.sh` once before any render.

## Open question for the customer

Are the other two long sides engraved? The photo does not show them; they are plain here.

## Judging

Three judges on 699397aa: same piece 3 of 3 for both weights; luxury 2 of 3 for the standard, 0 of 3 for the light one. Judge 4 on 5d1d948f: same
piece yes, luxury not yet (tongue under each knob, holes in sight, box edges too sharp). Judges 4 and 2 said yes to 6d9a8dbe. Judge 5 on it: same piece yes, luxury not yet: waves on the foot's front under the wire, the left
arm's turns too level, the right band's last turn short on its inner side. Judge 5 on 24c28898 closed those; left was D, the oval the finger bore cut. A fresh judge on 24c28898: same piece
yes, luxury not yet, in both weights: winding ends, flat on the finger side, chin under the knobs, rough groove walls. The form of now answers that card and has not been judged.

## What the sign-off says

- 10 of 10 printers and 10 of 10 casting machines accept each weight.
- Flow: standard 4 masses want their own feeder (shank 1, bezel 3), light 3 (shank), none severe. Gates on the sheet.
- Walls round the hollows: declared 0.8 mm (standard) and 0.65 mm (light), both held.
- One place under 0.5 mm in both: 0.4 mm of gold between cartouche and border on the right, as in the photo. Named on the sheet.
- Rubber mould: 18 % (standard) and 41 % (light) of the skin is shaded from both halves; print it, or the mould maker cuts round it.
- Shank and bezel are declared as the two castings (`Piece.castings`), in both weights.
- Finishing: both castings are polished apart, before the pins; the hollow is not polished.
- Nothing has been cast.
- Finished whole, before polishing: standard 81.58 g, light 51.73 g: castings plus 0.96 g and 1.40 g of pins, bushes, washers and the foot disc.
