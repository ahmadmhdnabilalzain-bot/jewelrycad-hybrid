"""Put a designer file and our build in one frame for measuring and same-camera renders.
usage: frames.py NAME DESIGNER.stl OURS.stl OUT_DIR [--scale 10] [--designer-map crossrod] [--keep-left]

Both come out in the engine's hanging frame (findings.py: bail +Y, face XY, front +Z) as NAME_designer.stl /
NAME_ours.stl, and in the render frame (up +Z, front to the camera at -Y) as NAME_designer_r.stl / NAME_ours_r.stl,
each centred on its bounding box's x and its top (the bail) so the shared camera sees both the same way.
--designer-map crossrod: 3alola-earning1.stl has its rod axis along Y and the bail on +Z (x10 cm); ours runs the
axis along X with the bail on +Y. --keep-left: our earring file holds the mirrored pair; keep the left one."""
import argparse
from pathlib import Path

import numpy as np
import trimesh

ap = argparse.ArgumentParser()
ap.add_argument("name"); ap.add_argument("designer"); ap.add_argument("ours"); ap.add_argument("out")
ap.add_argument("--scale", type=float, default=1.0); ap.add_argument("--designer-map", default=None)
ap.add_argument("--keep-left", action="store_true")
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
d = trimesh.load(a.designer, force="mesh")
d.apply_scale(a.scale)
if a.designer_map == "crossrod":  # (x, y, z) STL -> (y, z, x) ours: a cyclic permutation, det +1
    d.vertices = d.vertices[:, [1, 2, 0]]
o = trimesh.load(a.ours, force="mesh")
if a.keep_left:
    parts = o.split(only_watertight=False)
    xs = np.array([p.bounds[:, 0].mean() for p in parts])
    left = [p for p, x in zip(parts, xs) if x < (xs.min() + xs.max()) / 2]
    o = trimesh.util.concatenate(left)
R = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])  # hanging frame -> render frame
for tag, m in (("designer", d), ("ours", o)):
    lo, hi = m.bounds
    m.apply_translation([-(lo[0] + hi[0]) / 2, -hi[1], -(lo[2] + hi[2]) / 2])  # bail top at y = 0, centred
    m.export(out / f"{a.name}_{tag}.stl")
    r = m.copy()
    r.vertices = r.vertices @ R.T
    r.export(out / f"{a.name}_{tag}_r.stl")
    print(tag, np.round(m.extents, 2).tolist(), len(m.faces))
