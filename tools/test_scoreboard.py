"""Run: uv run python tools/test_scoreboard.py (offline: which results the scoreboard shows, what it lists as missing
builders, and when a stored measurement is used again)."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gate_rules as GR  # noqa: E402
import launch_gate as G  # noqa: E402
import launch_gate_local as L  # noqa: E402
import scoreboard as S  # noqa: E402

RUN = {'nonce': 'a', 'engine_sha': 'abc', 'engine_tree': 't1', 'dirty': False}


def bundle(folder, name, outcome, run=RUN, finished='1'):
    GR.write_json(folder / f'{name}.json', {
        'kind': L.KIND, 'run': 's', 'identity': run, 'options': {'cad': True}, 'finished': finished, 'metrics': {},
        'results': {'CB01': {'id': 'CB01', 'outcome': outcome, 'run': run, 'failing': []}}})


def refused(run, word):
    try:
        S.load_results(run)
    except SystemExit as e:
        assert word in str(e), e
        return
    raise AssertionError(f'{run} must be refused')


def test_results_follow_the_gate_rules(tmp):
    S.BUNDLES = tmp
    bundle(tmp / 'ok', '1', 'escalated')
    bundle(tmp / 'ok', '2', 'pass', RUN | {'nonce': 'b'}, '2')
    assert S.load_results('ok')[0]['CB01']['outcome'] == 'escalated'   # a later re-run does not erase a failure
    bundle(tmp / 'mixed', '1', 'pass')
    bundle(tmp / 'mixed', '2', 'pass', RUN | {'engine_tree': 't2'})
    refused('mixed', 'different engine')
    bundle(tmp / 'old', '1', 'pass', None)
    refused('old', 'which run and engine')


def test_dropped_elements_are_missing_pieces():
    signet = S.reading_of(next(d for d in G.plan()['designs'] if d['id'] == 'CB13'))
    plain = {'attempts': [{'templates': ['shank.tapered']}]}          # what the intent of CB13 kept
    miss = S.missing_pieces(plain, signet)
    assert [m.split(': ')[1] for m in miss] == ['head.signet_table', 'engraving.hand', 'enamel.champleve'], miss
    assert S.block_of(miss[0], []) == 'head.signet' and S.block_of(miss[1], []) == 'engraving.groove'
    d = next(x for x in G.plan()['designs'] if x['id'] == 'CB13')
    pending = S.row(d, {'outcome': 'render_pending'}, plain, {}, {}, signet)
    assert pending['outcome'] == 'pending_gpu' and pending['missing'] == miss   # it built, but not the design
    carried = {'head': {'style': 'head.prong_4'}, 'techniques': ['milgrain', 'pave.bead_set']}
    assert S.dropped_elements(carried, ['shank.classic', 'head.prong_6', 'ornament.milgrain']) == []


def test_measurements_belong_to_their_stl(tmp):
    import trimesh
    stl, out, log = tmp / 'o.stl', tmp / 'o.json', tmp / 'calls'
    fake = tmp / 'measure.py'
    fake.write_text('import json, sys\nopen(%r, "a").write("x")\n'
                    'json.dump({"seconds": 1}, open(sys.argv[2], "w"))\n' % str(log))
    S.MEASURE = fake
    trimesh.creation.box((20, 20, 20)).export(stl)
    S._m(stl, out, 'ring')
    S._m(stl, out, 'ring')
    assert log.read_text() == 'x'                                     # the same file: measured once
    trimesh.creation.box((30, 20, 20)).export(stl)
    assert S._m(stl, out, 'ring')['stl_sha256'] == GR.file_sha256(stl) and log.read_text() == 'xx'
    fake.write_text('raise SystemExit(3)')
    trimesh.creation.box((40, 20, 20)).export(stl)
    assert 'exited 3' in S._m(stl, out, 'ring')['error'] and not out.exists()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        test_results_follow_the_gate_rules(Path(t))
    test_dropped_elements_are_missing_pieces()
    with tempfile.TemporaryDirectory() as t:
        test_measurements_belong_to_their_stl(Path(t))
    print('test_scoreboard: OK')
