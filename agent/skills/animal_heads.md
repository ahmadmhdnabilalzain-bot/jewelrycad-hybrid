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

## Sculpting a head after several photos
Worked example: the ram, `analysis/opus_sculptor_ram/` (`clay.py` the tools, `form.py` the forms); proof, photo | before | after: `analysis/night/ram/before_after_1.jpg`.
- An outline within .1 mm says nothing about planes. Look at the clay in the photo's own light (`checks/kit/stage.py`) with the photo's outline over it, close up, in every view.
- Brow, socket and tear gutter are ONE job, solved in all views together. Draw the brow's edge and the gutter's floor in two photos each: where their sight lines meet is the true depth
  (they missed each other by .01 mm; the floor lay .65 to .9 mm under our smooth cheek). Then one ruled plane from edge to floor (`face` in `form.py`) makes shelf, socket and gutter at once. A crease cut into a smooth cheek never did. Proof: `before_after_1.jpg`, rows 10 and 11.
- A flat cut meant for one form (`Clay.facet`) also cuts whatever stands before it: the disc's flats had sliced the cobra's neck. Give it a reach (`within`).
- Eye: one domed ball that stands out past the cheek (.45 mm here), a lid fold along its top, a cut above it and in front only; below and behind, ball and cheek meet softly. A cut all round reads as a set stone, a flat lens in it as glass,
  a bead on the floor of a punched socket as a loose egg. The tear duct is a narrow uneven line. If it looks like a wide scoop, the brow's fold lies under it: make the fold shallow (.3 mm) at its source, filling it afterwards left crumbs. Proof, photo | before | after | gold: `analysis/night/ram/eyes_recut.jpg`. Brow: a crease, firm only to its corner. Muzzle: a proud pad between two channels.
- Clay grey hides what gold shows. Before you show a head, look at the plain skin in zebra stripes (`checks/kit/stripes.py`): a stripe that kinks or pinches is a fold line or the edge of a flat. Melt fold, rim and the flat between them in ONE wide pass before anything is cut there
  (`CALM` and `face` in `form.py`); ironing after a cut (nostril) made new facets, a broader swell there did not. Proof, before | after: `analysis/night/ram/stripes.jpg`.
- A nose bridge must roll into the cheek. Rings through few points leave a ridge down its whole length: take the section's first four waves (`even` in `form.py`).
- A flat facet between two guide lines: hold its direction from where they still lie apart (about .7 mm). Where they run together the direction spins and cuts a gash.
- Prefer moving the form's own curve to cutting or evening it afterwards: a late cut, or bringing the skin to a line (`Clay.meet`), left creases far from the place meant.
- A horn: trace its ridge and inner edge too, not the outer outlines alone, and fit all lines in all photos at once (`arms.py`). On a foreshortened arm the outline is not the section's own width.
- Where two photos ask for more than an oval gives, the section is squarer: pare it with a flat.
- A hole seen from two sides: fit its axis as well as its place. The ram's opening went from .18 to .03 mm.
- Where two parts were soldered do not pile up blocks: let a ball roll round the joint and fill what it cannot reach (`Clay.weld`), then cut the bowls. A soft union must not lower the field far from the skin, or the ball fits nowhere and leaves a block. End the fill behind something, never on bare skin.
- Smooth only the bare mass, before forms are laid on it.
- Two cuts that meet leave a kink: make one cut whose width and depth change along it (eye into tear). A cut beside a ball must lie on the ball, or a thin rough sliver stays between them. An eye needs the cut ALL round: brow side deep and dark, cheek side .2 to .3 mm deep and .24 wide with a crisp rim; without it the almond melts into the cheek. An eye that pokes out is set back at its top only, its lower edge stays (proof, photo | clay | gold: `analysis/night/ram/round3_eyes.jpg`).
- A nostril reads dark when it is narrow and deep, not when it is wide. But two deep ones leave the tip of the nose on a neck that freezes first: run the casting check on the sprues after it, in more than one order of uniting them, and set a feed under the jaw (proof: `analysis/night/ram/round3_fringe_nose_ear.jpg`; ram 1.6 mm deep left 1.2 mm3 unfed, 1.08 deep at most .8).
- A blur shrinks a form (a horn tip lost .8 mm). To take out wrinkles only, blur twice against itself, 2G - GG (`Clay.soften`), before the form is laid.
- An animal's ear is a pointed leaf, not a spoon: V fold at the head, upper edge overhanging, lower edge thin, tip filed in small flats (`Clay.bowl`, `Clay.facet`).
- Smooth an edge last, after every place traced in a photo has been hit. Then compare the widths again: the cobra's hood had lost .4 mm unseen.
- A leaf whose mouth closes to a point under its roll is not one section: pare the lower lip back, cut the bowl, then lay the roll on as a cord that starts deep inside the form. Bulges put into the section itself gave a beak, twice.
- A ramp with a hard start or end in a form's middle line shows as a fine ring round it in the polish. Ease both ends.

