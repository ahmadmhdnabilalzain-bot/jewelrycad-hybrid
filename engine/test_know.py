"""The agent finds the right source for the questions a jeweller asks (ledger #84). Run: python test_know.py

Each line is a question in plain words and where the answer stands. It must be among the first eight answers. Add the
question whenever the agent, or a session playing it, could not find something that is in the repository.
"""
from __future__ import annotations

import re

from bench import know

BANK = [
    # casting floors and gauges
    ('minimum wall thickness for cast 18k gold', 'karat_min_dimensions|gold_production/engine_defaults'),
    ('thinnest filigree wire that casts', 'CONVENTIONS|techniques.yaml|gold_production/engine_defaults'),
    ('how far over the girdle does a cast in place prong tip reach', 'bench_setting/engine_defaults|stones.md|stone_types'),
    ('thinnest prong at the waist in 22k gold', 'gold_production|CHECKLIST'),
    ('how thick must a ring shank be', 'gold_production/engine_defaults|CONVENTIONS|CHECKLIST'),
    ('prong diameter for a 6.5 mm round stone', 'bench_setting/engine_defaults|seat_rules'),       # seat_rules.prong_diameter reads the table
    ('smallest gap between parts that stays open in casting', 'CHECKLIST|casting_rules|resin_printing|rules_casting'),
    ('where to put the sprue on a heavy piece', 'rules_casting_design|bench_setting/engine_defaults|casting_rules'),
    ('shrinkage of gold after casting', 'casting_rules|CONVENTIONS|gold_production|factory_file'),
    # stones
    ('diameter of a 1 carat round diamond', 'cuts_mm_carat|settings_prong|diamond_round|calibrated'),
    ('weight of a 6 x 4 mm oval stone', 'cuts_mm_carat|calibrated|cut_proportions|gems_settings'),
    ('hole under a small pavé stone', 'CONVENTIONS|pave|heads|seats'),
    ('bead diameter for 1.5 mm pavé stones', 'pave|CONVENTIONS|bench_setting/engine_defaults'),
    ('distance between pavé stones', 'rules_pave_bead|bench_setting/engine_defaults|CONVENTIONS'),
    ('bezel wall for a round stone', 'bezel|bench_setting/engine_defaults|CONVENTIONS|karat_min'),
    ('channel setting overlap on the girdle', 'bezel_channel|pave_channel|bench_setting/engine_defaults'),
    ('can an emerald be cast in place', 'casting_rules|stone_types|rules_casting'),
    ('cubic zirconia cast in place burnout temperature', 'stone_types|casting_rules'),
    ('stones set before casting in the wax', 'skills/stones|stone_types|casting_rules|rules_casting|stone_policy'),
    ('how to protect an opal', 'bench_setting|stone_types|gems_settings'),
    ('marquise stone tip protection', 'bench_setting|gems_settings|seats|heads|CONVENTIONS'),
    # worn
    ('inner diameter of a US size 7 ring', 'ring_size|sizing_findings'),
    ('usual necklace length', 'sizing_findings'),
    ('ear post diameter and length', 'earring_findings|gold_production/engine_defaults|findings'),
    ('bail opening for a chain', 'findings|vs_designer|recipes|bail'),
    ('hinge pin of a bangle', 'findings|hinge|cast_vs_bought'),
    ('bangle inner size for a 17 cm wrist', 'sizing_findings|bangle|CONVENTIONS'),
    ('which parts are bought and not cast', 'cast_vs_bought|skills/findings|sizing_findings/README|earring_findings|CONVENTIONS|recipes'),
    # delivery
    ('density of 18k yellow gold', 'metal_densities|alloys|engine_defaults|weight'),
    ('resolution of the Asiga printer', 'printers|printer_profiles'),
    ('Solidscape wax printer smallest detail', 'printers|printer_profiles'),
    ('lightweight version how to remove gold safely', 'lighten|WEIGHT|sculpt|CONVENTIONS'),
    ('gold hallmark stamp size', 'hallmarking|gold_production'),
    ('which file does the factory need', 'factory_file|factory_files|CONVENTIONS|EXPORT'),
    # building
    ('steps to build a solitaire ring', 'recipes'),
    ('pin stem gauge of a brooch', 'sizing_findings/findings'),
    ('enamel cells cut in the clay grid failed the facet check', 'agent/lessons/pool'),
    ('how do designers build a panther ring', 'GROUP_figurative|panther|sculpt|recipes'),
    ('trace scrolls from the photo into wires', 'agent/METHOD|skills/wires|bench/'),
    ('sculpted figure clean surface from a mesh', 'sculpt|freeform|GROUP_figurative|repair'),
    ('texture with scales or fur', 'texture|techniques|relief|ornaments|building_blocks'),
    ('the ring looks top-heavy, what do I change', 'design_craft|hanging'),
    ('how much empty space between the elements', 'design_craft'),
    ('what is the focal point of the composition', 'design_craft'),
    ('how should the rhythm of the repeated elements run', 'design_craft'),
    ('milgrain edge', 'milgrain|techniques|lattice|ornaments|surface_detail'),
    ('hollow the back of a signet', 'CONVENTIONS|lighten|taxonomy|metals_casting|seats'),
    ('pavé on a curved sculpted surface', 'CONVENTIONS|pave|freeform|complex_seats|GROUP_figurative|heads'),
]


