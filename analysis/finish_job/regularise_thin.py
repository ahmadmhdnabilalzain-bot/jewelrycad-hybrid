import sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2] / 'engine'))
import numpy as np, trimesh, json
from scipy.spatial import cKDTree
import castability as C
d = sys.argv[1]
a = trimesh.load(f'{d}/crisp.stl', process=False); b = trimesh.load(f'{d}/reg.stl', process=False)
print('faces', len(a.faces), len(b.faces), 'same topo', np.array_equal(a.faces, b.faces))
mv = np.linalg.norm(b.vertices - a.vertices, axis=1)
moved = mv > 1e-4
print('moved verts', moved.sum(), 'max', mv.max(), 'p50 of moved', np.median(mv[moved]))
wall = np.load(f'{d}/wall.npy')
print('wall finite share on moved', np.isfinite(wall[moved]).mean() if len(wall)==len(a.vertices) else 'len mismatch')
nrm = a.vertex_normals; dn = np.einsum('ij,ij->i', b.vertices - a.vertices, nrm)
print('outward >0.1', (dn > 0.1).sum(), 'inward >0.1', (dn < -0.1).sum())
# folded faces: normal flip vs crisp
fa, fb = a.face_normals, b.face_normals
flip = np.einsum('ij,ij->i', fa, fb) < 0
print('flipped faces', flip.sum())
for tag, m in (('crisp', a), ('reg', b)):
    rep, F = C.analyse(np.asarray(m.triangles), kind='ring', scale=1.0)
    T, P = F['T'], F['P']
    th = rep['checks']['thickness']['thickness_mm']
    thin = T < 0.06
    print(tag, rep['verdict'], {k: v['verdict'] for k, v in rep['checks'].items()}, th, 'thin samples', thin.sum(), 'of', len(T))
    if tag == 'reg' and thin.any():
        dist, _ = cKDTree(b.vertices[moved]).query(P[thin])
        print(' thin samples within 0.1 of a moved vertex:', (dist < 0.1).mean())
        dist2, _ = cKDTree(b.triangles_center[flip]).query(P[thin]) if flip.any() else (np.full(thin.sum(), 9), 0)
        print(' within 0.1 of a flipped face:', (dist2 < 0.1).mean())
        np.save(f'{d}/thinP.npy', P[thin])
