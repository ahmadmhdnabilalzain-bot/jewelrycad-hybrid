"""Our closest TAKIM 6 R, best case: the engine's own pieces on a CLEAN dome (no Tripo sketch). The ring CAD path
(cad.plan) has no dome / relief head, so this is the library, not a job:
  1. band: cad.plan's shank builder from a hand intent (designer C8: 4.0 x 1.25 at the bottom -> 5.7 x 1.46 at the
     sides, ID 18.84);
  2. an oval bombe plate 24 x 31 mm, 0.6 mm skin, top 2.1 above the hole (manifold3d);
  3. engine/lattice.lattice(flower_of_life, openwork, 0.28 infill) on the plate: the regeneration the mesh path
     runs on a Tripo dome;
  4. cad.ornaments.flower: a 10-petal centre flower;
  5. engine/texture 'hammered' on the band's outer face (the nearest texture to the designer's pebbling).
usage: build_takim.py OUT_DIR"""
import sys, json, time, copy
from pathlib import Path
ROOT = Path('/home/user/jewelrycad-hybrid')
sys.path[:0] = [str(ROOT / 'engine')]
import numpy as np, trimesh, manifold3d as m3d
import seats
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rep, t0 = {}, time.time()
ID = 18.84; r0 = ID / 2
# 1. band from cad.plan with a shank-only intent
d = json.loads((ROOT / 'analysis/designer_vs_ours/intents/011_hand.intent.json').read_text())
d = copy.deepcopy(d); d['id_mm'] = ID; d['expect']['id_mm'] = ID
sh = next(e for e in d['elements'] if e['name'] == 'shank')
p = sh['path']; th = np.asarray(p['theta'], float)  # 0 = head, 180 = bottom
f = np.clip((180 - th) / 90, 0, 1)                  # 0 at the bottom .. 1 at the sides and above
p['w'] = list(np.round(4.0 + 1.7 * f, 3)); p['t'] = list(np.round(1.25 + 0.21 * f, 3)); p['r_in'] = [r0] * len(th)
sh['params'].update(id_mm=ID, width_bottom=4.0, thickness_bottom=1.25, width_top=5.7, thickness_top=1.46)
d['elements'] = [sh]
from cad import plan
asm, prep = plan.build(d)
band = asm.to_mesh()
rep['band'] = {'faces': len(band.faces), 'extents': band.extents.round(2).tolist()}
# 2. bombe plate: ellipsoid cap, semi-axes 12 x 15.5, top at r0 + 2.1, skin 0.6, cut at the band's outside
ztop = r0 + 2.1 + 1.46
zc = r0 + 0.2
def ell(a, b, c, z):
    return m3d.Manifold.sphere(1.0, 192).scale([a, b, c]).translate([0, 0, z])
outer = ell(12.0, 15.5, ztop - zc, zc); inner = ell(11.4, 14.9, ztop - zc - 0.6, zc)
cut = m3d.Manifold.cube([40, 40, 20]).translate([-20, -20, zc])
plate = (outer - inner) ^ cut
U = seats.trimesh_to_manifold(band) + plate
mesh = seats.manifold_to_trimesh(U)
rep['plate'] = {'top_z': round(ztop, 2), 'skin': 0.6}
# 3. flower-of-life openwork on the plate
import surface_pave as SP, lattice as LT
pred = lambda P: (P[:, 2] > zc + 0.35) & ((P[:, 0] / 12.0) ** 2 + (P[:, 1] / 15.5) ** 2 < 0.93)
region = SP.SurfaceRegion(mesh, pred, spacing=0.08, smooth=1.0, outward=lambda P: np.tile([0, 0, 1.0], (len(P), 1)))
st = LT.lattice(region, 'flower_of_life', cell=2.4, infill=0.28, frame=1.2, mode='openwork')
rep['lattice'] = {k: v for k, v in (st.meta or {}).get('report', {}).items() if not isinstance(v, (list, dict))}
mesh, dropped = SP.apply(mesh, [st])
rep['lattice']['chips_dropped'] = dropped
print('lattice done', round(time.time() - t0), flush=True)
# 4. centre flower, 10 petals
from cad import ornaments as O
fl = O.flower(n_petals=10, petal_l=3.2, petal_w=1.6, tilt_deg=15, hub_d=1.8, centre_bead=True, layers=1)
fm = O.to_mesh(fl.shape, chord=0.005); fm.apply_translation([0, 0, ztop - 0.3])
U = seats.trimesh_to_manifold(mesh) + seats.trimesh_to_manifold(fm)
mesh = seats.manifold_to_trimesh(U)
# 5. hammered band (outer face) as the pebbling
import texture as TX
try:
    tm, trep = TX.apply_layers(mesh, [{'kind': 'hammered', 'region': 'outer'}], ring=True, bore_r=r0)
    rep['texture'] = {k: v for k, v in trep.items() if k in ('layers', 'notes')}
    mesh = tm
except Exception as ex:
    rep['texture'] = {'error': repr(ex)}
print('texture done', round(time.time() - t0), flush=True)
mesh.export(out / 'takim_ours.stl')
rep.update(faces=len(mesh.faces), extents=mesh.extents.round(2).tolist(), watertight=bool(mesh.is_watertight),
           seconds=round(time.time() - t0))
(out / 'takim_ours.json').write_text(json.dumps(rep, indent=1, default=str))
print(json.dumps(rep, default=str)[:2000])
