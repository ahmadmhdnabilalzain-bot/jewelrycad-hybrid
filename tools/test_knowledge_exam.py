"""Run: uv run python tools/test_knowledge_exam.py (the exam is whole, and is not part of the pool it examines)."""
import knowledge_exam as exam
import yaml


def test_two_hundred_questions_sixty_held_back():
    open_, held = exam.questions(), exam.questions(check=True)
    assert (len(open_), len(held)) == (140, 60)
    both = [*open_, *held]
    assert len({q['id'] for q in both}) == len({q['q'] for q in both}) == 200
    for q in both:
        assert q['q'] and q['answer'] and q['source'], q['id']


def test_the_pool_cannot_read_the_answers():
    assert not [f.where for f in exam.know.index()[0] if f.where.startswith('knowledge/exam/')]


def test_it_asks_as_the_agent_does():
    q = 'What is the diameter of a 1 carat round diamond?'
    assert [a['where'] for a in exam.answer(q)] == [f.where for f in exam.know.ask(q)[:3]]


def test_every_recorded_round_is_graded_or_refused():
    for path in exam.EXAM.glob('grades_*.yaml'):
        ids = set(yaml.safe_load(path.read_text(encoding='utf-8')))
        assert ids <= {q['id'] for c in (False, True) for q in exam.questions(c)}, path.name
        exam.grades(path.stem.removeprefix('grades_'))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
