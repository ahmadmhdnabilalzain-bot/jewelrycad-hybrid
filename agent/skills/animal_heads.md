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
Worked example: the ram, `analysis/opus_sculptor_ram/` (`clay.py` the tools, `form.py` the forms); proof, photo | before | after: `analysis/night/ram/before_after_1.jpg`, `before_after_2.jpg`.
- An outline within .1 mm says nothing about planes. Look at the clay in the photo's own light (`checks/kit/stage.py`) with the photo's outline over it, close up, in every view.
- Eye: an almond grown into a thin lid, a cut only at its front corner; a bead on the floor of a punched socket reads as a loose egg. Brow: a crease, firm only to its corner. Muzzle: a proud pad between two channels.
- A nose bridge must roll into the cheek. Rings through few points leave a ridge down its whole length: take the section's first four waves (`even` in `form.py`).
- A flat facet between two guide lines: hold its direction from where they still lie apart (about .7 mm). Where they run together the direction spins and cuts a gash.
- Prefer moving the form's own curve to cutting or evening it afterwards: a late cut, or bringing the skin to a line (`Clay.meet`), left creases far from the place meant.
- A horn: trace its ridge and inner edge too, not the outer outlines alone, and fit all lines in all photos at once (`arms.py`). On a foreshortened arm the outline is not the section's own width.
- Where two photos ask for more than an oval gives, the section is squarer: pare it with a flat.
- A hole seen from two sides: fit its axis as well as its place. The ram's opening went from .18 to .03 mm.
- Where two parts were soldered do not pile up blocks: let a ball roll round the joint and fill what it cannot reach (`Clay.weld`), then cut the bowls. A soft union must not lower the field far from the skin, or the ball fits nowhere and leaves a block. End the fill behind something, never on bare skin.
- Smooth only the bare mass, before forms are laid on it.
- Two cuts that meet leave a kink: make one cut whose width and depth change along it (eye into tear). A cut beside a ball must lie on the ball, or a thin rough sliver stays between them.
- A blur shrinks a form (a horn tip lost .8 mm). To take out wrinkles only, blur twice against itself, 2G - GG (`Clay.soften`), before the form is laid.
- An animal's ear is a pointed leaf, not a spoon: V fold at the head, upper edge overhanging, lower edge thin, tip filed in small flats (`Clay.bowl`, `Clay.facet`).
- Smooth an edge last, after every place traced in a photo has been hit. Then compare the widths again: the cobra's hood had lost .4 mm unseen.

## Before you judge it
- Mesh with `forms.solid(work, step)` at 0.09 mm at most (0.05 to 0.06 for the last build: locks and scales show teeth
  on a coarser grid). A step above 0.098 mm is refused.
- The heads are solid. Hollow a large terminal (`bench.hollow`) for weight and casting; `bench.quick_check` names thin places.
- Nothing here says the head is the photo's animal: that is the coarse look and the three readers (`agent/JUDGE.md`).

## Adding an animal
One file in `engine/bench/heads/`: tables of points, small functions that build from them through the `Rig`
(`block`, `faces`, `limb`, `ball`, `skin`, `cut`), and `SPECIES = Species(name, landmarks, box, forms)`; add its name to
`NAMES`. `bench/test_heads.py` holds every head to one closed body with its landmarks on its surface.
