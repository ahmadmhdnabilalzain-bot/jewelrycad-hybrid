"""Per-file mesh-quality + chunked wall thickness + per-component renders.
usage: probe.py <stl> <tag>"""
import sys, json, numpy as np, trimesh
sys.path.insert(0, "tools")
from measure_stl import render
OUT = "analysis/A2_designer_sets/"
import glob; stl, tag = glob.glob(sys.argv[1])[0], sys.argv[2]
m = trimesh.load(stl, force='mesh', process=False)
raw_v = len(m.vertices)
m.merge_vertices()
def edge_stats(mm):
    e = np.sort(mm.edges, axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    return dict(boundary_edges=int((cnt == 1).sum()), nonmanifold_edges=int((cnt > 2).sum()))
def thick(mm, n=1500, seed=0):
    pts, fi = trimesh.sample.sample_surface(mm, n, seed=seed)
    nrm = mm.face_normals[fi]; out = []
    for s in range(0, n, 50):
        o = pts[s:s+50] - nrm[s:s+50]*1e-3
        locs, ri, _ = mm.ray.intersects_location(o, -nrm[s:s+50], multiple_hits=False)
        out.append(np.linalg.norm(locs - pts[s:s+50][ri], axis=1))
    d = np.concatenate(out); d = d[d > 0.01]
    return {f'p{q}': round(float(np.percentile(d, q)), 3) for q in (1, 5, 10, 25, 50, 75, 90)} | {'n': len(d), 'frac<0.4': round(float((d<0.4).mean()),3), 'frac<0.6': round(float((d<0.6).mean()),3)}
rep = dict(file=stl, raw_vertices=raw_v, merged_vertices=len(m.vertices), faces=len(m.faces),
           degenerate_faces=int((m.area_faces < 1e-10).sum()), bounds=m.bounds.round(3).tolist(),
           **edge_stats(m), winding_consistent=bool(m.is_winding_consistent), area_mm2=round(float(m.area), 2))
comps = m.split(only_watertight=False)
rep['components'] = []
for i, c in enumerate(sorted(comps, key=lambda c: -len(c.faces))):
    d = dict(i=i, faces=len(c.faces), extents=c.extents.round(3).tolist(), center=c.bounds.mean(0).round(2).tolist(),
             watertight=bool(c.is_watertight), **edge_stats(c), signed_vol=round(float(c.volume), 3), area=round(float(c.area),2))
    if i < 4 and len(c.faces) < 400000:
        try: d['thickness'] = thick(c)
        except Exception as e: d['thickness'] = repr(e)
        render(c, OUT + f"{tag}_comp{i}.png")
    rep['components'].append(d)
print(json.dumps(rep, indent=1))
json.dump(rep, open(OUT + f"{tag}_probe.json", "w"), indent=1)
