"""Run: uv run python engine/test_job.py (offline: Tripo, the photo reader, Blender and the unmerged modules are
replaced by small fakes; seats, stone_policy and export run for real on a synthetic US 7 ring)."""
import importlib.util
import json
import sys
import tempfile
import types
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import job  # noqa: E402

ID7 = 11.63 + 0.8128 * 7  # 17.32


def synthetic_ring(id_mm=ID7):
    """US 7 band, finger axis Y, with a 6.5 mm dome (the AI's 'stone in metal') on a 7 x 3 x 1.4 plate on top."""
    r = id_mm / 2
    band = trimesh.creation.annulus(r_min=r, r_max=r + 1.7, height=2.6, sections=192)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    plate = trimesh.creation.box([7.0, 3.0, 1.4])
    plate.apply_translation([0, 0, r + 2.0])
    dome = trimesh.creation.icosphere(subdivisions=3, radius=3.25)
    dome.apply_scale([1, 1, 0.5])
    dome.apply_translation([0, 0, r + 2.7])
    return trimesh.boolean.union([band, plate, dome], engine='manifold')


def bore_id(mesh):
    """Finger-hole diameter of a ring with axis Y centred at the origin: 2 x the nearest vertex in XZ."""
    V = np.asarray(mesh.vertices)
    return 2 * float(np.hypot(V[:, 0], V[:, 2]).min())


