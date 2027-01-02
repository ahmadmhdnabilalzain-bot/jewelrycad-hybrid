"""A cut-off, thinking-only or broken model answer is asked for once more, then raises one typed error (RJ-06).

Run: cd engine && PYTHONPATH=. python test_model_answer.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

import ab_judge
import judge as J
import model_answer
import render_judge as RJ
import understand as U
import variations as V
from test_reader_wire import _answer

sys.path.insert(0, str(Path(__file__).parent / 'cad'))
import compare as C  # noqa: E402

IMG = Image.new('RGB', (64, 64), 'white')


def reply(text=None, stop='end_turn'):
    content = [SimpleNamespace(type='thinking', thinking='')]
    if text is not None:
        content.append(SimpleNamespace(type='text', text=text))
    return SimpleNamespace(stop_reason=stop, content=content, stop_details=None, id='r')


class Client:
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []
        self.messages = self

    def create(self, **request):
        self.requests.append(request)
        return self.replies.pop(0)


def callers() -> dict:
    """name -> (a good answer's text, call(client))."""
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
        f.write(b'x')
    criteria = {k: 4 for k in (*J.RUBRIC_WEIGHTS, *V.VARIATION_CRITERIA)}
    render = {k: 4 for k in RJ.RENDER_CRITERIA} | {'verdict': RJ.VERDICTS[0]}
    ab = {q: ab_judge.CHOICES[0] for q in ab_judge.QUESTIONS}
    criteria['edit_visible'] = 4
    edit = {'attribute': 'metal', 'change': 'white gold'}
    return {
        'reader': (json.dumps(_answer()), lambda c: U.AnthropicProvider(client=c).read(IMG)),
        'vision judge': (json.dumps(criteria | {'verdict': J.MATCH}),
                         lambda c: J.AnthropicVisionProvider(client=c).judge([IMG], IMG)),
        'render judge': (json.dumps(render),
                         lambda c: RJ.AnthropicRenderProvider(client=c).judge_render(IMG, 'yellow gold', False)),
        'ab judge': (json.dumps(ab), lambda c: ab_judge.AnthropicABProvider(client=c).judge_ab(IMG, 'k')),
        'variation judge': (json.dumps(criteria), lambda c: V.AnthropicVariationJudge(client=c)(edit, IMG, IMG, 'k')),
        'compare': (json.dumps({'photo': {}, 'cad': {}, 'notes': ''}),
                    lambda c: C.AnthropicProvider(client=c).answer('d', 0, f.name, '0')),
    }


def test_a_cut_off_answer_is_asked_for_again_with_more_room():
    for name, (good, call) in callers().items():
        client = Client(reply(good[:20], 'max_tokens'), reply(good))
        assert call(client) is not None, name
        first, again = client.requests
        assert again['max_tokens'] == 2 * first['max_tokens'], (name, first['max_tokens'], again['max_tokens'])
        if again['max_tokens'] > 21_333:                 # the SDK refuses a long request without its own timeout
            assert again['timeout'] >= 600, name


def test_two_unusable_answers_are_one_typed_error():
    broken = (reply(stop='max_tokens'), reply('{"a":'), reply(), reply(stop='schema_enforcement_failed'))
    for name, (good, call) in callers().items():
        for bad in broken:
            client = Client(bad, bad, reply(good))
            try:
                call(client)
            except model_answer.NoAnswer:
                assert len(client.requests) == 2, (name, bad.stop_reason, len(client.requests))
            else:
                raise AssertionError(f'{name}: {bad.stop_reason} was taken')


def test_a_refusal_is_not_asked_again():
    for name, (good, call) in callers().items():
        client = Client(reply(stop='refusal'), reply(good))
        try:
            out = call(client)
        except (model_answer.NoAnswer, C.Refused):
            pass
        else:
            assert name == 'variation judge' and out is None, (name, out)
        assert len(client.requests) == 1, name


if __name__ == '__main__':
    tests = [f for n, f in sorted(globals().items()) if n.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
