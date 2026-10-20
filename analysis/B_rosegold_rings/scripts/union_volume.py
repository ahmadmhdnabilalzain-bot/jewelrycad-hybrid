"""Repair-light + boolean union volume. Merges near-duplicate vertices (1e-3 mm), fills simple holes,
unions all closed shells with manifold3d. Reports shells that stay open."""
import sys, numpy as np, trimesh, manifold3d as mf
D = {"18k_rose": 15.15, "14k_rose": 13.0, "18k_yellow": 15.5, "14k_yellow": 13.1}
for n in sys.argv[1:]:
    m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({n}).stl", process=False)
    m.merge_vertices(digits_vertex=3)
    m.update_faces(m.nondegenerate_faces()); m.remove_unreferenced_vertices()
    shells = m.split(only_watertight=False)
    ok, bad = [], []
    for s in shells:
        if not s.is_watertight:
            trimesh.repair.fill_holes(s); trimesh.repair.fix_normals(s)
        if s.is_watertight and s.volume > 1e-4:
            if s.volume < 0: s.invert()
            ok.append(s)
        elif s.extents.max() > 0.3: bad.append(s)
    U = mf.Manifold()
    for s in ok:
        U = U + mf.Manifold(mf.Mesh(vert_properties=np.asarray(s.vertices, np.float32), tri_verts=np.asarray(s.faces, np.uint32)))
    vol = U.volume(); naive = sum(s.volume for s in ok)
    print(f"{n}: shells={len(shells)} closed={len(ok)} still_open(>0.3mm)={len(bad)} "
          f"open_ext={[np.round(b.extents,2).tolist() for b in bad][:4]} union_vol={vol:.2f} sum_vol={naive:.2f} overlap={naive-vol:.2f} "
          + " ".join(f"{k}={vol*v/1000:.2f}g" for k, v in D.items()) + f" union_genus={U.genus()}")