def fake(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    return m


CALLS = []
_s = importlib.util.spec_from_file_location('preprocess_real', Path(__file__).parent / 'preprocess.py')
REAL_PRE = sys.modules['preprocess_real'] = importlib.util.module_from_spec(_s)
_s.loader.exec_module(REAL_PRE)


REAL_REC, REAL_CAST = (importlib.import_module(m) for m in ('recommend', 'castability'))
importlib.import_module('bench.pave')  # the gate before export is real: loaded here, before castability is faked


def install_fakes():
    """Fakes for the modules still in open PRs, with the call signatures job.py uses."""
    def preprocess(path, copies=1):
        if copies >= 2:  # the real one-copy crop (#228), classical mask: offline
            CALLS.append(('one_copy', copies))
            return REAL_PRE.preprocess(path, method='classical', copies=copies)
        im = Image.open(path).convert('RGBA')
        a = np.asarray(im)[..., :3].min(2) < 200
        return NS(image=im, mask=a, info={'method': 'fake', 'mask_fraction': float(a.mean())})

    def check_many(photos, views=None):
        """Fake gate: a photo named 'blurry*' fails sharpness; the others pass with preprocess() as their pre."""
        CALLS.append(('photo_gate', [Path(p).name for p in photos]))
        res = [NS(ok=False, reasons=['sharpness'], pre=None) if Path(p).name.startswith('blurry')
               else NS(ok=True, reasons=[], pre=preprocess(p)) for p in photos]
        ok = [i for i, r in enumerate(res) if r.ok]
        reqs = [] if ok else ['Please upload a sharper photo.']
        return NS(ok=bool(ok), primary=ok[0] if ok else None, extra_views=ok[1:], results=res, requests=reqs,
                  to_json=lambda: {'ok': bool(ok), 'requests': reqs, 'reasons': [r.reasons for r in res]})

    stones = [NS(role='centre', shape='round', count=1, setting='prong', colour='colourless', prongs=4),
              NS(role='accent', shape='round', count=12, setting='pave', colour='colourless', prongs=None)]
    spec = NS(piece=NS(category='ring', type='ring.solitaire'), stones=stones, metal=NS(colour='yellow'),
              shank=NS(style='shank.plain', open=False), concept=['piece_type'],
              to_dict=lambda: {'piece': {'type': 'ring.solitaire'}})

    def understand(photo, key=None, provider=None):
        CALLS.append(('understand', key))
        return spec

    def recommend(spec, us_size=None, id_mm=None, eu_size=None, karat=None, seat_mm=None):
        CALLS.append(('recommend', us_size, karat) + ((('seat_mm', seat_mm),) if seat_mm is not None else ()))
        rec = NS(piece=spec.piece.type, size={'id_mm': ID7}, warnings=[], construction={},
                 shank={'family': 'classic'}, head={'width': 7.5, 'height_above_finger': 5.0},
                 stones=[{'size': {'width': 6.5, 'length': 6.5}, 'group': NS(value='centre round single'),
                          'count': NS(value=1)},
                         {'size': {'width': 1.3, 'length': 1.3}, 'group': NS(value='accent round row'),
                          'count': NS(value=12)}])
        rec.settings = lambda: [{'builder': 'prong_head', 'stone_d': 6.5}]
        rec.shank_kwargs = lambda: {'id_mm': ID7, 'profile_family': 'classic', 'width_bottom': 2.4,
                                    'thickness_bottom': 1.6, 'width_top': 2.4, 'thickness_top': 1.6, 'edge_round': 0.1}
        return rec

    def scale_to(m, mm):
        m = m.copy()
        m.apply_scale(mm / float(m.extents.max()))
        return m

    def repair(mesh, floor=True):
        CALLS.append(('repair', floor))
        return mesh.copy(), {'watertight': bool(mesh.is_watertight), 'floor_sheets': []}

    def canonicalise(mesh):
        return mesh.copy(), {'source': 'fake', 'id_mm': bore_id(mesh)}

    def make_shank(id_mm, profile_family, width_bottom, thickness_bottom, width_top, thickness_top, edge_round):
        CALLS.append(('make_shank', round(id_mm, 3), thickness_bottom))
        b = trimesh.creation.annulus(r_min=id_mm / 2, r_max=id_mm / 2 + thickness_bottom, height=width_bottom,
                                     sections=192)
        b.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        return b

    def resize_ring(mesh, target):
        out = mesh.copy()
        out.apply_scale(target / bore_id(mesh))
        out.metadata['resize'] = {'id_before': bore_id(mesh), 'lift': 0.0, 'head_deg': (40, 40)}
        return out

    class Res:
        def __init__(self, mesh, frac):
            self.mesh, self.frac = mesh, frac
            self.manifold = mesh

        def summary(self):
            return {'saved_pct': 100 * self.frac}

    def versions(mesh, karat='18k', category=None, piece_type=None, spec=None):
        CALLS.append(('lighten', karat))
        light = mesh.copy()
        return {'recommended': Res(mesh, 0.0), 'lightest': Res(light, 0.3)}

    def exact(rec, light, colour):
        v = float(rec.volume)
        return {k: {'recommended': round(v * d / 1000, 2), 'lightest': round(0.7 * v * d / 1000, 2)}
                for k, d in (('18k', 15.5), ('21k', 16.9), ('22k', 17.8), ('14k', 13.1))}

    def symmetrize(mesh, spec_symmetry=None, ring=True):
        CALLS.append(('symmetry', spec_symmetry))
        return mesh, {'plane': 'x', 'match': 1.0, 'spec_symmetry': spec_symmetry, 'applied': False}

    def analyse(tris, kind=None, scale=None, solid=None, **_):
        CALLS.append(('castability', kind, len(tris)))
        return {'verdict': 'pass', 'checks': {'thickness': {'thickness_mm': {'p1': 0.9},
                                                               'thin_area_mm2': {'below_fail': 0.0}}}}, None

    sys.modules.update({
        'preprocess': fake('preprocess', preprocess=preprocess, open_photo=REAL_PRE.open_photo, release_models=lambda: None),
        'photo_gate': fake('photo_gate', check_many=check_many),
        'understand': fake('understand', understand=understand, AnthropicProvider=None),
        'recommend': fake('recommend', recommend=recommend, snap_stone=REAL_REC.snap_stone),
        'repair': fake('repair', load_mesh=lambda p, units='auto': trimesh.load(p, force='mesh'), scale_to=scale_to,
                       repair=repair),
        'pipeline': fake('pipeline', canonicalise=canonicalise),
        'symmetry': fake('symmetry', symmetrize=symmetrize),
        'shank': fake('shank', ring_size_to_id=lambda us=None, eu=None, uk=None, id_mm=None: id_mm or 11.63 + 0.8128 * us,
                      resize_ring=resize_ring, measure_id=bore_id, make_shank=make_shank),
        'lighten': fake('lighten', versions=versions, to_trimesh=lambda m: m),
        'weight': fake('weight', exact=exact),
        'castability': fake('castability', prepare=REAL_CAST.prepare, analyse=analyse),
        'render': None,  # Blender renders not merged: the marked stub runs
    })


def fake_tripo(glb_mesh):
    """Mock of job.tripo_generate: writes the GLB, reports a 40-credit spend, never touches the network."""
    def gen(image, out_dir, budget):
        CALLS.append(('tripo', Path(image).name, budget))
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / 'tripo.glb'
        glb_mesh.export(p)
        return p, {'region': 'fake', 'credits': 40}
    return gen


def photo(path):
    im = Image.new('RGB', (256, 256), 'white')
    im.paste((200, 160, 60), (70, 60, 186, 200))
    im.save(path)
    return path


def check_report(d):
    r = json.loads((d / 'job_report.json').read_text())
    names = [s['step'] for s in r['steps']]
    assert names == ['photo_gate', 'preprocess', 'understand', 'photo_detail', 'recommend', 'stone_options', 'image_to_3d', 'repair',
                     'canonicalise', 'symmetry', 'shank', 'seat_detect', 'seats', 'gallery', 'inlays', 'finish', 'texture',
                     'lighten', 'castfix', 'castability', 'export', 'render', 'judge'], names
    assert all({'step', 'status', 'verdict', 'seconds'} <= set(s) for s in r['steps'])
    return r, {s['step']: s for s in r['steps']}


install_fakes()
tri = synthetic_ring()
tri.apply_scale(0.05)  # "unitless" like a Tripo GLB
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    ph = photo(tmp / 'ring.png')
    glb = tmp / 'cand.glb'
    tri.export(glb)

    # 1. a reused GLB, US 7, 18k, lightest, CZ: the full job, no credits
    drawn, real_render = [], job.step_render
    job.step_render = lambda mesh, *a, **k: drawn.append(mesh) or real_render(mesh, *a, **k)
    d = job.run_job(ph, 7, 18, 'lightest', 'cz', tmp / 'job1', glb=glb, spec_key='T1',
                    generate=lambda *a: (_ for _ in ()).throw(AssertionError('Tripo must not run')))
    job.step_render = real_render
    written = trimesh.load(next(d.glob('*.stl')), force='mesh')  # what the customer gets, to the last float32
    assert len(drawn) == 1 and np.array_equal(drawn[0].triangles, written.triangles), 'drawn from memory, not the STL'
    r, s = check_report(d)
    assert r['status'] == 'partial', r['status']  # the render step is a marked stub
    assert s['render']['status'] == 'stub' and 'STUB' in s['render']['report']['stub']
    assert all(s[k]['status'] == 'ok' for k in s if k != 'render'), {k: (v['status'], v['report']) for k, v in s.items()}
    sh = s['shank']['report']
    assert abs(sh['id_measured_mm'] - ID7) < 0.05 and s['shank']['verdict'] == 'pass' and sh['mode'] == 'fit'
    assert sh['volume_mm3'] < sh['volume_ai_mm3'] and 0.35 <= sh['kt_min'] < 1 and sh['width_fitted'], sh
    assert s['canonicalise']['report']['id_after_scale_mm'] == round(ID7, 4)
    assert s['stone_options']['report']['chosen'] == 'cz' and 'diamond_natural' in s['stone_options']['report']['offered']
    assert s['seats']['report']['gems_placed'] == 1 and s['seats']['report']['solid']
    # this ring's dome has no claw beside it: the opening gets a rim, or the stone would lift out; its 12 read accents
    # are not on the form, and the band's edges are no place for them
    centre, accents = s['seats']['report']['stones']
    assert centre['seat'] == 'cut at the head centre, opening re-walled' and centre['seats_cut'] == 1, centre
    assert accents['seats_cut'] == 0 and accents['count_read'] == 12 and accents['seat'].startswith('not cut'), accents
    assert 'floor_depth_mm' in s['gallery']['report'] or 'skipped' in s['gallery']['status'], s['gallery']
    assert s['lighten']['report']['version'] == 'lightest'
    # #280: every mesh step records its face count, so a reduction of the deliverable shows in the report
    assert all(isinstance(s[k].get('faces'), int) and s[k]['faces'] > 0 for k in ('repair', 'shank', 'seats', 'lighten')), s
    assert 'faces' not in s['recommend'] and job.mesh_faces(None) is None
    assert job.mesh_faces(job._manifold(trimesh.creation.box())) == 12
    assert s['image_to_3d']['report']['reused'] and ('repair', True) in CALLS
    assert ('photo_gate', ['ring.png']) in CALLS and s['preprocess']['report']['from'] == 'photo_gate'
    assert ('castability', 'ring') == CALLS[[c[0] for c in CALLS].index('castability')][:2]
    assert ('recommend', 7, 18) in CALLS
    # #113: the stones measured on the mesh go back into recommend(seat_mm=…), measured vs read is recorded
    assert any(c[0] == 'recommend' and len(c) == 4 and c[3][0] == 'seat_mm' for c in CALLS), CALLS
    assert {'read_mm', 'measured_mm', 'used_mm'} <= set(s['seat_detect']['report']['stone_sizes'][0])
    out = r['output']
    assert out['solid'] and out['castability'] == 'pass' and out['grams']['18k']['lightest'] > 0
    for f in ('stl', '3dm', 'pdf', 'manifest'):
        assert (d / out['files'][f]).exists(), f
    assert len(out['renders']) == 6 and all((d / p).stat().st_size > 1000 for p in out['renders'])
    stl = trimesh.load(d / out['files']['stl'])
    assert stl.is_watertight and abs(bore_id(stl) - ID7) < 0.05
    man = json.loads((d / out['files']['manifest']).read_text())
    assert man['meta']['metal'] == 'gold_18k_yellow' and man['metal']['min_wall_mm'] == 0.9
    assert 'lightest' in man['meta']['notes'] and 'cz' in man['meta']['notes']
    # DOCS-01: the caster's temperatures reach the factory's sheet, whichever way the stones are set
    assert man.get('casting') or 'standard burnout' in man['meta']['notes'], man['meta']['notes']

    # 2. no GLB: one (mocked) Tripo generation from the preprocessed photo, budget passed through; 22k
    CALLS.clear()
    d = job.run_job(ph, {'id_mm': 18.0}, '22k', 'recommended', 'diamond_lab', tmp / 'job2', spec_key='T1',
                    generate=fake_tripo(tri), tripo_budget=40)
    r, s = check_report(d)
    assert ('tripo', 'preprocessed.png', 40) in CALLS and not s['image_to_3d']['report']['reused']
    assert abs(s['shank']['report']['id_measured_mm'] - 18.0) < 0.05 and r['order']['karat'] == '22k'

    # 2b. shank mode 'rebuild': an exact band (shank.make_shank) + the AI head, one body, exact ID
    CALLS.clear()
    d = job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / 'job2b', glb=glb, spec_key='T1', shank_mode='rebuild')
    r, s = check_report(d)
    sh = s['shank']['report']
    assert sh['mode'] == 'rebuild' and sh['bodies'] == 1 and abs(sh['id_measured_mm'] - ID7) < 0.05, sh
    assert sh['head_measure'] == 'width' and 0.7 <= sh['head_scale'] <= 1.15 and ('make_shank', round(ID7, 3), 1.6) in CALLS

    # 3. the Tripo budget: a refused generation fails the job, and the report says why
    def broke(*a):
        raise RuntimeError('Tripo budget: balance 12.0, one generation needs 40')
    try:
        job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / 'job3', spec_key='T1', generate=broke)
        raise AssertionError('expected a failure')
    except RuntimeError:
        pass
    r = json.loads((tmp / 'job3' / 'job_report.json').read_text())
    assert r['status'] == 'failed' and 'budget' in r['error'] and r['steps'][-1]['step'] == 'image_to_3d'

    # 4. modules not merged: their steps are skipped, the job still delivers, status partial
    saved = {k: sys.modules[k] for k in ('lighten', 'weight')}
    sys.modules.update(lighten=None, weight=None)
    d = job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / 'job4', glb=[glb, glb], spec_key='T1')
    r, s = check_report(d)
    sys.modules.update(saved)
    assert s['lighten']['status'] == 'skipped' and 'not merged' in s['lighten']['report'] and r['status'] == 'partial'
    assert len(s['image_to_3d']['report']['candidates']) == 2 and s['image_to_3d']['report']['candidates'][0]['silhouette']

    # 5. input validation: gold karats only, a known weight version, a stone type the design offers
    for bad in (dict(karat=10), dict(weight_version='heavy')):
        try:
            job.run_job(ph, 7, **({'karat': 18, 'weight_version': 'recommended', 'stone_type': 'cz'} | bad),
                        job_dir=tmp / 'bad', glb=glb, spec_key='T1')
            raise AssertionError(bad)
        except ValueError:
            pass
    try:
        job.run_job(ph, 7, 18, 'recommended', 'opal_black', tmp / 'job5', glb=glb, spec_key='T1')
        raise AssertionError('unknown stone accepted')
    except ValueError as e:
        assert 'not offered' in str(e)
    # 7. photo quality is the only decline (ledger #50): a failing photo ends the job 'declined' with the request,
    # before any spend; a second photo that passes fixes it and becomes the main input
    blurry = photo(tmp / 'blurry.png')
    CALLS.clear()
    d = job.run_job(blurry, 7, 18, 'recommended', 'cz', tmp / 'job7', spec_key='T1',
                    generate=lambda *a: (_ for _ in ()).throw(AssertionError('Tripo must not run')))
    r = json.loads((d / 'job_report.json').read_text())
    assert r['status'] == 'declined' and r['requests'] == ['Please upload a sharper photo.'], r
    assert [x['step'] for x in r['steps']] == ['photo_gate'] and r['steps'][0]['verdict'] == 'fail'
    assert not any(c[0] in ('understand', 'tripo') for c in CALLS)
    d = job.run_job(blurry, 7, 18, 'recommended', 'cz', tmp / 'job7b', glb=glb, spec_key='T1', extra_photos=[ph])
    r, s = check_report(d)
    assert r['photo'] == 'ring.png' and r['extra_views'] == [] and s['photo_gate']['verdict'] == 'pass'
    assert (d / 'input' / 'blurry.png').exists() and (d / 'input' / 'ring.png').exists()
    ph2 = photo(tmp / 'side.png')
    d = job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / 'job7c', glb=glb, spec_key='T1', extra_photos=[ph2])
    assert json.loads((d / 'job_report.json').read_text())['extra_views'] == ['side.png']

    # 7d. a failed reading escalates before any spend, export or render (#285: W2's invalid reading delivered raw
    # Tripo metal); so does a job with no reader at all
    U = sys.modules['understand']
    good = U.understand
    U.understand = lambda *a, **k: (_ for _ in ()).throw(ValueError("invalid DesignSpec: stones[0].role: 'cluster'"))
    no_tripo = lambda *a, **k: (_ for _ in ()).throw(AssertionError('Tripo must not run'))
    try:
        d = job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / 'job7d', spec_key='T1', generate=no_tripo)
    finally:
        U.understand = good
    r = json.loads((d / 'job_report.json').read_text())
    assert r['status'] == 'escalated' and 'understanding failed' in r['error'] and 'cluster' in r['error'], r
    assert r['escalation'] == {'reason': 'reading', 'step': 'understand', 'step_status': 'failed',
                               'detail': r['steps'][-1]['report']}, r['escalation']
    assert [x['step'] for x in r['steps']][-1] == 'understand', r['steps']
    assert sorted(p.name for p in d.iterdir()) == ['input', 'job_report.json'], list(d.iterdir())
    assert not list(d.rglob('*.stl')) and not list(d.rglob('*.3dm')) and not list(d.rglob('*.glb'))
    sys.modules['understand'] = None
    try:
        d = job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / 'job7e', spec_key='T1', generate=no_tripo)
    finally:
        sys.modules['understand'] = U
    r = json.loads((d / 'job_report.json').read_text())
    assert r['status'] == 'escalated' and r['escalation']['step_status'] == 'skipped', r
    assert not list(d.rglob('*.stl')) and not list(d.rglob('*.3dm'))

    # 8. without the gate module the step is skipped (status partial), never a decline
    saved = sys.modules['photo_gate']
    sys.modules['photo_gate'] = None
    d = job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / 'job8', glb=glb, spec_key='T1')
    sys.modules['photo_gate'] = saved
    r, s = check_report(d)
    assert s['photo_gate']['status'] == 'skipped' and r['status'] == 'partial'

    # 9. a photo with three views of the piece (spec view.copies 3, pavedome #228): Tripo and the judge get ONE copy,
    # the largest view, not the whole photo; the other steps are unchanged
    im = Image.new('RGB', (600, 400), 'white')
    for box in ((30, 40, 170, 240), (220, 60, 350, 260), (400, 80, 560, 330)):  # the right one is the largest
        im.paste((200, 160, 60), box)
    multi = tmp / 'views.png'
    im.save(multi)
    spec = sys.modules['understand'].understand(None)
    spec.view = NS(copies=3, angle='multi')
    CALLS.clear()
    d = job.run_job(multi, 7, 18, 'recommended', 'cz', tmp / 'job9', spec_key='T1', generate=fake_tripo(tri),
                    tripo_budget=40)
    del spec.view
    r = json.loads((d / 'job_report.json').read_text())
    s = {x['step']: x for x in r['steps']}
    assert [x['step'] for x in r['steps']][:5] == ['photo_gate', 'preprocess', 'understand', 'photo_detail', 'one_copy'], r['steps']
    oc = s['one_copy']['report']
    assert s['one_copy']['status'] == 'ok' and oc['copies']['found'] == 3, oc
    x0, y0, x1, y1 = oc['copies']['kept_xyxy']
    assert abs(x0 - 400) <= 3 and abs(x1 - 560) <= 3 and abs(y1 - 330) <= 3, oc
    assert ('one_copy', 3) in CALLS and ('tripo', 'one_copy.png', 40) in CALLS, CALLS
    assert (d / 'input' / 'one_copy.png').exists() and s['judge']['status'] == 'ok'

