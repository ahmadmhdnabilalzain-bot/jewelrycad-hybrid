# Skill: one smooth surface through traced curves, inside an outline, or between two edges

Tool: `bench.surface` (NetworkSrf, Loft, Sweep2, Patch, BlendSrf and FlowAlongSrf of a CAD seat). Every call give a closed wall in mm.

| The photo shows | Call |
|---|---|
| A petal, leaf, wing, shield or shoulder with its edges and ridge lines to trace | `surface.through(along, across, wall)` |
| A face with any other outline: a shield, a five-sided plate, a wing with one edge and no sides | `surface.patch(outline, wall)` |
| Ornament, lettering or a lattice drawn flat that runs over a curved face | `surface.flow(design, face)` |
| Two rails and a section or two (a shank flowing into a shape) | the same: rails are `along`, sections `across` |
| Metal that flows from one built part into another (shoulder into head, stem into leaf) | `surface.between(a, b, wall)` |

Not this tool: a closed mass (head, bud): `bench.cage`. Eyes, grooves and locks: it cannot hold what no curve crosses;
cut them afterwards (`bench.clay`), or trace them as curves. Stones, seats, finger hole: exact CAD, cut after.

## Where the curves come from

**Never trace by eye a face that the bench has a measured reading for.** A ring's band and shoulders: fit the camera
(`camera.fit_ring`), build the band with `start.hoop(cam.band['shape'], r_in, cam, shoulders={'outside', 'across'})`, and
take the curves off that mesh. Only the cross section is left to you. On a designer's signet shoulder this took the
error (median / 95 % / worst) from 0.43 / 1.65 / 2.53 mm by eye to 0.12 / 0.28 / 0.36 mm. The fitted band's thickness can
vary round the ring from a single view (1.6 mm too thick on the other shoulder there): on a symmetric ring take both
shoulders from the side that agrees with the outline, and mirror it.

## Through curves

```python
import numpy as np
from bench import surface
from bench.camera import facing

cam = facing((800, 600), 0.04, (400, 300))                  # your piece's camera (bench.camera); here 25 px to the mm
def line(pixels, z):                                        # traced on the photo; z mm towards you: you decide it
    return surface.on_photo(cam, pixels, z)

left = line([(150, 300), (275, 232), (400, 222), (525, 240), (650, 300)], [0.0, 0.9, 1.2, 1.1, 1.0])
mid = line([(150, 300), (275, 302), (400, 300), (525, 296), (650, 300)], [0.0, 0.1, 0.3, 0.6, 1.0])
right = line([(150, 300), (275, 370), (400, 380), (525, 362), (650, 300)], [0.0, 0.9, 1.2, 1.1, 1.0])
across = [line([(x, y0), (x, y1), (x, y2)], [z, low, z]) for x, y0, y1, y2, z, low in
          ((275, 232, 302, 370, 0.9, 0.1), (400, 222, 300, 380, 1.2, 0.3), (525, 240, 296, 362, 1.1, 0.6))]
ends = [line([(150, 300)], 0.0), line([(650, 300)], 1.0)]    # one point: the along curves meet in a tip
petal = surface.through([left, mid, right], [ends[0], *across, ends[1]], wall=0.8)
print(petal.report)
petal.mesh().export('petal.stl')                            # petal.solid is the manifold3d solid: unite, cut
```

- **along**: two or more curves running the same way, listed from one side edge to the other. **across**: two or more
  crossing all of them, listed from one end to the other. The first and last of each family are the surface's edges.
- **Every crossing is one place:** give both curves the same pixel and depth there (within 0.15 mm, or refused with
  the two names and the gap). 5 to 11 points a curve; more copies the wobble of your hand.
- **The traced lines are the face.** The wall goes behind it: `behind=(0, 0, -1)` (away from you) by default; give
  another direction for a surface that stands edge-on to the camera.
- **`tol`** (0.05 mm): the furthest any point you gave may be from the surface; else refused with the curve and point.
- **What lies between the curves is a guess** that nothing checks unless you give `form=` (a rough trimesh of the same
  place, in mm): then it is refused where the surface is over `form_tol` (0.15 mm) from it, naming the place and the two
  curves each way. Add a curve through that place, or sculpt it. A head from curves alone misses its eyes by 0.5 mm.
