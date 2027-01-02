"""Run: uv run python engine/test_castability.py  (offline, synthetic shapes, ~1 min)"""
import numpy as np
import trimesh
from shapely.geometry import Polygon

import castability
from castability import analyse, fill_length, prepare, read_triangles, solid_of  # noqa: F401


def tris(*meshes):
    return np.concatenate([m.triangles for m in meshes])


def dumbbell(neck_d):
    a = trimesh.creation.icosphere(subdivisions=4, radius=2.5)
    b = a.copy()
    a.apply_translation([-5.5, 0, 0])
    b.apply_translation([5.5, 0, 0])
    neck = trimesh.creation.cylinder(radius=neck_d / 2, height=8.0, sections=48)
    neck.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    return tris(a, b, neck)


def steps(m):
    f = analyse(m.triangles, kind='pendant', scale=1.0, max_points=400_000)[0]['checks']['flow']
    return f['transitions']['abrupt_count'], f['reasons']


# a hole in the delivered file is named, whoever closes it (trimesh's split fills a one-triangle hole unasked)
ball = trimesh.creation.icosphere(subdivisions=3, radius=4.0).triangles
for t, n in ((ball, 0), (ball[1:], 3)):
    r = analyse(t, kind='pendant', scale=1.0, max_points=100_000)[0]
    said = [x for x in r['checks']['print']['reasons'] if 'open edges' in x]
    assert r['repair']['open_edges_as_read'] == n and bool(said) == bool(n), (n, r['repair'], said)
print('ok a one-triangle hole in the file is named')

# dropped fragments are counted with their volume: under 4 faces closes no body, so it is 0 mm3
r = analyse(np.concatenate([ball, ball[:1] + 9.0]), kind='pendant', scale=1.0, max_points=100_000)[0]
assert '1 debris triangles/fragments dropped (under 4 faces each: 0 mm3 of metal)' in r['checks']['print']['reasons'], r
print('ok dropped debris is counted with its volume')

# 0. an abrupt step is a thin section on a thick one, never the thick one's own corner (a bevel along a bar)
for deg in (60, 70, 80):
    bevel = trimesh.creation.extrude_polygon(Polygon([(0, 0), (6, 0), (6 - 3 / np.tan(np.radians(deg)), 3), (0, 3)]), 8.0)
    assert steps(bevel)[0] == 0, (deg, steps(bevel))
for web in (0.4, 0.7):
    block, sheet = trimesh.creation.box((4, 4, 4)), trimesh.creation.box((5, 4, web))
    sheet.apply_translation((4, 0, 0))
    n, why = steps(trimesh.boolean.union([block, sheet], engine='manifold'))
    assert n >= 4 and any('abrupt' in r for r in why), (web, n, why)
print('ok abrupt steps: a bevel has none, a thin web on a block is one')

# 1. thin-neck dumbbell: the second ball is a mass fed only through the neck → flow flags it
rep, _ = analyse(dumbbell(0.8), kind='pendant', scale=1.0, max_points=400_000)
fl = rep['checks']['flow']
assert fl['verdict'] in ('warn', 'fail'), fl
assert fl['n_porosity_risk'] >= 1, fl
m = fl['isolated_masses'][0]
assert abs(abs(m['centre'][0]) - 5.5) < 2.6 and abs(m['mass_volume_mm3'] - 65.4) < 6 and m['modulus_mass_mm'] > 2 * m['modulus_neck_mm'], m
hot = [s for s in fl['suggested_sprues'] if s['reason'] == 'hot spot']
assert len(hot) == 2 and {np.sign(s['point'][0]) for s in hot} == {-1, 1}, hot   # one feeder per ball
print('ok dumbbell 0.8 neck: flow', fl['verdict'], 'mass', m['modulus_mass_mm'], 'neck', m['modulus_neck_mm'])

