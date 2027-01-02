"""The live reader's schema fits the documented limit for its model, and "not known" comes back as None (RJ-05).

Structured outputs on Claude 5.5 and earlier: at most 16 parameters with a union type per request.
https://platform.claude.com/docs/en/build-with-claude/structured-outputs/earlier-models#complexity-limits
"""
from __future__ import annotations

import json
from types import SimpleNamespace

from PIL import Image

import design_spec as D
import understand as U

UNION_LIMIT, OPTIONAL_LIMIT = 16, 24


def _walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def test_reader_schema_is_within_the_documented_limits():
    nodes = list(_walk(D.json_schema()))
    unions = [n for n in nodes if 'anyOf' in n or isinstance(n.get('type'), list)]
    assert len(unions) <= UNION_LIMIT, len(unions)
    optional = sum(len(set(n['properties']) - set(n['required'])) for n in nodes if n.get('type') == 'object')
    assert optional <= OPTIONAL_LIMIT, optional


def _answer() -> dict:
    """What the model writes for a piece where nothing optional could be read."""
    stone = {'role': 'centre', 'shape': 'round', 'count': 1, 'count_visible': -1, 'arrangement': 'single',
             'setting': 'prong', 'size_rel': -1, 'size_ref': 'finger_id', 'size_mm_est': -1, 'setting_detail': '',
             'prongs': -1, 'colour': 'white', 'field_rel': [], 'rows': -1, 'per_row': -1, 'confidence': -1,
             'orientation': 'none'}
    part = {'id': 'a', 'role': 'head', 'build': 'sculpted', 'shape': 'none', 'parent': '', 'joint': 'none',
            'size_mm_est': -1, 'width_mm': -1, 'stone': 'none', 'stone_mm': -1, 'inlay': '', 'detail': ''}
    return {'piece': {'category': 'ring', 'type': 'ring.solitaire', 'subtypes': []},
            'view': {'angle': 'front', 'copies': 1, 'photo_kind': 'studio_render'}, 'styles': [], 'motifs': [],
            'techniques': [], 'stones': [stone],
            'shank': {'style': 'none', 'profile': 'none', 'width_class': 'medium', 'taper': 'none', 'open': False},
            'head': None, 'symmetry': 'none', 'openwork': False,
            'metal': {'colour': 'yellow', 'secondary': 'none', 'finish': []}, 'findings': [], 'parts': [part],
            'net': None, 'brand_markers': [], 'confidence': 0.8,
            'field_confidence': {k: 0.8 for k in D.CONFIDENCE_FIELDS}, 'notes': ''}


class _Client:
    def __init__(self, data):
        reply = SimpleNamespace(stop_reason='end_turn',
                                content=[SimpleNamespace(type='text', text=json.dumps(data))])
        self.messages = SimpleNamespace(create=lambda **request: reply)


def test_not_known_reads_back_as_none():
    spec = U.AnthropicProvider(client=_Client(_answer())).read(Image.new('RGB', (64, 64), 'white'))
    stone, part = spec.stones[0], spec.parts[0]
    for name in ('count_visible', 'size_rel', 'size_mm_est', 'setting_detail', 'prongs', 'field_rel', 'rows',
                 'per_row', 'confidence', 'orientation'):
        assert getattr(stone, name) is None, (name, getattr(stone, name))
    for name in ('shape', 'parent', 'joint', 'size_mm_est', 'width_mm', 'stone', 'stone_mm', 'inlay'):
        assert getattr(part, name) is None, (name, getattr(part, name))
    assert spec.shank.style is None and spec.shank.profile is None and spec.metal.secondary is None
    assert spec.shank.taper == 'none' and spec.symmetry == 'none'          # "none" that is a real value stays
    assert D.validate(spec) == []


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
