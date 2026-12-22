"""Run: uv run python engine/test_nonring.py (offline, synthetic whole-photo scenes like Tripo makes them: a pendant
on its chain, an earring pair with ear wires, a bracelet loop, a cuff; then non-ring customer jobs end to end with
only the photo gate, the photo reader and Blender replaced)."""
import json
import math
import sys
import tempfile
import types
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import nonring as N  # noqa: E402


def union(parts):
    return trimesh.boolean.union(parts, engine='manifold')


def cyl(a, b, r, sections=24):
    return trimesh.creation.cylinder(radius=r, segment=[a, b], sections=sections)


def disc(c, r=6.0, h=2.0):
    d = trimesh.creation.cylinder(radius=r, height=h, sections=96)  # face XY, normal Z
    d.apply_translation(c)
    return d


def chain_scene():
    """A 12 mm pendant disc hanging at the bottom of a V chain (Ø 0.6 wire) 80 mm across, Y up, face XY."""
    top = np.array([0, 6.5, 0])
    parts = [disc([0, 0, 0]), cyl([0, 5.5, 0], top, 0.6)]
    for s in (-1, 1):
        parts.append(cyl(top, [s * 40, 70, 0], 0.3))
    return union(parts)


def pair_scene():
    """Two 12 mm drops 30 mm apart, each with a Ø 0.5 French-hook-like wire rising 14 mm above it, face YZ like
    Tripo's H7 (normal X)."""
    parts = []
    for z in (-15, 15):
        d = disc([0, 0, 0])
        d.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
        d.apply_translation([0, 0, z])
        parts += [d, cyl([0, 5.5, z], [0, 20, z], 0.25), cyl([0, 20, z], [0, 20, z + 5], 0.25)]
    return union(parts)


def loop_scene(r=30.0, minor=2.5):
    """A bracelet loop of centreline radius r, axis Z."""
    return trimesh.creation.torus(major_radius=r, minor_radius=minor, major_sections=128, minor_sections=24)


def spec(category, ptype, findings=(), stones=(), symmetry='mirror'):
    st = [NS(role=s[0], shape=s[1], count=s[2], size_mm_est=s[3]) for s in stones]
    return NS(piece=NS(category=category, type=ptype), findings=[NS(type=t) for t in findings], stones=st,
              symmetry=symmetry, main_stone=lambda: st[0] if st else None)


def repaired(cp):
    """The job's repair of the cast part (floor=True as in run_job: the caps must not read as a photo floor, H4)."""
    out, rep = N.repair_part(cp, floor=True)
    assert rep['solid'] and not rep.get('floor_sheets'), (rep['volume_mm3'], rep['solid_mm3_grid'], rep.get('floor_sheets'))
    return out


def grid(m, cells=160):
    return N.analysis_grid(m, cells=cells, repaired=m)


# 1. chain stripped: the kept part is the disc (+ its short bail stub), not the chain
m = chain_scene()
g = grid(m)
mask, rep = N.strip_thin(g.occ)
assert rep['stripped'], rep
ext = np.ptp(g.points(mask), axis=0)
assert ext[0] < 16 and ext[1] < 16, ext  # the 12 mm disc, not the 80 mm chain
cp = N.cast_part(m, spec('necklace', 'pendant.drop', ['chain.cable']), grid=g)
assert cp.report['chain']['stripped'] and cp.hull is not None
e = np.asarray(cp.mesh.extents)
assert abs(max(e) - 30.0) < 2.0 or max(e) <= 30.0 * 1.1, e  # scaled to the necklace class size (30 mm)
hull_ext = np.ptp(np.asarray(cp.hull.to_mesh().vert_properties)[:, :3], axis=0)
assert hull_ext.max() <= 31.5, hull_ext
assert np.ptp(np.asarray(cp.hull.to_mesh().vert_properties)[:, 2]) < hull_ext[:2].min()  # face XY: thin in Z
man, trep = N.trim(repaired(cp), cp.hull)
assert trep['bodies_kept'] >= 1 and man.volume() > 0
# solid, not a shell: the crop cuts the chain wire open, and an unsealed cut let the remesh fill leak (run 1 of the
# non-ring-jobs workflow delivered 0.01-0.13 g pieces: H5 kept 3.2 mm3 of a 29 mm butterfly)
s3 = cp.report['size']['scale_mm_per_unit'] ** 3
assert man.volume() > 0.9 * math.pi * 6.0 ** 2 * 2.0 * s3, (man.volume(), math.pi * 72 * s3)
assert len(man.decompose()) == 1, len(man.decompose())
print('chain', rep, cp.report['size'])

