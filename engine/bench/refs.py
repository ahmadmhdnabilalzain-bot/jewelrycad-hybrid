"""A pointer to a place in the repository, followed to its text and line: how the design brief quotes and never copies.

    refs.follow('knowledge/expert/bench_setting/engine_defaults.yaml#pave')      a yaml key, dotted
    refs.follow('knowledge/expert/bench_setting/rules_prong_head.csv#PR-001')    a csv row, by the id in its first column
    refs.follow('analysis/CONVENTIONS.md#4. Wire and wall gauges')               the text under a heading
    refs.follow('engine/bench/wires.py#solid')                                   a function or class; no anchor: the module
    refs.follow('agent/skills/heads.md')                                         a whole page: only what it opens with
    refs.follow('analysis/CONVENTIONS.md#3. Stone settings?halo')                only the lines there that say `halo`

A pointer that leads nowhere raises BrokenRef with the file and the anchor: a renamed key is found by the tests, not by a
customer's brief.
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass

import yaml

from . import know


class BrokenRef(ValueError):
    pass


@dataclass(frozen=True)
class Line:
    text: str
    where: str                                   # path:line
    kind: str                                    # rule | recipe | research | lesson | tool: its rank in KNOWLEDGE.md


def rank(line: Line) -> int:
    """The order of authority of agent/KNOWLEDGE.md, strongest first."""
    return list(know.KINDS).index(line.kind)


def _kind_of(rel: str) -> str:
    if rel.startswith('knowledge/'):
        return 'rule' if rel.endswith('engine_defaults.yaml') else 'research' if rel.endswith(('.csv', '.md')) else 'recipe'
    if rel.startswith('agent/pieces/') or (rel.startswith('analysis/') and rel != 'analysis/CONVENTIONS.md'):
        return 'lesson'
    return 'tool' if rel.endswith('.py') else 'rule'


@functools.cache
def _facts(rel: str) -> tuple[know.Fact, ...]:
    path = know.ROOT / rel
    if rel.endswith('.csv'):
        return tuple(know._csv_facts(path, rel))
    if rel.endswith('.py'):
        return tuple(know._code_facts(path, rel))
    return tuple(know._doc_facts(path, rel, _kind_of(rel)))


def _yaml_key(rel: str, anchor: str) -> Line:
    node = yaml.compose((know.ROOT / rel).read_text(encoding='utf-8'), Loader=yaml.SafeLoader)
    line, rest = 1, anchor
    while rest:
        pairs = node.value if isinstance(node, yaml.MappingNode) else []
        hits = [(k, v) for k, v in pairs if rest == k.value or rest.startswith(k.value + '.')]
        if not hits:
            raise BrokenRef(f'{rel}: no key {anchor!r}')
        key, node = max(hits, key=lambda h: len(h[0].value))           # a key such as `engraving.hand` holds a dot
        line, rest = key.start_mark.line + 1, rest[len(key.value) + 1:]
    return Line(f'{anchor}: {know._node_text(node)}', f'{rel}:{line}', _kind_of(rel))


def follow(ref: str) -> list[Line]:
    target, _, word = ref.partition('?')
    rel, _, anchor = target.partition('#')
    if not (know.ROOT / rel).is_file():
        raise BrokenRef(f'{rel}: no such file (from {ref!r})')
    if rel.endswith(('.yaml', '.yml')):
        return _saying(word, [_yaml_key(rel, anchor)], ref)
    facts = _facts(rel)
    if rel.endswith('.csv'):
        found = [f for f in facts if f.title.split(' ', 1)[0] == anchor]
    elif rel.endswith('.py'):
        module = rel.removeprefix('engine/').removesuffix('.py').replace('/', '.')
        want = f'{module}.{anchor}' if anchor else module
        found = [f for f in facts if f.title.split('(', 1)[0] == want]
    else:
        found = [f for f in facts if anchor in f.title.split(' > ')] if anchor else list(facts if word else facts[:1])
    if not found:
        raise BrokenRef(f'{rel}: nothing at {anchor!r}')
    return _saying(word, [Line(f.text if not rel.endswith('.py') else f'{f.title.split("(")[0]}: {f.text}', f.where,
                               f.kind if rel.endswith('.csv') else _kind_of(rel)) for f in found], ref)


def _saying(word: str, lines: list[Line], ref: str) -> list[Line]:
    """The lines that hold `word` as a word or the start of one (case is ignored)."""
    if not word:
        return lines
    found = [l for l in lines if re.search(rf'\b{re.escape(word)}', l.text, re.IGNORECASE)]
    if not found:
        raise BrokenRef(f'{ref}: no line there says {word!r}')
    return found