def test_the_question_bank():
    missed = []
    for question, where in BANK:
        found = know.ask(question)
        if not any(re.search(where, f.where, re.I) for f in found):
            missed.append(f'{question}: got {[f.where for f in found]}')
    assert not missed, f'{len(missed)} of {len(BANK)} not found:\n' + '\n'.join(missed)


ABSENT = [                              # nothing in the pool answers these; a near line must not pass as an answer
    'how long is the bar of a belly button piercing', 'what is the import duty on a gold ring in Japan',
    'how long is the post of a dermal anchor', 'how wide is a watch strap lug', 'how tall is a tiara comb tooth',
    'how big is the hole of a charm bead for a Pandora bracelet', 'what torque closes a titanium dental bridge screw',
    'how deep is a kintsugi lacquer line on a pendant', 'how many grams is a platinum grill for six teeth',
]


def test_a_question_the_pool_cannot_answer_is_said_so():
    passed = [q for q in ABSENT if know.answers(q, know.ask(q))]
    assert not passed, f'a near line was taken for the answer: {passed}'
    refused = [q for q, _ in BANK if not know.answers(q, know.ask(q))]
    assert not refused, f'refused though the pool has it: {refused}'


ASKED_ANOTHER_WAY = [   # rows that exist, asked in other words; each was refused before the search was mended
    ('How many grams is a simple 1 carat solitaire in 18k?', 'solitaire_weight'),
    ('My big cushion ring flops to one side, what do I change in the shank?', 'solitaire_stability'),
    ('How many claws does each diamond get in a claw set eternity band and how fat are they?', 'shared_prong_size'),
    ('On a fully diamond set wedding band in US 5 with 2 mm diamonds, how many diamonds do I model?', 'eternity_stone_count'),
    ('Should the sides of a collet be vertical or slanted?', 'bezel_outside_taper'),
    ('Is it possible to size a rubover ring up two sizes?', 'bezel_ring_resize'),
    ("I want a gent's signet in size 11, how big should the oval top be?", 'signet_face_size_and_shape'),
    ('Will a graver open up pinholes if the ring is cast rather than struck?', 'signet_cast_or_struck'),
]


def test_a_row_is_found_when_it_is_asked_another_way():
    missed = [(q, key) for q, key in ASKED_ANOTHER_WAY
              if know.decisions()[key][1]['question'] not in [f.title for f in know.answers(q, know.ask(q))]]
    assert not missed, f'the pool holds these and did not give them: {missed}'


def test_a_map_gives_its_rows_and_a_row_is_read_by_name():
    said = know.map_text('solitaire')
    assert '- ' in said and 'solitaire_claw_count' in said
    row = know.rows_text(['solitaire_claw_count'])
    assert row.startswith('solitaire_claw_count\n[rule] ') and 'source: knowledge/decisions/solitaire.yaml:' in row


