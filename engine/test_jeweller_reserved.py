"""An exam run of the in-house jeweller learns nothing of the designer files reserved for the blind test.
Run from engine/:  ../.venv/bin/python test_jeweller_reserved.py"""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from bench import know
from jeweller import workshop

NAMES = workshop._reserved_names()


def _shop(folder, hide):
    shop = workshop.Workshop(Path(folder) / 'bench', hide=hide, sandbox=False)
    return lambda tool, **given: shop.use(tool, given)[0]['text']


def test_an_exam_is_told_no_reserved_name_and_reads_no_analysis_page():
    with tempfile.TemporaryDirectory() as d:
        use = _shop(d, ('rg230',))
        for path in ('analysis/CONVENTIONS.md', 'engine/cad/dome.py', 'engine/cad/pendant_intent.py',
                     'knowledge/expert/sizing_findings/vs_designer_files.csv'):
            said = use('read', path=path, lines=2000)
            assert not NAMES.search(said), (path, NAMES.search(said)[0])
        for question in ('openwork shank solid sizing segment', 'oval bangle inner size hinge', 'pendant leaf rim wire'):
            said = use('ask', question=question)
            assert not NAMES.search(said), (question, NAMES.search(said)[0])
            assert not re.search(r'^\W*analysis/(?!CONVENTIONS)', said, re.M), said
        for path in ('analysis/A1_designer_large/notes.md', 'analysis/standard/files.csv', 'analysis/reserved_names.txt',
                     'knowledge/design_grammar/rings.json', 'agent/pieces/met238030/NOTES.md', 'analysis/reserved_sizes.txt'):
            try:
                use('read', path=path)
            except workshop.ToolError:
                continue
            raise AssertionError(f'an exam read {path}')


def test_the_brief_of_an_exam_names_none():
    from test_jeweller import READING
    with tempfile.TemporaryDirectory() as d:
        shop = workshop.Workshop(Path(d) / 'bench', hide=('rg230',), sandbox=False)
        shop.use('write', {'path': 'reading.yaml', 'text': READING})
        said = shop.use('brief', {})[0]['text']
        assert len(said) > 500 and not NAMES.search(said), NAMES.search(said) and NAMES.search(said)[0]


BY_KIND = ('heavy ring with a carved head, weight in grams', 'pendant of about 33 mm with a rosette, height and width',
           'oval bangle inner size and band width', 'open cuff gap size', 'leaf pendant length width rim wire',
           'filigree ring shank width and thickness sizing segment', 'pave stations flat links plate bead stone')


def test_an_exam_asking_by_kind_is_told_no_reserved_row():
    rows = [NAMES, *(p for p, _ in workshop._sizes())]
    with tempfile.TemporaryDirectory() as d:
        use = _shop(d, ('rg230',))
        said = [use('ask', question=q) for q in BY_KIND]
        said.append(use('read', path='analysis/CONVENTIONS.md', lines=2000))
        for text in said:
            assert not any(p.search(text) for p in rows), 'a reserved number came through'   # no size is printed
        for rule in ('Gauge hierarchy within a piece', 'Pavé plate', 'Tube/collet setting', 'Bangle', 'sacrificial strut'):
            assert rule in said[-1], f'an exam lost the rule: {rule}'        # as strong as the real agent, in ranges


def test_a_rule_from_several_pieces_is_rounded_and_a_colour_is_no_size():
    with tempfile.TemporaryDirectory() as d:
        use = _shop(d, ('rg230',))
        assert '3–4 wide × 1.2–1.6 thick, 7–9 mm of arc' in use('read', path='analysis/CONVENTIONS.md', lines=2000)
        assert '19–24.4' in use('read', path='knowledge/expert/metals_casting/README.md', lines=2000)


def test_the_data_an_exam_script_loads_keeps_its_shape():
    """A range written where a number stood would turn it into a word for the code that reads it."""
    import csv
    import io
    import yaml

    def shape(v):
        if isinstance(v, dict):
            return {shape(k) if not isinstance(k, str) else '': shape(x) for k, x in v.items()} | {'n': len(v)}
        return [shape(x) for x in v] if isinstance(v, list) else type(v) in (int, float)

    for rel, text in _tracked():
        if rel.endswith(('.yaml', '.csv')):
            told = workshop._unnamed_source(know.ROOT / rel, text)
            if rel.endswith('.yaml'):
                assert shape(yaml.safe_load(told)) == shape(yaml.safe_load(text)), rel
            else:
                assert [len(r) for r in csv.reader(io.StringIO(told))] == [len(r) for r in csv.reader(io.StringIO(text))], rel


