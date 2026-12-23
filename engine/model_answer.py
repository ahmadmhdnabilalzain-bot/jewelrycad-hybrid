"""One rule for every model answer the code reads: only a finished one (end_turn) that parses is used.

A cut-off, off-form or unreadable answer is asked for once more, with more room when it ran out of it; then it is a
NoAnswer. A refusal is not asked again: the same request would be refused again.
"""
from __future__ import annotations

MAX_TOKENS = 128_000
LONG_TIMEOUT_S = 1800        # the SDK will not send a long request that is not streamed without a timeout of its own


class NoAnswer(RuntimeError):
    """The model gave nothing that can be used. reason: its stop_reason, or 'time' when the job's time ran out."""

    def __init__(self, message: str, reason: str | None = None):
        super().__init__(message)
        self.reason = reason


def ask(create, request: dict, read, who: str):
    """(read(the answer's text), the response). `create`: the client's messages.create."""
    for last in (False, True):
        resp = create(**request)
        stop, cause = resp.stop_reason, None
        if stop == 'refusal':
            raise NoAnswer(f'{who} refused: {getattr(resp, "stop_details", None)}', stop)
        why = stop
        if stop == 'end_turn':
            try:
                return read(''.join(b.text for b in resp.content if b.type == 'text')), resp
            except (ValueError, KeyError, TypeError) as e:
                why, cause = f'unreadable answer, {e!r:.200}', e
        if last:
            raise NoAnswer(f'{who} gave no usable answer in two tries: {why}', stop) from cause
        if stop == 'max_tokens':
            request = request | {'max_tokens': min(2 * request['max_tokens'], MAX_TOKENS), 'timeout': LONG_TIMEOUT_S}
