"""Run: uv run python tools/test_launch_gate_local.py (offline: the shard split, the memory watchdog, a shard bundle
written by stub designs, the merge into the workflow's report and RESULTS.md, and the target refusal)."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'engine'))
import launch_gate as G  # noqa: E402
import launch_gate_local as L  # noqa: E402


def test_shards_cover_every_design_once():
    ids = G.runnable_ids(G.plan())
    cost = {d: 100.0 * (i % 7 + 1) for i, d in enumerate(ids)}
    for n in (1, 3, 5, 7):
        sh = L.shard_ids(ids, n, cost)
        flat = [d for s in sh for d in s]
        assert sorted(flat) == sorted(ids) and len(flat) == len(set(flat)), n
        loads = [sum(cost[d] for d in s) for s in sh]
        assert max(loads) - min(loads) <= max(cost.values()), (n, loads)  # greedy longest-first bound
        assert sh == L.shard_ids(list(ids), n, dict(cost))  # deterministic across sessions
    heavy = ids[:4]
    for n in (5, 8):
        sh = L.shard_ids(ids, n, cost, heavy)
        assert all(sum(d in heavy for d in s) <= 1 for s in sh), 'two heavy designs in one shard'
        assert sorted(d for s in sh for d in s) == sorted(ids)
    solo = L.shard_ids(ids, 6, cost, heavy, solo=True)
    assert sum(len(s) == 1 and s[0] in heavy for s in solo) == 4 and sorted(d for s in solo for d in s) == sorted(ids)
    assert set(L.heavy_ids()) >= {'CB04', 'CB08', 'mermaid', 'pavedome'}
    for bad in ('0/5', '6/5', '2', 'a/b'):
        try:
            L.parse_shard(bad)
            raise AssertionError(bad)
        except SystemExit:
            pass
    assert L.parse_shard('2/5') == (2, 5)
    print(f'shards: {len(ids)} designs split 1/3/5/7 ways, each once; heavy designs one per shard (or solo)')


def test_watchdog_kills_a_runaway(tmp):
    log = tmp / 'w.log'
    grow = 'import time\nb=[]\nfor _ in range(60):\n    b.append(bytearray(32*2**20)); time.sleep(0.05)\ntime.sleep(5)'
    m = L.watch([sys.executable, '-c', grow], {}, log, 0, kill_gb=0.5, timeout_s=60, period=0.1)
    assert m['killed'] and 'RSS' in m['killed'] and m['exit'] != 0, m
    ok = L.watch([sys.executable, '-c', 'x=bytearray(100*2**20)'], {}, log, 2, kill_gb=4, timeout_s=60, period=0.1)
    assert ok['exit'] == 0 and not ok['killed'] and ok['peak_rss_gb'] >= 0.09, ok
    cap = L.watch([sys.executable, '-c', 'x=bytearray(3*2**30)'], {}, log, 1, kill_gb=8, timeout_s=60, period=0.1)
    assert cap['exit'] != 0 and 'MemoryError' in log.read_text(), cap  # the address-space cap raises inside
    print(f"watchdog: killed at {m['peak_rss_gb']} GB; RLIMIT_AS raises MemoryError")


def test_stopped_runner_stops_its_design(tmp, slow=0.0):
    """SIGTERM to the runner kills the design child (it runs in its own session, so it would outlive the runner)."""
    import os
    import signal
    import subprocess
    import time
    pidf = tmp / 'child.pid'
    (tmp / 'child.py').write_text(f"import os, time\nopen({str(pidf)!r}, 'w').write(str(os.getpid()))\ntime.sleep(60)\n")
    (tmp / 'runner.py').write_text(
        "import os, signal, sys, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(Path(__file__).parent)!r})\nimport launch_gate_local as L\n"
        f"real = signal.signal\nL.signal.signal = lambda *a: (time.sleep({slow}), real(*a))[1]\n"
        f"L.watch([sys.executable, {str(tmp / 'child.py')!r}], dict(os.environ), Path({str(tmp / 'r.log')!r}), "
        "0, 8, 120)\n")
    runner = subprocess.Popen([sys.executable, str(tmp / 'runner.py')])
    for _ in range(200):
        if pidf.exists() and pidf.read_text():
            break
        time.sleep(0.05)
    child = int(pidf.read_text())
    runner.send_signal(signal.SIGTERM)
    runner.wait(timeout=20)
    time.sleep(0.3)
    try:
        os.kill(child, 0)
        alive = Path(f'/proc/{child}/stat').read_text().split()[2] != 'Z'
    except ProcessLookupError:
        alive = False
    assert not alive, 'the design child outlived its runner'
    print('stop: SIGTERM to the runner kills its design')



def test_a_stop_before_the_handler_is_in_place_still_stops_the_design(tmp):
    """The child can be running before the runner has its handler (a busy machine): the stop must wait for it."""
    test_stopped_runner_stops_its_design(tmp, slow=1.5)

def test_bundle_and_merge(tmp):
    ids = G.runnable_ids(G.plan())
    want = ids[:4]
    outcomes = {want[0]: ('pass', []), want[1]: ('escalated', ['watertight', 'weight']),
                want[2]: ('escalated', ['watertight']), want[3]: ('crashed', [])}
    bundles = tmp / 'bundles'
    ident = {'engine_sha': 'abc1234def', 'engine_tree': 't1', 'dirty': False}
    for i, d in enumerate(want):  # two "sessions", two designs each
        f = bundles / ('shard-1-of-2.json' if i < 2 else 'shard-2-of-2.json')
        b = json.loads(f.read_text()) if f.exists() else {
            'kind': L.KIND, 'run': 't', 'shard': [1 if i < 2 else 2, 2],
            'identity': ident | {'nonce': f's{i // 2}'}, 'options': {'cad': True, 'vision': 'recorded'}, 'host': {'cpus': 4, 'mem_gb': 15.0},
            'limits': {'mem_cap_gb': 13, 'kill_gb': 14, 'max_seconds': 100}, 'results': {}, 'metrics': {},
            'finished': f'2026-10-27T0{i}'}
        o, fail = outcomes[d]
        b['results'][d] = {'id': d, 'part': 'A', 'piece': 'ring', 'blocks': ['piece.ring'], 'outcome': o,
                           'status': o, 'failing': fail, 'reasons': {'watertight': '2 bodies'}, 'seconds': 10.0 * i,
                           'run': b['identity']}
        b['metrics'][d] = {'seconds': 10.0 * i + 1, 'peak_rss_gb': 1.5 + i, 'killed': None, 'exit': 0}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(b))
    res = L.merge([bundles], tmp / 'rep')
    a = res['parts']['A']
    assert res['verdict'] == 'FAIL' and a['pass'] == 1 and a['failures'] == a['designs'] - 1  # no result = crashed
    assert len(res['merge']['missing']) == len(ids) - 4 and res['engine_sha'] == 'abc1234def'
    md = (tmp / 'rep' / 'RESULTS.md').read_text()
    assert md.startswith('# Launch gate: current numbers') and '**`watertight`** | 2:' in md, md
    assert '| Part | Designs | Pass |' in md and 'evidence only' in md
    for f in ('launch_gate.json', 'LAUNCH_GATE_REPORT.md', 'issues.json', 'timings.json'):
        assert (tmp / 'rep' / f).exists(), f
    t = json.loads((tmp / 'rep' / 'timings.json').read_text())
    assert t['designs'][want[3]]['peak_rss_gb'] == 4.5
    assert L.costs(tmp / 'rep' / 'timings.json')[want[1]] == 11.0
    # a later pass never erases the failure of an earlier run
    f1, f2 = bundles / 'shard-1-of-2.json', bundles / 'rerun.json'
    b1, run2 = json.loads(f1.read_text()), ident | {'nonce': 'later'}
    again = {want[1]: b1['results'][want[1]] | {'outcome': 'pass', 'run': run2}}
    f2.write_text(json.dumps(b1 | {'identity': run2, 'results': again, 'finished': '2026-10-28'}))
    row = next(r for r in L.merge([bundles], tmp / 'rep')['results'] if r['id'] == want[1])
    assert row['outcome'] == 'escalated' and sorted(row['all_outcomes']) == ['escalated', 'pass'], row
    f2.unlink()
    # the report of an earlier merge into the same folder adds nothing
    assert len(L.merge([f1], tmp / 'rep')['merge']['missing']) == len(ids) - 2

    def first(to):
        return next(r for r in L.merge([f1], tmp / to)['results'] if r['id'] == want[0])
    # a result of another run inside a bundle, and a bundle without an identity, count as stale
    f1.write_text(json.dumps(b1 | {'identity': run2}))
    assert first('rep5')['outcome'] == 'stale'
    f1.write_text(json.dumps({k: v for k, v in b1.items() if k != 'identity'}))
    assert first('rep6')['outcome'] == 'stale'
    # shards from two engines are refused
    f1.write_text(json.dumps(b1 | {'identity': ident | {'nonce': 's0', 'engine_tree': 't2'}}))
    try:
        L.merge([bundles], tmp / 'rep3')
        raise AssertionError('mixed engine commits must not merge')
    except SystemExit:
        pass
    print('merge: 2 shard bundles → the workflow report + RESULTS.md; missing = crashed; one commit only')


def test_fetch_refuses_unknown_and_targets():
    try:
        L.fetch('N99', Path(tempfile.mkdtemp()))
        raise AssertionError('N99 has no cached mesh')
    except SystemExit as e:
        assert 'not runnable' in str(e)
    for d in G.plan()['designs']:
        assert 'target' not in json.dumps(d['source'] or {}).lower()
    print('fetch: unknown designs and holdout targets refused')


def test_part_c_pack_judge_merge(tmp):
    """pack → the judge step (fake API judges) → the report's decode: the judgments land on the right side, the names never say which side is the engine, and the report applies them."""
    from PIL import Image
    import ab_judge as A
    import judge as J
    import launch_gate_c as C
    import launch_gate_judge as LJ
    import render_judge as RJ
    pid = next(r['id'] for r in C.plan()['pairs'] if r['runnable'] and r['kind'] == 'training')
    row = next(r for r in C.plan()['pairs'] if r['id'] == pid)
    cdir, c_in = tmp / 'c_out', tmp / 'c_in'
    d = cdir / pid
    img = Image.new('RGB', (64, 64), (200, 160, 60))
    for sub in ('render_engine', 'render_designer', 'sheets'):
        (d / sub).mkdir(parents=True)
    for side in ('engine', 'designer'):
        for v in ('hero', 'top'):
            img.save(d / f'render_{side}' / f'{pid}-{side}-{v}.png')
    img.save(d / 'sheets' / f'{pid}_ab.jpg')
    (c_in / pid).mkdir(parents=True)
    img.save(c_in / pid / row['source']['photo'])
    res = {'id': pid, 'kind': 'training', 'piece': row['piece'], 'outcome': 'worse',
           'run': {'nonce': 'n'}, 'engine': {'render': {'files': [f'{pid}-engine-hero.png', f'{pid}-engine-top.png']}},
           'designer': {'render': {'files': [f'{pid}-designer-hero.png', f'{pid}-designer-top.png']}},
           'ab': {'sheet': f'{pid}_ab.jpg', 'key': A.order(pid)}}
    (d / 'result.json').write_text(json.dumps(res))
    man = LJ.pack(cdir, c_in, tmp / 'in')
    ent = man['pairs'][pid]
    assert set(ent['sides']) == {'x', 'y'} and ent['ab']
    names = [str(f.relative_to(tmp / 'in')) for f in (tmp / 'in').rglob('*') if f.is_file()]
    assert not any('engine' in n or 'designer' in n for n in names if n != 'manifest.json'), names

    class Fake:  # one fake for the three Anthropic providers
        name = 'anthropic:fake'

        def judge(self, cands, ref, key=None):
            s = {k: 3 for k in J.RUBRIC_CRITERIA}
            return J.parse_judgment(s | {'verdict': J.MATCH, 'reason': key}, self.name)

        def judge_render(self, im, metal, stones, key=None):
            return RJ.parse_render_judgment({k: 4 for k in RJ.RENDER_CRITERIA} | {'gem_realism': None,
                                                                                    'verdict': 'CATALOGUE'}, self.name)

        def judge_ab(self, sheet, key):
            return A.parse_ab({'factory': 'A', 'buyer': 'A', 'finish': 'tie', 'reason': 'x'}, self.name)

        def judge_house(self, ours, refs, key):
            return A.parse_house({'finish': 4, 'render': 4, 'indistinguishable': False}, self.name)

    house = tmp / 'house'
    house.mkdir()
    img.save(house / 'ref_00.png')
    (house / 'house.json').write_text(json.dumps([{'file': 'ref_00.png'}]))
    f = Fake()
    out = LJ.judge_all(tmp / 'in', house, tmp / 'judged', vision=f, render=f, ab=f)
    assert not out['errors'], out['errors']
    assert set(out['judgments']) == {f'{pid}:engine', f'{pid}:designer'} == set(out['render'])
    assert set(out['ab']) == {pid} == set(out['house'])
    rec = json.loads((tmp / 'judged' / 'judgments.json').read_text())['judgments'][f'{pid}:engine']
    assert J.parse_judgment(rec, rec['judge']).weighted == 3 and rec['judge'] == 'anthropic:fake'
    # the recorded format round-trips through the report's own decode, for exactly the images that were judged
    try:
        (tmp / 'half').mkdir()
        C.use_judgments(tmp / 'half', 'n')
        raise AssertionError('a judge step that left no files must stop the merge')
    except SystemExit as e:
        assert 'render_judgments.json' in str(e)
    try:
        C.use_judgments(tmp / 'judged', 'another run')
        raise AssertionError('judgments of another run must be refused')
    except SystemExit as e:
        assert 'not judged in this run' in str(e)
    shas = C.use_judgments(tmp / 'judged', 'n')
    assert set(shas) == {'judgments.json', 'render_judgments.json', 'ab_judgments.json'}
    sha = C.GR.file_sha256
    hero = [sha(d / 'render_engine' / f'{pid}-engine-hero.png')]
    seen = res['ab'] | {'sheet_sha256': sha(d / 'sheets' / f'{pid}_ab.jpg')}
    views = [sha(d / 'render_engine' / f'{pid}-engine-{v}.png') for v in ('hero', 'top')]
    assert C.fidelity_score(f'{pid}:engine', {'render_judge': {'views_sha256': views}})[:2] == (3, 'anthropic:fake')
    score, _, why = C.fidelity_score(f'{pid}:engine', {'render_judge': {'views_sha256': ['a rebuilt view']}})
    assert score is None and 'other images' in why, why
    other = C.decode_ab(pid, seen | {'sheet_sha256': 'a rebuilt sheet'}, ['a rebuilt view'])
    assert 'preferred' not in other and 'house' not in other and 'other images' in other['unjudged'], other
    dec = C.decode_ab(pid, seen, hero)
    assert dec['preferred']['factory'] == A.order(pid)['A'] and dec['house']['finish'] == 4
    print(f'part C: pack → judge (6 calls on {pid}) → recorded format, blind file names')


