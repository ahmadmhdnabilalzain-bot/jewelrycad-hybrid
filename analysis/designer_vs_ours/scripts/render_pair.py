"""Same-camera metal-only renders with the repo renderer (engine/render.py, Blender CPU).
usage: render_pair.py OUT_DIR --mesh A.stl --shift x,y,z --mesh B.stl --shift x,y,z --names designer,ours [--scale 10,1]
Both meshes are framed from the UNION of their hulls, so every view uses the identical camera."""
import argparse, json, sys
from pathlib import Path
ROOT = Path('/home/user/jewelrycad-hybrid')
sys.path[:0] = [str(ROOT / 'engine')]
import numpy as np, trimesh
import render as R

ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('--mesh', action='append'); ap.add_argument('--shift', action='append')
ap.add_argument('--names'); ap.add_argument('--scale', default=None); ap.add_argument('--kind', default='ring')
ap.add_argument('--views', default='hero,front,top'); ap.add_argument('--preset', default='preview')
ap.add_argument('--size', type=int, default=1024)
a = ap.parse_args()
names = a.names.split(',')
scales = [float(s) for s in a.scale.split(',')] if a.scale else [1.0] * len(a.mesh)
meshes = []
for p, sh, sc in zip(a.mesh, a.shift, scales):
    m = trimesh.load(p, force='mesh')
    m.apply_scale(sc)
    if a.kind in ('pendant', 'earring'):  # the pendant frame (hangs along +Y, front +Z) stood up: bail up, face -Y
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    if sh == 'auto':  # centre the bounding box in x, y and stand it on z = 0
        lo_, hi_ = m.bounds
        m.apply_translation([-(lo_[0] + hi_[0]) / 2, -(lo_[1] + hi_[1]) / 2, -lo_[2]])
    else:
        m.apply_translation([float(v) for v in sh.split(',')])
    meshes.append(m)
pts = np.vstack([trimesh.convex.convex_hull(m.vertices[::max(1, len(m.vertices) // 200000)]).vertices for m in meshes])
lo, hi = pts.min(0), pts.max(0)
POSE = np.eye(4)
POSE[:3, 3] = -np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])  # one pose for both: shared frame
FIXED = trimesh.convex.convex_hull(pts).vertices + POSE[:3, 3]
R.pose_matrix = lambda mesh, kind: POSE
of, ofc = R.fit_camera, R.frame_camera
R.fit_camera = lambda hull, *x, **k: of(FIXED, *x, **k)
R.frame_camera = lambda hull, *x, **k: ofc(FIXED, *x, **k)
R.PRESETS['cmp'] = {**R.PRESETS[a.preset], 'size': a.size}
out = {}
for n, m in zip(names, meshes):
    job = R.RenderJob(m, [], R.metal_key('yellow', '18k'), kind=a.kind, preset='cmp', views=a.views.split(','),
                      show_stones=False, conventional=False, name=n)
    rep = R.render(job, Path(a.out) / n, judge=False)
    out[n] = {'render_s': rep.get('render_s'), 'views': [v.get('png') for v in rep['views']]}
    print(n, out[n], flush=True)
Path(a.out, 'render_pair.json').write_text(json.dumps(out, indent=1, default=str))
