"""Run: uv run python tools/test_knowledge_maps.py (every place of a kind's decision map names rows that exist, and
`ask` does not answer from the map itself)."""
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from bench import brief, know, vocabulary  # noqa: E402
from bench.reading import Element, Reading  # noqa: E402

MAPS = sorted((ROOT / 'knowledge/coverage').glob('map_*.yaml'))


def test_every_place_names_rows_that_exist_or_an_open_question():
    rows = set(know.decisions())
    opened = {q.get('row') for q in yaml.safe_load((ROOT / 'knowledge/open_questions.yaml').read_text())['questions']}
    assert MAPS
    for path in MAPS:
        for place in yaml.safe_load(path.read_text(encoding='utf-8'))['places']:
            assert place['state'] in ('closed', 'weak', 'open') and place['axes'], (path.name, place)
            if place['state'] == 'open':
                assert set(place['rows']) <= opened and place['rows'], (path.name, place)
            else:
                assert place['rows'] and set(place['rows']) <= rows, (path.name, place['decision'], set(place['rows']) - rows)


def test_every_row_is_named_by_a_map_or_listed_as_unmapped():
    named = {k for m in know.maps().values() for p in m['places'] for k in p['rows']}
    listed = yaml.safe_load((ROOT / 'knowledge/coverage/unmapped.yaml').read_text(encoding='utf-8'))['unmapped']
    unmapped = [k for keys in listed.values() for k in keys]
    rows = set(know.decisions())
    assert not rows - named - set(unmapped), f'in no map and not listed: {sorted(rows - named - set(unmapped))}'
    assert set(unmapped) <= rows - named, f'listed but mapped or gone: {sorted(set(unmapped) - (rows - named))}'


def test_the_list_of_unmapped_rows_is_not_an_answer_either():
    assert not [f for f in know.index()[0] if f.where.startswith('knowledge/coverage/unmapped')]


def test_every_map_says_what_it_belongs_to():
    for name, m in know.maps().items():
        assert m['kind'] == name and m['for'] and m['asked'] and m['places'], name


def test_ask_does_not_answer_from_a_map():
    facts, *_ = know.index()
    assert not [f.where for f in facts if f.where.startswith('knowledge/coverage/map_')]


def facts_of(text):
    """The numbers of a text (which ones) and its negations (how many of each)."""
    return set(re.findall(r'\d+(?:\.\d+)?', text)), Counter(re.findall(r'\b(?:not|never|no)\b', text.lower()))


def lost(full, shown):
    (numbers, negations), (held, said) = facts_of(full), facts_of(shown)
    return sorted(numbers - held) + sorted((negations - said).elements())


def test_a_cut_answer_keeps_every_number_and_negation():
    """A shortened answer that loses a number or a 'not' says something else. 48 words is the shortest a page cuts to."""
    bad = {}
    for key, (_, row) in know.decisions().items():
        full = ' '.join(str(row['answer']).split())
        shown = know._row(key, row, 48).split('\n', 1)[1].replace(f'(whole: rows {key})', '')
        if missing := lost(full, shown):
            bad[key] = missing
        if short := row.get('short'):
            assert len(str(short).split()) <= 48, (key, len(str(short).split()))
            assert not facts_of(str(short))[0] - facts_of(full)[0], (key, 'a number the answer does not have')
    assert not bad, f'cut answers that lose a number or a negation: {bad}'


def test_the_search_shows_every_number_and_negation_of_an_answer():
    shown = {f.title: f.show() for f in know.index()[0] if f.where.startswith(know.DECISIONS)}
    bad = [key for key, (_, row) in know.decisions().items()
           if lost(' '.join(str(row['answer']).split()), shown[row['question']])]
    assert not bad, bad


def _page(kind):
    return brief.maps_of(Reading(kind, 'worn', '18k yellow', 'not given', ()))


def test_every_row_is_on_a_page_that_some_piece_gets():
    """A row in no map is found only by the right words. `casting` is the page of a casting question."""
    reachable = set(vocabulary.kinds()) | set(vocabulary.parts()) | set(vocabulary.TECHNIQUES) | {'casting'}
    shown = {k for m in know.maps().values()
             if any(brief.covers(item, name) for item in m['for'] for name in reachable)
             for p in m['places'] for k in p['rows']}
    assert not set(know.decisions()) - shown, sorted(set(know.decisions()) - shown)


