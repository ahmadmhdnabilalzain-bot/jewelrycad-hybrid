"""One reading of a Claude answer for the older callers (engine/claude_answer.py): a cut-off answer is asked once more,
and nothing but a finished one is read.  python engine/test_claude_answer.py"""
from __future__ import annotations

from types import SimpleNamespace as NS

import ab_judge
import claude_answer as C


def scripted(*answers):
    asked = []
    def ask(tokens):
        asked.append(tokens)
        return answers[len(asked) - 1]
    return ask, asked


def fails(*answers) -> str:
    ask, _ = scripted(*answers)
    try:
        C.answer(ask, 1000)
    except C.NoAnswer as e:
        return str(e)
    raise AssertionError(f'{answers} was read')


def test_a_cut_off_answer_is_asked_once_more_with_more_room():
    ask, asked = scripted(('max_tokens', '{"a": '), ('end_turn', '{"a": 1}'))
    assert C.answer(ask, 1000) == {'a': 1} and asked == [1000, 2000]


def test_nothing_but_a_finished_answer_is_read():
    for stop in ('refusal', 'schema_enforcement_failed', 'tool_use', 'pause_turn', None):
        assert str(stop) in fails((stop, '{"a": 1}'))
    assert 'max_tokens' in fails(('max_tokens', '{}'), ('max_tokens', '{}'))
    assert 'no text' in fails(('end_turn', None))


def test_the_ab_judge_reads_only_a_finished_answer():
    answers = [NS(stop_reason='max_tokens', content=[NS(type='text', text='{"winner":')]),
               NS(stop_reason='end_turn', content=[NS(type='text', text='here: {"winner": "A"}')])]
    client = NS(messages=NS(create=lambda **kw: answers.pop(0)))
    assert ab_judge.AnthropicABProvider(client=client)._ask([]) == {'winner': 'A'}


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
