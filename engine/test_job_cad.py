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
    g = lambda shape, size, setting: NS(shape=shape, size_mm=size, setting=setting)  # noqa: E731
    gems = [g('cushion', (7.0, 6.0), 'prong')] + [g('round', (1.2,), 'pave')] * 18 + [g('round', (1.0,), 'pave')] * 4
    rows = job.cad_stone_rows(gems, {'option': {'cast_in_place': True}})
    assert [(r['role'], r['shape'], r['count']) for r in rows] == [('centre', 'cushion', 1), ('pave', 'round', 18),
                                                                    ('pave', 'round', 4)], rows
    assert rows[0]['size_mm'] == [7.0, 6.0] and all(r['cast_in_place'] for r in rows)


if __name__ == '__main__':
    test_intent_must_fit_the_order()
    test_stone_rows()
    test_plan_gap_escalates()
    print('PASS')
