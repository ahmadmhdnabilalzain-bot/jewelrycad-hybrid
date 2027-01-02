"""The design brief (analysis/proof_plan/23, part A): the reading is checked, every line has its place, gaps are said,
and a piece is checked against its own reading. Run: python test_bench_brief.py"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from bench import know, brief, brief_page, finished, refs, vocabulary
from bench.know import ROOT
from bench.reading import (
    OUTSIDE,
    Element,
    Reading,
    ReadingError,
    differences,
    load,
    parse,
)

EXAMPLES = sorted((ROOT / 'agent/examples/readings').glob('*.yaml'))
QUOTE = re.compile(r'^- \[(rule|recipe|research|lesson|tool)\] .+  \((?P<path>[^():]+):(?P<line>\d+)\)$')


ROOM = 1500                                 # characters a case keeps free once all that may give way has
FLOORS: list[tuple[int, str]] = []          # (that length, the title) of every brief this file renders


def _record_floor(render):
    def recorded(page):
        text = render(page)
        FLOORS.append((page.floor(), text.splitlines()[0]))
        return text
    return recorded


brief_page.Page.render = _record_floor(brief_page.Page.render)


def reading_of(**changed) -> dict:
    element = {'name': 'head.prong_4', 'count': 1, 'technique': 'plain', 'role': 'main', 'stones': 1}
    return {'kind': 'ring.solitaire', 'worn': 'on a finger', 'metal': '18k yellow', 'size': 'US 7',
            'elements': [element]} | changed


def test_an_element_outside_the_vocabulary_is_said_loudly_with_what_search_finds():
    element = {'name': OUTSIDE, 'words': 'champleve enamel cell', 'count': 1, 'technique': 'plain', 'role': 'main'}
    text = brief.brief(parse(reading_of(elements=[element]), 'r.yaml'))
    line = next(l for l in text.splitlines() if l.startswith('OUTSIDE THE VOCABULARY'))
    assert 'colour_and_finish.md' in line


def test_cufflinks_and_a_piece_with_no_name_get_a_brief():
    """Examiner round 3: a cufflinks reading crashed the brief, a head ornament could not be written down."""
    assert 'cufflinks' in brief.brief(parse(reading_of(kind='cufflinks.swivel', worn='shirt cuff', size='18 mm'), 'r.yaml'))
    text = brief.brief(parse(reading_of(kind=OUTSIDE, words='forehead ornament', worn='on the forehead'), 'r.yaml'))
    assert 'forehead ornament' in text and 'no id for this piece' in text
    assert 'words' in refused(reading_of(kind=OUTSIDE))


def refused(data: dict) -> str:
    try:
        parse(data, 'r.yaml')
    except ReadingError as e:
        return str(e)
    raise AssertionError(f'accepted: {data}')


def test_every_pointer_of_the_map_leads_somewhere():
    found: list[str] = []

    def walk(node):
        if isinstance(node, str) and node.split('?')[0].split('#')[0].endswith(('.md', '.py', '.yaml', '.csv')):
            found.append(node)
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    book = brief.brief_map()
    walk(book)
    order = Reading('ring', 'w', '18k', 'US 7', ())
    found = brief.filled(found, order)
    assert len(found) > 150
    broken = []
    for ref in dict.fromkeys(found):
        try:
            refs.follow(ref)
        except refs.BrokenRef as e:
            broken.append(str(e))
    assert not broken, '\n'.join(broken)
    for entry in book['parts']:
        for prefix in entry['match']:
            assert any(brief.covers(prefix, i) for i in vocabulary.parts()), f'{prefix} matches no name'
    for key in book['kinds']:
        assert any(brief.covers(key, i) for i in [*vocabulary.kinds(), *vocabulary.families()]), f'kind {key}'


def test_a_pointer_that_leads_nowhere_is_loud():
    for ref in ('nowhere.md', 'agent/METHOD.md#No such heading', 'agent/METHOD.md#1. Look (before any geometry)?zebra',
                'engine/bench/wires.py#no_function', 'knowledge/expert/bench_setting/engine_defaults.yaml#pave.nothing'):
        try:
            refs.follow(ref)
        except refs.BrokenRef:
            continue
        raise AssertionError(f'{ref} was followed')


def test_a_name_outside_the_vocabulary_is_refused_with_the_nearest():
    said = refused(reading_of(elements=[{'name': 'head.prong4', 'count': 1, 'technique': 'plain', 'role': 'main'}]))
    assert 'element 1 (head.prong4)' in said and 'head.prong_4' in said, said
    assert 'nearest' in refused(reading_of(kind='ring.solitare'))
    assert 'nearest' in refused(reading_of(elements=[{'name': 'head.prong_4', 'count': 1, 'technique': 'plian',
                                                      'role': 'main'}]))


def test_the_reading_is_checked_field_by_field():
    assert "missing ['size']" in refused({k: v for k, v in reading_of().items() if k != 'size'})
    assert "unknown ['colour']" in refused(reading_of(colour='red'))
    element = dict(reading_of()['elements'][0])
    for changed, word in (({'count': 0}, 'count'), ({'count': True}, 'count'), ({'role': 'big'}, 'role'),
                          ({'stones': -1}, 'stones'), ({'name': 'not in the vocabulary'}, 'words')):
        assert word in refused(reading_of(elements=[element | changed])), changed
    assert 'at least one element' in refused(reading_of(elements=[]))


def test_no_key_of_the_map_is_written_twice():
    """YAML keeps the last of two equal keys and says nothing: the first one's pointers would be gone."""
    def keys(node, at=''):
        if isinstance(node, yaml.MappingNode):
            names = [k.value for k, _ in node.value]
            assert len(names) == len(set(names)), f'{at}: {sorted(n for n in names if names.count(n) > 1)}'
            for k, v in node.value:
                keys(v, f'{at}/{k.value}')
        elif isinstance(node, yaml.SequenceNode):
            for i, v in enumerate(node.value):
                keys(v, f'{at}[{i}]')
    keys(yaml.compose((ROOT / 'agent/brief_map.yaml').read_text(encoding='utf-8')))


