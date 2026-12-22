"""YAML written by a job, read without trusting it: the file is small, and holds no aliases (which can blow up).

    data = safe_yaml.load(path)          # raises safe_yaml.Unsafe with a short reason
"""
from __future__ import annotations

from pathlib import Path

import yaml

MOST_BYTES = 100_000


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


def parse(text: str):
    try:
        return yaml.load(text, Loader=_NoAliases)
    except Unsafe:
        raise
    except (yaml.YAMLError, ValueError, RecursionError, KeyError, IndexError, TypeError, AttributeError) as e:    # !!bool x, !!int ""
        raise Unsafe(f'not readable as YAML: {str(e)[:200]}') from e


def load(path: Path):
    return parse(text_of(path))