# 1a. the hot-spot count is the median over the shifted cell grids (issue #66: 91.stl read 9-18 on one mesh),
# so moving the piece by part of a cell does not change the judged count
hg = fl['hot_spot_grid']
assert len(hg['counts']) == 9 and hg['min'] <= hg['median'] <= hg['max'], hg
assert fl['hot_spot_sprues_max_per_part'] == int(np.ceil(hg['median'])) == 2, hg
rep, _ = analyse(dumbbell(0.8) + 0.13, kind='pendant', scale=1.0, max_points=400_000)
assert rep['checks']['flow']['hot_spot_sprues_max_per_part'] == 2, rep['checks']['flow']['hot_spot_grid']
print('ok hot-spot count is pose-independent:', hg)

# 1b. same with a 0.15 neck: below every proven gauge and everything beyond it depends on it → thickness FAIL
rep, _ = analyse(dumbbell(0.15), kind='pendant', scale=1.0, max_points=400_000)
th = rep['checks']['thickness']
assert th['verdict'] == 'fail' and rep['verdict'] == 'fail', th
loc = th['locations'][0]
assert loc['role'] == 'bridge' and loc['thickness_mm'] < 0.18 and abs(loc['centre'][0]) < 3, loc
print('ok dumbbell 0.15 neck: thickness fail at', loc['centre'], loc['thickness_mm'])

# 2. sealed cavity: a 6 mm cube with a closed 2 mm void inside → trapped resin, print FAIL
outer = trimesh.creation.box((6, 6, 6))
void = trimesh.creation.box((2, 2, 2))
void.invert()
rep, _ = analyse(tris(outer, void), kind='pendant', scale=1.0, max_points=300_000)
pr = rep['checks']['print']
assert pr['verdict'] == 'fail' and pr['n_sealed_cavities'] == 1, pr
assert abs(pr['sealed_cavities'][0]['volume_mm3'] - 8.0) < 0.05, pr['sealed_cavities']
assert abs(rep['checks']['weight']['volume_mm3'] - 208.0) < 0.1, rep['checks']['weight']
print('ok sealed cavity:', pr['sealed_cavities'][0])

# 2b. the inner wall exported with outward normals: the union reads it solid, even-odd slicers hollow → warn
rep, _ = analyse(tris(outer, trimesh.creation.box((2, 2, 2))), kind='pendant', scale=1.0, max_points=300_000)
pr = rep['checks']['print']
assert pr['verdict'] == 'warn' and len(pr['nested_shells']) == 1, pr
print('ok nested shell flagged')

# 2c. a flat, stone-sized void in our own metal is a sealed cavity (GEOM-06); only a designer file has placeholders
import manifold3d as m3
slab = m3.Manifold.cube([10, 10, 4], True)
disc = m3.Manifold.cylinder(1.0, 1.5, 1.5, 48, True)
holed = solid_of(trimesh.Trimesh(*(lambda q: (np.asarray(q.vert_properties)[:, :3], q.tri_verts))((slab - disc).to_mesh())))
for kw in ({'solid': holed}, {}):
    src_ = np.asarray(castability._to_trimesh(holed).triangles)
    rep, _ = analyse(src_, kind='pendant', scale=1.0, max_points=200_000, **kw)
    pr = rep['checks']['print']
    assert pr['verdict'] == 'fail' and pr['n_sealed_cavities'] == 1, (kw, pr)
    assert abs(rep['checks']['weight']['volume_mm3'] - holed.volume()) < 0.01, rep['checks']['weight']
    rep, _ = analyse(src_, kind='pendant', scale=1.0, max_points=200_000, designer_file=True, **kw)
    assert rep['checks']['print']['n_sealed_cavities'] == 0 and rep['checks']['weight']['volume_mm3'] == 400.0
print('ok a flat void is a cavity in our metal, a placeholder in a designer file')

# 2d. two shells that overlap are one valid manifold3d solid; their metal counts once (GEOM-07)
b1, b2 = trimesh.creation.box((6, 6, 3)), trimesh.creation.box((6, 6, 3)).apply_translation([3, 0, 0])
both = trimesh.util.concatenate([b1, b2])
rep, _ = analyse(np.asarray(both.triangles), kind='pendant', scale=1.0, max_points=200_000, solid=solid_of(both))
wt = rep['checks']['weight']
assert abs(wt['volume_mm3'] - 162.0) < 0.01 and wt['bodies'] == 1, wt
from weight import density
assert wt['grams']['gold_21k_yellow'] == round(162.0 * density('21k') / 1000, 2), wt['grams']   # one density table
print('ok overlapping shells counted once')