def test_every_quoted_line_names_its_file_and_line():
    text = brief.brief(load(ROOT / 'agent/examples/readings/ring_halo.yaml'))
    quotes = [l for l in text.splitlines() if l.startswith('- [')]
    assert len(quotes) > 40
    for line in quotes:
        m = QUOTE.match(line)
        assert m, line
        path = ROOT / m['path']
        assert path.is_file() and int(m['line']) <= len(path.read_text(encoding='utf-8').splitlines()), line


def test_the_ten_readings_give_briefs():
    assert len(EXAMPLES) == 10
    for path in EXAMPLES:
        reading = load(path)
        text = brief.brief(reading)
        for part in ('## This kind', '## Elements', '## Finished pieces most like it', '## Questions', '## Gaps'):
            assert part in text, f'{path.name}: no {part}'
        for element in reading.elements:
            assert element.said in text, f'{path.name}: {element.said}'
        assert len(text) < brief_page.LIMIT, f'{path.name}: {len(text)} characters is more than a brief'


def test_an_element_with_nothing_behind_it_is_a_gap():
    data = reading_of(elements=[{'name': 'not in the vocabulary', 'words': 'silk cord', 'count': 1,
                                 'technique': 'not in the vocabulary', 'role': 'minor'}])
    gaps = brief.brief(parse(data, 'r.yaml')).split('## Gaps')[1]
    assert 'silk cord' in gaps and 'no rule' in gaps and 'no tool' in gaps, gaps
    gaps = brief.brief(parse(reading_of(kind='brooch'), 'r.yaml')).split('## Gaps')[1]
    assert 'only its family' in gaps, gaps


def test_the_questions_of_each_element_are_quoted_or_listed_as_open():
    element = {'name': 'head.prong_4', 'count': 1, 'technique': 'plain', 'role': 'main'}
    open_ = brief.brief(parse(reading_of(elements=[element]), 'r.yaml'))
    assert 'reading: made_of, relief, lies not answered for element 1' in open_
    answered = element | {'made_of': 'stone', 'relief': 0.5, 'lies': 'over the shank'}
    text = brief.brief(parse(reading_of(elements=[answered]), 'r.yaml'))
    assert 'Read on the photo: made of stone; relief 0.5 of its width; lies over the shank.' in text
    assert 'not answered for element' not in text
    for wrong in ({'made_of': 'pebble'}, {'relief': 'high'}, {'relief': -1}):
        assert next(iter(wrong)) in refused(reading_of(elements=[element | wrong])), wrong


