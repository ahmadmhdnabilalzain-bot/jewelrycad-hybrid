"""The regression suite never shrinks, and an item without a result is a failure. Run: python test_regression_release.py"""
import json
import tempfile
from pathlib import Path

import regression_release as S


def test_an_item_never_disappears():
    index = {'items': [{'id': 'a'}, {'id': 'b'}]}
    assert S.item_ids(['b.zip', 'a.zip', 'suite.json', 'RESULTS.md'], index) == ['a', 'b']
    try:
        S.item_ids(['a.zip', 'suite.json'], index)
        raise AssertionError('a lost item must be an error')
    except SystemExit as e:
        assert 'without a zip: b' in str(e)


def test_new_items_are_added_to_the_index():
    old = {'items': [{'id': 'a', 'v': 1}, {'id': 'b', 'v': 1}]}
    assert S.merged_index(old, {'items': [{'id': 'b', 'v': 2}, {'id': 'c', 'v': 2}]})['items'] == \
        [{'id': 'a', 'v': 1}, {'id': 'b', 'v': 2}, {'id': 'c', 'v': 2}]


def test_a_lost_item_job_is_a_failure():
    ok = {'id': 'a', 'design': 'x', 'baseline': 'delivered', 'status': 'delivered', 'outcome': 'ok', 'failing': [],
          'attempts': 1, 'vision': 'recorded'}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / 'dl' / 'item-a').mkdir(parents=True)
        (tmp / 'dl' / 'item-a' / 'results.json').write_text(json.dumps({'results': [ok]}))
        assert S.main(['merge', '--results', str(tmp / 'dl'), '--ids', '["a"]', '--out', str(tmp / 'one')]) == 0
        assert S.main(['merge', '--results', str(tmp / 'dl'), '--ids', '["a", "b"]', '--out', str(tmp / 'two')]) == 1
        res = json.loads((tmp / 'two' / 'results.json').read_text())
        assert res['summary']['regressed'] == 1 and res['results'][1]['status'] == 'no result'
        assert [i['title'] for i in json.loads((tmp / 'two' / 'issues.json').read_text())] == \
            ['regression-suite: b REGRESSED (was delivered)']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
    print('test_regression_release: OK')
