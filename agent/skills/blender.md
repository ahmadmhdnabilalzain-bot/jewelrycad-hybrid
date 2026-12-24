# Skill: Blender's modelling tools

Tool: `bench.blender` (from a job script: `from bench import blender`). A trimesh or manifold3d solid in mm goes in, one
closed trimesh comes out, the same bytes on every run. When it cannot, it raises `BlenderError` with the reason; change the
numbers, never work around it. Blender runs as its own program; `timeout_s` (180) stops it.

## Which one

| You need | Call | Seconds |
|---|---|---|
| A petal, leaf or fold of your own surface, as a wall | `thicken(sheet, 0.8)` | 0.6 to 2 |
| Curl a leaf, blade or band | `bend(part, 60, along='x', toward='z')` | 0.6 |
| Twist a blade or stem; widen one end | `twist(part, 30)`, `taper(part, 0.6)` | 0.6 |
| Change proportions smoothly (a fuller cheek, a longer crown) | `lattice(part, (3, 3, 3), {(2, 1, 2): (0, 0, 1.2)})` | 0.7 |
| A straight ornament (a row of beads, a plait) round a collar or hoop | `along_curve(part, path)` | 0.6 |
| A cord, lock, horn or stem: your section, changing size, twisting | `sweep(path, section, scale=[..], twist_deg=[..])` | 0.6 |
| Veins, feathers, engraving-like relief from a grey picture | `displace(part, picture, (x0, y0, x1, y1), 0.35)` | 1 to 5 |
| A vein, lock or vine lying on a curved skin, its height kept | `drape(part, target, sink_mm=0.1)` | 0.6 |
| Take facets or noise off, volume kept, CAD edges kept | `smooth(part, 0.6, 5, keep_edges_deg=50)` | 0.6 |
| Melt several overlapping meshes into one even skin | `remesh([a, b], voxel_mm=0.12, smooth_iterations=8)` | 1 to 17 |
| Round or chamfer every hard edge of a part | `bevel(part, 0.3, segments=6)` | 0.6 |
| Drapery: real folds of a cloth fallen over a form | `cloth(form, (12, 12), 0.6)` | 5 to 17 |

Seconds: on 4 cores, parts of 10 to 25 mm; each includes starting Blender (about 0.5 s). The finished leaf below: 17 s.

**Use the other tools for:** heads, limbs, muzzles, any mass with blended joints: `bench.forms` (built both ways, the
Blender fox was faceted with flat ends and failed to beat it; `analysis/blender_skills/proof.png`). A photo-fitted clay:
`bench.clay`. A creased subdivision cage: `cad.sculpt.subdivide`. A fillet between two exact parts: `cad.blend.fillet`.
Constant-section straps: `bench.straps`. Stones, seats, finger holes: exact CAD, cut after all of this.

## A leaf with veins and curl

```python
import numpy as np, trimesh
from PIL import Image, ImageDraw, ImageFilter
from bench import blender

t, w = np.linspace(0, 1, 60), np.linspace(-1, 1, 31)
half = np.maximum(6 * np.sin(np.pi * t ** .8) ** .85, .35)                   # pointed tips, never zero wide
v = [(24 * a, h * b, .035 * (h * b) ** 2) for a, h in zip(t, half) for b in w]
f = [q for i in range(59) for j in range(30) for p in [i * 31 + j] for q in ((p, p + 31, p + 32), (p, p + 32, p + 1))]
leaf = blender.thicken(trimesh.Trimesh(v, f, process=False), .9)
veins = Image.new('L', (480, 240), 0)
ImageDraw.Draw(veins).line([(30, 120), (420, 120)], fill=255, width=18)
veins = veins.filter(ImageFilter.GaussianBlur(4))                             # soft flanks, clear of rim and tips
leaf = blender.displace(leaf, np.asarray(veins, float) / 255, (0, -6, 24, 6), .35, edge_mm=.13)
leaf = blender.smooth(leaf, 1.2, 12)
leaf = blender.bend(leaf, 55, along='x', toward='z', edge_mm=.13)
leaf = blender.twist(leaf, 22, edge_mm=.13)
leaf.export('leaf.stl')
```

The whole pendant (veins, stalk, bail), signed off castable: `analysis/blender_skills/proof.py`.

## The other calls

```python
import numpy as np, trimesh
from bench import blender

ball = trimesh.creation.icosphere(4, 5)
strip = blender.drape(trimesh.creation.box((6, .8, .5)), ball)                 # lies on the ball, 0.5 high
horn = blender.sweep([(0, 0, 0), (3, 0, 1), (6, 0, 3)], [(np.cos(a), .6 * np.sin(a)) for a in np.linspace(0, 6.283, 48, False)],
                     scale=[1.2, .9, .4])
ring = blender.along_curve(trimesh.creation.box((20, 1, 1)), [(9 * np.cos(a), 9 * np.sin(a), 0) for a in np.linspace(0, 3, 40)])
soft = blender.bevel(trimesh.creation.box((4, 4, 2)), .4, segments=6)
skin = blender.remesh([ball, ball.copy().apply_translation((6, 0, 0))], voxel_mm=.15, smooth_iterations=8)
folds = blender.cloth(ball, (20, 20), .6, voxel_mm=.2)
wider = blender.lattice(ball, (2, 2, 2), {(1, 1, 1): (2, 2, 0)})
```

## Traps

- **Frame.** `bend` curls the length `along` towards `toward`, about the part's middle. `displace` and `drape` work seen
  from +z: build and treat the part flat, then bend it, then turn it into place.
- **The detail bar** (turn p95 5 degrees, facet edges 0.1 mm): on the last build use `edge_mm=0.13` in every deforming
  call, `smooth` after `displace`, 64 points or more in a round `section`. The default 0.3 is for looking.
- `displace` with a hard-edged picture, or one that runs over a thin rim or tip, folds the rim and is refused: blur it
  (0.2 mm) and stop it short of the edge.
- A sheet's tip of zero width cannot be thickened: keep 0.3 mm of width.
- `remesh` drops a fin thinner than about a voxel (refused when the outline loses it; inside the outline nothing tells) and
  turns a thin pin into a 0.02 mm hair without a word: keep parts 3 voxels thick, or unite them afterwards. Smoothing
  shrinks thin tips. A part that only touches floats
  free: look at `body_count`.
- `sweep` has flat ends; end it inside another part, or close it with a ball. A path straight up has no "up": lay it flat.
- `bevel` wider than half the thinnest wall crosses itself, and is refused.
- `drape` needs the whole part over the target; `cloth` returns the cloth alone, so unite it with the figure (`+` on
  manifolds) and check the joint.
- Walls: nothing here knows a casting floor. `quick_check`, then the sign-off, as for every part.

Not there, on purpose: sculpt brushes (they need Blender's window and do not run headless; carve and raise along a traced
line with `bench.clay` or `forms`), skin and metaballs (`forms` does it better), scatter (`bench.pave`, `forms.pack`),
decimate (`trimesh.simplify_quadric_decimation`), QuadriFlow (quads are lost in an STL).