# 2e. a ring whose finger axis is no world axis: the shank is not graded, and the report says so (GEOM-16)
tilted = trimesh.creation.annulus(r_min=8.5, r_max=10.0, height=3.0, sections=128)
tilted.apply_transform(trimesh.transformations.rotation_matrix(np.radians(40), [1, 1, 0]))
rep, _ = analyse(tilted.triangles, kind='ring', scale=1.0, max_points=200_000)
th = rep['checks']['thickness']
assert th['verdict'] == 'warn' and any('not graded' in r for r in th['reasons']), th['reasons']
print('ok unseen finger hole is said')

# 3. uniform band, ID 17, 1.5 thick, 3 wide → everything passes; ring frame and shank found
band = trimesh.creation.annulus(r_min=8.5, r_max=10.0, height=3.0, sections=256)
rep, _ = analyse(band.triangles, scale=1.0, max_points=400_000)
assert rep['verdict'] == 'pass', {k: v['verdict'] for k, v in rep['checks'].items()}
sh = rep['checks']['thickness']['shank']
assert abs(sh['bore_diameter_mm'] - 17.0) < 0.3 and abs(sh['thickness_mm'] - 1.5) < 0.06, sh
g18 = rep['checks']['weight']['grams']['gold_18k_yellow']
assert abs(g18 - np.pi * (10 ** 2 - 8.5 ** 2) * 3 * 15.5 / 1000) < 0.05, g18
print('ok uniform band: PASS, shank', sh['thickness_mm'], '18k', g18, 'g')

# 3b. the same band at 0.9 thick fails the solid-shank floor (CONVENTIONS §2: ≥ 1.0 warn, < 0.8 fail → warn)
rep, _ = analyse(trimesh.creation.annulus(r_min=8.5, r_max=9.4, height=3.0, sections=256).triangles,
                 scale=1.0, max_points=400_000)
assert rep['checks']['thickness']['shank']['verdict'] == 'warn', rep['checks']['thickness']['shank']
print('ok thin band shank warn')

# 4. two rings 0.1 mm apart → they fuse (CONVENTIONS §5: ≥ 0.3). Proven files ship gaps down to 0.037 (20),
# so this warns, naming the proven file, with the location; below 85 % of the closest proven gap it fails
r1 = trimesh.creation.annulus(r_min=8.5, r_max=10.0, height=2.0, sections=256)
r2 = r1.copy()
r2.apply_translation([0, 0, 2.1])
rep, _ = analyse(tris(r1, r2), kind='ring', scale=1.0, max_points=400_000)
cl = rep['checks']['clearance']
assert cl['verdict'] == 'warn' and cl['n_fusing_pairs'] == 1 and abs(cl['min_gap_mm'] - 0.1) < 0.01, cl
assert abs(cl['fusing_pairs'][0]['location'][2] - 1.05) < 0.1, cl['fusing_pairs']
assert 'proven file 20' in cl['reasons'][0], cl['reasons']
print('ok rings 0.1 apart: clearance warn, gap', cl['min_gap_mm'], 'at', cl['fusing_pairs'][0]['location'])

r3 = r1.copy()
r3.apply_translation([0, 0, 2.02])
rep, _ = analyse(tris(r1, r3), kind='ring', scale=1.0, max_points=400_000)
cl = rep['checks']['clearance']
assert cl['verdict'] == 'fail' and abs(cl['min_gap_mm'] - 0.02) < 0.005 and cl['fail_floor_mm'] < 0.035, cl
print('ok rings 0.02 apart: clearance fail (closer than any proven file)')

# 4b. 0.5 mm apart is fine
r2.apply_translation([0, 0, 0.4])
rep, _ = analyse(tris(r1, r2), kind='ring', scale=1.0, max_points=400_000)
assert rep['checks']['clearance']['verdict'] == 'pass', rep['checks']['clearance']
print('ok rings 0.5 apart: clearance pass')

