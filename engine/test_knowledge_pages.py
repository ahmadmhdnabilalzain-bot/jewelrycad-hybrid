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


def test_rare_settings():
    for element in ('head.trellis', 'head.halo', 'head.bezel', 'head.tension', 'shank.channel'):
        assert 'agent/skills/settings_rare.md' in brief_of('ring.solitaire', element, stones=1), element
    found('settings_rare.md', 'fanned tapered baguettes', 'woven trellis head', 'scalloped halo',
          'large cabochon bezel', 'invisible mystery setting', 'tension setting', 'kite trillion half moon briolette')


def test_wearing():
    assert 'agent/skills/wearing.md' in brief_of('earring', 'motif.flower')
    found('wearing.md', 'how many grams can an earring weigh', 'top-heavy ring spins',
          'room beside a wedding band', 'edges that catch cloth', 'bangle comfort on the wrist')


def test_no_section_heading_of_a_skill_page_is_crowded_out():
    """Asked in the words of a section's own heading (two searched words or more), a page of that heading is among the answers,
    however many rows are added."""
    pages: dict[str, set[str]] = {}
    for fact in know.index()[0]:
        if fact.where.startswith('agent/skills/') and ' > ' in fact.title:
            pages.setdefault(fact.title.split(' > ')[-1], set()).add(fact.where.rsplit(':', 1)[0])
    lost = [heading for heading, own in pages.items() if len(set(know.words(heading))) >= 2
            and not own & {f.where.rsplit(':', 1)[0] for f in know.ask(heading)}]
    assert not lost, lost


def test_finish_plan():
    assert 'agent/skills/finish_plan.md' in brief_of('ring.solitaire', 'head.prong_4', stones=1)
    found('finish_plan.md', 'what is polished before soldering', 'order of setting stones plating and enamel',
          'matte where no tool reaches')


def test_settings_outside_claws():
    assert 'agent/skills/settings_rare.md' in brief_of('ring.cocktail', 'head.bar', stones=5)
    found('settings_rare.md', 'bar setting between stones', 'illusion plate small stone looks large')


def test_moving_parts():
    assert 'agent/skills/moving_parts.md' in brief_of('pendant.locket', 'bail.hinged')
    found('moving_parts.md', 'spinner fidget ring clearance', 'tremblant flower that shakes')


def test_flat_and_metal():
    text = brief_of('brooch', 'motif.lettering')
    assert 'agent/skills/flat_layered.md' in text and 'agent/skills/metal_choice.md' in text
    found('flat_layered.md', 'layered brooch back plate and frame')
    found('metal_choice.md', 'platinum or silver wall and claw thickness')


def test_uncut_stones():
    assert 'agent/skills/uncut_stones.md' in brief_of('pendant', 'head.bezel', stones=1)
    assert 'agent/skills/uncut_stones.md' in brief_of('ring.cocktail', 'head.dome_pave', stones=30)
    found('uncut_stones.md', 'rough crystal uncut stone setting', 'shell cameo mount', 'coin pendant held without solder',
          'star setting rays round a small stone', 'side stones tilt in a three stone ring', 'rose cut old mine cut depth')


def test_foreign_signs():
    found('lettering.md', 'Chinese or Hebrew characters customer approval', 'smallest lettering height that casts')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
