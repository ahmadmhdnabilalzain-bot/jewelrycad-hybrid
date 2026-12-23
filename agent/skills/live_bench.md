# Skill: the live bench

Your piece beside the photo seconds after a change. A senior looks after every stroke; look after every change, about a
hundred times in a job. Looking at your own work is free; only the readers (`coarse_look`, the judges) are limited.

## Look

As the agent: the `bench_look` tool. From a shell, in the job folder (engine environment, `bash render/setup.sh` once):

    PYTHONPATH=<repo>/engine <repo>/.venv/bin/python -m bench.live look build.py photo.png
    ... -m bench.live look build.py photo.png --view over --matt --box 400 200 900 600
    ... -m bench.live stop                                             # when the job is done

| `view` | You see | Use it for |
|---|---|---|
| `photo` (default) | photo and build from the same camera, side by side | after every change; what lies over what |
| `photo` with `box` | that part of the photo and of the build at full detail | one element: its edges, counts, joints |
| `over` | each part's outline and name on the photo; red = metal missing, blue = too much | shape and place; which part is off |
| `front` `top` `side` `back` `under` | free views | what floats, ends nowhere or is flat |

`matt` (`light`) is matt metal under one low light: relief that is flat looks flat. Every picture says its seconds and
which parts changed. The text gives the outline error in mm for nine regions, `wider` or `narrower` than the photo (98th percentile,
the same measure as `bench.fit_photo`; a region without a line is at 0). It needs a cut-out photo and reads the
outline only, never depth.
`covered` and `inside` are the two numbers the hand-over refuses by; it takes them from the finished casting, so a part
that skips a cut can differ a little.

## Name the parts, so that only the changed one is built again

Beside `build(photo)` in `build.py`:

```python
from bench.live import Part

def parts(photo):      # name, function, its inputs
    return [Part('band', band, WIDTH_MM), Part('head', head, material='white'), Part('stones', stones)]

def camera_of(photo):  # the camera you saved
    return CAMERA

def build(photo):      # as ever: unite the same functions' solids, cut seats and finger hole, return the Piece
    ...
```

- A part function returns a trimesh or manifold3d solid in mm, or a list of `export.Stone`.
- It runs again only when its code, what it uses from your job folder (functions, constants, files passed as `Path`) or
  its inputs changed. A file it opens by a path written inside it is not seen: pass the `Path` as an input.
- Without `parts`, `build(photo)` runs as it is and is shown as metal, stones, fills and bought parts: the picture is fast,
  the build takes its usual time. So name the parts first, before the shapes are right.
- Parts are shown as they are: cuts made only in `build` (seats, finger hole) are not in them unless a part makes them.
- Make a part no larger than what you change together: one head, one leaf field, the band.

Worked example: `agent/pieces/scrollband/build.py`. A wing edit there computes one repeat of the wing and nothing
else: split by what you change together, compute a repeat once and turn it, leave out what no view can see, and use a
coarse step (`LOOK_STEP`) for the look.

A part that is slow by itself (a sculpted head): wrap its long early steps in `live.kept(step, args)`. It gives what
`step(args)` gave before while its code and inputs are the same, so a later change starts from there
(`agent/pieces/met446732/build.py`, `rolled_clay`).

Coarse parts (step 0.07 mm) while shaping. The sign-off and the hand-over do not use this bench: they build afresh.

Blender stays open in its own process and is reached by files only. If it dies the next picture says so and rebuilds the
scene from the parts on disk. `live/` in the job folder is a cache: deleting it costs one rebuild.
