# Skill: the general body (a whole piece from a generated form)

Tool: `bench.general`. A rough 3D form of the piece goes in; one closed solid in the photo's pose and the order's size
comes out, with the exact finger hole (ring) or bail or post pad (pendant, necklace, earring). It is refused when the
build grew blemishes the form does not have, or closed a place the form lets you see through.

**Use it** when no builder and no bench tool can make the shape: an organic whole, melted together, chunky. **Do not use
it** for wires, chains, filigree, pavé or claws: its 0.6 mm wall floor thickens them. Build those element by element
([METHOD](../METHOD.md), "Choose the construction"). The form itself is never delivered.

## Run it (from `engine/`)

```
python -m bench.general form.glb photo_cut.png out/ --kind pendant --size 32
python -m bench.general form.glb photo_cut.png out/ --kind ring --id 17.3 --camera camera.json
```

- `photo_cut.png` is the photo cut out (`bench.cutout`), with alpha.
- `--size`: the largest extent in mm, read off the photo from a stone or chain of known size; write how in the notes. A
  bracelet may take the order's length instead (`build(..., order={'length_mm': 180})`). Nothing is guessed.
- `--id`: the ordered inner diameter of a ring.
- `--camera`: a ring's camera from `camera.fit_ring`. Without it the camera is searched from the outline. When it says the
  outline fits two ways, give `--marks marks.json`: `[[[x, y, z], [u, v]], ...]`, a place on the form in mm and where the
  photo shows it (for a ring, mm in the finger-hole frame: head +Z).
- `--symmetry mirror`, `--bodies 2` (a pair), `--karat`.

A ring with no findable finger hole is placed by clicks: `clay.fit` gives a `Pose`, then
`general.build(form, mask, 'ring', bore_mm=..., pose=pose, cam=cam)`. Stone seats: `build(..., seats=[Seat(...)])`.

## What comes out

`out/piece.stl` (only when both gates passed), `out/camera.json` (use it for every later comparison), `out/over.png` (the
photo with the build's outline in red) and `out/report.json`: `refused` with the reasons, `overlap_with_photo`, the
blemish patches with their places, the closed openings with their view and pixel, the build's stages and seconds.

**Look at `over.png` first.** Under 0.9 overlap the form, the camera or the size is wrong; fix that before anything else.
A refusal is not tuned away: change the form (`bench.clay`), or build the element with its own tool.

Passing here is not the sign-off: `checklist.sign_off` and the three readers follow as for every piece.

## Cost and limits

On 4 cores: a 24 mm pendant about 1.5 minutes; a large sculpted ring (CB03) about 4.5 minutes and 5 GB. A lean of a flat
piece cannot be seen in an outline: the piece is stood on its own face and the camera carries the lean. A form with sharp
CAD corners fails the blemish gate: the surface fit rounds them.
