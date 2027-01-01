"""Run: uv run python tools/test_workshop_steps.py (the working guide's steps: every field, ids in order, every figure
with a source, no number that disagrees with the pool or stands in the text without a figure)."""
import csv
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from bench import grade, know  # noqa: E402

GUIDE = yaml.safe_load((ROOT / 'knowledge/expert/workshop_process/steps.yaml').read_text(encoding='utf-8'))
SOURCES, STEPS = GUIDE['sources'], GUIDE['steps']
FIELDS = ['id', 'title', 'applies', 'before_you_start', 'do', 'variants', 'stop_if', 'tools', 'materials', 'chemicals',
          'figures', 'time', 'checks', 'good', 'wrong', 'safety',
          'safety_sources', 'safety_settled', 'safety_say', 'safety_lines', 'maker_sheet', 'pool', 'open', 'sources_for_do', 'picture', 'shop_practice']
ORDER = ['check_file', 'place_on_plate', 'print', 'take_off_plate', 'remove_support_wax', 'inspect_repair_wax',
         'rubber_mould_and_wax', 'sprues_and_tree', 'weigh_wax_and_gold', 'base_and_flask', 'invest', 'burnout',
         'melt_and_cast', 'cool_and_quench', 'break_out', 'pickle', 'cut_gates', 'inspect_casting', 'fit_dry',
         'prepolish_hidden', 'solder_and_laser', 'rivets_pins_hinges', 'harden_18k', 'file_emery_tumble', 'set_stones',
         'polish', 'clean_ultrasonic_steam', 'blacken_enamel_plate', 'hallmark_and_weigh', 'last_checks']


def numbers(text) -> set[str]:
    return set(re.findall(r'\d+(?:\.\d+)?', re.sub(r'\b(?:14|18|21|22)k\b|\b3DM?\b', '', str(text))))


def pool_rows() -> dict[str, str]:
    rows = {k: str(r['answer']) for k, (_, r) in know.decisions().items()}
    for path in (ROOT / 'knowledge/expert').rglob('*.csv'):
        with path.open(encoding='utf-8', newline='') as f:
            for row in csv.reader(f):
                if row:
                    rows.setdefault(row[0], ' '.join(row[1:]))
    return rows


def test_steps_are_all_there_in_order_with_every_field():
    assert [s['id'] for s in STEPS] == [f's{n:02d}_{name}' for n, name in enumerate(ORDER, 1)]
    for s in STEPS:
        assert list(s) == FIELDS, (s['id'], list(s))
        assert s['title'] and s['do'] and s['good'] and s['wrong'], s['id']
        assert list(s['applies']) == ['route', 'karat', 'colour', 'setting', 'finish'], s['id']
        assert s['applies']['route'] and set(s['applies']['route']) <= {'printed_wax', 'rubber_mould'}, s['id']
        assert set(s['safety']) == {'gloves', 'eyes', 'fumes', 'fire', 'waste'}, s['id']
        assert all(w['problem'] and w['cure'] for w in s['wrong']), s['id']
        assert all(m['sheet'] and m['read'] for m in s['maker_sheet']), s['id']


def test_every_source_has_a_link_and_the_grade_its_site_gives():
    for key, s in SOURCES.items():
        assert set(s) == {'name', 'url', 'grade', 'read'} and s['url'].startswith('https://'), key
        most = 'C' if s['read'] == 'search excerpt' else grade.of_url(s['url'])
        assert s['grade'] == most, (key, s['grade'], most)


def test_every_figure_and_chemical_has_a_source():
    for s in STEPS:
        for f in s['figures']:
            assert {'for', 'value', 'unit', 'src'} <= set(f) <= {'for', 'value', 'unit', 'src', 'pool', 'when', 'settled'}, (s['id'], f)
            assert f['for'] and numbers(f['value']) and f['unit'] and f['src'], (s['id'], f)
        for c in s['chemicals']:
            need = {'name', 'strength', 'temperature', 'time', 'use', 'src'}
            assert need <= set(c) <= need | {'pool', 'settled'} and all(c[k] for k in need), (s['id'], c)
        for entry in (*s['figures'], *s['chemicals']):
            assert set(entry['src']) <= set(SOURCES), (s['id'], entry['src'])


