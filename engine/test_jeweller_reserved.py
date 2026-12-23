"""An exam run of the in-house jeweller learns nothing of the designer files reserved for the blind test.
Run from engine/:  ../.venv/bin/python test_jeweller_reserved.py"""
import re
import tempfile
from pathlib import Path

from bench import know
from jeweller import workshop

NAMES = re.compile('|'.join(x for x in (know.ROOT / 'analysis/reserved_names.txt').read_text().splitlines()
                            if x and not x.startswith('#')), re.IGNORECASE)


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
                     'knowledge/design_grammar/rings.json'):
            try:
                use('read', path=path)
            except workshop.ToolError:
                continue
            raise AssertionError(f'an exam read {path}')


def test_a_customer_job_reads_the_workshop_as_before():
    with tempfile.TemporaryDirectory() as d:
        use = _shop(d, ())
        assert NAMES.search(use('read', path='engine/cad/dome.py', lines=2000))
        assert use('read', path='analysis/A1_designer_large/notes.md')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
