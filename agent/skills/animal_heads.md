# Animal heads for bangle and bracelet terminals

`bench.heads` holds five heads, each a form in its own frame (x forward, y the animal's left, z up, from the brow):
`panther`, `lion`, `ram`, `snake`, `dragon` (the dragon also serves makara-like beasts). Do not sculpt a head from
nothing: take the nearest one and adjust its landmarks.

## With a photo
    from bench import figure, heads
    PIXELS = dict(brow=(.., ..), browL=(.., ..), browR=(.., ..), nose=(.., ..), earL=(.., ..), jaw=(.., ..))
    rig = heads.fit(heads.species('ram'), cam, PIXELS, near=figure.place(cam, PIXELS['brow'], x=4))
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
- **Then trace the head's outline and let the number judge** (the clicks land on their pixels whatever the proportions):
  `fit_photo.head_miss(rig, fit_photo.outline(cam, HEAD_PX), strict=True)` raises with the region and the mm when the
  outline is further out than 0.08 of the head's length. Then click more landmarks there, or the head is another animal.
- The panther also takes traced lines: `lines={'slit': [...], 'lid': [...], 'bag': [...], 'crest': [...]}` (px).

## Without a photo of the head
    rig = heads.stand(heads.species('snake'), at=brow_point, forward=tube_end_direction, up=out, length_mm=14)

## The lion's mouth and mane
`from bench.heads import lion`; `lion.lion(mouth=20, mane=(lion.Row(...), ...))` gives a species for `fit` or `stand`:
`mouth` in degrees (0 closed, 25 roaring), one `Row` per row of locks, counted and sized from the photo.

## Before you judge it
- Mesh with `forms.solid(work, step)` at 0.09 mm at most (0.05 to 0.06 for the last build: locks and scales show teeth
  on a coarser grid). A step above 0.098 mm is refused.
- The heads are solid. Hollow a large terminal (`bench.hollow`) for weight and casting; `bench.quick_check` names thin places.
- Nothing here says the head is the photo's animal: that is the coarse look and the three readers (`agent/JUDGE.md`).

## Adding an animal
One file in `engine/bench/heads/`: tables of points, small functions that build from them through the `Rig`
(`block`, `faces`, `limb`, `ball`, `skin`, `cut`), and `SPECIES = Species(name, landmarks, box, forms)`; add its name to
`NAMES`. `bench/test_heads.py` holds every head to one closed body with its landmarks on its surface.
