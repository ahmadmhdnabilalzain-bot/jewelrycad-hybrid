# rehearsal_r1: swivel signet ring

**Both weights signed (31 December 2026). No judge has seen this build**; three judged the one before it (699397aa), see Judging. Picture: `own_render.png`.

Photo (CC0, by Shonagon): [ring of Horemheb, Louvre](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b5/Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg/1280px-Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg),
sha256 `8112d3bb53531dded129cfcab13b3e6e1175ba57a434ce0b531bc8f45fb31203`. It stays out of git.

## What is built

Two castings, two pins and two washers, all in `build.py` (one builder, `light=True` for the light version):

- **Bezel**: rounded box. Upper face: the cartouche and its signs. Front face: the crocodile in its frame. Both are sunk as a
  seal is cut: one depth map per face, each cut a graver's rounded hollow that is shallower where it is narrower, so a line
  ends in a point or in another cut. Depth, floors and tail plates vary slightly (seed 747, the same at every build).
  Upper cuts keep a pale brown patina, the front a dark one, as the photo shows them.
- **Shank**: stirrup hoop, plain crescent foot with its crease, each arm wound with one round wire (0.62 mm pitch, grooves 0.20 to 0.23 mm
  in the middle, up to 0.28; turns nearly level, dipping towards the foot, end burnished down) right up to the bent knob at its top.
- **Pins**: 1.2 mm hard 18k wire, left 6.8 mm, right 6.4 mm, 1.3 mm bores, fixed at the outer end only by laser.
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
- **Lightweight**: both castings hollow and closed to the eye. Bezel: sides 1.2, ends 1.3, roof 1.75, front 1.65, floor 1.0 mm; one 2.06 mm
  way out in each end face, over the pin. Shank: 1.45 mm shell under the plain bar, one way out in each knob face, under the pin. The
  assembled ring hides all four. Round every pin 0.6 mm or more of whole wall over its full seat.
- **Closed hollow, not a plate**: a floor costs about 3.4 g either way. A plate needs some 60 mm of soldered seam beside the engraving and
  still a 2 mm hole. The price of the hollow: its core hangs on two ways out alone, so the caster must agree first.

## Measured on the build

| | before | now |
|---|---|---|
| standard, 18k cast | 92.84 g | 92.14 g, **signed** |
| light, 18k cast | 47.29 g | 51.29 g, **signed** |
| size | 36.90 x 13.36 x 37.67 mm | 36.95 x 13.36 x 37.67 mm |

"Before" is the build the judges saw. The light one is 4 g heavier: floor of the box, whole walls round the pins.

- Finger size 18.14 mm. Outline against the photo's: overlap 0.94 (the rest: shadowed inner edges, museum clips).
- Signs against their traces: each separate sign 0.77 to 0.99 overlap, no edge more than 0.04 mm off, nothing cut that is not traced.
  Cuts that run together in the photo (tie and ring, the beetle's parts, the hooked sign and a scratch) run together here.
- Swivel: both weights turned a full round in steps of 15 degrees, smallest gap to the shank 0.40 mm all the way, no overlap. Pins and washers
  0.05 mm free.
- Opening over the foot: 18.1 mm with the name on top, 16.5 mm with the crocodile; the box's edges pass 15.0 mm above it, so the ring comes
  off the finger to turn the box.
- Signs against the judged build: the same 21 and 2 cuts; overlap 99.8 and 98.7 %. Moved more than 0.02 mm: tie with ring, and the snout.
- Light against standard: no visible loss in the photo's view or along the axes.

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

Three judges on 699397aa: same piece 3 of 3 for both weights; luxury 2 of 3 for the standard, 0 of 3 for the light one. This build answers
their list (`log.md`); it has not been judged. The 3 of 3 of 22 December 2026 (older rules, another shape) does not count.

## What the sign-off says

- 10 of 10 printers and 10 of 10 casting machines accept each weight.
- Flow: standard 7 masses want their own feeder, light 5, none severe by our check. That check caps a mass at 6 mm and so understates the
  solid box (48 g, 23 x 13 x 10 mm): by our reckoning it is severe. Gates on the sheet; the light version is the safer casting.
- One place under 0.5 mm in both: 0.4 mm of gold between cartouche and border on the right, as in the photo. Named on the sheet.
- The pin sockets in the bezel are 1.3 mm wide and 2.6 mm deep.
- Rubber mould: 8 % of the skin is shaded from both halves; print it, or the mould maker cuts round it.
- Shank and bezel are declared as the two castings (`Piece.castings`), in both weights.
- Finishing: both castings are polished apart, before the pins; the hollow is not polished.
- Nothing has been cast.
