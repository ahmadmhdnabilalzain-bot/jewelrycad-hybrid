"""Run: uv run python tools/test_launch_gate_c.py (offline: the engine job is a stub that writes a synthetic ring; the
pair plan, the measuring, the comparison, the blind A/B sheet, the recorded judgments and the report run for real)."""
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
import yaml

sys.path.insert(0, str(Path(__file__).parent))
import launch_gate as G  # noqa: E402,F401  (puts engine/ on the path)
import launch_gate_c as C  # noqa: E402
import gate_rules as GR  # noqa: E402

import ab_judge as A  # noqa: E402
import render as R  # noqa: E402
import render_schedule as RS  # noqa: E402


def test_plan():
    pl = C.plan()
    tr = [r for r in pl['pairs'] if r['kind'] == 'training']
    ho = [r for r in pl['pairs'] if r['kind'] == 'holdout']
    assert len(tr) == 29 and len(ho) == 7, (len(tr), len(ho))
    run = {r['id'] for r in tr if r['runnable']}
    assert {'rg154', 'mermaid', 'pavedome'} <= run and 'rg158' not in run, run
    readings = json.loads(C.READINGS.read_text())['readings']
    for r in pl['pairs']:
        assert r['id'] in readings, r['id']                       # every pair has a recorded photo reading
        assert 'target' not in json.dumps(r).lower()              # never a holdout target
        assert r['kind'] == 'training' or r['stl'] is None        # holdout designer files are not named here
    assert C.pair_of_file('parent__1_(154).stl') == 'rg154' and C.pair_of_file('02.stl') == 'r46'
    assert C.pair_of_file('random.stl') is None
    print(f"plan: {len(tr)} training pairs ({len(run)} runnable), {len(ho)} holdouts")


def test_a_partial_plan_says_so():
    pl = C.plan()
    assert C.restrict(pl, []) is pl
    part = C.restrict(pl, ['dragon', 'CB02'])       # CB02 is a design of part A only
    assert [r['id'] for r in part['pairs']] == ['dragon']
    assert part['incomplete'][-1] == 'a partial run: only dragon, CB02'


def test_refuses_targets():
    try:
        C._gh_download('blind-holdout-v1', 'holdout_targets.zip', Path(tempfile.mkdtemp()))
    except SystemExit as e:
        assert 'never downloads holdout targets' in str(e)
    else:
        raise AssertionError('a holdout target download must be refused')
    try:
        C.fetch('rg158', Path(tempfile.mkdtemp()))
    except SystemExit as e:
        assert 'not runnable' in str(e)


