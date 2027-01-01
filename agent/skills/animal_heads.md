# Animal heads for bangle and bracelet terminals

`bench.heads` holds five heads, each a form in its own frame (x forward, y the animal's left, z up, from the brow):
`panther`, `lion`, `ram`, `snake`, `dragon` (the dragon also serves makara-like beasts). Do not sculpt a head from
nothing: take the nearest one and adjust its landmarks.

## With a photo
    from bench import figure, heads
    PIXELS = dict(brow=(.., ..), browL=(.., ..), browR=(.., ..), nose=(.., ..), earL=(.., ..), jaw=(.., ..))
    rig = heads.fit(heads.species('ram'), cam, PIXELS, near=figure.place(cam, PIXELS['brow'], x=4), outline=HEAD_PX)
    work = [*hoop_and_collar, forms.Stroke(heads.head(rig), blend=.3)]      # the head as one Stroke, joined to the neck

- **Click 5 landmarks at least**, more is better. L is the animal's left, not the picture's. The names of each head:
  `sorted(heads.species('ram').landmarks)`.
- The head is first turned, sized and placed; then every clicked landmark is moved across its line of sight onto its
  pixel and the surface between follows. A hidden twin takes the mirrored move. Depth along the sight line stays the
  species' own: one photo cannot give it.
- **Read the two printouts.** `rig.place.miss_px` is how far the rigid head missed each click, `rig.moved` how far (mm, in
  the head's frame) each landmark was then bent. A large number in one place is a wrong click or the wrong side; a click
  more than a third of the head away is refused and named.
- `near` fixes how far from the lens the head is: the one thing a photo cannot say. Check the side view.
- **`outline=HEAD_PX`: trace the head's outline first; `fit` needs it and judges by it** (clicks land on their pixels
  whatever the proportions). It refuses, with the region and the mm, a head whose outline is more than 0.08 of its length
  from yours: click more landmarks there, or the head is another animal.
- The panther also takes traced lines: `lines={'slit': [...], 'lid': [...], 'bag': [...], 'crest': [...]}` (px).

## Without a photo of the head
    rig = heads.stand(heads.species('snake'), at=brow_point, forward=tube_end_direction, up=out, length_mm=14)

## The lion's mouth and mane
`from bench.heads import lion`; `lion.lion(mouth=20, mane=(lion.Row(...), ...))` gives a species for `fit` or `stand`:
`mouth` in degrees (0 closed, 25 roaring), one `Row` per row of locks, counted and sized from the photo.

## A head sculpted after sharp photos, form by form
Proved on the gold griffin (Met 324171): `analysis/night/griffin/method.jpg` shows photo, the same head smoothed and
patched, and the head made this way. Code to copy from: `analysis/opus_sculptor_griffin/` (`drawn.py`, `bodies.py`, `carve.py`, `sculpt.py`).

1. **One calm ground first.** Even the bare mass (0.5 mm), lay it on the photos' outlines, and keep it. Every form is measured
   from this ground, never from the last form. Patching form over form is what melts a head.
2. **Pick the way by the form**, not by habit:
   | the gold shows | make it as |
   |---|---|
   | low relief seen square on (brow, lid, cheek fold, shield) | heights drawn along traced lines, a taut skin solved between them (`drawn.py`) |
   | a ledge that hides its own foot | ONE traced line with its whole cross-section, not two traced lines: two cross at a slant and tear |
   | hair, feathers, ruff: forms that overlap | a body for each lock, roof-like in section, tip narrower and lower; joined with a valley of 0.14 mm (0.06 left saw teeth in the metal) |
   | a bowl behind a narrow rim (ear) | a crisp leaf, then the bowl carved along the photo's own sight line inside its traced edge |
   | plain faces that meet in an edge (crest, beak) | planes ruled between traced edges, put into the ground; no lines drawn on them |
3. **Nothing is smoothed afterwards**, but an edge radius of 0.035 mm. A crease must be broken by its true distance to the line:
   a break that hops from cell to cell leaves stairs on every slanting edge, and a finer grid does not cure them.
4. **Forms carry the outline outward.** Measure the finished skin against the outlines, put the miss back into the GROUND
   (spread over 2 mm, 0.25 mm at most, none at eyes and lips), then lay the same forms again. Easing the finished skin itself
   eats thin locks to threads.
5. **After each form look at all views**, also from below and behind: a row of tips under the chin was lost once this way
   and no side view showed it.
6. Two rounds without progress: change the way in the table, not the numbers.
7. **What made a strap, a crest and a hollow read** (photo, judged state, after: `analysis/night/griffin/ten_points_near.jpg`):
   - A strap that crosses two patches must be the very same line in space in both (trace it once, name its photo); two tracings break it.
   - Two traced lines must not cross inside one patch: the crossing makes a thorn. Let one end where the other begins.
   - Two faces that meet in a valley: ONE line for the valley, plus a soft line at half the width of each face. A taut skin alone sags.
   - A crest is one taut surface between its traced edges, not a stack of boxes; it must fade out before its own grid ends, or a step stays on the neck.
   - Locks need samples much closer than the grid (0.008 mm at cells of 0.07): at 0.05 each lock carried ripples.
8. **Where brow, valley, nose and beak meet, build one height field, not patches** (`panel.py`; photo, judged, after: `analysis/night/griffin/five_points_near.jpg`):
   - Planes first, each ruled between traced edges; lay them together and let the HIGHER one stand: the break comes by itself, crisp and in the right place.
   - A plane must stop where it meets the next (it lands on it within 0.3 mm); carried on, it stands beside it as a thin wall that only a side view shows.
   - Lines last: grooves are gouged into the finished planes. Their depth is measured, not guessed, by meeting the same pit's end in two photos.
9. **Look from straight below, always.** A lock that lies level had its steeper side flip half way along, which chopped it in two
   (`from_below.jpg`, before and after). The four photos showed nothing. One side for a whole lock, chosen from its mean.
10. **A row of locks reads by its outline.** Measure how deep the outline is scalloped, photo against clay (`scallop.py`; photo, judged, after:
   `analysis/night/griffin/fan_and_ruff_near.jpg`): equal heights gave half the gold's depth. Every second lock higher, its neighbour lower;
   below its middle each goes straight down into the head, or it hangs loose over a slit. A step at a field's edge is laid after the field.
   No two alike in width or height: a strict high-low beat reads as a machine. The tips fade into the neck.
11. **Hand work is a last layer of its own** (`detail.py`; photo and cast metal: `analysis/night/griffin/handwork_crest_ears.jpg`).
   Read every stroke off a photo: from, to, width, depth. Three tools, by what the photo shows:
   - *cut* (a drop): round floor, firm sides, pointed ends. A ball sunk along a line gave square ends and a halo: press the skin in instead.
   - *rib*: a narrow valley with wide shoulders, so what stands between two is a round rib. A plain wide valley reads as a stamped leaf.
   - *scoop* through a rim: a ball drawn along a straight line in ONE direction; following the skin's own direction tore the lip.
   - A stroke starts in an edge or fades out, no two ends stand in one line, width and depth vary a little (seeded).
   - Hammered skin: overlapping soft blows of uneven size and weight (up to 0.07 mm). Even cells with ridges look like a cut polygon net.
   - Even the coarse cells' steps by 0.04 mm before the finer grid, or they show as ripples.
12. **Judge the metal, not the clay.** The step to metal has its own faults: here a row of beads inside the lips (balls laid along thin places)
   and softened rays, unseen in every clay picture. Draw the sheets from the field that is cast. Let the hollow follow each cut, so the wall stays whole.
   A feather edge where a hollow breaks out is cut back, never thickened: added metal only moves the thin tip along (0.36 mm became 0.31). Even the cut face after.
13. **Forms right, but it looks like warm wax? Recut, do not remodel** (photo, before, after: `analysis/night/griffin/cut_before_after.jpg`; `arris.py`, `detail.py`).
   In that order, each on the finest grid and nothing smoothed after it:
   - *Planes to an edge*: gather the skin's directions until faces lie flat and turn suddenly, move the skin 0.1 mm at most. Leave out thin forms (rims, rings, locks): they fray.
   - *Hammer*: overlapping flats of uneven size, the deepest stands, so two meet in an edge. A small blow is a light one: three of 0.024 to 0.037 mm were refused as nicks, none since depth is kept to 6 % of the lesser half width.
   - *Hair*: a row of slanted cuts, steep above, long slope below. Raised bars, however exact, read as dark slots.
   - *Thin raised crease, eye ring*: a wire more than half sunk, laid last. At 0.17 mm it stood on a neck and the casting check warned; at 0.27 it passes.
   - *Flat plane on a tuft*: a wide ball, held to its own depth and reach. Left free it ate through both ears.
   - *Torn neck edge*: the wall keeps the casting floor; its end gets an uneven bevel on both corners and the photo's tears.
14. **What rounds an edge again is a later step.** Valley filling before the metal softened every ring and crease: fill first, cut after, and fill once more only away from strokes.
   Moves read off the outer skin must not reach the hollow's inside: there they left ledges 0.1 mm high (161 saw teeth; 15 once a move ends 0.35 mm from its own skin).
   Prove it with one section across a stroke, sculpt against the STL: here 92 % of a hair's relief and 91 % of a brow's stayed.
15. **Look at the metal in gold light, not only in clay** (`GOLD=1`, `seen.py`; photo, before, after: `analysis/night/griffin/rolls_and_cuts.jpg`). Gold shows what matt clay hides:
   - *A roll* is its own round body: crest line, two valley lines, a round tip that ends by itself. Valleys as lines cut into one sheet stay flat there.
     Higher crests need wider feet: too steep, the edge tears and fins stand up.
   - *Rows of cuts* are one relief: each groove as wide as the distance to the next, long and slanting, two rows meeting at a middle line. Short drops side by side read as stamped leaves.
   - *Small single marks read as faults.* A hard-rimmed facet or a heavy blow crossing a smooth cheek is a scratch to a caster: soften or leave out.
   - *Keep blows and edge-crisping off thin rims.* They took a rim from .41 to .16 mm; without them, and made stouter from inside, .26. Measure the rim after every mark.

## Before you judge it
- Mesh with `forms.solid(work, step)` at 0.09 mm at most (0.05 to 0.06 for the last build: locks and scales show teeth
  on a coarser grid). A step above 0.098 mm is refused.
- The heads are solid. Hollow a large terminal (`bench.hollow`) for weight and casting; `bench.quick_check` names thin places.
- Nothing here says the head is the photo's animal: that is the coarse look and the three readers (`agent/JUDGE.md`).

## Adding an animal
One file in `engine/bench/heads/`: tables of points, small functions that build from them through the `Rig`
(`block`, `faces`, `limb`, `ball`, `skin`, `cut`), and `SPECIES = Species(name, landmarks, box, forms)`; add its name to
`NAMES`. `bench/test_heads.py` holds every head to one closed body with its landmarks on its surface.