def test_the_reading_page_has_every_decided_place_of_its_kinds_and_stays_readable():
    every = list(know.maps())
    for names in [[n] for n in every] + [['pave_eternity', 'bezel'], every]:
        page = know.reading_page(names, limit=6000 if len(names) < 3 else 100_000)
        for name in names:
            for place in know.maps()[name]['places']:
                assert f'### {place["decision"]}' in page, (name, place['decision'])
                assert all(f'[{k}]' in page for k in place['rows'] if place['state'] != 'open'), place
        assert len(page.split()) <= (6000 if len(names) < 3 else 100_000), names
    short = know.reading_page(every, limit=6000)            # far too much for one page: cut answers, not places
    assert 'long answers cut' in short and short.count('### ') == sum(len(m['places']) for m in know.maps().values())
    assert len(short.split()) < len(know.reading_page(every, limit=100_000).split())
    assert '[solitaire_claw_count]' not in know.reading_page(['solitaire'], lambda said: 'solitaire_claw_count' in said)


def test_a_question_the_words_miss_gets_the_nearest_rows_marked_not_sure():
    question = 'Can the client sleep and garden in a rubover ring?'
    assert know.maps_asked(question) == ['bezel'] and not know.answers(question, know.ask(question))
    said = know.not_sure(question, know.maps_asked(question))
    assert said.startswith('NOT SURE') and len(know.nearest(question, ['bezel'])) == 5
    assert know.maps_asked('how is a box clasp made') == [] and know.not_sure('how is a box clasp made', []) == ''


def test_each_answer_says_what_it_covers():
    """The lead's second layer: the word test leaks, the agent that reads does not, so it is told what it reads."""
    row = next(f for f in know.ask('how thick must a ring shank be') if f.where.startswith(know.DECISIONS))
    said = know.covers(row)
    assert said.startswith('covers: ') and row.title in said and said.endswith('number: yes') and 'ring' in said, said
    assert know.covers(know.Fact('rule', 'T', 'no figure here', 'agent/skills/back.md:3')) \
        == 'covers: agent/skills/back.md | T | number: no'
    assert 'yes / beside / weak' in know.CHECK and 'miss' in know.CHECK


def test_every_answer_can_be_opened():
    for question, _ in BANK[::4]:
        for f in know.ask(question):
            name, line = f.where.rsplit(':', 1)
            lines = (know.ROOT / name).read_text(encoding='utf-8').splitlines()
            assert 1 <= int(line) <= len(lines), f.where
            assert f.where in f.show()


def test_our_own_rule_comes_before_the_source_it_overrules():
    kinds = [f.kind for f in know.ask('distance between pavé stones')]
    assert kinds == sorted(kinds, key=list(know.KINDS).index) and kinds[0] == 'rule', kinds
    fact = next(f for f in know.ask('stone to stone spacing pave', kinds=('rule',)) if 'CONFLICTS' in f.text)
    assert 'our decision' in fact.text, 'a source that was overruled is shown without the decision'


def test_the_sealed_designs_stay_sealed():
    facts, *_ = know.index()
    assert not [f.where for f in facts if know.SEALED.search(f.text)]


def test_an_exam_piece_hides_its_own_measurements():
    question = 'panther ring head height and back channel'
    assert any('panther' in f.where + f.text.lower() for f in know.ask(question))
    assert not any('panther' in (f.where + f.title + f.text).lower() for f in know.ask(question, hide=('panther',)))


def test_a_question_without_an_answer_says_so():
    assert know.ask('xylophone quarterback') == []
    for bad in (lambda: know.ask('the of and'), lambda: know.ask('prong', kinds=('gossip',))):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError('a bad question was accepted')


def test_a_row_that_no_page_confirmed_says_so_beside_its_value():
    said = {f.title.split()[0]: f.text for f in know.index()[0] if f.where.endswith(tuple('0123456789')) and '.csv:' in f.where}
    assert said['anklet_l'].startswith('250..280 mm (UNCONFIRMED')
    assert said['PV-056'].startswith('1 count (UNCONFIRMED')
    assert 'UNCONFIRMED' not in said['PV-040'] and 'UNCONFIRMED' not in said['tr.fineness']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(name, 'ok')
