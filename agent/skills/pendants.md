# Pendants: figures with pavé, moving drops, a clip bail

Tools: `bench.form` (test: `engine/test_bench_form.py`), `cad.pendant_hang`, `seats`, `bench.checklist`.

## CB16: a paved figure with drops that move

- **Clay gives the volume, once.** Take only the plain skin of the clay (leave out ears, nose, eyes, mouth, loops) and turn
  it into about a hundred numbers: `Form.fit(points, centre, degree)`. Degree 12 followed a head to 0.06 mm in the middle of
  its points. The build then needs no mesh file, is exactly mirrored, and has none of the clay's melted stones.
- **Every line of the face is its own shape**, read on the photo and laid on that skin: a bar for the nose bridge, a tube for
  the brow, `carved` for the mouth, `raised` for the lip, a hollowed leaf for the ear. `join(a, b, soft)` rounds the seam.
- **Lower the skin before setting.** The photo's outline runs over the stones. Put the metal about 0.3 mm under it.
- **Pavé of mixed sizes:** `pack(...)` places the stones that can be recognised on the photo first, then fills every hole
  with the largest size that fits. The lattice bead placer (`surface_pave.bead_sites`) drops stones on such a layout;
  `grains(...)` puts each bead where it holds the most stones and tells the open arc of every stone. A stone that cannot
  be held gets 0.1 mm smaller and is tried again. It is never left out in silence.
- A grain holds only when it stands over the crown: 0.12 mm over the edge, top 0.2 mm or more above the girdle. With 0.08 mm
  the sign-off found one stone in ten not retained.
- **Keep-out distances are not the shapes.** Give the stones their own distance for "stay out of this cup or groove"; when it
  shares a name with the shape's field, the cup is filled with metal.
- **Hollow** by the same smooth skin moved in by the wall, thicker behind a deep groove or a set stone, open downwards
  through the neck. The standard and the lightweight version differ in that wall and nothing else.
- **Drops move.** Closed eye through closed staple, 0.6 mm wire, 1.24 mm inside, so 0.32 mm free all round. On a ring of drops
  check the inner corners of the neighbours' bezels too: they meet long before the fronts do. Give `sign_off` an
  `assembly` (parts, bought pin, links): it proves that nothing touches and nothing comes away.
- **Hanging:** the loop goes over the centre of mass in depth, or the face nods. Check it with `pendant_hang`.
- **Clip bail:** body and gate with three knuckles, 0.3 mm free everywhere, a bought pin. Its spring or snap is not cast.
- **Spikes** are round stones set upside down: table on the metal, point out, held by tall grains.
- A stone reads as its colour in the working picture when `export.Stone(material=...)` names it.
- Size: over a million facets do not leave memory for two sign-offs at once. Merge facets at 0.002 mm, run one at a time.