# 1b. the box caps survive the repair's debris pass (open scraps under 1 mm2 are dropped; one quad per cell was,
# and the fill leaked through the cut chain: H5 came back a 3.4 mm3 shell), and a repair that leaks is refused
import repair as R  # noqa: E402
assert cp.report['caps']['sheets'] >= 1, cp.report['caps']
_, drep = R.drop_debris(R.weld(cp.mesh)[0])
assert drep['dropped_open_scraps'] == 0, drep
shell = trimesh.creation.icosphere(subdivisions=3, radius=5.0)
shell.update_faces(shell.triangles_center[:, 2] < 4.0)  # a sphere with its cap open: the fill leaks
try:
    N.repair_part(N.CastPart(shell, None, np.eye(4), {}, 4 / 3 * math.pi * 125), floor=False)
    raise AssertionError('a leaked shell came back as a part')
except RuntimeError as e:
    assert 'lost the piece' in str(e), e
_, rr = N.repair_part(N.CastPart(trimesh.creation.icosphere(subdivisions=3, radius=5.0), None, np.eye(4), {},
                                 4 / 3 * math.pi * 125), floor=False)
assert rr['solid'], rr['volume_mm3']

# 2. a pendant whose reading has no chain is kept whole
cp2 = N.cast_part(m, spec('pendant', 'pendant.charm', ['bail.fixed']), grid=g)
assert cp2.hull is None and 'chain' not in cp2.report

# 3. earring pair: one earring kept, its ear wire stripped, face → XY (Tripo's YZ face turned)
p = pair_scene()
gp = grid(p)
one, prep = N.one_of_pair(gp.occ)
assert prep['pair'] and prep['open_vox'] == 0, prep
assert abs(one.sum() / gp.occ.sum() - 0.5) < 0.05
wire, wrep = N.strip_wire(one)
assert wrep['stripped'], wrep
cpe = N.cast_part(p, spec('earring', 'earring.drop', ['finding.french_hook']), grid=gp)
pts = gp.points(wire)
assert np.ptp(pts[:, 1]) < 15.5, np.ptp(pts[:, 1])  # the 12 mm drop without the 14 mm wire
he = np.ptp(np.asarray(cpe.hull.to_mesh().vert_properties)[:, :3], axis=0)
assert he[2] < he[0] and he[2] < he[1], he  # the drop's face is now XY
assert he.max() <= 25.0 * 1.15, he
print('pair', prep, wrep, cpe.report['size'])

# 4. a bracelet loop: scaled so the centreline is the ordered length, axis → Y
lp = loop_scene()
gl = grid(lp, 200)
cpl = N.cast_part(lp, spec('bracelet', 'bracelet.link'), rec=NS(construction={'length': NS(value=180.0)}), grid=gl)
assert cpl.hull is None
r = N.loop_radii(np.asarray(cpl.mesh.vertices), np.array([0, 1.0, 0]))
assert abs(2 * math.pi * r['mid'] - 180.0) / 180.0 < 0.03, r
assert np.ptp(np.asarray(cpl.mesh.vertices)[:, 1]) < 0.2 * cpl.mesh.extents.max()  # the arm axis is Y
print('loop', cpl.report['size'])

