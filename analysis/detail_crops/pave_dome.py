"""The designer pave dome (a1 parameters, ID 16.56) at the CAD standard: its three finest-detail spots and their
100 % zoom crops (DETAIL_RESULTS.md section 6). usage: uv run python analysis/detail_crops/pave_dome.py OUT_DIR"""
import sys, time, json
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2] / 'engine'))
import numpy as np, trimesh
import pave_dome as P, detail_metrics as D, export as X
p = P.params_for(16.56)
man, rep = P.build(p, "18k")
out, stones, prep = P.pave(man, p, rep)
m = out.to_mesh()
t = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts))
t0 = time.time()
d = D.measure(t, spots=3)
t1 = time.time()
crops = X.detail_crops(t, d['finest'], sys.argv[1])
print(len(t.faces), 'measure', round(t1 - t0, 1), 's crops', round(time.time() - t1, 1), 's')
print(json.dumps(d['finest'], indent=0))