def test_stones_and_machines_come_only_when_called_for():
    plain = brief.brief(load(ROOT / 'agent/examples/readings/ring_plain.yaml'))
    assert '## Stones' not in plain and '## Machines' not in plain
    halo = brief.brief(load(ROOT / 'agent/examples/readings/ring_halo.yaml'))
    assert '## Stones' in halo and '## Machines' in halo


def test_a_piece_left_out_is_named_nowhere_and_its_tools_still_come():
    """Done-when 2: the brief of a finished piece, without that piece, names the tools its build really used."""
    generic = {'bench.camera', 'bench.piece', 'bench.look', 'bench.trace', 'bench.checklist', 'export', 'final_check'}
    by_id = {p.id: p for p in finished.index()}
    misses = []
    for pid, (kind, elements), used in LEFT_OUT:
        data = reading_of(kind=kind, elements=[{'name': n, 'count': 1, 'technique': t, 'role': 'main'} for n, t in elements])
        text = brief.brief(parse(data, pid), without=(pid,))
        assert pid not in text, f'{pid} is named in its own brief'
        missing = [t for t in used if t not in generic and not _names_tool(text, t)]
        if missing:
            misses.append(f'{pid}: the brief misses {missing} (index says {by_id[pid].tools})')
    assert not misses, '\n'.join(misses)


def _names_tool(text: str, tool: str) -> bool:
    """The tool as a module path (cad.chains, `bench.wires`, engine/cad/chains.py), not as a part of a longer word."""
    path = tool.replace('.', '/') + '.py'
    return path in text or bool(re.search(rf'(?<![\w.]){re.escape(tool)}(?![\w])', text))


def test_every_bench_module_is_in_the_map_or_left_out_on_purpose():
    """A new tool cannot be forgotten: name it in agent/brief_map.yaml, under an element or under left_out."""
    book = brief.brief_map()
    said = (ROOT / 'agent/brief_map.yaml').read_text(encoding='utf-8')
    modules = {p.stem for p in (ROOT / 'engine/bench').glob('*.py') if not p.stem.startswith(('test_', '__'))}
    forgotten = sorted(m for m in modules - set(book['left_out']) if f'engine/bench/{m}.py' not in said)
    assert not forgotten, f'engine/bench modules no brief can name: {forgotten}'
    assert set(book['left_out']) <= modules, 'left_out names a module that is gone'


def test_numbers_are_the_orders_own():
    refs_ = ['a.yaml#x.by_karat.{karat}', 'b.csv#{us}', 'c.md']
    order = Reading('ring.band', 'w', '22k yellow', 'US 7.5', ())
    assert brief.filled(refs_, order) == ['a.yaml#x.by_karat.22', 'b.csv#7.5', 'c.md']
    assert brief.filled(refs_, Reading('ring.band', 'w', 'gold', 'not given', ())) == ['a.yaml#x.by_karat.18', 'c.md']


def test_a_kind_without_its_own_row_is_a_gap_not_another_kinds_row():
    text = brief.brief(load(ROOT / 'agent/examples/readings/ring_sculpted.yaml'))
    assert 'no weight row is for this kind' in text and 'no shank row is for this kind' in text
    assert 'Thin fashion rings' not in text


def test_rivals_are_printed_with_the_one_that_rules():
    text = brief.brief(load(ROOT / 'agent/examples/readings/earrings_pave_huggie.yaml'))
    part = text[text.index('## Where two lines differ'):]
    gap = part[part.index('gap between pavé stones'):].splitlines()
    assert gap[1].strip().startswith('rules:') and 'engine_defaults.yaml' in gap[1], gap[1]
    assert gap[2].strip().startswith('overruled:') and 'stones.md' in gap[2], gap[2]


