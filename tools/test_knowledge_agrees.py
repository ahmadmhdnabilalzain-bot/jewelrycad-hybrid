"""Run: uv run python tools/test_knowledge_agrees.py (the knowledge pages say what the code builds)."""
import csv
import importlib
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
import seats  # noqa: E402
from bench import know  # noqa: E402
from cad import shanks  # noqa: E402

TOOLS = yaml.safe_load((ROOT / 'knowledge/expert/cad_workflow/tools.yaml').read_text())


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding='utf-8')


def test_one_pave_gap():
    """TD-12: the gap a new field is laid with is the one the engine builds."""
    gap = seats.RULES['pave_gap']
    surface = TOOLS['ops']['gem_on_surface']['params']['gap']['value']
    assert surface == gap, (surface, gap)
    for rel in ('knowledge/expert/cad_workflow/README.md', 'knowledge/expert/cad_workflow/tools.yaml'):
        assert 'new layouts **0.10**' not in read(rel) and 'new layouts use 0.10' not in read(rel), rel
        assert '= 0.10 for new layouts' not in read(rel), rel


def test_claw_text_says_the_table():
    """TD-13: no page gives a claw of 0.15 x stone, or 0.2 x stone past the sizes the table has it."""
    assert seats.prong_diameter(10.0) == 1.3
    assert 'about 0.15 × stone' not in read('knowledge/expert/bench_setting/README.md')
    assert '3–6 mm: **0.2 × D**' not in read('knowledge/expert/gems_settings/README.md')


def test_a_shank_the_engine_builds_is_not_missing():
    """TD-14"""
    blocks = yaml.safe_load(read('knowledge/coverage/building_blocks.yaml'))['blocks']
    for name, style in (('shank.split', 'split'), ('shank.split', 'bypass'), ('shank.twisted', 'twist')):
        assert style in shanks.STYLES
        assert blocks[name]['status'] == 'built' and 'engine/cad/shanks.py' in blocks[name]['engine'], name


def test_every_named_module_exists():
    """TD-15"""
    gone = []
    for name, op in TOOLS['ops'].items():
        for module in str(op.get('module', '')).replace(',', ' ').split():
            if module.endswith('.py') and not (ROOT / module).is_file():
                gone.append((name, module))
    assert not gone, gone


def test_the_exceptions_an_examiner_found_stay_stated():
    """analysis/audit_2026-12-23/knowledge_exam.md: six lines that led to a wrong piece."""
    checklist = read('agent/CHECKLIST.md')
    assert 'foiled or closed-back setting' in checklist and 'graduated or living row' in checklist
    soft = yaml.safe_load(read('knowledge/expert/bench_setting/engine_defaults.yaml'))['soft_gems']['rule']
    assert 'use 6 prongs' not in soft and 'V prongs' in soft
    joints = read('knowledge/expert/bench_setting/rules_casting_design.csv')
    assert 'overlap >= 0.06' not in joints and '>= 0.15' in joints
    assert 'not one style' in read('knowledge/expert/design_vocabulary/techniques.yaml')
    assert '**top third**' in read('agent/skills/pendants.md')


def test_one_number_for_each_use():
    """The examiner's contradictions: the page that lost says which use it is, or says it is not the number to build."""
    assert 'flat rows and layouts' in read('knowledge/expert/cad_workflow/tools.yaml') and seats.RULES['pave_gap'] == 0.05
    cap = yaml.safe_load(read('knowledge/expert/gold_production/engine_defaults.yaml'))
    assert '3000000' in read('knowledge/expert/cad_workflow/production.yaml') and '5000000' in str(cap)
    assert 'NOT the number to build' in read('knowledge/expert/bench_setting/rules_bezel_channel_flush.csv')
    assert 'not the number to build' in read('knowledge/expert/metals_casting/casting_rules.csv')


# a number the agent's pages may state only one way. The test sees the quantities listed here, no others: add a row when
# two pages are caught disagreeing. Seat light holes (0.35) are another quantity and are worded otherwise.
ONE_VALUE = {
    'smallest plate opening, mm': (r'openings?(?: at least| under)? (0\.\d+)', '0.4'),
    'gold shrinkage, %': (r'(\d(?:\.\d+)?) ?% (?:for )?gold', '1'),
    'rubber-mould shrinkage, %': (r'rubber-mould[^.\n]{0,40}?(\d+ to \d+) ?%', '6 to 12'),
}