def test_pool_rows_exist_and_agree():
    rows = pool_rows()
    for s in STEPS:
        assert set(s['pool']) <= set(rows), (s['id'], set(s['pool']) - set(rows))
        for entry in (*s['figures'], *s['chemicals']):
            if row := entry.get('pool'):
                assert row in rows, (s['id'], row)
                if 'value' in entry:
                    assert numbers(entry['value']) <= numbers(rows[row]), (s['id'], row, entry['value'])


def test_open_questions_named_by_a_step_are_open():
    asked = yaml.safe_load((ROOT / 'knowledge/open_questions.yaml').read_text(encoding='utf-8'))['questions']
    opened = {q.get('row') for q in asked if q['status'] == 'open'}
    for s in STEPS:
        assert set(s['open']) <= opened, (s['id'], set(s['open']) - opened)


def test_no_number_in_the_text_is_without_a_figure():
    for s in STEPS:
        held = set().union(*(numbers(f['value'] + ' ' + f['unit']) for f in [*s['figures'], *s['checks'], *s['time']] if 'value' in f), set())
        said = [*s['do'], *s['before_you_start'], *s['stop_if'], s['picture'], *(a for v in s['variants'] for a in v['do']),
                *(c['check'].split(', stone')[0] for c in s['checks'] if 'value' not in c), *s['tools'], *s['materials'], *s['good'], *s['safety'].values(),
                *(w['problem'] + ' ' + w['cure'] for w in s['wrong']),
                *(c[k] for c in s['chemicals'] for k in ('strength', 'temperature', 'time'))]
        loose = set().union(*(numbers(t) for t in said)) - held
        assert not loose, (s['id'], sorted(loose))


def test_a_new_worker_can_follow_each_step():
    for s in STEPS:
        assert s['before_you_start'] and s['stop_if'] and s['picture'], s['id']
        assert 6 <= len(s['do']) <= 15, (s['id'], len(s['do']))
        assert all(v['name'] and 6 <= len(v['do']) <= 15 for v in s['variants']), s['id']
        assert set(s['sources_for_do']) <= set(SOURCES), s['id']
    by = {s['id'][4:]: [v['name'] for v in s['variants']] for s in STEPS}
    assert by['set_stones'] == ['claw', 'bezel', 'pave or bead', 'channel', 'flush']
    assert len(by['polish']) == 3


def test_a_weak_line_is_marked_and_a_check_points_at_its_row():
    rows = pool_rows()
    for s in STEPS:
        for e in [*s['figures'], *s['chemicals'], *s['time']]:
            weak = all(SOURCES[k]['grade'] == 'C' for k in e['src'])
            assert e.get('settled', True) is (not weak), (s['id'], e)
        for c in s['checks']:
            assert c['row'] in rows, (s['id'], c)
            if 'value' in c:
                assert c['unit'] and numbers(c['value']) <= numbers(rows[c['row']]), (s['id'], c)


def publisher(key):
    parts = SOURCES[key]['url'].split('/')[2].split('.')
    return '.'.join(parts[-3:] if parts[-2] == 'gov' else parts[-2:])


def test_a_hazard_has_two_publishers_or_says_it_is_not_settled():
    for s in STEPS:
        assert set(s['safety_sources']) <= set(SOURCES), s['id']
        for line in s['safety_lines']:
            assert set(line['src']) <= set(s['safety_sources']), (s['id'], line)
            assert line['settled'] is (len({publisher(k) for k in line['src']}) >= 2), (s['id'], line)
        if s['safety_lines']:
            want = all(line['settled'] for line in s['safety_lines'])
        else:
            want = len({publisher(k) for k in s['safety_sources']}) >= 2 or not any(s['safety'].values())
        assert s['safety_settled'] is want, s['id']
        assert bool(s['safety_say']) is not want, s['id']


def test_the_dangerous_steps_are_checked_line_by_line():
    for s in STEPS:
        if s['id'][4:] in ('invest', 'burnout', 'melt_and_cast', 'cool_and_quench', 'break_out', 'pickle', 'solder_and_laser', 'polish'):
            assert s['safety_lines'], s['id']


def test_wording_with_no_training_text_says_shop_practice():
    for s in STEPS:
        assert s['shop_practice'] is (not s['sources_for_do']), s['id']


def test_a_cyanide_or_hydrofluoric_line_says_who_may():
    for s in STEPS:
        for line in s['do']:
            if re.search(r'cyanide|hydrofluoric', line, re.I):
                assert re.search(r'trained person|never|not used', line, re.I), (s['id'], line)
        assert not [c for c in s['chemicals'] if re.search(r'cyanide|hydrofluoric', c['name'], re.I)], s['id']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
