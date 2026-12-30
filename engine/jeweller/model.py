"""The one place that talks to the model: which one, how, and what it has cost so far.

Settings (environment): JEWELLER_MODEL only to try another model than MODEL, the founder's choice (ledger #92), because
the exam proves nothing about any other; ANTHROPIC_API_KEY as the SDK reads it;
JEWELLER_EFFORT; JEWELLER_PRICES, dollars per million tokens "input,output,cache read" when the model's price changes.
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field

from model_answer import NoAnswer

BETAS = ('server-side-fallback-2026-07-01',)
MODEL = 'claude-opus-5-6'
MAX_TOKENS = 128_000
KEEP = {'type': 'ephemeral', 'ttl': '1h'}            # a build can run for longer than the short cache lives
ANSWER_S = 20 * 60.0                                  # one answer: a guard against a call that hangs, not a budget
UNREADABLE_TRIES = 3                                  # a tool call whose JSON arrived broken is asked for again


@dataclass
class Meter:
    """Dollars spent, from the usage the API reports."""
    prices: tuple[float, float, float]
    dollars: float = 0.0
    tokens: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)   # readers answer side by side

    def add(self, usage: dict) -> None:
        inp, out, read = self.prices
        made = usage.get('cache_creation') or {}
        rest = (usage.get('cache_creation_input_tokens') or 0) - sum(made.values())
        got = {'input': usage.get('input_tokens') or 0, 'output': usage.get('output_tokens') or 0,
               'cache_read': usage.get('cache_read_input_tokens') or 0,
               'cache_1h': made.get('ephemeral_1h_input_tokens') or 0,
               'cache_5m': (made.get('ephemeral_5m_input_tokens') or 0) + max(rest, 0)}
        cost = {'input': inp, 'output': out, 'cache_read': read, 'cache_1h': 2 * inp, 'cache_5m': 1.25 * inp}
        with self._lock:
            for k, n in got.items():
                self.tokens[k] = self.tokens.get(k, 0) + n
                self.dollars += n * cost[k] / 1e6


def echo(content: list[dict]) -> list[dict]:
    """An answer as it goes back into the conversation: unchanged, except after a switch to the fallback model, where the
    thinking and the unanswered tool calls of the model that stopped must not come back."""
    last = max((i for i, b in enumerate(content) if b['type'] == 'fallback'), default=-1)
    return [b for i, b in enumerate(content) if i >= last or b['type'] in ('text', 'fallback')]


class Model:
    def __init__(self, client=None, name: str | None = None, effort: str | None = None, prices=None):
        self.name = name or os.environ.get('JEWELLER_MODEL') or MODEL
        self.effort = effort or os.environ.get('JEWELLER_EFFORT') or 'high'
        prices = prices or tuple(float(x) for x in os.environ.get('JEWELLER_PRICES', '4,20,0.2').split(','))
        self.meter, self._client = Meter(tuple(prices)), client

    @property
    def client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(max_retries=8)          # overloads and rate limits are waited out
        return self._client

    def say(self, messages: list[dict], system: str, tools=(), schema: dict | None = None,
            max_tokens: int = MAX_TOKENS, keep: dict = KEEP, began=None) -> dict:
        """One answer: {'content': blocks as they go back, 'stop_reason', 'usage', 'model': the one that answered}.
        An off-form answer, or one that ran out of a cap that can be raised, is asked for once more.
        keep: how long the prompt cache is kept. began(): called when the answer starts to arrive."""
        config = {'effort': self.effort}
        if schema:
            config['format'] = {'type': 'json_schema', 'schema': schema}
        request = {'model': self.name, 'max_tokens': max_tokens, 'messages': messages, 'output_config': config,
                   'system': [{'type': 'text', 'text': system, 'cache_control': keep}], 'cache_control': keep,
                   'betas': list(BETAS), 'fallbacks': 'default'}
        if tools:
            request['tools'] = list(tools)
        got = self._streamed(request, began)
        cut = got['stop_reason'] == 'max_tokens' and max_tokens < MAX_TOKENS
        if cut or got['stop_reason'] == 'schema_enforcement_failed':
            if cut:
                request['max_tokens'] = min(2 * max_tokens, MAX_TOKENS)
            got = self._streamed(request, began)
        if got['stop_reason'] in ('refusal', 'schema_enforcement_failed'):
            raise NoAnswer(f'{got["stop_reason"]}: {(got.get("stop_details") or {}).get("category")}', got['stop_reason'])
        return {'content': echo(got['content']), 'stop_reason': got['stop_reason'], 'usage': got.get('usage') or {},
                'model': got.get('model')}

    def _streamed(self, request: dict, began=None) -> dict:
        """The finished answer to one request; its cost is counted. A silent line is cut by the SDK, a talking one here;
        either is asked for once more."""
        request['timeout'] = ANSWER_S
        unreadable = slow = 0
        while True:
            until = time.monotonic() + ANSWER_S
            try:
                with self.client.beta.messages.stream(**request) as stream:
                    for _ in stream:
                        if began:
                            began()
                        if time.monotonic() > until:
                            raise TimeoutError
                    got = stream.get_final_message().to_dict(mode='json')
                break
            except ValueError as e:                    # broken JSON of a tool call; API errors are other classes
                unreadable += 1
                if unreadable == UNREADABLE_TRIES:
                    raise NoAnswer(f'unreadable tool calls: {e}') from e
            except TimeoutError as e:
                slow += 1
                if slow == 2:
                    raise NoAnswer(f'the model did not finish an answer in {ANSWER_S / 60:g} minutes, twice', 'slow') from e
        self.meter.add(got.get('usage') or {})
        return got