def test_a_rule_for_all_kinds_is_on_every_kinds_page():
    everywhere = {name for name, m in know.maps().items() if m.get('all_kinds')}
    assert everywhere
    missed = {kind: sorted(everywhere - set(_page(kind))) for kind in vocabulary.kinds() if everywhere - set(_page(kind))}
    assert not missed, missed


STYLES = (('bracelet.bangle', ('style.ottoman',)), ('necklace', ('style.gulf_bridal',)),
          ('pendant', ('bail', 'style.arabian_amulet', 'motif.lettering')))      # the longest pages a piece gets


def _reading(kind, names=()):
    return Reading(kind, 'worn', '18k yellow', 'not given', tuple(Element(n, '', 1, 'plain', 'main', 0) for n in names))


def _pages():
    """(maps, what the piece is) of every page measured, as the designer gets it."""
    readings = [_reading(kind) for kind in vocabulary.kinds()] + [_reading(kind, names) for kind, names in STYLES]
    return {(tuple(brief.maps_of(r)), brief._piece(r)) for r in readings} | {(('casting_finishing',), frozenset())}


def test_every_page_stays_within_its_length_and_cuts_no_answer_below_48_words():
    caps, real = [], know._row

    def spy(key, row, cap, *rest):
        caps.append(cap)
        return real(key, row, cap, *rest)

    know._row = spy
    try:
        long = {names: size for names, on in _pages()              # each page as a builder is handed it
                if (size := max(len(p.split()) for p in know.reading_pages(list(names), on=on))) > know.PAGE_WORDS}
    finally:
        know._row = real
    assert not long, long
    assert min((c for c in caps if c is not None), default=48) >= 48 and know.SHORTEST >= 48, sorted({c for c in caps if c})


REGIONS = ('style.ottoman', 'style.gulf_bridal', 'style.arabian_amulet')     # Turkish, Gulf, Islamic
# A stud is not held here: its page is 5,019 words with no style at all (stays, child, earring), so a region does not fit.
REGION_KINDS = ('ring', 'ring.signet', 'bracelet.bangle', 'earring.drop', 'earring.hoop', 'pendant', 'necklace')


def test_a_turkish_gulf_or_islamic_piece_of_each_kind_has_its_page_within_its_length():
    """A full page has no room for a new row of the style, so it gets filed where only another kind reads it."""
    long = {(kind, style): size for kind in REGION_KINDS for style in REGIONS for r in [_reading(kind, [style])]
            if (size := max(len(p.split()) for p in brief.reading_pages(r))) > know.PAGE_WORDS}
    assert not long, long


def test_every_order_is_handed_whole_pages_and_a_style_its_own():
    """No page over the length and none shortened; an order with a style gets the piece's page and the style's, both
    named in the brief."""
    readings = [_reading(kind) for kind in vocabulary.kinds()] + [_reading(kind, names) for kind, names in STYLES]
    readings += [_reading(kind, [style]) for kind in REGION_KINDS for style in REGIONS]
    for r in readings:
        names, pages = brief.maps_of(r), brief.reading_pages(r)
        assert all(len(p.split()) <= know.PAGE_WORDS and 'long answers cut' not in p for p in pages), (r.kind, names)
        style = know.style_maps(names)
        if style:
            titles = [p.split('already decided for ', 1)[1].split('\n', 1)[0] for p in pages]
            own = [t for t in titles if any(n.replace('_', ' ') in t for n in style)]
            assert own and len(pages) > len(own), (r.kind, names, titles)
            assert all(n in brief.brief(r) for n in style) and 'read every page' in brief.brief(r), (r.kind, names)


def test_a_place_left_off_a_kinds_page_still_has_its_rows_named_there():
    lost = {}
    for kind in vocabulary.kinds():
        for style in REGIONS:
            r = _reading(kind, [style])
            page = brief.reading_page(r)
            rows = {k for n in brief.maps_of(r) for p in know.maps()[n]['places'] if p['state'] != 'open' for k in p['rows']}
            if gone := [k for k in sorted(rows) if not re.search(rf'\b{k}\b', page)]:
                lost[kind, style] = gone
    assert not lost, lost


def test_a_place_is_for_kinds_and_parts_that_exist():
    known = [*vocabulary.kinds(), *vocabulary.parts(), *vocabulary.TECHNIQUES, 'child']
    bad = {(n, p['decision'], item) for n, m in know.maps().items() for p in m['places'] for item in p.get('only', [])
           if not any(brief.covers(item, name) for name in known)}
    assert not bad, bad


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