# 5. a cuff (gap at one side): the inner perimeter = the medium oval's (bracelet.oval_for_wrist)
import bracelet as B  # noqa: E402
cuff = loop_scene()
cut = trimesh.creation.box([20, 20, 10])
cut.apply_translation([30, 0, 0])
cuff = trimesh.boolean.difference([cuff, cut], engine='manifold')
gc = grid(cuff, 200)
cpc = N.cast_part(cuff, spec('bracelet', 'bracelet.cuff'), grid=gc)
a, b = B.oval_for_wrist()
rc = N.loop_radii(np.asarray(cpc.mesh.vertices), np.array([0, 1.0, 0]))
assert abs(2 * math.pi * rc['inner'] - B.ellipse_perimeter(a / 2, b / 2)) / 175 < 0.04, rc
assert rc['bins_with_metal'] < rc['bins']  # the gap is skipped, not read as a small radius
print('cuff', cpc.report['size'])

# 6. findings choices from the reading
assert N.earring_finding(spec('earring', 'earring.drop', ['finding.french_hook'])) == 'french_hook'
assert N.earring_finding(spec('earring', 'earring.chandelier', ['finding.omega'])) == 'post'
assert N.earring_finding(spec('earring', 'earring.stud')) == 'post'
assert N.earring_finding(spec('earring', 'earring.drop')) == 'drop_eye'
assert N.pendant_bail(spec('pendant', 'pendant.charm', ['bail.fixed'])) == 'none'
assert N.pendant_bail(spec('pendant', 'pendant.charm', ['bail.v_rabbit_ear'])) == 'rabbit_ear'
assert N.pendant_bail(spec('necklace', 'pendant.drop', ['chain.cable'])) == 'drop_eye'
assert N.is_line_bracelet(spec('bracelet', 'bracelet.tennis')) and not N.is_line_bracelet(spec('bracelet', 'bracelet.cuff'))

# 7. builders: an earring pair (2 bodies, bought hooks x2), a pendant with its eye, a tennis bracelet of links
man, _ = N.trim(repaired(cpe), cpe.hull)
metal, bought, brep, skin = N.build(man, spec('earring', 'earring.drop', ['finding.french_hook']), 18)
assert len(metal.decompose()) >= 2 and brep['pair'] in ('mirror', 'copy'), brep
assert abs(skin.volume() - 2 * man.volume()) < 0.01 * man.volume()  # the AI form of both earrings: both are finished
assert np.allclose(np.asarray(skin.bounding_box())[[0, 3]], np.asarray(metal.bounding_box())[[0, 3]], atol=0.5)
assert any('ear wire' in b['item'].lower() and b['qty'] == 2 for b in bought), bought
pm, _ = N.trim(repaired(cp), cp.hull)
metal_p, bought_p, prep_, _ = N.build(pm, spec('necklace', 'pendant.drop', ['chain.cable']), 22)
assert metal_p.volume() > pm.volume() and any('chain' in b['item'] for b in bought_p)
metal_l, _, lrep = N.line_bracelet(spec('bracelet', 'bracelet.tennis', stones=[('station', 'princess', 28, 5.0)]),
                                   NS(construction={'length': NS(value=165.0)}), 18)
assert lrep['links'] == 28 and abs(lrep['length_mm'] - 165) < 5.4, lrep  # GLBR-0031: 28 links for 165 mm
print('builders ok', brep['pair'], prep_['bail'], lrep['links'])


# 8. the customer job end to end on non-ring pieces (real repair, nonring, findings, seats, castability, export;
#    the photo gate, the photo reader and Blender replaced), with a ring size in the order like the gate sends
def fake(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    return mod


def preprocess(path):
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im)[..., :3].min(2) < 200
    return NS(image=im, mask=a, info={'method': 'fake'})


