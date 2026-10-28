"""Our closest 91 (flat woven-link strip with rails and a box clasp) from the engine library; no job path builds a
woven/rope bracelet in CAD (engine/bracelet.py: stone line links, station bars, bangles). Pieces:
two Ø2.0 rails 183.6 long at y = ±7.76 (designer A2), Ø1.4 rungs every 6.0 mm, a 3-strand cad.ornaments.rope down
the middle in place of the hollow interlocking links (the library has no hollow link), and findings.box_clasp
(box fused on one end, tongue on the other). Flat, as the designer lays it out."""
import sys, json, time
from pathlib import Path
ROOT = Path('/home/user/jewelrycad-hybrid')
sys.path[:0] = [str(ROOT / 'engine')]
import numpy as np, trimesh, manifold3d as m3d
import seats, findings as F
from cad import ornaments as O
out = Path(sys.argv[1]); t0 = time.time()
Lr, yr = 183.6, 7.76
x = np.linspace(0, Lr, 60)
parts = []
for s in (1, -1):
    parts.append(O.wire(np.c_[x, np.full_like(x, s * yr), np.zeros_like(x)], 2.0, name=f'rail{s}'))
rope = O.rope(np.c_[x, np.zeros_like(x), np.zeros_like(x)], strand_d=0.8, strands=3)  # the library's thickest rope strand (GAUGE rope_strand 0.5-0.8)
parts.append(rope)
for xi in np.arange(3.0, Lr - 1, 6.0):
    for s in (1, -1):
        parts.append(O.wire(np.array([[xi, s * 0.6, 0], [xi, s * (yr - 0.2), 0]]), 1.4, name='rung'))
mans = [seats.trimesh_to_manifold(O.to_mesh(p.shape, chord=0.005)) for p in parts]
cl = F.box_clasp(15.5, 18, height=4.7)
box = cl['box'].manifold()
bb = box.bounding_box()
box = box.translate([Lr - 0.5 - bb[0], -(bb[1] + bb[4]) / 2, -(bb[2] + bb[5]) / 2])
tg = cl['tongue'].manifold(); tb = tg.bounding_box()
tg = tg.translate([-tb[3] + 0.5, -(tb[1] + tb[4]) / 2, -(tb[2] + tb[5]) / 2])
U = m3d.Manifold.batch_boolean(mans + [box, tg], m3d.OpType.Add)
mesh = seats.manifold_to_trimesh(U)
mesh.export(out / '91_ours.stl')
rep = {'faces': len(mesh.faces), 'extents': mesh.extents.round(2).tolist(), 'volume_mm3': round(U.volume(), 1),
       'bodies': len(U.decompose()), 'clasp': cl['dims'], 'seconds': round(time.time() - t0)}
(out / '91_ours.json').write_text(json.dumps(rep, indent=1, default=str)); print(rep)
