"""One Claude answer in JSON, for the callers that ask for a single one (photo reading, the judges).

Only a finished answer ('end_turn') is read. A cut-off one is asked once more with twice the room; anything else is no
answer. The agentic loop has its own handling (engine/jeweller/loop.py)."""
from __future__ import annotations

import json


class NoAnswer(RuntimeError):
    """The model gave nothing that can be used: refused, cut off, or unreadable again and again."""


def answer(ask, max_tokens: int, parse=json.loads):
    """ask(max_tokens) -> (stop_reason, the text of the answer or None)."""
    for tokens in (max_tokens, 2 * max_tokens):
        stop, text = ask(tokens)
        if stop != 'max_tokens':
            break
    if stop != 'end_turn':
        raise NoAnswer(f'no answer: the model stopped with {stop}')
    if text is None:
        raise NoAnswer('no answer: it held no text')
    return parse(text)


def of_response(create, request: dict, parse=json.loads):
    """`answer` for the SDK's messages.create."""
    def ask(tokens):
        got = create(**request | {'max_tokens': tokens})
        return got.stop_reason, next((b.text for b in got.content if b.type == 'text'), None)
    return answer(ask, request['max_tokens'], parse)
