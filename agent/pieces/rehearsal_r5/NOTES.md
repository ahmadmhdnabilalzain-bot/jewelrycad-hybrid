# rehearsal_r5: hinged hollow bangle with lion hinges, four-strand chains and a box clasp (18k yellow, 80 x 70 x 20 mm)

After the museum's "Bracelet with Lion Hinges", Metropolitan Museum 447083 (19.111.2), 19th century, public domain.
Judged against one photo (`photo.yaml`, the view called _1 here); the museum's other views gave the shape.
The rounds before 31 December built the ends as leaf collars. They are lion heads: only the other views show it.

## What each view told
| view | what it gave |
|---|---|
| _1, the judged one | lengths: neck rings 24.6, 41.1 and 48.9 mm along the line from the crown's middle, hinge axis at 32.3, line 57.9; a head 7.2 mm from ring to snout; open wedge between two snouts; clasp and chains |
| _0, _5, outer face | two rails side by side; 9 ruby cabochons a rail on the crown, 2 a rail on each arm; flat diamonds in lozenge frames between the rails, 10 and 2; twelve heads in pairs; six hinge knuckles, low |
| _2, _4, from the side | the head's profile: nose on top, face falling to a round jaw on a scooped foot; bead band between two plain rims; ribbed ear whose rim runs down to the foot; pin about 1.3 mm inside the middle line |
| _3, _6, the faces | falling almond eyes under heavy lids, narrow bridge, nostrils, a flat pear diamond on the brow in a closed setting, point to the rail |

**Guessed, because the photos are too soft:** the mouth inside, how many beads a row has, the ears between two heads, the
underside of the clasp, the thickness of any wall. The stones' depth is not visible: flat old cut assumed, 0.9 mm over the bed.

## How it is made
- `lions.py`: one head as one sculpted volume (masses, folds, beads last), used twelve times. Beads 0.40 across, 0.21 proud:
  polishing takes about 0.1, so 0.11 is left. The grid's steps are combed out of the mesh; the volume stays.
- `body.py`: crown and two arms, hollow, open towards the wrist. The heads' hollow follows their own skin.
- Hinges: 2.0 mm pin in a 2.21 hole, wall 0.9 (grade A for a bangle). Pin and wall are what keep the knuckle row from being
  lower than it is; the swing would allow more. Axis 0.8 inside the middle line: _1 reads 0.7, _4 about 1.3.
  Riveted: pin with a flower soldered on its front, cast flower laid over the back, end peened into it.
- `clasp.py`: the tongue in the photo is 3 mm long, and a spring that short strains four times what gold takes. So the
  spring is the front strip of the box's floor, 13.3 mm long, with a thumb tab beside the box (press towards the wrist).
  `test_clasp.py` closes the halves and measures: 0.25 mm bite, 0.33 % strain (leaf 0.45), limit 0.42 % **age hardened**. As cast it
  would stay bent: the hardening is not optional, and no soldering near the box after it. It will wear; say so to the customer.
- Delivered as photographed, clasp open. Chains and end bars are bought.
- Stones: cubic zirconia; rubies as red cabochons, the diamonds as flat old cuts in collets open behind (light, cleaning).
  Close crops of _1, _3, _5, _6: every ruby lies in flat sunk gold that shows all round it, thin raised bars between the cells, no
  collet. Crown 4 x 3, arms 3.4 x 2.7, clasp 4 x 3, read off the crops against the cell's width.
- Printers: 9 of 10 take the whole bangle, both weights; for the tenth it is too large. What was too fine (0.06 to 0.07) were slits
  between forms that only kissed and steps in the hollows, not ornament: sunk into each other or smoothed, pegs of the cleaning 0.
  Floors of the head's valleys are round, 0.07; its ridges are as they were. Small facets are merged at 0.0005 mm: at 0.001 they turned too far.

## Build and sign
`uv run python tools/sign_record.py sign rehearsal_r5`; one weight alone:
`PYTHONPATH=engine uv run python agent/pieces/rehearsal_r5/build.py <photo> <out> standard|light [pictures]`.
Clasp: `cd engine; PYTHONPATH=.:../agent/pieces/rehearsal_r5 ../.venv/bin/python ../agent/pieces/rehearsal_r5/test_clasp.py`.
