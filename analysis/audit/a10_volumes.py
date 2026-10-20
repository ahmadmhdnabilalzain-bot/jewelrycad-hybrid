"""Claims: summing overlapping shells overcounts by 7-20 %; weights (18k yellow 15.5 g/cm3);
interlocked bail rings in 12#10010P have 0.038 mm clearance. Own method: manifold3d per shell,
batch_boolean union; clearance = min distance between surface samples of the two ring shells
(dense sampling + KD-tree), refined by trimesh closest-point."""
import numpy as np, manifold3d as mf, trimesh
from scipy.spatial import cKDTree
from alib import OR, EX, DS, read_tris, tmesh

def man(s):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(s.vertices, np.float32), tri_verts=np.asarray(s.faces, np.uint32)))

F = {"ADCAD-323": EX + "emerald-cut-diamond-eternity-band-ring20260910-1-e3ttin/CADia/emerald-cut-diamond-eternity-band-ring/ADCAD-323.stl",
     "GLBR-0031": OR + "GLBR-0031.stl", "GPD-0006": OR + "GPD-0006.stl", "GLBR-0020": OR + "GLBR-0020.stl",
     "FiveStone": EX + "14k-gold-five-stone-bar-ring-ready-for-printable-3d20260905-1-2h8fcr/PhamHan/14k-gold-five-stone-bar-ring-ready-for-printable-3d-model-free-3d-print-mo/Five-Stone Bar Ring - Ready for printable - 3D Model.stl",
     "drnGNf": OR + "drnGNf.stl", "a1": OR + "a1.stl", "TAKIM6R": DS + "TAKIM 6 R.stl", "50": DS + "50.stl", "20": DS + "20.stl"}
for k, p in F.items():
    m = tmesh(read_tris(p))
    parts = [s for s in m.split(only_watertight=False)]
    ms = []
    for s in parts:
        if len(s.faces) < 4: continue
        M = man(s)
        if M.status() == mf.Error.NoError and M.volume() > 0: ms.append(M)
    summed = sum(M.volume() for M in ms)
    U = mf.Manifold.batch_boolean(ms, mf.OpType.Add) if len(ms) > 1 else ms[0]
    u = U.volume()
    print(f"{k:10s} shells {len(parts):5d} manifold-ok {len(ms):5d}  summed {summed:8.1f}  union {u:8.1f}  over {100*(summed/u-1):5.1f}%  18kY {u*15.5/1000:6.2f} g  bodies {len(U.decompose())}", flush=True)

# 12#10010P interlocked rings
m = tmesh(read_tris(OR + "12#10010P.stl"))
sh = m.split(only_watertight=False)
tor = [s for s in sh if 1.9 < max(s.extents) < 2.6 and len(s.faces) > 100]
print("12#: ring-sized shells", [np.round(s.extents, 2).tolist() for s in tor])
best = None
for i in range(len(tor)):
    for j in range(i + 1, len(tor)):
        A, B = tor[i], tor[j]
        pa = A.sample(200000); d, _ = cKDTree(B.sample(200000)).query(pa)
        q = pa[np.argsort(d)[:200]]
        cp, dist, _ = trimesh.proximity.closest_point(B, q)
        print(f"  pair {i}-{j}: min surface gap ~ {dist.min():.3f} mm (sample-based {d.min():.3f})")