- Curves 2 to 60 mm long, walls 0.5 to 5. Refused, with the place: a bend tighter than the wall, a crease (build a
  crisp ridge as two surfaces that share the ridge curve), a curve running past the edge.

## Inside an outline

```python
import numpy as np
from bench import surface

x = np.linspace(-6, 6, 9)                                   # a leaf in mm: two sharp tips, two curved edges
half = 2.5 * (1 - (x / 6) ** 2)
outline = np.r_[np.c_[x, -half, 0 * x], np.c_[x, half, 0 * x][::-1][1:-1]]
leaf = surface.patch(outline, corners=(0, 8), inner=[(-3, 0, .5), (0, 0, .7), (3, 0, .5)], wall=0.6)
print(leaf.report)
```

- **outline**: points round the edge, in order; the loop closes itself. **corners**: which of them are sharp; elsewhere
  the edge runs smooth. **inner**: points the face passes through (a midrib, the top of a dome).
- Between its outline and its inner points the face bends as little as it can. It is a height above the outline's own
  plane: an outline that wraps round (a half tube) is refused. 2 to 60 mm across; 60 mm takes about 15 s.
- Refused, with the place: an outline that crosses itself, an inner point outside it, a wall that would fold.

On a designer's faces: within 0.02 mm on a wave and a curled ribbon, 0.2 mm on a signet shoulder, where curves in two
directions (through) reach 0.05.

## A flat design flowed onto a face

```python
import numpy as np, manifold3d as m3d
from bench import surface

a = np.radians(np.linspace(-40, 40, 11))                    # a bent strip: radius 8 mm, 4 mm wide
rail = lambda y: np.c_[8 * np.sin(a), np.full(11, y), 8 * np.cos(a)]
ends = [np.c_[np.full(3, p[0]), [-2, 0, 2], np.full(3, p[2])] for p in rail(0)[::5]]
face = surface.through([rail(-2), rail(0), rail(2)], ends, wall=0.8)
beads = m3d.Manifold.sphere(0.5, 64).translate((-2, 0, 0)) + m3d.Manifold.sphere(0.5, 64).translate((2, 0, 0))
metal = face.solid + surface.flow(beads, face)              # one body
print(metal.volume())
```

- Draw the design flat: **x** runs along the face's `along` curves, **y** across, **z** is its height. Its lowest point
  sinks `sink` (0.1 mm) into the face.
- `fit='true'`: true size, centred. `fit='stretch'`: the design's box covers the face from edge to edge.
- On a face from `through` or `between`; a `patch` has no two directions. Refused: a design longer or wider than the
  face, or taller than the face's hollow bends.

On a designer's faces a relief flowed back lands within 0.003 mm. The design must stay lower than the tightest bend.

## Between two edges

```python
import numpy as np, trimesh
from bench import surface

def bar(x):                                                 # stands for two built parts: a band's side, a head
    c = trimesh.creation.cylinder(radius=3.0, height=8.0, sections=256)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return c.apply_translation([x, 0, 0])

def edge(x, deg):                                           # points ON the part, on a face, in one order for both
    a, ys = np.radians(deg), np.linspace(-3, 3, 7)
    return np.c_[np.full(7, x + 3 * np.cos(a)), ys, np.full(7, 3 * np.sin(a))]

a = surface.edge_on(bar(0), edge(0, 60), towards=(10, 0, 3))      # towards: a point across the gap
b = surface.edge_on(bar(10), edge(10, 120), towards=(0, 0, 3))
shoulder = surface.between(a, b, wall=0.9)                        # bulge=1: 0.3 nearly straight, 1.5 full
print(shoulder.report)                                            # gap, turn and curvature at each joint
metal = shoulder.solid                                            # runs 0.15 mm into each part: unite them
```

- **Smooth at both edges**, measured on what you get and in `report`: gap 0.01 mm, turn 1 degree, curvature 5 % on 95 % of each joint
  (position, tangent, curvature, as BlendSrf and GCon name them). `continuity='curvature'` is the default with two edges
  from `edge_on`; it needs a smooth face 1 mm behind each edge. `'tangent'` leaves the part flat and is what you get
  with hand-given edges. Past those limits it is refused. Gap 1 to 30 mm.
- Edges not on a part: `surface.Edge(points, direction_it_leaves_in)` for both, and `behind=`.
- Unite, then look: the blend may pass through a third part, and nothing here knows casting beyond the wall:
  `quick_check`, then the sign-off, as for every part.