def test_a_hostile_reading_is_refused_and_not_crashed_on():
    bomb = 'a: &a [x, x]\nb: *a\n'
    for text in (bomb, 'kind: ' + '1:' * 200 + '1.0\n', 'kind: 0x' + 'f' * 5000, 'kind: !!bool maybe\n', 'kind: !!int ""\n', 'kind: ' + '[' * 5000, 'x' * 200_000):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'reading.yaml'
            path.write_text(text, encoding='utf-8')
            try:
                load(path)
            except ReadingError as e:
                assert len(str(e)) < 600, len(str(e))
            else:
                raise AssertionError(f'{text[:20]!r} was read')
    for field in ('worn', 'metal', 'size'):
        try:
            parse(reading_of(**{field: {'nested': ['list']}}), 'x')
        except ReadingError:
            continue
        raise AssertionError(f'{field} took a structure')


def test_a_kind_outside_the_vocabulary_says_that_no_family_rules_apply():
    text = brief.brief(parse(reading_of(kind='not in the vocabulary', words='hair comb'), 'x'))
    assert 'hair comb' in text and 'no family rules apply' in text and 'ask the customer' in text
    assert 'only its family' not in text


def _decided(text: str) -> str:
    assert '## Decided' in text and text.index('## Decided') < text.index('## This kind'), 'right after the head'
    return text[text.index('## Decided'):text.index('## This kind')]


def _piece(kind: str, *elements: str, stones: int = 0, **more) -> str:
    made = [{'name': e, 'count': 1, 'technique': 'plain', 'role': 'main', 'stones': stones} for e in elements]
    return brief.brief(parse(reading_of(kind=kind, elements=made, **more), 'x'))


def test_the_brief_answers_the_questions_this_piece_raises_and_no_others():
    pave = _decided(_piece('ring.band', 'shank.pave', stones=40))
    assert '#pave_bead)' in pave and '#pave_gap)' in pave and '#shank_thickness)' in pave
    assert 'hinge_wall_and_pin' not in pave and 'cufflink_size' not in pave
    locket = _decided(_piece('pendant.locket', 'bail.fixed'))
    assert '#hinge_wall_and_pin)' in locket and '#bail_and_jump_ring)' in locket
    assert 'pave_bead' not in locket and 'shank_thickness' not in locket
    for line in (pave + locket).splitlines():
        if line.startswith('- '):
            assert re.search(r'\[grade [AB]\]|our choice \(not proven\): .*ask the caster', line), line
            assert '[grade C]' not in line.split(' -> ')[1][:12], 'a C is never said as a fact'


def test_eternity_rows_come_only_with_an_eternity_ring_or_stones_all_round():
    assert '#eternity_' not in _decided(_piece('ring.band', 'shank.pave', stones=40))
    assert '#eternity_' in _decided(_piece('ring.eternity.full', 'shank.pave', stones=40))


def test_a_brief_prints_at_most_six_decisions_the_elements_first_and_names_the_rest():
    text = _decided(_piece('ring.band', 'shank.pave', 'head.prong_4', 'motif.animal', 'motif.lettering', stones=40))
    rows = [l for l in text.splitlines() if l.startswith('- ')]
    assert len(rows) == 6 and '#claw_diameter)' in rows[0], rows[:3]
    assert '#pave_bead)' in text and ('#shank_thickness)' not in text.split('Also decided')[0]
                                      or text.index('#pave_bead)') < text.index('#shank_thickness)')), 'elements first'
    rest = [l for l in text.splitlines() if l.startswith('Also decided for this piece')]
    assert rest and '#' in rest[0], 'what was left out is named'


def test_a_brief_that_was_cut_ends_by_saying_what_and_where_to_read_it():
    text = brief.brief(load(ROOT / 'agent/examples/readings/ring_halo.yaml'))
    last = text.strip().splitlines()[-1]
    assert last.startswith('Left out for length: ') and 'read them' in last, last


def test_a_row_about_holding_or_strength_is_never_cut_before_one_about_looks():
    text = _decided(_piece('brooch.pin', 'motif.animal', 'head.prong_4', 'shank.pave', 'motif.lettering', stones=40))
    shown = [l.rsplit('(', 1)[1].split('#')[0] for l in text.splitlines() if l.startswith('- ')]
    cut = [c.split('#')[0] for l in text.splitlines() if l.startswith('Also decided') for c in l.split(': ', 1)[1].split(', ')]
    looks = {'figures', 'masters', 'world'}
    assert cut, 'the piece raises more than the limit'
    assert not (set(shown) & looks and set(cut) - looks), (shown, cut)


