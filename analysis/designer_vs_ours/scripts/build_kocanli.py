"""Our closest KOCANLi with the engine library (no job path builds a CAD pendant): a leaf outline filled with
cad.ornaments.lattice_panel (hex: the nearest regular pattern to the designer's irregular vein lattice), 0.30 infill,
0.65 outline / midrib / veins, a 1.70 frame arc on the left with 6 bars, the engine's drop_eye bail
(pendant.make_pendant). Flat in XY: the library has no bend for pendants (the designer bows 8 mm)."""
import sys, json, time
from pathlib import Path
ROOT = Path('/home/user/jewelrycad-hybrid')
sys.path[:0] = [str(ROOT / 'engine')]
import numpy as np, trimesh, manifold3d as m3d
from cad import ornaments as O
import seats, pendant as PD
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
cell = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
t0 = time.time()
# leaf: base at +Y (bail end), tip at -Y; 38 long x 18 wide, slightly asymmetric (designer leaf ~ 38 x 18 inside its frame)
t = np.linspace(0, 1, 200)
L, W = 38.0, 18.0
y = L / 2 - L * t
half = W / 2 * np.sin(np.pi * t) ** 0.85 * (1 - 0.25 * t)
xr = half + 1.2 * np.sin(np.pi * t) ** 2          # right side bulges a little: asymmetric leaf
xl = -half * 0.9
leaf = np.r_[np.c_[xr, y], np.c_[xl, y][::-1][1:-1]]
leaf_c = leaf[np.linspace(0, len(leaf) - 1, 48, endpoint=False).astype(int)]  # OCC sweeps a coarse polygon
parts = []
parts.append(O.lattice_panel(leaf_c, pattern='hex', cell=cell, wire_d=0.30, frame_d=0.65, name='leaf'))
# midrib (curved) and 5 veins a side, Ø0.65, ending inside the frame
mid = np.c_[0.8 * np.sin(np.pi * t), y, np.zeros_like(t)][5:-5]
parts.append(O.wire(mid, 0.65, name='midrib'))
from shapely.geometry import Polygon, LineString
poly = Polygon(leaf).buffer(-0.2)
for k, f in enumerate(np.linspace(0.18, 0.78, 5)):
    i = int(f * 199); p0 = np.array([0.8 * np.sin(np.pi * t[i]), y[i]])
    for s in (1, -1):
        d = np.array([s * 1.0, -0.55]); d /= np.linalg.norm(d)
        seg = LineString([p0, p0 + 14 * d]).intersection(poly)
        if seg.is_empty: continue
        g = max(getattr(seg, 'geoms', [seg]), key=lambda g: g.length)
        P = np.asarray(g.coords)
        P = np.c_[np.linspace(P[0, 0], P[-1, 0], 12), np.linspace(P[0, 1], P[-1, 1], 12), np.zeros(12)]
        parts.append(O.wire(P, 0.65, name=f'vein{k}{s}'))
# frame arc Ø1.70 3 mm outside the left edge, 6 bars Ø0.75 to the leaf
ia = np.arange(10, 190)
arc = np.c_[xl[ia] - 3.0 - 1.0 * np.sin(np.pi * t[ia]), y[ia], np.zeros(len(ia))]
parts.append(O.wire(arc, 1.70, name='frame'))
for j in np.linspace(25, 165, 6).astype(int):
    a = np.array([xl[j] - 3.0 - 1.0 * np.sin(np.pi * t[j]), y[j], 0]); b = np.array([xl[j] + 0.1, y[j], 0])
    parts.append(O.wire(np.linspace(a, b, 6), 0.75, name=f'bar{j}'))
mans = [seats.trimesh_to_manifold(O.to_mesh(p.shape, chord=0.005)) for p in parts]
U = m3d.Manifold.batch_boolean(mans, m3d.OpType.Add)
pd = PD.make_pendant(U, bail='drop_eye', karat=18)
M = pd.metal.to_mesh()
mesh = trimesh.Trimesh(M.vert_properties[:, :3], M.tri_verts, process=False)
mesh.export(out / 'kocanli_ours.stl')
rep = {'parts': [p.name for p in parts], 'pendant_dims': pd.dims, 'pendant_notes': pd.notes, 'bought': pd.bought,
       'faces': len(mesh.faces), 'extents': mesh.extents.round(2).tolist(), 'volume_mm3': round(pd.metal.volume(), 2),
       'genus': pd.metal.genus(), 'lattice_meta': parts[0].meta, 'seconds': round(time.time() - t0)}
(out / 'kocanli_ours.json').write_text(json.dumps(rep, indent=1, default=str))
print(json.dumps(rep, default=str)[:1500])