def test_a_quantity_has_one_value_on_every_page():
    pages = [*(ROOT / 'agent/skills').glob('*.md'), ROOT / 'agent/CHECKLIST.md', ROOT / 'agent/METHOD.md']
    for quantity, (pattern, value) in ONE_VALUE.items():
        said = [(p.name, v) for p in pages for v in re.findall(pattern, p.read_text(encoding='utf-8'), re.IGNORECASE)]
        assert said and {v for _, v in said} == {value}, (quantity, said)


def test_no_page_adds_a_polish_allowance_or_forgets_the_climber():
    """Examiner round 3: designer gauges are final, and an ear climber's post is at its lower end."""
    for p in (ROOT / 'agent/skills').glob('*.md'):
        assert 'comes off the model: add it' not in p.read_text(encoding='utf-8'), p.name
    for rel in ('agent/skills/findings.md', 'knowledge/expert/design_vocabulary/design_craft.yaml'):
        assert 'climber' in read(rel), rel


def test_a_decision_agrees_with_what_is_enforced_and_names_real_rows():
    said = {key: row for key, (_, row) in know.decisions().items()}     # refuses a key in two files
    ids = set()
    for path in (ROOT / 'knowledge/expert').rglob('*.csv'):
        with path.open(encoding='utf-8', newline='') as f:
            ids |= {row[0] for row in csv.reader(f) if row}
    closed = [i for d in said.values() for i in d['supersedes']]
    assert len(closed) == len(set(closed)), 'a row is replaced by two answers'
    assert not set(closed) - ids, sorted(set(closed) - ids)
    assert len({d['question'] for d in said.values()}) == len(said), 'a question has two answers'
    for key, d in said.items():
        need = {'question', 'when', 'page', 'answer', 'grade', 'basis', 'agrees', 'supersedes', 'for'}
        assert need <= set(d) <= need | {'choices', 'short'}, (key, need ^ set(d))
        assert d['grade'] in ('A', 'B', 'C'), key
        assert (ROOT / d['page'].partition('#')[0]).is_file(), (key, d['page'])
        # a figure measured in the code wins over any article: an A or B row is held to the code, or says none has it
        assert d['grade'] == 'C' or d['agrees'] or 'no code holds it' in d['basis'], key
        if d['grade'] == 'C' and re.search(r'\d\.\d', d['answer']):   # never a bare measure: a range, and whom to ask
            assert re.search(r'\d ?(?:-|to) ?\d', d['answer']) and re.search(r'ask the caster|measure', d['answer']), key
        for a in d['agrees']:
            where, _, path = a['at'].partition('#' if '#' in a['at'] else ':')
            node = yaml.safe_load((ROOT / where).read_text(encoding='utf-8')) if '#' in a['at'] else \
                importlib.import_module(where)
            for step in path.split('.'):
                if isinstance(node, list):
                    node = node[int(step)]
                elif isinstance(node, dict):
                    node = node[step] if step in node else node[int(step)]
                else:
                    node = getattr(node, step)
            assert node == a['value'], f'{key}: {a["at"]} is {node}, the answer says {a["value"]}'


def test_every_decision_says_which_pieces_it_is_for():
    """The brief prints a row where one of its `for` items begins the kind, an element or a technique of the reading."""
    sys.path.insert(0, str(ROOT / 'engine'))
    know = importlib.import_module('bench.know')
    vocabulary = importlib.import_module('bench.vocabulary')
    names = {*vocabulary.kinds(), *vocabulary.families(), *vocabulary.parts()}
    words = {'every', 'stones', 'child', 'karat.21', 'karat.22'}
    for key, (path, row) in know.decisions().items():
        assert row.get('for'), (path, key, 'no `for`')
        for item in row['for']:
            assert item in words or any(n == item or n.startswith((item + '.', item + '_')) for n in names), (path, key, item)


def test_no_page_still_gives_a_ten_karat_floor():
    """The pool's answer (16 CFR 23.3 today): state the karat, there is no 10k floor. The older line and row go."""
    assert '10k minimum' not in read('knowledge/expert/metals_casting/README.md')
    assert 'reg.us.gold.min_karat' in know.superseded(), 'the row of the old floor is still answered with'


def test_a_retired_id_hides_only_its_own_row():
    retired = yaml.safe_load((ROOT / 'knowledge/retired.yaml').read_text(encoding='utf-8'))
    where: dict[str, list[str]] = {}
    for path in (ROOT / 'knowledge').rglob('*.csv'):
        with path.open(encoding='utf-8', errors='replace', newline='') as f:
            for row in csv.reader(f):
                if row:
                    where.setdefault(row[0], []).append(path.relative_to(ROOT).as_posix())
    for file, ids in retired.items():
        for i in ids:
            assert where.get(i) and set(where[i]) == {file}, (i, file, where.get(i))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
