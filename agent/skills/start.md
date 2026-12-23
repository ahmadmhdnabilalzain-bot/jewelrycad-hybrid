# The first step: from a photo to a first shape

    python -m bench.start <job folder>          # from engine/; the folder holds order.json and photo.png

It writes `start.md` (what was read), `start.png` (red: where the shape and the photo differ), `cutout.png`,
`elements.yaml` and `build.py`. No model is called: **you** read the photo, split the piece into the things a jeweller
makes separately, write them into `elements.yaml` (the template says how), and run it again. Seconds each run.

1. **Read the top of `start.md`.** `Ask first` means no dimension is known and every size is assumed. A ring with its
   finger hole in view and `inner_diameter_mm` in the order sizes itself; anything else needs `scale:` (two points, mm).
2. **Elements:** `wire` (points along the middle, `width_px`), `plate` and `dome` (outline, `holes`), `stones` (the
   outline of one field: the stones in it are found, `bench.stones_on_photo`). Count what you see; give each a name.
3. **Read the table** (mm the shape is wider or narrower than the photo, nine regions) and mend the outlines that miss.
4. **Then work on `build.py`:** one `part_<name>` per element, shown by `bench.live` through `parts()`. Replace each
   solid by the right tool ([METHOD](../METHOD.md) lists them). Once you have edited it, the command writes
   `build.new.py` instead and leaves yours alone.

## What it does not read (yours to settle)

- **Depth and thickness:** one face-on photo shows none. Set `thick_mm`, `height_mm`, `z_mm` from a second view, the
  order or the kind of piece.
- **A turned piece:** the camera is taken as face-on. A ring seen at an angle needs its camera first (`bench.camera`).
- **A photo that is not on a plain ground** is refused: `python preprocess.py <original> <job>/photo.png`.

## Design

One command, no new dependency. Reused: `bench.cutout`, `camera.facing`, `stones_on_photo.find_stones`,
`fit_photo.regions`, `finished.most_like` (give `vocabulary:` ids), `agent/LIBRARY.md`. Solids are the simplest that lie
on an outline, so that shape, count and place are wrong only where the reading is, and depth is visibly a placeholder.