# 5. units: a 2 cm-scale file (max extent < 8) is read as cm
P = prepare(trimesh.creation.annulus(r_min=0.85, r_max=1.0, height=0.3).triangles)
assert P['units'].startswith('cm') and abs(P['solid'].volume() - np.pi * (100 - 72.25) * 3) < 3, P['units']
assert fill_length(0.27) == 6.0
print('ok units')

# 6. proven floors (founder rule #23): a thin web inside the proven range warns and names the proven file;
# the same web thinner than every proven file fails. PROVEN is pinned here so the
# synthetic case does not move when the calibration table is regenerated.
import castability as C  # noqa: E402

C.PROVEN = {'thickness.web_t.plate': {'value': 0.131, 'file': 'EE1'},
            'print.web_t.any': {'value': 0.097, 'file': 'EE2'}}


def web(t, w=2.0, d=2.5):
    """A 4 mm block with a thin w × d sheet of thickness t sticking out of one face (a scallop web)."""
    block = trimesh.creation.box((4, 4, 4))
    sheet = trimesh.creation.box((d + 0.5, w, t))
    sheet.apply_translation([2 + d / 2 - 0.25, 0, 0])
    return tris(block, sheet)


assert C.grade_patch('thickness', 'plate', 'tip', 0.13, 10.0)[:2] == ('warn', 'web')
assert C.grade_patch('thickness', 'plate', 'tip', 0.10, 10.0)[0] == 'fail'        # < 0.85 × 0.131
assert C.grade_patch('thickness', 'plate', 'tip', 0.13, 90.0)[0] == 'warn'        # area is reported, not graded
assert C.grade_patch('thickness', 'plate', 'bridge', 0.17, 3.0)[0] == 'fail'      # no proven plate bridge
assert C.grade_patch('thickness', 'wire', 'tip', 0.13, 3.0)[0] == 'warn'          # held to the plate entry
assert C.grade_patch('thickness', 'prong', 'tip', 0.17, 3.0)[0] == 'fail'         # no proven prong web
assert C.grade_patch('thickness', 'plate', 'tip', 0.05, 1.0)[:2] == ('warn', 'tip')
rep, _ = analyse(web(0.14), kind='pendant', scale=1.0, max_points=600_000)
th = rep['checks']['thickness']
webs = [l for l in th['locations'] if l.get('kind') == 'web']
# the web itself still grades warn (EE1 carries a thinner one), but it is a true wall of 10 mm2: refused. A designer
# file that somebody cast is evidence, not our floor
assert th['verdict'] == 'fail' and webs and all(l['level'] == 'warn' for l in webs), th['locations'][:3]
assert any(r.startswith('walls under 0.25 mm') for r in th['reasons']), th['reasons']
assert any('EE1' in r for r in th['reasons']) and abs(webs[0]['thickness_mm'] - 0.14) < 0.02, th['reasons']
print('ok 0.14 web: refused, the web graded warn;', th['reasons'][0])
rep, _ = analyse(web(0.07), kind='pendant', scale=1.0, max_points=600_000)
assert rep['checks']['thickness']['verdict'] == 'fail' and rep['verdict'] == 'fail', rep['checks']['thickness']['reasons']
print('ok 0.07 web: fail,', rep['checks']['thickness']['reasons'][0])

# 6b. a caller's own valid manifold (engine/lighten.py, job.py) is the union itself (prepare_solid): no weld, so
# neither the false 'no closed solid' of the 2.38 M-face sunflower (the 10 µm weld fused its pinch points,
# analysis/WEIGHT_VARIANTS.md §6) nor repair-lite's 6.7 GB on a 4.4 M-face mesh (CB18, #376).
# _solid_fallback still covers an invalid caller solid.
import manifold3d as mf  # noqa: E402

from castability import _solid_fallback  # noqa: E402

