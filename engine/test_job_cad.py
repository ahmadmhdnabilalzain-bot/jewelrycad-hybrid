"""Run: uv run python engine/test_job_cad.py: the job's full-CAD steps (#288) without Blender or Tripo. The build
itself is engine/cad/test_plan.py's; here: a design no builder covers escalates to the mesh path (never a half-CAD
ring), a recorded intent must be the order's size, and the spec sheet's stone rows of a CAD ring."""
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
    print('PASS')

# gem colours (W3: a pink cushion ordered in CZ rendered white): the ordered type in the photo's colour
assert job.gem_material('cz', 'pink') == 'pink_cz'
assert job.gem_material('cz', 'colourless') == 'cubic_zirconia'
assert job.gem_material('diamond', 'pink') == 'pink_diamond'  # the stone ordered, not a sapphire (RENDER-09)
assert job.gem_material('sapphire', 'colourless') == 'white_sapphire' and job.gem_material('garnet', 'green') == 'tsavorite'
assert job.gem_material('moissanite', None) == 'moissanite'
assert job.gem_material('cz', 'blue') == 'sapphire'
from types import SimpleNamespace as NS  # noqa: E402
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

# a doomed attempt never renders (#361: about 17 min a view in-session)
assert job.attempt_failed([{'step': 'castability', 'verdict': 'fail'}]) == 'castability failed this attempt'
assert job.attempt_failed([{'step': 'quality', 'verdict': 'fail'}]) == 'quality failed this attempt'
assert job.attempt_failed([{'step': 'castability', 'verdict': 'warn'}, {'step': 'quality', 'verdict': 'pass'}]) is None
st = job.Steps()
assert st.run('render', job._skip_render, 'castability failed this attempt', required=False) is None
assert st.records[-1]['status'] == 'skipped' and 'cannot be delivered' in st.records[-1]['report']
print('doomed attempts skip renders: OK')
