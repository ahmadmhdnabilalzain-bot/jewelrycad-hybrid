"""Run: uv run python tools/test_launch_gate_local.py (offline: the shard split, the memory watchdog, a shard bundle
written by stub designs, the merge into the workflow's report and RESULTS.md, and the target refusal)."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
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
    for bad in ('0/5', '6/5', '2', 'a/b'):
        try:
            L.parse_shard(bad)
            raise AssertionError(bad)
        except SystemExit:
            pass
    assert L.parse_shard('2/5') == (2, 5)
    print(f'shards: {len(ids)} designs split 1/3/5/7 ways, each once')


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


def test_bundle_and_merge(tmp):
    ids = G.runnable_ids(G.plan())
    want = ids[:4]
    outcomes = {want[0]: ('pass', []), want[1]: ('escalated', ['watertight', 'weight']),
                want[2]: ('escalated', ['watertight']), want[3]: ('crashed', [])}
    bundles = tmp / 'bundles'
    for i, d in enumerate(want):  # two "sessions", two designs each
        f = bundles / ('shard-1-of-2.json' if i < 2 else 'shard-2-of-2.json')
        b = json.loads(f.read_text()) if f.exists() else {
            'kind': L.KIND, 'run': 't', 'shard': [1 if i < 2 else 2, 2], 'engine_sha': 'abc1234def',
            'dirty': False, 'vision': 'recorded', 'host': {'cpus': 4, 'mem_gb': 15.0},
            'limits': {'mem_cap_gb': 13, 'kill_gb': 14, 'max_seconds': 100}, 'results': {}, 'metrics': {},
            'finished': f'2026-10-27T0{i}'}
        o, fail = outcomes[d]
        b['results'][d] = {'id': d, 'part': 'A', 'piece': 'ring', 'blocks': ['piece.ring'], 'outcome': o,
                           'status': o, 'failing': fail, 'reasons': {'watertight': '2 bodies'}, 'seconds': 10.0 * i}
        b['metrics'][d] = {'seconds': 10.0 * i + 1, 'peak_rss_gb': 1.5 + i, 'killed': None, 'exit': 0}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(b))
    res = L.merge([bundles], tmp / 'rep', only=','.join(want))
    assert res['verdict'] == 'FAIL' and res['parts']['A']['designs'] == 4 and res['parts']['A']['pass'] == 1
    assert res['parts']['A']['failures'] == 3 and res['merge']['missing'] == []
    assert res['engine_sha'] == 'abc1234def'
    md = (tmp / 'rep' / 'RESULTS.md').read_text()
    assert md.startswith('# Launch gate: current numbers') and '**`watertight`** | 2:' in md, md
    assert '| Part | Designs | Pass | Escalated | Not runnable | Failures | Verdict |' in md
    for f in ('launch_gate.json', 'LAUNCH_GATE_REPORT.md', 'issues.json', 'timings.json'):
        assert (tmp / 'rep' / f).exists(), f
    t = json.loads((tmp / 'rep' / 'timings.json').read_text())
    assert t['designs'][want[3]]['peak_rss_gb'] == 4.5
    assert L.costs(tmp / 'rep' / 'timings.json')[want[1]] == 11.0
    # a full merge with a shard missing: the missing designs are crashed, never skipped
    res = L.merge([bundles / 'shard-1-of-2.json'], tmp / 'rep2')
    assert len(res['merge']['missing']) == len(ids) - 2 and res['parts']['A']['crashed'] >= len(ids) - 2
    # shards from two engine commits are refused
    b = json.loads((bundles / 'shard-2-of-2.json').read_text()) | {'engine_sha': 'other'}
    (bundles / 'shard-2-of-2.json').write_text(json.dumps(b))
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


if __name__ == '__main__':
    test_shards_cover_every_design_once()
    with tempfile.TemporaryDirectory() as t:
        test_watchdog_kills_a_runaway(Path(t))
    with tempfile.TemporaryDirectory() as t:
        test_bundle_and_merge(Path(t))
    test_fetch_refuses_unknown_and_targets()
    print('ok')