ball = trimesh.creation.icosphere(subdivisions=3, radius=3.0)
man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(ball.vertices, np.float32), tri_verts=np.asarray(ball.faces, np.uint32)))
prep = prepare(ball.triangles, scale=1.0)
assert _solid_fallback(prep, man) is prep                            # same metal: repair-lite is kept
lost = {'ok': False, 'reason': 'no closed solid shell', 'open_shells': [], 'debris': [], 'n_input_faces': 9, 'units': 'mm'}
fb = _solid_fallback(lost, man)
assert fb['ok'] and fb['solid'] is man and fb['open_shells'] == [] and 'weld' in fb['solid_fallback'], fb
assert _solid_fallback({**prep, 'scale': 10.0}, man.scale([0.5, 0.5, 0.5]))['solid'] is prep['solid']  # cm input: never
speck = trimesh.creation.icosphere(subdivisions=1, radius=0.1)        # repair-lite sees only a speck of the metal
rep, _ = analyse(speck.triangles, kind='pendant', scale=1.0, max_points=200_000, solid=man)
assert rep['verdict'] != 'fail' and abs(rep['checks']['weight']['volume_mm3'] - man.volume()) < 0.5, rep['checks']['weight']
assert 'from_solid' in rep['repair'], rep['repair']
strip = lambda r: {k: v for k, v in r.items() if k != 'seconds'} | {'repair': {k: v for k, v in r['repair'].items()
                                                                              if k not in ('seconds', 'from_solid')}}
rep, _ = analyse(ball.triangles, kind='pendant', scale=1.0, max_points=200_000, solid=man)
ref, _ = analyse(ball.triangles, kind='pendant', scale=1.0, max_points=200_000)
assert 'from_solid' in rep['repair'] and strip(rep) == strip(ref), (rep['repair'], ref['repair'])
hollow = mf.Manifold.cube((6, 6, 6), True) - mf.Manifold.cube((2, 2, 2), True)     # a sealed cavity
ht = trimesh.Trimesh(np.asarray(hollow.to_mesh().vert_properties)[:, :3], np.asarray(hollow.to_mesh().tri_verts))
rep, _ = analyse(ht.triangles, kind='pendant', scale=1.0, max_points=200_000, solid=hollow)
ref, _ = analyse(ht.triangles, kind='pendant', scale=1.0, max_points=200_000)
assert rep['checks']['print']['verdict'] == 'fail' and strip(rep) == strip(ref), (rep['checks']['print'], ref['repair'])
print('ok caller solid: the union itself, the same report as repair-lite (ball, sealed cavity),',
      rep['checks']['weight']['volume_mm3'], 'mm3')

# 6c. no caller solid (job.py, verify.py pass bare triangles): the triangles' own exactly shared vertices give it.
# On CB02's whole-figure pavé (#136) the weld kept 0.012 of a valid 412.7 mm3 manifold: a false 'no closed solid'
import castability as C  # noqa: E402

es = C.exact_solid(ball.triangles)
assert es is not None and abs(es.volume() - man.volume()) < 1e-3, es
assert C.exact_solid(ball.triangles[:-6]) is None                     # an open surface is not a solid
real_prepare = C.prepare
try:
    C.prepare = lambda tris, scale=None, **_: {**lost, 'scale': scale or 1.0}   # repair-lite lost all the metal
    rep, _ = analyse(ball.triangles, kind='pendant', scale=1.0, max_points=200_000)
    assert rep['verdict'] != 'fail' and 'solid_fallback' in rep['repair'], rep.get('reason')
    assert abs(rep['checks']['weight']['volume_mm3'] - man.volume()) < 0.5, rep['checks']['weight']
    C.prepare = lambda tris, scale=None, **_: {**lost, 'scale': 10.0}      # cm input: the mm solid is never used
    rep, _ = analyse(ball.triangles, kind='pendant', max_points=200_000)
    assert rep['verdict'] == 'fail' and rep['reason'] == 'no closed solid shell', rep.get('reason')
finally:
    C.prepare = real_prepare
print('ok exact solid: recovered when the weld loses a valid manifold, never for an open surface or cm input')

