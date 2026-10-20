"""Shell census for one STL: per-shell bbox/OBB/volume, grouped by OBB shape.
usage: census.py <stl> <out_json> [scale]"""
import sys, json, collections
import numpy as np, trimesh

path, out = sys.argv[1], sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
m = trimesh.load(path, force="mesh", process=True)
if scale != 1.0:
    m.apply_scale(scale)
print("faces", len(m.faces), "extents", np.round(m.extents, 3), "bounds", np.round(m.bounds, 2).tolist())
shells = m.split(only_watertight=False)
rows = []
for i, s in enumerate(shells):
    if len(s.faces) < 4:
        rows.append(dict(i=i, f=len(s.faces), debris=True)); continue
    try:
        obb = sorted(np.round(s.bounding_box_oriented.primitive.extents, 2).tolist(), reverse=True)
    except Exception:
        obb = sorted(np.round(s.extents, 2).tolist(), reverse=True)
    rows.append(dict(i=i, f=len(s.faces), wt=bool(s.is_watertight), genus=int(s.euler_number) if s.is_watertight else None,
                     vol=round(float(abs(s.volume)), 3) if s.is_watertight else None,
                     c=np.round(s.bounds.mean(0), 2).tolist(), ext=np.round(s.extents, 2).tolist(), obb=obb))
groups = collections.defaultdict(list)
for r in rows:
    if r.get("debris"): continue
    groups[tuple(round(x * 5) / 5 for x in r["obb"]) + (round(r["f"], -1) if r["f"] < 200 else round(r["f"], -2),)].append(r["i"])
print("shells", len(rows), "debris(<4f)", sum(1 for r in rows if r.get("debris")))
for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    r = rows[v[0]]
    print(f"x{len(v):3d} obb~{k[:3]} faces~{k[3]} vol={r['vol']} wt={r['wt']} euler={r['genus']}")
json.dump(dict(file=path, scale=scale, extents=m.extents.tolist(), bounds=m.bounds.tolist(), shells=rows), open(out, "w"))
