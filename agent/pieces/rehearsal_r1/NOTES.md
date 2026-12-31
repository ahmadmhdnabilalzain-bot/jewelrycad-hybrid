# rehearsal_r1: swivel signet ring

**Standard weight signed (31 December 2026). Light version built, NOT signed: one line refuses it, `hollow.drain`, read with the bezel
standing before the way out (see `handover/night/r1.md`). No judge has seen this build.** Picture: `own_render.png`.

Photo (CC0, by Shonagon): [ring of Horemheb, Louvre](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b5/Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg/1280px-Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg),
sha256 `8112d3bb53531dded129cfcab13b3e6e1175ba57a434ce0b531bc8f45fb31203`. It stays out of git.

## What is built

Two castings and two pins, all in `build.py` (one builder, `light=True` for the light version):

- **Bezel**: rounded box. Upper face: the cartouche and its signs. Front face: the crocodile in its frame. Both are sunk as a
  seal is cut: one depth map per face, each cut a graver's rounded hollow that is shallower where it is narrower, so a line
  ends in a point or in another cut. Depth, floors and tail plates vary slightly (seed 747, the same at every build).
  Upper cuts keep a pale brown patina, the front a dark one, as the photo shows them.
- **Shank**: stirrup hoop, plain crescent foot with its crease, each arm wound with one wire (0.62 mm pitch, turns lying nearly
  level and dipping towards the foot, end burnished down), a bent knob at each arm top.
- **Pins**: two 1.2 mm 18k pins through the knobs into 1.3 mm bores, soldered in the knob only and filed flush.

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
- **Lightweight**: bezel hollow and open underneath (sides 1.2, ends 1.3, roof 1.75, front 1.65 mm: 1 mm behind the deepest cut);
  shank a tube with a 1.35 mm wall
  that runs from knob to knob and opens in both flat knob faces under the pins (2.12 mm each): no hole in the foot, and the investment
  washes straight through before the pins go in. Each pin keeps its full bore over the outer 1.4 mm of the knob.

## Measured on the build

| | before | now |
|---|---|---|
| standard, 18k cast | 92.40 g | 92.85 g, **signed** |
| light, 18k cast | 44.61 g | 47.22 g, built, not signed |
| size | 38.33 x 13.40 x 36.56 mm | 36.90 x 13.36 x 37.67 mm |

- Finger size 18.14 mm. Outline against the photo's: overlap 0.94 (the rest: shadowed inner edges, museum clips).
- Signs against their traces: each separate sign 0.77 to 0.99 overlap, no edge more than 0.04 mm off, nothing cut that is not traced.
  Cuts that run together in the photo (tie and ring, the beetle's parts, the hooked sign and a scratch) run together here.
- Swivel: bezel turned a full round in steps of 5 degrees, smallest gap to the shank 0.40 mm all the way, no overlap (measured on the
  standard; the light shank only has less metal). Pins 0.05 mm free in their bores.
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

## Judging

No verdict stands. The 3 of 3 of 22 December 2026 was given under older rules, an older engine and another shape; it does not count.
The rounds are in `log.md` and in git.

## What the sign-off says of the standard weight

- 10 of 10 printers and 10 of 10 casting machines accept it.
- Flow: 7 masses want their own feeder, none severe. The shank's thickness is not graded (no finger hole along a world axis).
- One place under 0.5 mm: 0.47 mm (gold between cartouche and border on the right, as in the photo).
- The pin sockets in the bezel are 2.4 mm deep, 1.85 times their width.
- Rubber mould: 8 % of the skin is shaded from both halves; print it, or the mould maker cuts round it.
- Shank and bezel are declared as the two castings (`Piece.castings`), in both weights.
- Finishing: both castings are polished apart, before the pins; the hollow is not polished.
- Nothing has been cast.
