"""Run: uv run python engine/test_job_cad.py: the job's full-CAD steps (#288) without Blender or Tripo. The build
itself is engine/cad/test_plan.py's; here: a design no builder covers stops the job by name (never a half-CAD ring,
never the mesh path's piece), a crash of the CAD kernel is the step's failure and not the job's, a recorded intent must be the order's size, and the spec sheet's stone rows of a CAD ring."""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).parent))
import job  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
H3 = ROOT / 'analysis' / 'design_intent' / 'H3.intent.json'


def test_plan_gap_escalates():
    d = json.loads(H3.read_text())
    d['elements'].append({'name': 'mystery', 'role': 'ornament', 'template': 'ornament.unheard_of', 'params': {}})
    steps = job.Steps()
    with tempfile.TemporaryDirectory() as tmp:
        got = job.cad_geometry(steps, lambda n, m: m, None, None, None, '18k', True, d['id_mm'], None, Path(tmp), d)
    assert got is None, 'an element no builder covers must escalate, not build a partial ring'
    rec = steps.records[-1]
    assert rec['step'] == 'cad_build' and rec['status'] == 'failed', rec
    assert 'PlanGap' in rec['report'] and 'unheard_of' in rec['report'], rec['report']


def test_an_unbuilt_category_escalates_by_name():
    """A category without a CAD builder stops at cad_build with its name; it is never built as a ring."""
    d = json.loads(H3.read_text()) | {'category': 'bracelet', 'id_mm': None}
    steps = job.Steps()
    with tempfile.TemporaryDirectory() as tmp:
        got = job.cad_geometry(steps, lambda n, m: m, None, None, None, '18k', True, None, None, Path(tmp), d)
    rec = steps.records[-1]
    assert got is None and rec['step'] == 'cad_build' and 'PlanGap' in rec['report'] and 'bracelet' in rec['report'], rec


def test_a_crash_or_an_endless_build_is_a_named_failure():
    """The CAD kernel can die (SIGSEGV) or never return: in a child process, both are one failed step."""
    from cad import isolate
    d = json.loads(H3.read_text())
    python = isolate.sys.executable
    with tempfile.TemporaryDirectory() as tmp:
        fake = Path(tmp) / 'python'
        for script, words in (("echo 'cad step: centre_setting (head.prong_4)' >&2; kill -SEGV $$", ('SIGSEGV', 'centre_setting')),
                              ('exec sleep 30', ('limit', 'start-up'))):
            fake.write_text(f'#!/bin/bash\n{script}\n')
            fake.chmod(0o755)
            isolate.sys.executable = str(fake)
            try:
                isolate.build(d, 18, limit_s=2)
            except isolate.BuildCrash as e:
                assert all(w in str(e) for w in words), e
            else:
                raise AssertionError('a dead child came back as a build')
            finally:
                isolate.sys.executable = python


def test_no_sketch_needed_when_every_part_has_a_builder():
    """The sketch service is down: a ring the exact CAD builds whole goes on from its reading, any other piece stops."""
    import design_spec as D
    readings = json.loads((ROOT / 'analysis' / 'understanding' / 'readings.json').read_text())['readings']
    spec = {k: D.finalize(D.from_dict(json.loads(json.dumps(readings[k]['spec'])))) for k in ('ring021', 'stark', 'gpd0006')}
    assert job.designs_without_sketch(spec['ring021'], 17.32, '18k', 'cz')
    assert not job.designs_without_sketch(spec['stark'], 17.32, '18k', 'cz')    # a sculpted wolf's head: no builder
    assert not job.designs_without_sketch(spec['gpd0006'], None, '18k', 'cz') and not job.designs_without_sketch(None, 17, '18k', 'cz')
    steps = job.Steps()
    for alone in (True, False):
        try:
            got = steps.run('image_to_3d', job.step_image_to_3d, [], None, None, Path('.'), None, 0, required=not alone)
            assert alone and got is None and steps.records[-1]['status'] == 'failed'
        except RuntimeError:
            assert not alone, 'a covered ring stopped for want of a sketch'


