"""The finished clay's size, volume and wall.    size.py <work folder>  -> size.json here; <folder>/head.ply and bar.ply, the finished skins at the final scale (the .npz stay in the photos' frame)"""
import json, sys, numpy as np, trimesh
from pathlib import Path
from skimage.measure import marching_cubes
from side import clay
MET = dict(length=25.4, width=20.6, height=19.1)
SCALE = .982      # the whole piece, last of all: the photos give no absolute size (README)      # record: .75 x .81 x 1 in, taken as height x width x length
def skin(F): v, f, *_ = marching_cubes(np.pad(F.f, 1, constant_values=1.), 0.); return trimesh.Trimesh(((v-1)*F.step+F.lo)*SCALE, f[:, ::-1])
F = clay(sys.argv[1], 'head'); m = skin(F); r = skin(clay(sys.argv[1], 'bar')); b = np.ptp(m.vertices, axis=0); s = dict(length=b[0], width=b[2], height=b[1])
m.export(f'{sys.argv[1]}/head.ply'); r.export(f'{sys.argv[1]}/bar.ply')
out = dict(scale=SCALE, size_mm={k: round(float(a), 2) for k, a in s.items()}, recorded_mm=MET, scale_to_record={k: round(float(MET[k]/s[k]), 3) for k in s}, closed={n: bool(a.is_watertight and a.body_count == 1) for n, a in dict(head=m, bar=r).items()}, volume_mm3=dict(head=round(abs(float(m.volume)), 1), bar=round(abs(float(r.volume)), 1)))
i = np.random.default_rng(0).choice(len(m.faces), 6000, replace=False); p, n = m.triangles_center[i], m.face_normals[i]; n = n if m.volume > 0 else -n; t = np.arange(.1, 3, .02); q = F((p[:, None]-n[:, None]*t[None, :, None]).reshape(-1, 3)/SCALE).reshape(len(p), -1); hit = q > 0; w = np.where(hit.any(1), t[hit.argmax(1)], 3.)
back = p[:, 0] < -13; out['wall_mm'] = {k: [round(float(a), 2) for a in np.percentile(w[z], [5, 50, 95])] for k, z in dict(all=back | True, neck=back).items()}
print(json.dumps(out, indent=1)); (Path(__file__).parent/'size.json').write_text(json.dumps(out, indent=1))
if not all(out['closed'].values()): sys.exit('head and bar must each be one closed body')
