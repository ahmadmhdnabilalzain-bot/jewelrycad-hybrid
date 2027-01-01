# rehearsal_r4: hinged bangle with two beast heads and a chased ball (18k yellow, 80 x 78 x 22 mm)

## Read anew on all four museum views
- The band is NOT scrollwork: it is the beast head of the front, repeated and shrinking to the back. Every unit has a hooked
  crest with two rolled flames, two rolled horns with a ringed knob on top, a ribbed leaf between them, a feathered collar
  behind; on each flank an almond eye with cross-hatching and a feathered lid, beads, a lobed leaf, a volute.
  That is why both rounds of readers called the band wrong: it was drawn as spirals.
- Measured on view 3 (80 mm over all = 26 pixels a mm): from eye to eye about 13 mm; an eye about 6 x 4 mm.
- View 3: the ball carries a demon's mask on each flank (brows, round eyes, nose, open mouth, tongue), a fluted parasol
  and a stepped eight-petalled button on a neck. View 0 shows pierced curls round the parasol.
- The back joint: two narrow collars with a row of punched dots each, and a small barrel on the outside.
- Lost stones: view 0 shows three rubies and one empty collet; view 1 (black and white) shows the pair, collets empty.
- Outline read on view 3 with the width set to 80 mm: depth 78.5 (museum: 78), so the view is square on. Opening 51.8 x 39.1,
  NOT near round: the 78 holds the ball and its parasol. Band, relief and all, from
  the inner edge: 18 to 19 mm wide beside the ball, 17 at 40 deg, 14 to 15 at 90, 13 at 120, 11 to 12 at 150 to 170. Six heads a side.
- `chase.py`: the unit as heights on the unrolled tube (the original is chased sheet).
- The skin was melted by smoothing (0.5 to 0.84 mm) made for the facet check. rehearsal_r5 passes that check with a 0.045 grid
  and facets of 0.001, without such smoothing: sculpt one unit as a volume (`r5/lions.Clay`), repeat it scaled.

## Run
From `engine/`: `build.build(photo)` / `build.build(photo, light=True)` of `agent/pieces/rehearsal_r4/build.py`.

## The form
`tube.py` (oval, tube, six heads a side), `chase.py` (the head: a swelling body, then the forms that grow out of it), `beak.py`,
`rubies.py`, `ball.py` on `crisp.py`, `shells.py` (hollow). Own renders: `form_plain.jpg` (bodies alone), `form_carved.jpg`,
`form_pair.jpg` (front head and the second, view 3's camera above, view 0's below).
Read on view 3: the outline has valleys at 27, 58, 86, 107, 130 and 154 degrees from the ball, 2 to 3 mm deep, between the snout
of each head and its horns; the wrist's edge is smooth (0.3). The eyes stand nearly across the band (26 to 30 degrees off the
radius on heads 2 and 3), not along it. The ball sits 0.75 mm off the middle. The rubies of one head are 7.2 mm apart (view 0).
Ours against the mean of the photo's two sides: outline +0.04 mm, scatter 0.70; the photo's sides differ by 0.56 themselves.
Worst places: -2.0 at 82 degrees, -1.7 at 54, +1.6 at 106. 22.0 mm high (museum: 80 x 78 x 22).
Floors for the fine strokes: 0.55 mm apart and 0.2 deep (finishes.yaml: polishing takes up to 0.2; tools.yaml: a line wants 0.3 of
width). The eyes' net is deeper: measured on the smoothed surface, six eyes: 0.50 to 0.56 apart, 0.31 to 0.33 deep.
Eyes: brush or hand polish only, no wheel.
The photo's hatching is finer (0.47 front, 0.39 next, read by its frequency): the floor won.
The two halves differ: places by up to 0.16, eyes' lean by up to 4 degrees; surface 0.07 mm in the mean, 0.98 at most.
The crown of leaves carries 16 small ring collets: six show on view 0, 22.6 degrees apart, which makes 16 round; the back is a guess.
They stay empty, and sunk, not pierced. The fourth ruby is FILLED: its three sisters show what was there. Both go to the customer.
Back hinge (`hinge.py`), read on view 3: collars 2.1 wide, sunk dots 1.05 apart, slit 0.25; barrel 3.0 across (photo 2.85), axis 1.2
outside the collars, a slender curl each side 0.35 clear of it. Five knuckles, 9.2 long (length not seen: a guess), wire pin 1.3,
peened both ends (the photo shows an open end). A plate 1.0 thick with a 3.2 hole shuts each tube behind the slit.
Measured: each half one body, 0 mm3 shared, least gap 0.25, swings free to 40 degrees.
Clasp (`clasp.py`): the parasol's button is the pin's head (view 1: the twin has lost it, an open hole is there). The post, 1.6,
runs through the eye of the right half's tongue into a cap sunk in the ball's wrist side. Ball and left half are one casting.
Decided, not seen: the cap, its two spanner holes, the tongue. Button and post are one casting, thread cut with a die afterwards.
Tests (`test_bangle.py`, 6): one body each, nothing shared, swings free to 35 degrees, the pin stops it, the pin draws out.
Ruby tubes: seat 2.1 over the horn, bezel wall 0.5. Over all 79.3 x 78.3 x 22.0 mm (museum: 80 x 78 x 22).
Weight with everything in it: wall 0.9: 194.0 g; wall 0.65: 156.1 g (a fifth less).
True walls under 0.25 mm: 1 place, 0.044 mm2, before the two core holes (refused from 0.25); not read again since.
OPEN: the casting check counts 32 hot-spot feeders (limit 16), and thin edges of 0.09 to 0.18 mm where the heads' ends are cut round
the ball (9, -27, -2), (-8, -31, 7), (-8.5, -21, 7) and at the ball's foot. To mend before any signing. Not signed, likeness not read.
View 0's camera comes from the old build: for looking only.