def test_ab_order_and_sheet(tmp):
    keys = [A.order(r['id']) for r in C.plan()['pairs']]
    left = sum(k['A'] == 'engine' for k in keys)
    assert 8 <= left <= len(keys) - 8, left                      # both sides get the engine
    assert A.order('rg154') == A.order('rg154') and set(A.order('x').values()) == {'engine', 'designer'}
    from PIL import Image
    a, b = tmp / 'a.png', tmp / 'b.png'
    Image.new('RGB', (300, 200), 'gold').save(a)
    Image.new('RGB', (200, 300), 'grey').save(b)
    s = A.sheet(a, b, tmp / 'ab.jpg', cell=256)
    assert Image.open(s).size == (2 * 256 + 30, 256 + 60)
    j = A.parse_ab({'factory': 'A', 'buyer': 'tie', 'finish': 'B'})
    assert j.preferred({'A': 'engine', 'B': 'designer'}) == {'factory': 'engine', 'buyer': 'tie', 'finish': 'designer'}
    for bad in ({'factory': 'C', 'buyer': 'A', 'finish': 'A'}, {'factory': 'A'}):
        try:
            A.parse_ab(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    h = A.parse_house({'finish': 4, 'render': 3, 'indistinguishable': False, 'reason': 'r'})
    assert h.finish == 4 and not h.indistinguishable
    print(f"A/B: engine on the left in {left}/{len(keys)} pairs; sheets and judgments parse")


def test_house_reference():
    d = yaml.safe_load(C.HOUSE_REFERENCE.read_text())
    refs = d['references']
    houses = {r['house'] for r in refs}
    assert houses == {'Van Cleef & Arpels', 'Cartier', 'Graff', 'Bulgari'}, houses
    for r in refs:
        host = r['product_page'].split('/')[2]
        assert host.endswith(('vancleefarpels.com', 'cartier.com', 'graff.com', 'bulgari.com')), host
        assert r['look_at'] and 'gold' in r['metal']                 # ALWAYS GOLD
    assert C.og_image('<meta content="https://h/i.jpg" property="og:image">') == 'https://h/i.jpg'
    print(f"house reference: {len(refs)} official product pages, {len(houses)} houses")


def ring(scale=1.0, noise=0.0, seed=0):
    m = trimesh.creation.torus(9.2, 1.0 * scale, major_sections=192, minor_sections=48)
    if noise:
        rng = np.random.default_rng(seed)
        m.vertices = m.vertices + m.vertex_normals * rng.normal(0, noise, (len(m.vertices), 1))
    return m


def small_renders():
    """What is checked below is the sheets, the order and the report, never the picture, so both sides are drawn small
    through the product's own JOB_RENDER_PRESET (a full customer set takes over half an hour a piece)."""
    assert os.environ.get('JOB_RENDER_PRESET') is None
    assert (RS.HERO_PRESET, RS.VIEW_PRESET) == ('final', 'catalogue')   # what a customer gets stays full size
    assert R.PRESETS['final']['size'] == 4000 and R.PRESETS['catalogue']['size'] == 3000
    R.PRESETS['test'] = R.PRESETS['preview'] | {'size': 320, 'samples': 4}
    os.environ['JOB_RENDER_PRESET'] = 'test'


def test_run_compare_report(tmp, _):
    small_renders()
    # recorded judgments of the real runs must not leak into this synthetic pair
    C.JUDGMENTS = C.RENDER_JUDGMENTS = C.AB_JUDGMENTS = tmp / 'no_judgments.json'
    src = tmp / 'in' / 'rg154'
    src.mkdir(parents=True)
    (src / 'rg154.glb').write_bytes(b'glTF')
    from PIL import Image
    Image.new('RGB', (64, 64), 'white').save(src / 'rg154.input.png')
    committed = C.PAIRS
    unpinned = C.run('rg154', src, tmp, tmp / 'x', engine_runner=lambda *a: {})
    assert unpinned['outcome'] == 'not_runnable' and 'another file' in unpinned['reason'], unpinned
    pairs = yaml.safe_load(C.PAIRS.read_text())
    mesh = pairs['pairs']['rg154']['mesh']
    mesh |= {f'{k}_sha256': C.GR.file_sha256(src / mesh[k]) for k in ('glb', 'photo')}
    C.PAIRS = tmp / 'pairs.yaml'
    C.PAIRS.write_text(yaml.safe_dump(pairs))
    designer = tmp / 'designer'
    designer.mkdir()
    ring().export(designer / 'rg154.stl')

    def fake_engine(pid, s, out, vision):
        d = out / 'job' / 'delivery'
        d.mkdir(parents=True)
        ring(scale=1.25, noise=0.01).export(d / 'engine_metal.stl')  # heavier and rippled: worse on two axes
        (d / 'job_report.json').write_text(json.dumps({'output': {'files': {'stl': 'engine_metal.stl'}}}))
        (out / 'job' / 'job_report.json').write_text(json.dumps({'status': 'delivered', 'attempts': [],
                                                                 'order': {'target_id_mm': 17.35}}))
        return {'status': 'delivered'}
    r = C.run('rg154', src, designer, tmp / 'out' / 'rg154', engine_runner=fake_engine, nonce='n')
    assert r['outcome'] in ('pass', 'worse'), r
    ax = r['axes']
    assert set(ax) == set(C.AXES), ax.keys()
    assert not ax['weight']['ok'], ax['weight']               # 1.25x section → ~1.5x grams
    assert not ax['surface']['ok'], ax['surface']             # rippled
    assert not ax['fidelity']['ok'] and 'no recorded' in ax['fidelity']['why']   # could not verify = fail
    # detail (issue #280): both sides measured the same way; the 1.25x engine ring has the same facets over more area
    assert ax['detail']['engine']['faces'] and ax['detail']['designer']['faces'], ax['detail']
    assert not ax['detail']['ok'] and 'faces_per_mm2' in ax['detail']['why'], ax['detail']
    assert r['ab']['sheet'] and set(r['ab']['key'].values()) == {'engine', 'designer'}
    assert (tmp / 'out' / 'rg154' / 'sheets' / 'rg154_ab.jpg').exists()
    # a job that ended without a delivery fails, even when its closest attempt measures as well as the designer
    good = r | {'axes': {k: v | {'ok': True} for k, v in ax.items()}}
    assert C.pair_outcome(good) == 'pass'
    for status in ('escalated', 'declined', 'render_pending', None):
        assert C.pair_outcome(good | {'job': r['job'] | {'status': status}}) == 'not_delivered', status
        assert C.pair_outcome({'job': r['job'] | {'status': status}}) == 'not_delivered', status   # a holdout
    assert GR.LIMIT_SECONDS == 3 * 3600   # the founder's ceiling (eea109a5); one second past it is too late
    assert C.pair_outcome(good | {'job': r['job'] | {'seconds': GR.LIMIT_SECONDS + 1}}) == 'over_time'
    assert C.pair_outcome({'job': r['job']}) == 'engine_only'
    nr = C.run('rg158', tmp / 'in' / 'rg158', designer, tmp / 'out' / 'rg158', engine_runner=fake_engine, nonce='n')
    assert nr['outcome'] == 'not_runnable', nr
    C.PAIRS = committed
    rep = C.report(C.plan() | {'run': r['run']}, tmp / 'out', tmp / 'report')
    assert rep['verdict'] == 'FAIL' and rep['counts']['worse'] == 1, rep['counts']
    assert rep['counts']['not_runnable'] >= 14 and rep['failures'] == len(rep['results']), rep['counts']
    md = (tmp / 'report' / 'PART_C_REPORT.md').read_text()
    assert 'Launch gate part C: **FAIL**' in md and '| rg154 |' in md
    print(f"run: rg154 {r['outcome']} (failing axes: {[k for k, v in ax.items() if not v['ok']]}); "
          f"report {rep['verdict']}, {rep['failures']} failures")


def test_verdict_needs_live_judgments_of_every_pair(tmp):
    """PASS only when every pair passed and the live judge judged every one of these outputs."""
    run = {'nonce': 'n', 'engine_sha': 'abc', 'engine_tree': 't', 'dirty': False}
    live = 'anthropic:x'

    def verdict(judge=live, preferred='engine', house=True, drop=(), judged=True, **row):
        axes = {a: {'ok': True, 'why': '', 'engine': 1, 'designer': 1, 'judges': [judge, judge]} for a in C.AXES}
        ab = {'preferred': dict.fromkeys(('factory', 'buyer', 'finish'), preferred), 'judge': judge,
              'house': {'indistinguishable': house, 'judge': judge}}
        got = {p['id']: {'id': p['id'], 'kind': p['kind'], 'piece': p['piece'], 'outcome': 'pass', 'run': run,
                         'conditions': C.GR.LAUNCH_CONDITIONS, 'axes': axes,
                         'ab': {k: v for k, v in ab.items() if k not in drop}} | row for p in C.plan()['pairs']}
        res = C.build_report(C.plan() | {'run': run} | ({'judgments_sha256': {'x': 'y'}} if judged else {}), got, tmp / 'v')
        return res['verdict'], ' '.join(res['incomplete'] + res['broken_rules'])
    assert verdict()[0] == 'INCOMPLETE' and 'evidence only' in verdict()[1]  # not written by the workflow
    os.environ.update({'GITHUB_WORKFLOW_REF': f'{GR.REPO}/{GR.WORKFLOW}@refs/heads/main', 'GITHUB_RUN_ATTEMPT': '1'})
    assert verdict() == ('PASS', '')
    assert verdict(judge='session')[0] == 'INCOMPLETE' and 'live judge' in verdict(judge='session')[1]
    assert verdict(drop=('house',))[0] == 'INCOMPLETE' and verdict(drop=('preferred',))[0] == 'INCOMPLETE'
    assert verdict(judged=False)[0] == 'INCOMPLETE' and 'judge step' in verdict(judged=False)[1]
    assert verdict(preferred='designer')[0] == 'FAIL' and verdict(house=False)[0] == 'FAIL'
    assert verdict(outcome='engine_only')[0] == 'INCOMPLETE' and verdict(outcome='not_delivered')[0] == 'FAIL'
    print('part C verdict: PASS only on live judgments of every compared pair')


def test_recorded_judgments_decode(tmp):
    """A recorded A/B judgment is decoded with the pair's key; the report counts the designer share."""
    key = A.order('rg154')
    eng_side = 'A' if key['A'] == 'engine' else 'B'
    rec = {'ab': {'rg154': {'factory': eng_side, 'buyer': eng_side, 'finish': 'tie'}}}
    j = A.RecordedABProvider(rec).judge_ab(None, 'rg154')
    assert j.preferred(key) == {'factory': 'engine', 'buyer': 'engine', 'finish': 'tie'}


if __name__ == '__main__':
    tmp = Path(tempfile.mkdtemp())
    test_plan()
    test_a_partial_plan_says_so()
    test_refuses_targets()
    test_ab_order_and_sheet(tmp)
    test_house_reference()
    test_recorded_judgments_decode(tmp)
    test_verdict_needs_live_judgments_of_every_pair(tmp)
    test_run_compare_report(tmp, None)
    print('launch_gate part C: all checks passed')
