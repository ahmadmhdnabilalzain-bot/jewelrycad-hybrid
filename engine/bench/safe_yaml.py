"""YAML written by a job, read without trusting it: the file is small, and holds no aliases (which can blow up).

    data = safe_yaml.load(path)          # raises safe_yaml.Unsafe with a short reason
"""
from __future__ import annotations

from pathlib import Path

import yaml

MOST_BYTES = 100_000
LARGEST_NUMBER = 10**9                 # a count or a size; a huge int cannot even be printed


class Unsafe(ValueError):
    pass


class _NoAliases(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise Unsafe('aliases (*name) are not read')
        return super().compose_node(parent, index)


def text_of(path: Path) -> str:
    try:
        with path.open('rb') as f:
            raw = f.read(MOST_BYTES + 1)
        if len(raw) > MOST_BYTES:
            raise Unsafe(f'larger than {MOST_BYTES} bytes')
        return raw.decode('utf-8')
    except (OSError, UnicodeError) as e:
        raise Unsafe(f'not readable ({type(e).__name__})') from e


def _refuse_huge_numbers(data) -> None:
    if isinstance(data, dict):
        for item in (*data.keys(), *data.values()):
            _refuse_huge_numbers(item)
    elif isinstance(data, (list, tuple, set)):
        for item in data:
            _refuse_huge_numbers(item)
    elif isinstance(data, (int, float)) and not -LARGEST_NUMBER <= data <= LARGEST_NUMBER:
        raise Unsafe(f'a number beyond {LARGEST_NUMBER}')


def parse(text: str):
    try:
        data = yaml.load(text, Loader=_NoAliases)
        _refuse_huge_numbers(data)
    except Unsafe:
        raise
    except Exception as e:      # untrusted text: the parser raises KeyError, OverflowError and more, all mean "refused"
        raise Unsafe(f'not readable as YAML ({type(e).__name__}): {str(e)[:200]}') from e
    return data


def load(path: Path):
    return parse(text_of(path))
