"""The names a jeweller may use for a piece and its parts, read from knowledge/expert/design_vocabulary (never typed here).

A name is the dotted id of taxonomy.yaml or techniques.yaml: `ring.halo`, `head.prong_4`, `pave.bead_set`,
`motif.scroll`. A kind of piece is an id of `piece_types`; its first word is the family.
"""
from __future__ import annotations

import difflib
import functools
from dataclasses import dataclass

import yaml

from .know import ROOT

TAXONOMY = 'knowledge/expert/design_vocabulary/taxonomy.yaml'
TECHNIQUES = 'knowledge/expert/design_vocabulary/techniques.yaml'
PART_SECTIONS = {TAXONOMY: ('profiles', 'shanks', 'heads', 'galleries', 'chains', 'bails', 'findings'),
                 TECHNIQUES: ('techniques', 'motifs', 'styles')}
NOT_A_NAME = ('lengths_in', 'engine_note', 'sizing', 'owner_note', 'measured_note')     # entries that are notes


@dataclass(frozen=True)
class Term:
    id: str
    name: str                                    # as a jeweller says it
    definition: str
    where: str                                   # path:line


def _terms(rel: str, sections: tuple[str, ...]):
    root = yaml.compose((ROOT / rel).read_text(encoding='utf-8'), Loader=yaml.SafeLoader)
    for key, body in root.value:
        if key.value not in sections:
            continue
        for term, entry in body.value:
            if term.value in NOT_A_NAME:
                continue
            fields = {k.value: v for k, v in entry.value}
            said = {k: str(fields[k].value) for k in ('name', 'definition') if k in fields}
            yield Term(term.value, said.get('name', term.value), said.get('definition', ''),
                       f'{rel}:{term.start_mark.line + 1}')


@functools.lru_cache(maxsize=1)
def kinds() -> dict[str, Term]:
    """The kinds of piece."""
    return {t.id: t for t in _terms(TAXONOMY, ('piece_types', 'bench_kinds'))}


@functools.lru_cache(maxsize=1)
def parts() -> dict[str, Term]:
    """What a piece is made of: shanks, heads, chains, findings, techniques, motifs, styles."""
    return {t.id: t for rel, sections in PART_SECTIONS.items() for t in _terms(rel, sections)}


def families() -> list[str]:
    return sorted({k.split('.')[0] for k in kinds()})


def nearest(name: str, among: dict[str, Term], n: int = 4) -> list[str]:
    """The ids closest to a name that is not in the vocabulary, by id and by the jeweller's words."""
    spoken = {t.name.lower(): t.id for t in among.values()}
    ends = {i.rsplit('.', 1)[-1].replace('_', ' '): i for i in among}
    said = name.lower().replace('_', ' ')
    found = [i for i in among if said and said in f'{i} {among[i].name}'.lower().replace('_', ' ')]
    for table in ({i: i for i in among}, spoken, ends):
        found += [table[m] for m in difflib.get_close_matches(said, list(table), n, 0.5)]
    return list(dict.fromkeys(found))[:n]