def test_a_decided_row_is_shown_for_what_the_reading_names():
    plain = _decided(_piece('ring.band', 'shank.pave', stones=40))
    for row in ('flush_setting_metal', 'cast_apart_and_locate', 'sprues_and_supports'):
        assert row not in plain, row
    diamonds = [{'name': 'shank.pave', 'words': 'diamond pave', 'count': 1, 'technique': 'plain', 'role': 'main', 'stones': 40}]
    assert 'stone_takes_no_heat' not in _decided(brief.brief(parse(reading_of(kind='ring.band', elements=diamonds), 'x')))
    opals = [diamonds[0] | {'words': 'opal drops'}]
    assert '#stone_takes_no_heat_or_bath' in _decided(brief.brief(parse(reading_of(kind='ring.band', elements=opals), 'x')))
    assert '#cast_apart_and_locate' in _decided(_piece('ring.band', 'shank.pave', stones=40, metal='18k yellow and white'))


def test_an_unproven_answer_says_what_to_do_with_it():
    text = _decided(_piece('pendant.drop', 'openwork.pierced_sheet', 'bail.fixed'))
    assert "use this value; the sheet says 'ask the caster'" in text and 'applied.yaml' in text
    assert 'ask the caster - ' not in text.lower() and 'do not choose these again' not in text


def test_a_row_for_another_kind_is_not_shown():
    real = know.decisions
    planted = dict(real()) | {'planted': (real()['claw_diameter'][0], {
        'question': 'PLANTED', 'answer': 'PLANTED', 'grade': 'C', 'page': 'x', 'for': ['pendant.locket']})}
    know.decisions = lambda: planted
    try:
        assert 'PLANTED' in _piece('pendant.locket', 'bail.fixed')
        assert 'PLANTED' not in _piece('ring.signet', 'shank.plain')
    finally:
        know.decisions = real


def test_twenty_pieces_each_have_their_decisions_and_a_lesson():
    readings = [load(p) for p in sorted((ROOT / 'agent/examples/readings').glob('*.yaml'))]
    for kind, element, stones in (('ring.solitaire', 'head.prong_4', 1), ('ring.band', 'shank.pave', 40),
                                  ('ring.signet', 'shank.plain', 0), ('pendant.locket', 'bail.fixed', 0),
                                  ('earring.stud', 'finding.push_back', 1), ('bracelet.bangle.hinged', 'shank.plain', 0),
                                  ('necklace.station', 'chain.cable', 0), ('brooch.pin', 'motif.animal', 0),
                                  ('cufflinks.fixed', 'motif.lettering', 0), ('pendant.drop', 'motif.flower', 3)):
        made = [{'name': element, 'count': 1, 'technique': 'plain', 'role': 'main', 'stones': stones}]
        readings.append(parse(reading_of(kind=kind, elements=made), kind))
    assert len(readings) >= 20
    lacking = {}
    for r in readings:
        text = brief.brief(r)
        rows, lesson = any(l.startswith('- ') for l in _decided(text).splitlines()), '- [lesson] ' in text
        if not (rows and lesson):
            lacking[r.kind] = (rows, lesson)
    assert not lacking, f'(decisions, lesson) missing: {lacking}'


def test_every_brief_says_how_sure_its_sizes_are():
    for path in sorted((ROOT / 'agent/examples/readings').glob('*.yaml')):
        text = brief.brief(load(path))
        assert 'Ask the customer' in text and 'Only ratios are sure' in text, path.name


def test_a_size_outside_the_table_is_a_gap_and_an_exam_takes_no_lesson():
    text = brief.brief(parse(reading_of(size='US 99'), 'x'))
    assert 'ring size table has no row' in text
    assert brief.filled(['b.csv#{us}'], Reading('ring', 'w', 'm', 'US 7.25', ())) == []
    assert brief.filled(['b.csv#{us}'], Reading('ring', 'w', 'm', 'US 7.0', ())) == ['b.csv#7']
    enamel = load(ROOT / 'agent/examples/readings/pendant_enamel.yaml')
    assert '[lesson] (' in brief.brief(enamel) and '[lesson] (' not in brief.brief(enamel, without=('job-17',))