def check_many(photos, views=None):
    res = [NS(ok=True, reasons=[], pre=preprocess(p)) for p in photos]
    return NS(ok=True, primary=0, extra_views=[], results=res, requests=[], to_json=lambda: {'ok': True})


READINGS = {
    'P1': {'piece': {'category': 'necklace', 'type': 'pendant.drop'}, 'symmetry': 'mirror',
           'stones': [{'role': 'melee', 'shape': 'round', 'count': 12, 'arrangement': 'pave_field', 'setting': 'pave',
                       'size_ref': 'piece_width', 'size_mm_est': 1.2}],
           'findings': [{'type': 'chain.cable'}]},
    'E1': {'piece': {'category': 'earring', 'type': 'earring.drop'}, 'symmetry': 'mirror', 'stones': [],
           'findings': [{'type': 'finding.french_hook'}]},
    'B1': {'piece': {'category': 'bracelet', 'type': 'bracelet.cuff'}, 'symmetry': 'mirror', 'stones': []},
    'T1': {'piece': {'category': 'bracelet', 'type': 'bracelet.tennis'}, 'symmetry': 'polar',
           'stones': [{'role': 'station', 'shape': 'princess', 'count': 28, 'arrangement': 'line', 'setting': 'prong',
                       'size_ref': 'link_width', 'size_mm_est': 5.0, 'prongs': 4}],
           'findings': [{'type': 'clasp.box'}]},
}
import understand as U  # noqa: E402
import job  # noqa: E402

sys.modules.update({'preprocess': fake('preprocess', preprocess=preprocess, release_models=lambda: None),
                    'photo_gate': fake('photo_gate', check_many=check_many), 'render': None,
                    'lighten': None})  # weight versions are engine/test_lighten.py's (a 65 mm cuff takes ~15 min)
reader = U.RecordedProvider({k: {'spec': v} for k, v in READINGS.items()})


def photo(path):
    im = Image.new('RGB', (256, 256), 'white')
    im.paste((200, 160, 60), (70, 60, 186, 200))
    im.save(path)
    return path


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    ph = photo(tmp / 'p.png')
    for key, scene, size in (('P1', chain_scene(), {'us': 7}), ('E1', pair_scene(), None),
                             ('B1', cuff, {'wrist_mm': 165.0}), ('T1', loop_scene(), {'length_mm': 165.0})):
        glb = tmp / f'{key}.glb'
        s = scene.copy()
        s.apply_scale(1.0 / s.extents.max())  # unitless, ~1 across, like a Tripo GLB
        s.export(glb)
        d = job.run_job(ph, size, 18, 'recommended', 'cz', tmp / key, glb=glb, spec_key=key,
                        understand_provider=reader, design=key)
        r = json.loads((d / 'job_report.json').read_text())
        steps = {x['step']: x for x in r['steps']}
        names = [x['step'] for x in r['steps']]
        assert 'canonicalise' not in names and 'shank' not in names and 'gallery' not in names, names
        assert r['order']['target_id_mm'] is None and r['order']['category'] == READINGS[key]['piece']['category']
        assert steps['findings']['status'] == 'ok', steps['findings']
        assert steps['export']['status'] == 'ok', steps['export']
        assert steps['castability']['status'] == 'ok'
        assert steps['castfix']['status'] == 'ok', steps['castfix']  # NOTESA-04: repaired like a ring, without its shank
        assert r['output']['solid'], r['output']
        if key != 'T1':
            assert names[names.index('image_to_3d') + 1:names.index('findings') + 1] == \
                ['cast_part', 'repair', 'trim', 'symmetry', 'findings'], names
        if key == 'E1':
            assert steps['findings']['report']['pair'] in ('mirror', 'copy')
        if key == 'T1':
            assert steps['findings']['report']['links'] == 28
        print(key, r['status'], [(x['step'], x['status'], x['verdict']) for x in r['steps']][5:])

print('test_nonring: all checks passed')
