import trimesh, numpy as np
from scipy.spatial import cKDTree
D = "C:/Users/Opera/Downloads/Designer STL/"
a = trimesh.load(D+"50.stl"); b = trimesh.load(D+"51.stl")
for n,m in (("50",a),("51",b)):
    print(n, len(m.faces), m.bounds.round(3).tolist(), m.extents.round(3), "wt", m.is_watertight)
ta, tb = cKDTree(a.vertices), cKDTree(b.vertices)
dab,_ = tb.query(a.vertices); dba,_ = ta.query(b.vertices)
print("a->b dist pct", np.percentile(dab,[50,90,99,100]).round(4))
print("b->a dist pct", np.percentile(dba,[50,90,99,100]).round(4))
for n,d,m in (("50 only",dab,a),("51 only",dba,b)):
    sel = m.vertices[d>0.02]
    print(n, len(sel), sel.min(0).round(2) if len(sel) else None, sel.max(0).round(2) if len(sel) else None)
np.save("analysis/A2_designer_sets/diff_a.npy", a.vertices[dab>0.02]); np.save("analysis/A2_designer_sets/diff_b.npy", b.vertices[dba>0.02])
