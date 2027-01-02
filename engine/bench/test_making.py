"""A piece's making.yaml (agent/MAKING_YAML.md) holds only what the code does not carry, and can never disagree with the
signed record beside it: the same castings, the same parts that are not cast, the same seams.

    uv run python engine/bench/test_making.py
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import yaml

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

from bench import making  # noqa: E402

ROOT = ENGINE.parent
PAGE = ROOT / 'agent' / 'MAKING_YAML.md'
NAMES = ('top', 'upper cage', 'cup', 'lower cage', 'drop')
RECORD = {'files': {'stl': 'x', **{f'stl_{n}': 'x' for n in NAMES}}, 'findings': ['ear hook, drawn 21k wire'],
          'remarks': [f'seam: {a} to {b}, faces within 0.05 mm: 9.3 mm2; located' for a, b in zip(NAMES, NAMES[1:])]}


def example() -> dict:
    return yaml.safe_load(re.search(r'```yaml\n(.*?)```', PAGE.read_text(encoding='utf-8'), re.S)[1])


def faults(change) -> str:
    data = copy.deepcopy(example())
    change(data)
    return ' | '.join(making.problems(data, RECORD))


def test_the_page_s_example_is_true_to_its_signed_record():
    assert making.problems(example(), RECORD) == []


def test_a_casting_or_a_seam_that_differs_from_the_record_is_refused():
    assert 'cup' in faults(lambda d: d['names'].pop('cup'))
    assert 'ring' in faults(lambda d: d['names'].update(ring='a ring'))
    assert 'lower cage to drop' in faults(lambda d: d['joins'].pop(0))
    assert 'no seam' in faults(lambda d: d['joins'].append({'put': 'top', 'into': 'drop', 'how': 'solder', 'grade': 'easy',
                                                          'where': 'x'}))
    assert 'grams' in faults(lambda d: d.update(grams=1))


def test_a_part_that_is_not_cast_needs_its_drawing():
    hook = 'ear hook, drawn 21k wire'
    assert 'no drawing' in faults(lambda d: d['drawings'].pop(hook))
    assert 'temper' in faults(lambda d: d['drawings'][hook]['stock'].pop('temper'))
    assert 'path' in faults(lambda d: d['drawings'][hook].pop('path'))
    assert 'shorter' in faults(lambda d: d['drawings'][hook].update(cut_mm=20))
    assert not faults(lambda d: d['drawings'].update({hook: {'bought': 'ready-made hook, 21k, 1.0 mm'}}))


def test_every_piece_s_making_file_agrees_with_its_signed_record():
    for path in sorted((ROOT / 'agent' / 'pieces').glob('*/making.yaml')):
        record = json.loads((path.parent / 'sign_off.json').read_text(encoding='utf-8'))
        found = making.problems(yaml.safe_load(path.read_text(encoding='utf-8')), record)
        assert not found, (path.parent.name, found)


def plugged() -> tuple[dict, dict]:
    """A head of one casting whose light version alone has a plug, as its record keeps it: under lightweight."""
    record = {'files': {'stl': 'x'}, 'findings': [], 'remarks': [],
              'lightweight': {'files': {'stl': 'y'}, 'findings': ['nape plug'], 'remarks': []}}
    data = {'version': 1, 'make': 1, 'names': {'piece': 'the head', 'nape plug': 'the plug'},
            'joins': [{'put': 'nape plug', 'into': 'piece', 'how': 'solder', 'grade': 'hard', 'where': 'the nape', 'only': 'light'}],
            'drawings': {'nape plug': {'bought': 'a plug', 'only': 'light'}},
            'wash_out': [{'casting': 'piece', 'where': 'the skull', 'way_out': 'the hole', 'only': 'light'}]}
    return data, record


def test_a_part_only_the_light_version_has_is_checked_against_that_record():
    data, record = plugged()
    assert making.problems(data, record) == []
    data['drawings']['horn plug'] = {'bought': 'x', 'only': 'light'}
    assert 'horn plug' in ' | '.join(making.problems(data, record)), 'a part no record has'
    data, record = plugged()
    del data['joins'][0]['only']
    assert 'nape plug' in ' | '.join(making.problems(data, record)), 'not marked, so the standard version has to have it'
    data, record = plugged()
    del record['lightweight']
    assert 'lightweight' in ' | '.join(making.problems(data, record))
    data, record = plugged()
    data['joins'][0]['only'] = 'lite'
    assert 'only' in ' | '.join(making.problems(data, record))


def test_each_weight_gets_its_own_steps_only():
    data, record = plugged()
    standard, light = making.of(data, 'standard'), making.of(data, 'light')
    assert not standard['joins'] and not standard['drawings'] and not standard['wash_out']
    assert light['joins'] and light['drawings']['nape plug'] and light['wash_out']
    assert making.problems(data, record, 'standard') == [], 'as the sign-off asks: the whole file and the weight'
    assert making.problems(data, record['lightweight'], 'light') == []


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