test_no_sketch_needed_when_every_part_has_a_builder()
def test_a_brooch_is_refused_before_anything_is_paid():
    from types import SimpleNamespace as NS
    job.refuse_without_fittings(NS(piece=NS(category='pendant', type='pendant.charm')))
    try:
        job.refuse_without_fittings(NS(piece=NS(category='pendant', type='brooch.pin')))
    except RuntimeError as e:
        assert 'pin and a catch' in str(e), e
    else:
        raise AssertionError('a brooch would be cast with a bail')


test_a_brooch_is_refused_before_anything_is_paid()


def test_full_cad_never_falls_back():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            job.run_job('photo.jpg', 7, job_dir=tmp, cad=True, cad_only=False)
        except ValueError as e:
            assert 'no mesh fallback' in str(e), e
        else:
            raise AssertionError('a full-CAD job accepted a mesh fallback')


def test_a_mismatch_left_open_is_a_failure():
    """The judge's last answers differ from the photo: the job says so by name, and expects the corrected count."""
    from cad import compare as C
    seen = []
    d0 = {'stones': [{}] * 5, 'counts': [{'asked': 5}], 'expected_stones': 5}
    d1 = {'stones': [{}] * 9, 'counts': [{'asked': 9}], 'expected_stones': 9}
    mesh = lambda n: NS(faces=[0] * n, volume=float(n))  # noqa: E731
    real = job.step_cad_intent, job.step_cad_build, job.step_compare
    job.step_cad_intent = lambda *a: ((d1 if a[6] else d0), {})
    job.step_cad_build = lambda d, *a: ((mesh(len(seen) + 1), [], [], ['head.style']), {})

    def compare(*a):
        seen.append(a[5])
        return ({'pave_per_side': 4 + len(seen)}, [], [{'key': 'pave_per_side', 'photo': 7, 'cad': 5}]), {'verdict': 'warn'}
    job.step_compare = compare
    steps = job.Steps()
    try:
        got = job.cad_geometry(steps, lambda n, m: m, None, None, None, '18k', True, 17.32, 'photo', Path('.'), None, 'session')
    finally:
        job.step_cad_intent, job.step_cad_build, job.step_compare = real
    assert seen == list(range(C.ROUNDS + 1)), f'the last rebuild was never judged: {seen}'
    last = steps.records[-1]
    assert last['step'] == 'photo_match' and last['status'] == 'failed' and 'pave_per_side' in last['report'], last
    assert job.attempt_failed(steps.records) == 'photo_match failed this attempt'
    assert got[5]['expected_stones'] == 9, got[5]['expected_stones']


def test_intent_must_fit_the_order():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            job.step_cad_intent(None, None, 18.95, '18k', Path(tmp), H3)
        except ValueError as e:
            assert 'not the order' in str(e)
        else:
            raise AssertionError('a 17.32 mm intent built for an 18.95 mm order')
        d, rep = job.step_cad_intent(None, None, 17.32, '18k', Path(tmp), H3)
        assert (Path(tmp) / 'cad' / 'intent.json').exists() and rep['stones'] == 22 and rep['source'].startswith('recorded')


