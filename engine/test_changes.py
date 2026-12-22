"""Run: uv run python engine/test_changes.py: the customer's wishes about the design (engine/changes.py). Ten written
wishes (made, partly made, impossible, nonsense, two at once) are read, settled and built on real readings, and each
answer is checked against the built piece."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import changes as C  # noqa: E402
import design_spec as D  # noqa: E402
import job  # noqa: E402
from cad import intent as I, isolate  # noqa: E402

ID_MM = 17.32
READINGS = json.loads((Path(__file__).resolve().parents[1] / 'analysis' / 'understanding' / 'readings.json').read_text())['readings']


def reading(key):
    return D.finalize(D.from_dict(json.loads(json.dumps(READINGS[key]['spec']))))


def design(spec, overrides):
    return I.design_intent(spec, None, id_mm=ID_MM, karat=18, overrides=overrides or None, stone_type='cz')


def measured(it):
    mesh, placed, _ = isolate.build(json.loads(it.to_json()), 18)
    return C.measure(mesh, [s.to_export() for s in placed], ID_MM)


def said(key, *texts):
    """(the answers, what was measured before and after) for the wishes on one recorded reading."""
    spec = reading(key)
    plan = C.settle(spec, [{'text': t} for t in texts], design)
    before = measured(design(spec, {}))
    after = measured(design(plan.spec, plan.overrides)) if plan.edits else before
    return {a['text']: a for a in C.answers(plan, before, after)}, before, after


def test_only_what_is_wholly_understood_is_read():
    one = {'a much thinner band': [('band_width', 'scale', 0.65), ('band_thickness', 'scale', 0.65)],
           'please make the band a bit wider': [('band_width', 'scale', 1.1)],
           'a 2 mm band': [('band_width', 'set', 2.0)], 'band 1.6mm thick': [('band_thickness', 'set', 1.6)],
           'make the center stone bigger': [('centre_size', 'scale', 1.2)], 'six petals': [('petal_count', 'set', 6.0)],
           'without the halo': [('halo_count', 'remove', 0.0)], 'fewer small stones': [('small_count', 'scale', 0.8)],
           'lower setting': [('head_height', 'step', -1)], 'a bigger flower': [('flower_size', 'step', 1)]}
    for text, edits in one.items():
        assert [(e.what, e.how, round(e.value, 4)) for e in C.read(text)] == edits, (text, C.read(text))
    for text in ('thinner prongs', 'engrave Sara', 'band not wider', 'thinner band with a heart', 'thinner', 'nicer band',
                 'a band like my mother had', "don't make the band thinner", 'no thinner band', 'wider and thinner band',
                 'remove the band', 'asdf', '', '2 bands', 'halo', 'a wider band than 3 fingers', '0 petals'):
        assert C.read(text) == (), (text, C.read(text))


def test_a_solitaire():
    got, before, after = said('ring021', 'a thinner band', 'lower setting', 'without the halo',
                              'a 40 mm band', 'make it sing')
    assert got['a thinner band']['applied'] and after['band_width'] < 0.85 * before['band_width'], got
    assert after['band_thickness'] < 0.9 * before['band_thickness'] and 'it was' in got['a thinner band']['note'], got
    assert after['head_height'] < before['head_height'] - 1, (before, after)
    assert not got['without the halo']['applied'] and 'have that' in got['without the halo']['note'], got
    assert not got['a 40 mm band']['applied'] and '14 mm' in got['a 40 mm band']['note'], got
    assert got['make it sing'] == {'text': 'make it sing', 'applied': False}, got


def test_a_halo_ring_two_wishes_at_once():
    got, before, after = said('H1', 'without the halo', 'smaller small stones')
    assert got['without the halo']['applied'] and after['small_count'] == before['small_count'] - 18, (got, before, after)
    assert got['smaller small stones']['applied'] and after['small_size'] < before['small_size'], (got, before, after)


def test_a_wish_that_is_not_on_the_piece_is_not_made():
    """The answer is the measurement's, whatever the design was asked for."""
    plan = C.settle(reading('ring021'), [{'text': 'a wider band'}], design)
    same = {'band_width': 3.0}
    assert plan.edits and C.answers(plan, same, same) == [{'text': 'a wider band', 'applied': False}]
    assert C.answers(plan, None, None) == [{'text': 'a wider band', 'applied': False}]
    assert C.answers(plan, same, {'band_width': 3.6})[0]['note'] == 'the band: 3.6 mm wide (it was 3.0)'
    assert C.answers(plan, same, {'band_width': 2.4})[0]['applied'] is False  # the other way
    assert {'band_width', 'head_vs_band'} <= C.on_purpose(plan) and C.on_purpose(None) == set()


def test_the_job_builds_and_answers_them():
    """The two job steps around one CAD build: the wish is in the reading and the overrides, the answer in the report."""
    steps, spec = job.Steps(), reading('ring021')
    wishes = [{'id': 'c1', 'text': 'a thinner band', 'latest': True}, {'id': 'c1', 'text': 'bigger stone', 'latest': True}]
    plan = steps.run('changes', job.step_changes, spec, wishes, ID_MM, '18k', 'cz')
    assert plan.overrides['band'] and plan.spec.stones[0].size_rel > spec.stones[0].size_rel, plan
    mesh, placed, _ = isolate.build(json.loads(design(plan.spec, plan.overrides).to_json()), 18)
    got = steps.run('changes_made', job.step_changes_made, plan, spec, None, ID_MM, '18k', 'cz', {},
                    (mesh, [s.to_export() for s in placed]))
    assert [a['applied'] for a in got] == [True, True], got
    rep = steps.records[-1]['report']
    assert rep['after']['centre_size'] > rep['before']['centre_size'] and rep['after']['band_width'] < rep['before']['band_width']
    # a job whose wishes were never measured says so, and never that they were made
    with tempfile.TemporaryDirectory() as tmp:
        d = json.loads(design(spec, {}).to_json())
        _, _, _, _, _, info = job.cad_geometry(job.Steps(), lambda n, m: m, None, spec, {}, '18k', True, ID_MM, None,
                                               Path(tmp), d, wishes=(C.Plan(spec, {}, [C.Wish('a wider band')]), spec))
    assert info['changes'] == [{'text': 'a wider band', 'applied': False}], info['changes']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(name, 'PASS', flush=True)