def test_a_piece_is_held_to_its_reading():
    reading = Reading('ring.solitaire', 'w', 'm', 's', (Element('head.prong_4', '', 1, 'plain', 'main', 1),))
    assert differences(reading, 'ring', (('head.prong_4', 1),), 1) == []
    wrong = differences(reading, 'pendant', (('head.prong_4', 2), ('bail.fixed', 1)), 0)
    assert len(wrong) == 4 and any('bail.fixed' in w for w in wrong), wrong


def test_the_clasp_page_runs_and_reaches_the_agent():
    """WN-07, WN-08: the working clasps, backs and bracelet builders are named in the brief, and the examples run."""
    page = (ROOT / 'agent/skills/clasps.md').read_text(encoding='utf-8')
    for block in re.findall(r'```python\n(.*?)```', page, re.S):
        exec(block, {})
    book = brief.brief_map()
    for kind in ('bracelet', 'bracelet.tennis', 'bracelet.link', 'necklace'):
        assert 'agent/skills/clasps.md' in book['kinds'][kind]['skills'], kind
    backs = next(e for e in book['parts'] if 'finding.lever_back' in e['match'])
    assert 'agent/skills/clasps.md' in backs['skills'] and 'engine/joints/earwire.py#lever_back' in backs['tools']


def test_a_brooch_is_its_own_kind_of_order():
    reading = Reading('brooch', 'w', 'm', 's', ())
    assert differences(reading, 'brooch', (), 0) == []
    assert differences(reading, 'ring', (), 0), 'a brooch ordered as a ring'


def test_an_animal_and_every_piece_bring_their_design_pages():
    lion = {'name': 'motif.animal', 'words': 'lion head', 'count': 1, 'technique': 'sculpted', 'role': 'main'}
    text = brief.brief(parse(reading_of(kind='ring.figurative', elements=[lion]), 'r.yaml'))
    assert 'agent/skills/animals.md' in text and 'agent/skills/composition.md' in text
    plain = brief.brief(load(ROOT / 'agent/examples/readings/ring_plain.yaml'))
    assert 'agent/skills/composition.md' in plain and 'agent/skills/animals.md' not in plain


def test_any_living_thing_brings_the_reading_method():
    for name in ('motif.animal', 'motif.human', 'motif.flower', 'motif.wing'):
        element = {'name': name, 'count': 1, 'technique': 'sculpted', 'role': 'main'}
        text = brief.brief(parse(reading_of(kind='pendant', elements=[element]), 'r.yaml'))
        assert 'agent/skills/living_form.md' in text, name
    assert 'animal_depth.yaml' in brief.brief(parse(reading_of(kind='pendant', elements=[
        {'name': 'motif.animal', 'count': 1, 'technique': 'sculpted', 'role': 'main'}]), 'r.yaml'))
    assert 'human eye on an animal' in brief.brief(parse(reading_of(kind='pendant', elements=[
        {'name': 'motif.animal', 'count': 1, 'technique': 'sculpted', 'role': 'main'}]), 'r.yaml'))


def test_each_kind_of_living_thing_brings_its_page():
    for name, page in (('motif.fish', 'living_creatures'), ('motif.sea_life', 'living_creatures'),
                       ('motif.wing', 'living_creatures'), ('motif.leaf', 'living_plants'),
                       ('motif.seed_head', 'living_plants')):
        element = {'name': name, 'count': 1, 'technique': 'sculpted', 'role': 'main'}
        text = brief.brief(parse(reading_of(kind='pendant', elements=[element]), 'r.yaml'))
        assert f'agent/skills/{page}.md' in text, name


def test_old_and_regional_types_bring_their_pages():
    def page(kind, name):
        element = {'name': name, 'count': 1, 'technique': 'plain', 'role': 'main'}
        return brief.brief(parse(reading_of(kind=kind, elements=[element]), 'r.yaml'))
    for name in ('motif.clasped_hands', 'motif.buckle', 'motif.coil', 'style.najdi'):
        assert 'agent/skills/old_types.md' in page('ring', name), name
    assert 'agent/skills/old_types.md' in page('brooch', 'motif.leaf')


