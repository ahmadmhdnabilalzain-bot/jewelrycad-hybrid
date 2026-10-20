"""Volume estimate without vertex merging: manifold union of closed shells + |signed volume| of
open shells (>0.8 mm) after trimesh hole fill. ponytail: open-shell volume is approximate (missing caps)."""
import sys, numpy as np, trimesh, manifold3d as mf
for n in sys.argv[1:]:
    m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({n}).stl")
    U, openv, nopen = mf.Manifold(), 0.0, 0
    for s in m.split(only_watertight=False):
        if s.is_watertight:
            if s.volume < 0: s.invert()
            U = U + mf.Manifold(mf.Mesh(vert_properties=np.asarray(s.vertices, np.float32), tri_verts=np.asarray(s.faces, np.uint32)))
        elif s.extents.max() > 0.8:
            trimesh.repair.fill_holes(s); openv += abs(s.volume); nopen += 1
    v = U.volume() + openv
    print(f"{n}: closed_union={U.volume():.2f} open_shells={nopen} open_vol~{openv:.2f} total~{v:.2f} 18kRose={v*0.01515:.2f}g 14kRose={v*0.0130:.2f}g 18kY={v*0.0155:.2f}g 14kY={v*0.0131:.2f}g")
