"""One quantity, one number. Rows of knowledge/decisions that speak of the same thing must not give different figures,
and a figure that holds only under a condition must say it. Each test sweeps every row, so a new row is caught too.
The pairs found and why each was settled: handover/night/pool-contradictions.md. No test framework."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ROWS = {k: r for p in sorted((ROOT / 'knowledge' / 'decisions').glob('*.yaml'))
        for k, r in yaml.safe_load(p.read_text(encoding='utf-8'))['decisions'].items()}
# Brown and Sharpe, mm
GAUGE = {8: 3.26, 10: 2.59, 12: 2.05, 14: 1.63, 16: 1.29, 18: 1.02, 20: 0.81, 22: 0.64, 24: 0.51, 26: 0.40, 28: 0.32}


def texts():
    """(row, field, text): the short line is what the agent is shown, so it is held to the same figures."""
    for key, row in ROWS.items():
        for field in ('answer', 'short'):
            if row.get(field):
                yield key, field, row[field]


def sentences():
    for key, field, text in texts():
        for s in re.split(r'(?<=[.;])\s+', text):
            yield key, field, s


def none_of(found: list):
    assert not found, '\n'.join(map(str, found))


def test_a_wire_gauge_agrees_with_its_mm():
    bad = []
    for key, field, text in texts():
        pairs = [(m[1], m[2]) for m in re.finditer(r'(\d+(?:\.\d+)?) ?(?:mm )?\((\d+) gauge\)', text)]
        pairs += [(m[2], m[1]) for m in re.finditer(r'\b(\d+) gauge \((\d+(?:\.\d+)?)', text)]
        for mm, gauge in pairs:
            if int(gauge) in GAUGE and abs(float(mm) - GAUGE[int(gauge)]) > 0.08 and 'the source' not in text:
                bad.append((key, field, f'{gauge} gauge is {GAUGE[int(gauge)]} mm, row says {mm}'))
    none_of(bad)


def test_a_wide_band_goes_up_in_size_from_6_mm():
    none_of([(k, f, m[0]) for k, f, t in texts()
             for m in re.finditer(r'quarter(?: a)? size (?:from|over) (\d+)[^,;.]*', t) if m[1] != '6'])


def test_a_drain_hole_is_2_mm_or_more():
    """final_check.DRAIN_HOLE_MM."""
    none_of([(k, f, m[0]) for k, f, t in texts()
             for m in re.finditer(r'(?:drain holes?(?: of)?|two holes(?: of)?) (\d(?:\.\d+)?)', t) if float(m[1]) < 2.0])


def test_a_gypsum_breakdown_says_what_is_hot():
    """815 C is the mould with carbon left in it, about 1200 C is the binder under the metal: never a bare figure."""
    none_of([(k, f, s) for k, f, s in sentences()
             if re.search(r'gypsum', s, re.I) and 'break' in s and re.search(r'\d{3}', s)
             and not re.search(r'carbon|under (hot )?metal|metal poured', s, re.I)])


def test_wax_to_flask_wall_names_platinum():
    none_of([(k, f, t) for k, f, t in texts()
             if re.search(r'wax to (flask )?wall', t) and re.search(r'\b6 mm', t) and not re.search(r'platinum 7', t)])


def test_a_stone_cast_in_place_states_the_burnout_limit():
    none_of([(k, f, t) for k, f, t in texts() if 'stone-casting investment' in t and '630' not in t])


def test_a_child_chain_names_the_age_it_starts():
    none_of([(k, f, t) for k, f, t in texts()
             if re.search(r'child|baby', k + ' ' + t, re.I) and re.search(r'chains? \d{3} to \d{3}', t)
             and 'three' not in t])


def test_a_pearl_peg_has_one_glue_play():
    none_of([(k, f, t) for k, f, t in texts()
             if 'pearl' in t.lower() and re.search(r'clearance 0\.05', t) and '0.03' not in t])


def test_metal_kept_under_cut_lettering_is_one_figure():
    """0.9 mm; a deep seal face is the named exception."""
    none_of([(k, f, s) for k, f, s in sentences()
             for m in re.finditer(r'[Kk]eep (\d(?:\.\d+)?)(?: mm)? under', s)
             if m[1] != '0.9' and not re.search(r'seal', s)])


def test_a_claw_over_the_girdle_is_one_range():
    """A third of the claw, as seats.RULES['prong_girdle_overlap'] draws it; never over half, the designer files."""
    none_of([(k, f, t) for k, f, t in texts()
             if re.search(r'claw[^.]*(overlap|reach)[^.]*(0\.5 x|half)', t) and 'third' not in t])


def test_a_skill_file_gives_the_rows_size_up_for_a_wide_band():
    """`wide_band_size`: a quarter from 6 mm, a half from 8."""
    first = {'quarter': '6', 'half': '8'}
    none_of([(p.name, m[0]) for p in sorted((ROOT / 'agent' / 'skills').glob('*.md'))
             for m in re.finditer(r'(quarter|half)(?: a)? size (?:up )?from (\d+)[^,;.)]*', p.read_text(encoding='utf-8'))
             if m[2] != first[m[1]]])


def test_an_earring_worn_all_day_has_one_limit():
    """4 g one earring, as craft.earring_weight and agent/skills/wearing.md; another figure only as one we do not use."""
    earring = [t for k, f, t in texts() if re.search(r'\bear(ring)?s?[_ ]|\bper ear\b', f"{k} {ROWS[k]['question']} {t}", re.I)]
    earring.append((ROOT / 'agent' / 'skills' / 'wearing.md').read_text(encoding='utf-8'))
    none_of([clause for t in earring if 'we do not use' not in t
             for clause in re.split(r'[,;:]|\. ', t.replace('**', ''))
             if re.search(r'all[- ]day|every ?day|daily', clause)
             for m in re.finditer(r'(\d+(?:\.\d+)?)(?:\s*(?:to|-)\s*(\d+(?:\.\d+)?))? ?g\b', clause)
             if float(m[2] or m[1]) > 4])


if __name__ == '__main__':
    failed = []
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            try:
                fn()
                print('ok', name)
            except AssertionError as e:
                failed.append(name)
                print('FAIL', name, str(e)[:700], sep='\n')
    raise SystemExit(1 if failed else 0)
