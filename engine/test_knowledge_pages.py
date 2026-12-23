"""Each page written for a gap of the knowledge exam reaches an agent: the brief of such a piece names it, and a question in
the words an agent would use finds it. Run: python test_knowledge_pages.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import brief, know
from bench.reading import parse


def brief_of(kind: str, *names: str, technique: str = 'plain', stones: int = 0) -> str:
    elements = [{'name': n, 'count': 1, 'technique': technique, 'role': 'main', 'stones': stones} for n in names]
    return brief.brief(parse({'kind': kind, 'worn': 'by a person', 'metal': '18k yellow', 'size': 'not given',
                              'elements': elements}, 'r.yaml'))


def found(page: str, *questions: str) -> None:
    for question in questions:
        where = [f.where for f in know.ask(question)]
        assert any(w.startswith(f'agent/skills/{page}') for w in where), f'{question}: got {where}'


def test_lettering():
    text = brief_of('pendant', 'motif.lettering')
    assert 'agent/skills/lettering.md' in text and 'name_plate' in text
    found('lettering.md', 'Arabic calligraphy name necklace thuluth dots', 'is a seal signet ring mirrored',
          'optical centring of a word on a pendant', 'monogram initials order')


def test_findings():
    for kind, element in (('brooch', 'motif.flower'), ('earring', 'motif.flower'), ('necklace', 'chain.cable'),
                          ('bracelet', 'chain.cable')):
        assert 'agent/skills/findings.md' in brief_of(kind, element), kind
    found('findings.md', 'cufflinks back swivel bar', 'tie bar tie clip', 'brooch pin catch opens downward two stems',
          'collar torque follows the neck', 'omega back lever back ear wire', 'bracelet safety clasp links move')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