# 6. attach_parts: a part floating 0.3 mm off the main body is moved onto it and unioned; a far one stays apart
a = trimesh.creation.box([4, 4, 4])
b = trimesh.creation.box([2, 2, 2])
b.apply_translation([0, 0, 3.3])  # 0.3 mm above the top face
c = trimesh.creation.box([1.5, 1.5, 1.5])
c.apply_translation([0, 0, -6.0])  # 3.5 mm below: not attached
man, rep = job.attach_parts(job._manifold(a) + job._manifold(b) + job._manifold(c))
assert len(rep['attached']) == 1 and 0.25 < rep['attached'][0]['gap_mm'] < 0.35 and len(rep['left_apart']) == 1, rep
assert len(man.decompose()) == 2 and abs(man.volume() - (64 + 8 - 4 * 0.15 + 1.5 ** 3)) < 0.05  # 0.15 overlap

# gallery (#81): a basket that narrows to a neck over the shank (Tripo's H6) is never cut off its shank. The full-depth
# core would sever it; the ladder raises the floor until the piece stays one body.
import manifold3d as m3  # noqa: E402
import seats  # noqa: E402
r = ID7 / 2
band = m3.Manifold.cylinder(2.6, r + 1.7, r + 1.7, 192) - m3.Manifold.cylinder(2.6, r, r, 192)
band = band.translate([0, 0, -1.3]).rotate([90, 0, 0])
neck = m3.Manifold.cylinder(2.6, 1.4, 1.4, 64).translate([0, 0, r + 1.5])           # z r+1.5 … r+4.1
basket = m3.Manifold.cube([7.6, 7.6, 4.4], center=True).translate([0, 0, r + 6.2])  # z r+4.0 … r+8.4: over the culet
piece = band + neck + basket
seat = seats.frame_at(np.array([0, 0, r + 8.4]), np.array([0, 0, 1.0]), np.array([1.0, 0, 0]))
cut = seats.apply_settings(piece, [seats.fancy_seat('princess', 7.0, 7.0, seat, 1.0, hole_ratio=0.45)])
assert len(cut.decompose()) == 1, 'the seat alone leaves the head on its shank'
rec = NS(shank={'thickness_top': 1.2})
gal_mesh, rep = job.step_gallery(job._trimesh(cut), {'shape': 'princess', 'size_mm': (7.0, 7.0), 'seat_frame': seat,
                                                     'setting': 'prong'}, rec, 18, ID7)