def test_stone_rows():
    g = lambda shape, size, setting: NS(shape=shape, size_mm=size, setting=setting, extra={})  # noqa: E731
    gems = [g('cushion', (7.0, 6.0), 'prong')] + [g('round', (1.2,), 'pave')] * 18 + [g('round', (1.0,), 'pave')] * 4
    order = {'option': {'stone_type': 'diamond_lab', 'cast_in_place': 'some'},
             'input': {'karat': 18, 'stones': [{'cut': 'cushion', 'colour': 'colourless'},
                                               {'cut': 'round', 'colour': 'colourless'}]}}
    rows = job.cad_stone_rows(gems, order)
    assert [(r['role'], r['shape'], r['count']) for r in rows] == [('centre', 'cushion', 1), ('pave', 'round', 18),
                                                                    ('pave', 'round', 4)], rows
    assert rows[0]['size_mm'] == [7.0, 6.0] and [r['cast_in_place'] for r in rows] == [False, True, True], rows
    assert [g.extra['cast_in_place'] for g in gems] == [False] + [True] * 22  # the manifest says what the sheet says
    order['option'] = {'stone_type': 'emerald', 'cast_in_place': 'none'}  # the word 'none' once read as True
    rows = job.cad_stone_rows(gems, order)
    assert not any(r['cast_in_place'] for r in rows), rows
    assert [r['seats_cut'] for r in rows] == [1, 18, 4]


if __name__ == '__main__':
    test_intent_must_fit_the_order()
    test_stone_rows()
    test_plan_gap_escalates()
    test_an_unbuilt_category_escalates_by_name()
    test_a_crash_or_an_endless_build_is_a_named_failure()
    test_full_cad_never_falls_back()
    test_a_mismatch_left_open_is_a_failure()
    print('PASS')

# gem colours (W3: a pink cushion ordered in CZ rendered white): the ordered type in the photo's colour
assert job.gem_material('cz', 'pink') == 'pink_cz'
assert job.gem_material('cz', 'colourless') == 'cubic_zirconia'
assert job.gem_material('diamond', 'pink') == 'pink_diamond'  # the stone ordered, not a sapphire (RENDER-09)
assert job.gem_material('sapphire', 'colourless') == 'white_sapphire' and job.gem_material('garnet', 'green') == 'tsavorite'
assert job.gem_material('moissanite', None) == 'moissanite'
assert job.gem_material('cz', 'blue') == 'sapphire'
dd = {'stones': [{'group': 0}, {'group': 1}, {'group': None}]}
job.colour_stones(dd, NS(stones=[NS(colour='pink'), NS(colour='colourless')]), 'cz')
assert [s.get('material') for s in dd['stones']] == ['pink_cz', 'cubic_zirconia', None], dd
# a pale pink / peach / champagne read renders the pale peach-pink CZ (W2: 'pale pink oval stones')
assert job.gem_material('cz', 'champagne') == job.gem_material('cz', 'peach') == 'peach_cz'
assert job.gem_material('diamond', 'champagne') == 'brown_diamond'  # its trade name
dd = {'stones': [{'group': 0}]}
job.colour_stones(dd, NS(stones=[NS(colour='pink', setting_detail=None)], notes='~10 pale pink oval stones'), 'cz')
assert dd['stones'][0]['material'] == 'peach_cz', dd
import render as _R  # noqa: E402
assert _R.gem_key('peach_cz') == 'peach_cz'
print('gem colours: OK')

# the castings of an order are those its builder declared: a CAD pair of earrings is two, not a broken ring
def declared(**reports):
    st = job.Steps()
    for name, rep in reports.items():
        st.run(name, lambda rep=rep: (None, rep), required=False)
    return job.cast_bodies(st)


assert declared(cad_build={'cast_bodies': 2}) == 2 and declared(findings={'cast_bodies': 30}) == 30
assert declared(cad_build={'stones': 1}) == declared() == 1
print('declared castings: OK')

# a doomed attempt never renders (#361: about 17 min a view in-session)
assert job.attempt_failed([{'step': 'castability', 'verdict': 'fail'}]) == 'castability failed this attempt'
assert job.attempt_failed([{'step': 'quality', 'verdict': 'fail'}]) == 'quality failed this attempt'
assert job.attempt_failed([{'step': 'castability', 'verdict': 'warn'}, {'step': 'quality', 'verdict': 'pass'}]) is None
st = job.Steps()
assert st.run('render', job._skip_render, 'castability failed this attempt', required=False) is None
assert st.records[-1]['status'] == 'skipped' and 'cannot be delivered' in st.records[-1]['report']
print('doomed attempts skip renders: OK')