def test_options_reach_the_job(tmp):
    """The default job is the product's full-CAD path; --no-render, --cad-judge none and --mesh-path change it."""
    import argparse
    import inspect
    seen = []
    orig = G.run
    G.run = lambda d, src, out, vision, job_kwargs=None, nonce=None: seen.append((job_kwargs, nonce)) or {'id': d}

    def opts(**kw):
        return L.run_options(argparse.Namespace(**({'mesh_path': False, 'no_render': False, 'cad_judge': 'session'} | kw)))
    try:
        L.main(['_child', '--id', 'rg154', '--src', str(tmp), '--out', str(tmp), '--nonce', 'n', '--job-kwargs',
                json.dumps(opts(no_render=True, cad_judge='none'))])
    finally:
        G.run = orig
    assert seen == [({'cad': True, 'cad_only': True, 'final_render': False, 'judge': None}, 'n')], seen
    assert opts() == {'cad': True, 'cad_only': True} and opts(mesh_path=True) == {}
    import job
    import retry
    assert 'cad_only' in inspect.signature(job.run_job).parameters
    assert 'final_render' in inspect.signature(retry.guarded_job).parameters
    print('options: full CAD by default; they reach run_job and guarded_job')


if __name__ == '__main__':
    test_shards_cover_every_design_once()
    with tempfile.TemporaryDirectory() as t:
        test_watchdog_kills_a_runaway(Path(t))
    with tempfile.TemporaryDirectory() as t:
        test_stopped_runner_stops_its_design(Path(t))
    with tempfile.TemporaryDirectory() as t:
        test_a_stop_before_the_handler_is_in_place_still_stops_the_design(Path(t))
    with tempfile.TemporaryDirectory() as t:
        test_bundle_and_merge(Path(t))
    test_fetch_refuses_unknown_and_targets()
    with tempfile.TemporaryDirectory() as t:
        test_options_reach_the_job(Path(t))
    with tempfile.TemporaryDirectory() as t:
        test_part_c_pack_judge_merge(Path(t))
    print('ok')