def test_a_customer_job_reads_the_workshop_as_before():
    with tempfile.TemporaryDirectory() as d:
        use = _shop(d, ())
        assert NAMES.search(use('read', path='engine/cad/dome.py', lines=2000))
        assert use('read', path='analysis/A1_designer_large/notes.md')


def test_a_number_is_no_name():
    assert not NAMES.search('energy_min 0.011, ratio 0.91, see ee = edges') and NAMES.search('EE1 and 011 and 011.stl')


def _tracked():
    listed = subprocess.check_output(['git', 'ls-files', '-z', *workshop.READABLE], cwd=know.ROOT, text=True)
    for rel in filter(None, listed.split('\0')):
        try:
            yield rel, (know.ROOT / rel).read_text(encoding='utf-8')
        except UnicodeDecodeError:
            assert not NAMES.search(rel) or rel.startswith('analysis/'), rel      # a picture of one, outside analysis/


def test_every_file_that_names_one_is_refused_or_told_without_the_name():
    with tempfile.TemporaryDirectory() as d:
        use = _shop(d, ('rg230',))
        for rel, text in _tracked():
            if not (NAMES.search(text) or NAMES.search(rel)):
                continue
            try:
                said = use('read', path=rel, lines=100_000)
            except workshop.ToolError:
                continue
            assert not NAMES.search(said), rel                        # the message prints no size


def test_a_script_of_an_exam_reads_no_name_and_no_data():
    if not shutil.which('bwrap'):
        print('skipped: no bwrap here, scripts do not run outside a sandbox')
        return
    bait = know.ROOT / 'data' / 'bait_training_originals.zip'              # as an unpacked release would lie
    bait.parent.mkdir(exist_ok=True)
    bait.write_bytes(b'PK designer files')
    try:
        with tempfile.TemporaryDirectory() as d:
            shop = workshop.Workshop(Path(d) / 'bench', hide=('rg230',))
            shop.use('write', {'path': 'try.py', 'text': f"""
import ast, json, os, re
from pathlib import Path
from cad import dome, intent
root = Path({str(know.ROOT)!r})
names = re.compile({NAMES.pattern!r}, re.IGNORECASE)
held, broken = [], []
for top in {(*workshop.READABLE, 'tools')!r}:
    for folder, dirs, files in os.walk(root / top):
        dirs[:] = [x for x in dirs if x not in ('.venv', 'node_modules')]
        for f in files:
            p = Path(folder) / f
            try:
                text = p.read_bytes().decode('utf-8')
            except (UnicodeDecodeError, OSError):
                continue
            if names.search(text):
                held.append(str(p.relative_to(root)))
            if f.endswith('.py'):
                try:
                    ast.parse(text)
                except SyntaxError:
                    broken.append(str(p.relative_to(root)))
print('held', held)
print('broken', broken)
print('lists', (root / 'analysis/reserved_sizes.txt').exists(), (root / 'analysis/reserved_names.txt').exists())
print('data', os.path.exists({str(bait)!r}) and os.path.getsize({str(bait)!r}))
print('rings', sorted(json.loads((root / 'knowledge/design_grammar/rings.json').read_text()))[:3])
"""})
            said = shop.use('run', {'script': 'try.py'})[0]['text']
            assert 'held []' in said and 'broken []' in said, said
            assert re.search(r'data (False|0)$', said, re.M), said
            assert "rings ['adcad323', " in said and 'lists False False' in said, said
    finally:
        bait.unlink()


def test_the_walls_open_every_link_on_the_way_to_the_real_python():
    with tempfile.TemporaryDirectory() as d:                         # as uv lays it: .venv -> 3.13 (a link) -> 3.13.18
        top = Path(d).resolve()
        for home in ('real', 'venv'):
            (top / home / 'bin').mkdir(parents=True)
            (top / home / 'lib/python3.13').mkdir(parents=True)
        (top / 'real/bin/python3.13').touch()
        (top / 'minor').symlink_to('real')
        (top / 'loose/bin').mkdir(parents=True)
        (top / 'loose/bin/python').symlink_to(top / 'minor/bin/python3.13')
        (top / 'venv/bin/python').symlink_to(top / 'loose/bin/python')
        homes = {Path(h).name for h in workshop._python_homes(top / 'venv/bin/python')}
    assert homes == {'venv', 'minor', 'real'}, homes


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