## The fine detail: ribs, rungs, hair (ram: `detail.py`, `ribs.json`; proof, photo | clay | gold: `analysis/night/ram/detail.jpg`)
- **A line ends IN something (rim, cord, edge) or fades out. Never a free round-ended bar.** Bars with round ends lying on a smooth floor were the first thing two judges called "pressed on by machine".
- **Cut lines vary as a hand does:** way, spacing, depth, length by 5 to 15 %, seeded, so every build is the same (`hand`: a smooth curve through random values; steps or kinks in it show as creases).
- Ribs side by side (ear, ladder, hair): not line by line but one height map read in the photo's own pixels (`painted`): number of the rib = a smooth function of x and y, a wave over it, a mask to the rim. They touch by themselves and end where the mask says. Even the added height by one or two grid cells: the sight lines jump by part of a cell, and `locks.finish` turns that into rows of beads on steep ribs. Look at the finished metal at 10 times, not at the field. A straight step turns over at least two cells of the grid: .15 mm high in one cell came out as 103 saw teeth.
- See which part stands and which is sunk before you cut. Rungs stand up between low ground and grow out of both cords; sunk slots read as vents. Round bars on a flat ground, not a sine.
- Horn: a full horn with narrow cuts and broad low ribs, not a hose. Shallow where the horn is outline (measure the teeth on the silhouette: .06 mm here), crisp on the faces, on to the tip, a raised cord where they meet the plain face.
- Lay it as a layer over the finished form, reading the form's own skin: then a form that moves again costs only one more run.
- Ribs on a horn: unroll every photo on to the horn (mm along, angle round) and even out the light (local mean and contrast). Set one seed per rib by hand and let each line find its own dark valley
  (dynamic programming across the strip). Then smooth the tilt from rib to rib and space them evenly at the photo's own count. Lines counted between a few guides ran in waves of uneven width; these do not. Proof: `analysis/night/ram/detail.jpg`.
- Open each cut as far as the next crest (`cord` in `detail.py`): ribs read as round cords. A narrow cut on a full horn reads as a scratch.
- Where ribs stop under an ear, mask by the ear itself. A straight guard band left a bare patch and a row of cut-off ends.
- Read a guide curve between its points, never at the nearest one: jumps of .02 mm show as beads in the polish.
- Measure across the skin, not in space: drop each grid point on to the skin first, then take its way to the line. Otherwise ends turn square and tight corners get specks. Where two lines meet let the stronger count.
- Mask by where a groove lands: horn grooves came through a thin ear on to the floor of its bowl.
- Depth and pitch come from casting, not from the worn original (.03 to .1 mm deep): rounded cuts .1 to .2 deep, at least .18 wide at half their depth. Where the photo's pitch is finer than gold holds, take fewer and write it down.
- Grid .045 mm for the detail; the form itself may stay at .1.

## A hollow head beside solid horns
`metal.py` of the ram. A room that stops at the skull's bare skin leaves a thin wall against thick roots: 29 abrupt steps, 11 feeders. Let the room run on towards the roots and close gently
(at most 1 mm of depth for each mm outwards): no abrupt step. The wall decides the feeding: 1.5 mm left 4 to 8 lumps at the roots which no sprue reached, 2 mm drawn (.6 less right behind the lumps; measured 1.9 and 1.4) none.
Prove the feeding with the sprues on: union piece, sprues and runner (`metal.fed`) and run the same `castability.analyse` on it. The piece alone always says "needs its own feeder"; more sprues do not cure
a thin neck, they sit on the lump itself. The result tips over on forms that differ by .3 mm in one place: a plan that passes once may be luck. Run a few plans on two states of the form and take the one that passes on all, with one feeder on nearly every grid. Thicker sprues did not help, they made new lumps at their feet;
moving one 1 mm towards the unfed lump did. Two sprues closer than .4 mm read as a narrow gap: join them or part them. Proof: `analysis/night/ram/feeding.jpg`. Round the lip of a drain (`metal.joined`), else it is a blade. Taper the bore, wider outside, so that the plug wedges and cannot fall in; say in which order the plugs go: the last one by laser, for shut-in air bursts under a torch. Close every slit of the room lower than 1 mm (`SLIT`): investment stays in it.
A drain needs metal beside it too: low on the narrow jaw it left a flank of 1.2 mm, 2.5 mm higher at least 1.4. Choose its place in the frame the piece hangs in, where chest, horns and jaw hide it, not in the photo's
(`agent/pieces/met547771/build.py`). Prove it is hidden before the long sign-off: run `bench.shown_loss.find` on both weights with the plugs drawn; a plug seen from any judged side refuses the lighter weight, however flush it sits. Proof: `analysis/night/ram/hollow_inside.jpg`.
- A lid laid as a strip can hang free over its socket. Take off what is too thin with the rolling ball from inside (`c.f = -c.f; c.weld(..); c.f = -c.f`); filling closes the gutter. Read `machines.measure` spot and gap before the long sign-off. Proof: `analysis/night/ram/left_profile.jpg`.
- Two photos give the depth of an edge: slide the front photo's point along z until it lies on the other photo's edge. A wrong bend in one view with a right outline in the other is a wrong depth, not a wrong height.
- Smoothing in several spots side by side leaves a chain of dents in the polish: one pass along the line (`Clay.iron` with many places). A blend of k mm takes k / 4 off an outline: give it back.
- Fine rungs are raised on the ground's own level. A sunk ground reads as dark slots in a box. Let the first ones fade, close no frame.

## Before you judge it
- Mesh with `forms.solid(work, step)` at 0.09 mm at most (0.05 to 0.06 for the last build: locks and scales show teeth
  on a coarser grid). A step above 0.098 mm is refused.
- The heads are solid. Hollow a large terminal (`bench.hollow`) for weight and casting; `bench.quick_check` names thin places.
- Nothing here says the head is the photo's animal: that is the coarse look and the three readers (`agent/JUDGE.md`).

## Adding an animal
One file in `engine/bench/heads/`: tables of points, small functions that build from them through the `Rig`
(`block`, `faces`, `limb`, `ball`, `skin`, `cut`), and `SPECIES = Species(name, landmarks, box, forms)`; add its name to
`NAMES`. `bench/test_heads.py` holds every head to one closed body with its landmarks on its surface.
