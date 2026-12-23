"""The finished clay's size, volume and wall.    size.py <work folder>  -> size.json here"""
import json, sys, numpy as np, trimesh
from pathlib import Path
from skimage.measure import marching_cubes
from side import clay
MET = dict(length=25.4, width=20.6, height=19.1)      # record: .75 x .81 x 1 in, taken as height x width x length
F = clay(sys.argv[1]); v, f, *_ = marching_cubes(np.pad(F.f, 1, constant_values=1.), 0.); m = trimesh.Trimesh((v-1)*F.step+F.lo, f[:, ::-1]); b = np.ptp(m.vertices, axis=0); s = dict(length=b[0], width=b[2], height=b[1])
out = dict(size_mm={k: round(float(a), 2) for k, a in s.items()}, recorded_mm=MET, scale_to_record={k: round(float(MET[k]/s[k]), 3) for k in s}, closed=bool(m.is_watertight), bodies=int(m.body_count), volume_mm3=round(abs(float(m.volume)), 1))
i = np.random.default_rng(0).choice(len(m.faces), 6000, replace=False); p, n = m.triangles_center[i], m.face_normals[i]; n = n if m.volume > 0 else -n; t = np.arange(.1, 3, .02); q = F((p[:, None]-n[:, None]*t[None, :, None]).reshape(-1, 3)).reshape(len(p), -1); hit = q > 0; w = np.where(hit.any(1), t[hit.argmax(1)], 3.)
back = p[:, 0] < -13; out['wall_mm'] = {k: [round(float(a), 2) for a in np.percentile(w[z], [5, 50, 95])] for k, z in dict(all=back | True, neck=back).items()}
print(json.dumps(out, indent=1)); (Path(__file__).parent/'size.json').write_text(json.dumps(out, indent=1))
if not m.is_watertight or m.body_count != 1: sys.exit('the clay is not one closed body')
