# making.yaml: what only the builder knows about making a piece

File: `agent/pieces/<id>/making.yaml`, beside the piece's `sign_off.json`. The working guide is drawn from the code and
from this file. Check it with `engine/bench/test_making.py` (it reads every piece's file). Write no weight, no file name,
no mm2 of a seam, no stone list: the code carries those, and the checker refuses them.

Names are the code's own: the names you give in `Piece.castings` or `Piece.parts` (`piece` where there is one casting)
and in `Piece.findings`.

| key | what it holds |
|---|---|
| `version`, `make`, `mirrored` | `1`; how many pieces the order is for; whether the second is a mirror |
| `only` (on an entry of `joins`, `drawings`, `wash_out`) | `light` or `standard`, for a part only one weight has; left out, the entry is for both |
| `title` | optional: the plain name of the piece, printed before its number |
| `names` | plain words for EVERY casting and every part not cast |
| `joins` | in working order: `put`, `into`, `how` (solder, laser weld, rivet, screw, press), `grade` (solder: hard, medium, easy), `where`, `set_by_eye` (what the worker judges by eye) |
| `drawings` | one for EVERY part not cast. Either `bought:` (a ready-made part, with all that is needed to order it), or `stock` {form: wire, sheet, tube, rod; metal; size_mm; temper}, `cut_mm` (not for sheet), `path` (wire: its centre line) or `outline` (sheet: closed), points [x, y] in mm, printed 1:1; `bends` [{say, radius_mm}] for every round bend; `how` (cut and bend, in order) |
| `wash_out` | `casting`, `where`, `way_out`: hollows to be washed before they are closed |
| `finish` | `polish`, `burnish_and_brush`, `before_joining`: lists in plain words |
| `close` | `how` it is opened and closed, and its figures |
| `warnings`, `tell_customer` | lists of sentences |

Without a drawing for each part that is not cast, the guide says it is not complete. A figure you do not have is left
out, never guessed.

## Example (earring Met 451068; the hook's path is its `LINE` from `shape.py`, at its signed size)

```yaml
version: 1
make: 2
mirrored: false
names:
  top: the ball with its tube
  upper cage: the upper cage
  cup: the pleated cup
  lower cage: the lower cage
  drop: the drop with nine beads
  "ear hook, drawn 21k wire": the ear hook
joins:
  - {put: drop, into: lower cage, how: solder, grade: hard, where: the foot of the lower cage in the middle}
  - {put: lower cage, into: cup, how: solder, grade: hard, where: eight bar ends in the lower rim of the cup}
  - {put: upper cage, into: cup, how: solder, grade: medium, where: eight bar ends in the upper rim of the cup}
  - {put: top, into: upper cage, how: solder, grade: medium, where: "the neck of the ball in the collar, the peg in its notch"}
  - put: "ear hook, drawn 21k wire"
    into: top
    how: solder
    grade: easy
    where: the hole in the top of the tube
    set_by_eye: "the side with the small disc between the two upper front beads is the front; the ring lies flat across the front, open end to the left"
drawings:
  "ear hook, drawn 21k wire":
    stock: {form: wire, metal: 21k yellow gold, size_mm: 1.0, temper: hard}
    cut_mm: 39.5
    path: [[0.0, 0.08], [0.7, 1.21], [2.35, 1.73], [3.9, 2.48], [4.9, 3.47], [5.69, 4.96], [6.0, 6.64], [5.93, 8.08], [5.49, 9.75], [4.71, 11.28], [3.83, 12.38], [2.49, 13.45], [0.9, 14.17], [-0.78, 14.35], [-2.13, 14.03], [-3.61, 13.18], [-4.84, 11.95], [-5.62, 10.71], [-6.22, 9.07], [-6.45, 7.37], [-6.32, 5.97], [-5.78, 4.41], [-4.77, 3.08], [-3.27, 2.09]]
    bends: [{say: the ring, radius_mm: 6.25}]
    how:
      - "Cut 39.5 mm of hard wire, a little longer is safe."
      - "File the foot to 0.68 mm over 1.4 mm."
      - "Bend it on the 1:1 drawing."
      - "Round and polish the free end: it goes through the ear."
wash_out:
  - {casting: top, where: the ball, way_out: "a bore 1.5 mm wide down through its neck, and the windows"}
  - {casting: drop, where: behind the nine ringed beads, way_out: a bore 1.7 mm wide at its top}
finish:
  polish: [discs, cup, the nine bosses, plain beads]
  burnish_and_brush: ["twisted wires and grains: no wheel, it takes the twist away"]
  before_joining: [pre-polish what a seam will hide]
close:
  how: "the hook stays open and hangs by its weight; 2.8 mm from the wire end to the wire across"
warnings: []
tell_customer: ["heavy, about 15 g an ear: short wear only", a support chain over the ear or a hair hook, "cast, not hand filigree"]
```