# 6d. closed=True (finish.py's guard on a watertight engine mesh, #312): the exact-duplicate weld runs first and
# gives the same report (H6's finish input: 93.5 -> 41.2 s, the same report, analysis/finish_job/cast_closed.json)
strip = lambda r: {k: v for k, v in r.items() if k != 'seconds'} | {'repair': {k: v for k, v in r['repair'].items() if k != 'seconds'}}
assert ball.is_watertight
p9 = C.prepare(ball.triangles, scale=1.0, closed=True)
assert p9['ok'] and not p9['open_shells'] and p9['weld'].startswith('exact duplicates'), p9.get('weld')
a, _ = analyse(ball.triangles, kind='pendant', scale=1.0, max_points=200_000)
b, _ = analyse(ball.triangles, kind='pendant', scale=1.0, max_points=200_000, closed=True)
assert strip(a) == strip(b), (a['verdict'], b['verdict'])
print('ok closed=True: exact weld first, the same report')

# a thin wall is told with its place: without it N6's (the floor under a post hole) took a script to find
slab = trimesh.creation.box((12, 12, 2.0)).apply_translation([0, 0, 0])
pit = trimesh.creation.cylinder(radius=1.5, height=2.0, sections=64).apply_translation([3.0, -2.0, 0.35])   # its floor: 0.35 mm
note = [n for n in analyse(trimesh.boolean.difference([slab, pit], engine='manifold').triangles, kind='pendant', scale=1.0,
                           max_points=400_000)[0]['risky'] if n.startswith('RISKY')]
assert len(note) == 2 and ' mm at [' in note[1], note                  # how many, then the places of the one kind
place = np.array([float(v) for v in note[1].split(' mm at [')[1].split(']')[0].split(',')])
assert np.linalg.norm(place - [3.0, -2.0, -0.825]) < 0.4, note
print('ok a thin wall is told with its place')

# 7. the committed calibration (analysis/CASTABILITY_CALIBRATION.md): no production-proven designer file FAILs,
# every raw Tripo GLB still FAILs, and engine/castability_proven.json is what the reports give
import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

CAL = Path(__file__).resolve().parents[1] / 'analysis' / 'castability'
for out in (CAL / 'out', CAL / 'out_22k'):
    reps = {f.stem: json.loads(f.read_text()) for f in out.glob('*.json') if f.name != 'summary.json'}
    designer = {k: r['verdict'] for k, r in reps.items() if 'tripo/' not in r.get('file', '')}
    tripo = {k: r['verdict'] for k, r in reps.items() if 'tripo/' in r.get('file', '')}
    assert all(v in ('pass', 'warn') for v in designer.values()), {k: v for k, v in designer.items() if v not in ('pass', 'warn')}
    assert all(v == 'fail' for v in tripo.values()), tripo
    assert out.name != 'out' or (len(designer) == 47 and len(tripo) == 7), (len(designer), len(tripo))
    print(f'ok {out.name}: {len(designer)} designer reports, 0 FAIL; {len(tripo)} raw Tripo, all FAIL')
# the pipeline view (after engine/repair.py) is reported, not asserted here: its FAILs are repair defects
# (CASTABILITY_CALIBRATION §2b), which the Phase 1 exit test (tools/phase1_exit.py) holds repair to
rep_fail = sorted(f.stem for f in (CAL / 'out_repaired').glob('*.json')
                  if f.name != 'summary.json' and json.loads(f.read_text())['verdict'] not in ('pass', 'warn'))
print('info out_repaired FAIL (repair defects, §2b):', rep_fail)
r = subprocess.run([sys.executable, str(CAL / 'proven_floors.py'), '--check'], capture_output=True, text=True)
assert r.returncode == 0, r.stdout + r.stderr
print('ok', r.stdout.strip())


# a ball counts only for its own body: a thin plate read its thick neighbour's metal across the play between them
def _plate_and_block(gap):
    plate = m3.Manifold.cube((0.8, 8, 8), True)
    if gap is None:
        return [plate]
    block = m3.Manifold.cube((2.4, 8, 8), True)
    block = block.translate((0.4 + gap + 1.2, 0, 0))
    return [plate, block]


_read = {}
for _gap in (None, 0.05, 0.10, 0.20, 0.30):
    _F = castability.thickness_field(_plate_and_block(_gap))
    _F = _F[0] if isinstance(_F, tuple) else _F
    _T = _F['T'][_F['L'] == 0]
    _read[_gap] = round(float(_T.max()), 3)
print('plate reads', _read)
assert all(v < 1.0 for v in _read.values()), _read
print('ok a thin plate does not read its neighbour')
