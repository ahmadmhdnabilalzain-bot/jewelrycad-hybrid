"""Run: PYTHONPATH=. uv run python test_grade.py"""
from bench import grade, know


def test_a_site_has_one_grade_and_an_unknown_one_is_c():
    assert grade.of_url('https://www.gia.edu/x') == 'A'
    assert grade.of_url('https://stuller.scene7.com/is/content/x') == 'B'
    assert grade.of_url('https://orchid.ganoksin.com/t/x/1') == 'C'
    assert grade.of_url('https://notgia.edu.example.com/') == 'C'


def test_a_line_takes_its_best_source_and_our_own_measuring_is_a():
    assert grade.of_text('0.5 mm, designers\' files') == 'A'
    assert grade.of_text('0.5 mm (https://orchid.ganoksin.com/t/1, https://www.cooksongold.com/p)') == 'B'
    assert grade.of_text('0.5 mm') == 'C'


def test_an_answer_from_a_table_says_its_grade():
    found = [f for f in know.ask('shrinkage rubber mould', limit=8) if f.where.split(':')[0].endswith('.csv')]
    assert found and all('[grade ' in f.text for f in found), [f.where for f in found]


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
