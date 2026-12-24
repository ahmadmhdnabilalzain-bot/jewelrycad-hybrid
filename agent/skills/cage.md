# Skill: a sculpted part as a subdivision cage (beast head, face, paw, scroll, petal)

**For the base form of a sculpted head** (skull, muzzle, brow, the big masses) that must land on the photo and on known
sizes. **Not for relief:** its faces are 2 to 3 mm, so nothing finer, and no line running diagonally across them. Fit the
form here, hand `fitted.solid()` to `bench.clay` (`load`, `model` with a box 2 mm larger), and work locks, lids, grooves
and punching there with `trace_line` + `raise_` / `carve`. Worked example: `analysis/cage_proof/head.py`, `relief.py`.

Tool: `bench.cage`. The way a senior models it: a light cage whose rings and loops follow the form, creases where the metal
is crisp, smooth everywhere else. The cage is yours; `fit` only moves it onto what the photo shows.

1. **Camera first** (`bench.camera`), one for each photo. A fit is no better than its camera.
2. **Loft** rings along the part's middle line: name, centre, mm above, mm below, half width. 6 to 10 rings, `around` 12
   or 16. `mirror='z'` builds one half and keeps the two exactly equal.
3. **Block in the features** before fitting: `split` (a ring where a form turns), `extrude` (ear, brow ridge, lobe),
   `inset` (eye, mouth), `line` (a loop of your own), `crease` (a crisp edge, sharpness 1 to 3), `move` (mm).
4. **Trace** on the enlarged photo (`bench.trace.zoom`): `outline` (the parts of it that are this form's own, not where it
   runs into another part), `lines` (a loop's name → the edge it follows), `marks` (a point → its pixel). A twin's loop is
   `name~`.
5. **Fit** and read the table: mm per named part, before → after, and the worst pixel. `NotFitted` says what to repair:
   move those rings nearer, add a ring, or check the trace. A trace line must not run past the end of its loop.
6. **Look** at the result beside the photo. The numbers cover only what was traced.
   **Sizes you know** (the trade, a second view, the order): `hold('z', 10)` makes the form 10 mm along z and keeps it
   through every fit; the photo is then missed where it wants otherwise, and the table says by how much.
   **Folds:** a `move`, `extrude` or fit that would turn a face over stops short and is named (`cage.held`, the report).
7. **Deliver** `fitted.solid()`: one closed manifold; a section under 0.5 mm is refused with the part's name.

## One full example

A `build.py` for a side view: three rings, an eye, the outline traced in pixels. Change a number, then
`bench_look` (or `python -m bench.live look build.py photo.png`): the fit runs again and the head is beside the photo.
The fit's table is printed: read it. `NotFitted` stops the look and says what to repair.

```python
import numpy as np
from bench import cage
from bench.camera import Camera
from bench.live import Part

# 10 px to the mm, looking along -z, the piece's origin at pixel (400, 300)
CAMERA = Camera(np.eye(3), 200.0, 2000.0, 400, 300, 800, 600)
BROW = np.array([(342, 268), (370, 263), (400, 262), (430, 270), (452, 282)], float)     # traced: the upper outline
JAW = np.array([(342, 332), (370, 333), (400, 332), (430, 326), (452, 316)], float)      # traced: the lower outline


def head():
    c = cage.loft([('neck', (-6, 0, 0), 3, 3, 3), ('brow', (0, 0, 0), 3.4, 3, 3), ('nose', (6, 0, 0), 1.6, 1.6, 1.6)],
                  up=(0, 1, 0), around=12, mirror='z')
    c.split('brow', 'nose', .5, 'eyes')
    c.inset('neck', 'brow', cols=(1, 3), by=.4, name='eye')
    c.crease('eye', 2.0)
    fitted, report = cage.fit(c, [cage.View(CAMERA, outline=[BROW, JAW])])
    print(report)                                    # mm per part, before -> after, and what no photo sees
    return fitted.solid(step=.2)


def parts(photo):
    return [Part('head', head)]                      # build(photo) unites the parts and cuts what is exact


def camera_of(photo):
    return CAMERA
```

**Rings of a beast head**, neck to nose: `neck`, `mane`, `cheek`, `brow`, `eyes`, `muzzle`, `nose`. `around` 16.

## Features of a face

Each is cut into the faces between two rings, over columns `cols` (0 is the top, 4 the side, 8 the underside). Sizes in
mm; `name` is the loop a traced line follows (`View.lines`) and `move` drags, with all that is inside it. Both sides get it.

| Call | What | Loops |
|---|---|---|
| `ridge(a, b, cols, out, name)` | brow ridge, lock of mane; `crease=0`: cheek | `name` |
| `eye(a, b, cols, depth, ball)` | almond lid, socket, ball. Give it two ring spans | `eye`, `eye_floor`, `eye_ball` |
| `hollow(a, b, cols, depth, name)` | nostril; mouth between parted lips (one column wide) | `name`, `name_floor` |
| `ear(a, b, cols, height_mm, depth)` | tapering flap with a hollow | `ear`, `ear_rim`, `ear_floor` |

Cut features before moving anything into them; two features do not share faces. A one-column mouth has little room: about
0.4 mm before its lips would fold. Pictures: `analysis/cage_proof/features.jpg`.

## What it does not know

- **Depth one photo does not show** stays where you built it; the report says `depth not seen`. A second photo from
  another side, or a rough form (`fit(..., reference=mesh)`, never delivered), moves it. A wrong depth cannot be read off
  one photo: do not claim it.
- **Inner relief** (mouth, fur, teeth) moves only where you traced a line on a cage loop. Fine chasing goes on afterwards
  (`bench.chase`, `bench.blender`).
- **The delivered solid is full.** Hollow it before casting if it is heavy.
- A fit that lands on the outline can still be a smooth lump: its error says nothing about depth or relief. Hold a known
  width (an oblique view inflates it) and judge the bare head by eye before chasing it.
- Proof on a museum piece, with its numbers and limits: `analysis/cage_proof/README.md`.

## Before you cut features (learned on a real head)

- **Find the faces first.** `cols` counts round the ring from `up`; which columns a photo sees depends on its camera.
  Lay the loops over the photo and read them off: `cam.project(c.V[c.loop('brow')])[0]` gives each column's pixel.
- After a feature, check its loop against its trace: `c.curve(name, towards=cam)[0]` projected. Over about 1 mm off, or
  shorter than the trace, means wrong columns or wrong rings, and the fit will not repair it.
- Give neighbouring features a column between them. Crowded ones are refused as thin at the wall check.
- A line that runs across the columns cannot be followed at `around=16`: place it, do not trace it.
- The features are a base form: locks, scales, teeth and punching are chased on top (`sculpting.md`), not caged.
- Sides that differ: `mirror=None`, each side gets its own features.

## Against a file (practice and judging only)

`cage.measure(fitted, reference, towards=(0, 1, 0))` gives (rms, worst) mm per part, from the cage to the file, and as
`file` from the file back to the cage. Cut the file to the form first and put it in mm and in the cage's frame; `towards`
keeps the visible side of a relief. **Read `file` too:** a flat cage on the plate under a relief scores well on every
part. Nothing of the file goes into a delivered part.