def test_a_style_a_figure_and_the_back_bring_their_pages():
    def element(name):
        return {'name': name, 'count': 1, 'technique': 'plain', 'role': 'main'}
    gulf = brief.brief(parse(reading_of(kind='necklace', elements=[element('style.gulf_bridal')]), 'r.yaml'))
    assert 'agent/skills/styles_eastern.md' in gulf and 'murta' in gulf
    assert 'agent/skills/styles_western.md' not in gulf and 'agent/skills/back.md' in gulf
    assert 'Bahrain' in gulf and 'Oman' in gulf, 'the countries with no record must be named in the brief'
    deco = brief.brief(parse(reading_of(kind='pendant', elements=[element('style.art_deco')]), 'r.yaml'))
    assert 'agent/skills/styles_western.md' in deco and 'calibr' in deco
    figure = brief.brief(parse(reading_of(kind='pendant', elements=[element('motif.human')]), 'r.yaml'))
    assert 'agent/skills/human_figure.md' in figure and 'agent/skills/human_figure.md' not in gulf


def test_a_set_a_medal_and_an_amulet_case_bring_their_pages():
    def page(kind, name='motif.leaf'):
        element = {'name': name, 'count': 1, 'technique': 'plain', 'role': 'main'}
        return brief.brief(parse(reading_of(kind=kind, elements=[element]), 'r.yaml'))
    for kind in ('necklace', 'earring.drop'):
        assert 'agent/skills/suites.md' in page(kind)
    assert 'agent/skills/medals.md' in page('pendant.medallion', 'relief.figurative')
    assert 'agent/skills/medals.md' in page('ring.signet', 'head.signet_table')
    amulet = page('necklace', 'style.arabian_amulet')
    assert 'agent/skills/styles_eastern.md' in amulet and 'danglers' in amulet
    assert 'Maghreb' in page('necklace', 'style.maghreb')


def test_no_case_comes_near_the_limit():
    """The early warning, last so that it sees every case above: must lines and pointers only grow, and at LIMIT the
    brief is refused. Run alone it still renders the fullest case there was (four elements on a band)."""
    _piece('ring.band', 'shank.pave', 'head.prong_4', 'motif.animal', 'motif.lettering', stones=40)
    for path in EXAMPLES:
        brief.brief(load(path))
    near = sorted({(n, title) for n, title in FLOORS if n > brief_page.LIMIT - ROOM}, reverse=True)
    assert not near, (f'within {ROOM} of {brief_page.LIMIT} characters with everything that may give way only pointed at: '
                      f'{near[:5]}')
    print(f'   fullest of {len(FLOORS)} briefs: {brief_page.LIMIT - max(FLOORS)[0]} characters free at the floor')


# (piece, (kind, [(element, technique)]), tools its build.py imports and calls). The elements are what a reader would
# write from the photo (the piece's NOTES "counted on the photo"); the tools are read off its build.py.
LEFT_OUT = [
    ('rg230', ('ring', [('shank.plain', 'plain'), ('motif.scroll', 'filigree'), ('head.bezel', 'setting.bezel_tube')]),
     ('bench.wires',)),
    ('rg158', ('ring', [('shank.split', 'plain'), ('relief.figurative', 'sculpted'), ('head.prong_3', 'plain')]),
     ('bench.wires', 'bench.plates')),
    ('neck10010', ('pendant', [('motif.star_rosette', 'openwork.lattice'), ('head.bezel', 'setting.bezel_tube'),
                               ('bail.jump_ring_fixed', 'plain'), ('chain.cable', 'plain')]),
     ('bench.wires', 'bench.straps', 'cad.chains', 'cad.pendant_hang')),
    ('N5', ('necklace', [('head.prong_4', 'plain'), ('chain.cable', 'plain')]), ('cad.heads', 'cad.chains', 'bench.claws')),
    ('glbr0031', ('bracelet', [('head.prong_4', 'plain')]), ('cad.bracelets.seat', 'bench.claws')),
    ('N7', ('bracelet.bangle.hinged', [('twisted_wire.rope', 'twisted_wire.rope'), ('head.prong_6', 'plain')]),
     ('cad.bracelets.bangle_hinge', 'bench.claws')),
    ('panther', ('ring', [('head.figurative', 'sculpted'), ('pave.bead_set', 'pave.bead_set')]),
     ('bench.figure', 'bench.forms', 'bench.wires')),
]

if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