assert any(t.get('skipped') == 'severs the head from the shank' for t in rep['tried']), rep
assert rep.get('removed_mm3', 0) > 0 and rep['floor_depth_mm'] < 8.4 - 1.7 - 1e-6, rep
assert len(job._manifold(gal_mesh).decompose()) == 1

# a flat-backed cabochon centre sits on the seat plane; seats has no pavilion depth for it (#209: CB05, KeyError)
assert seats.girdle_level('cabochon', 6.0) == 0.0
assert seats.girdle_level('oval', 6.0) > seats.fancy_girdle_height('oval', 6.0) > 0
assert seats.girdle_level('round', 6.0) > seats.girdle_height(6.0)
assert job._level(seats.girdle_level, 'kite', 6.0) == seats.girdle_level('round', 6.0)  # no kite seat: round
assert job._level(seats.girdle_level, 'trillion', 6.0) == seats.girdle_level('trillion', 6.0)  # it has one (SP-05): 0.51, not a round's 0.76
assert abs(seats.pavilion_depth('trillion', 6.0) / 6.0 - 0.27) < 0.001  # total 0.40 W, cut_proportions.csv tr_depth_kd

print('ok: job orchestration, photo gate (decline / second photo), one copy of several views, reuse/generate/budget, skipped modules, validation, '
      'attach_parts, gallery never severs the head')
