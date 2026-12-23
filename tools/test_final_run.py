"""Run: uv run python tools/test_final_run.py (the safeguards of analysis/ci/final_run.py, the sharded run of a tip)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / 'analysis' / 'ci'))
import final_run as F  # noqa: E402

FILES = ['engine/test_a.py', 'engine/test_b.py']


def shard(number, files, tip='abc', **more):
    return {'shard': number, 'of': 2, 'tip': tip, 'dirty': False, 'start': 's', 'end': 'e',
            'files': [{'file': f, 'exit': '0', 'seconds': 1, 'skips': []} for f in files]} | more


def test_every_test_file_of_the_tip_is_in_exactly_one_shard():
    assert F.plan_problems(F.tracked_tests(), F.shards()) == []
    assert F.plan_problems(FILES, [['engine/test_a.py'], []]) == ['in no shard: engine/test_b.py']
    assert F.plan_problems(FILES, [FILES, ['engine/test_a.py', 'engine/test_gone.py']]) == [
        'in 2 shards: engine/test_a.py', 'in a shard but not in the tip: engine/test_gone.py']


def test_the_non_ring_files_never_run_beside_a_heavy_one():
    plan = F.shards()
    nonring = [f for f in F.tracked_tests() if f.startswith(F.NONRING)]
    assert nonring and nonring in [sorted(s) for s in plan], 'a shard of their own'
    assert F.jobs(next(s for s in plan if sorted(s) == nonring)) == 1
    assert all(F.jobs([f]) == 1 for f in F.HEAVY) and F.LIMIT_SECONDS >= 3 * 60 * 60


def test_a_skip_is_counted_with_its_reason_and_behaviour_that_says_skip_is_not_one():
    log = ('ok test_x\nSKIP nose: a sculpted figure needs the 3D sketch\nskipped: bubblewrap is not installed\n'
           'Blender not available: real render skipped (run render/setup.sh)\nno Blender: the sheet is not checked\n'
           '(no CB04.png: CB04 crop skipped)\nrhino3dm missing: 3DM round trip skipped\n'
           'doomed attempts skip renders: OK\n10 rungs skipped on the CAD path; fine\n')
    got = F.skips(log)
    assert len(got) == 6, got
    assert got[0].startswith('SKIP nose') and got[-1].startswith('rhino3dm'), got


def test_the_sum_is_green_only_when_every_file_ran_once_at_one_tip_and_passed():
    a, b = shard(1, FILES[:1]), shard(2, FILES[1:])
    table, problems = F.total([a, b], FILES, 'abc')
    assert problems == [] and 'engine/test_a.py | ok |' in table, (problems, table)

    assert any('no output of shard 2' in p for p in F.total([a], FILES, 'abc')[1])
    assert any('shard 2 ran at def' in p for p in F.total([a, shard(2, FILES[1:], tip='def')], FILES, 'abc')[1])
    assert any('not committed' in p for p in F.total([a, shard(2, FILES[1:], dirty=True)], FILES, 'abc')[1])
    assert any('not run: engine/test_b.py' in p for p in F.total([a, shard(2, [])], FILES, 'abc')[1])

    b['files'][0]['exit'] = '1'
    a['files'][0]['skips'] = ['skipped: bubblewrap is not installed']
    table, problems = F.total([a, b], FILES, 'abc')
    assert 'engine/test_b.py | FAIL 1 |' in table and any('red: engine/test_b.py' == p for p in problems), (table, problems)
    assert 'engine/test_a.py | 1 SKIPPED |' in table and 'bubblewrap' in table, table


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
