"""bench/lessons.py and tools/lessons.py: what a job taught is kept, and a wrong lesson does not spread.

python engine/test_bench_lessons.py
"""
import contextlib
import importlib.util
import io
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench import lessons
from bench.know import ROOT

_spec = importlib.util.spec_from_file_location('tools_lessons', ROOT / 'tools/lessons.py')
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

GOOD = {'what': 'grains did not hold', 'seen': 'sign-off', 'cause': 'the grain stood too low', 'cure': 'raise it',
        'proof': '0.08 mm left 1 stone in 10 loose', 'element': 'pave.bead_set', 'piece': 'job-1'}
TEST = 'engine/test_bench_lessons.py::test_the_real_pool_loads'


@contextlib.contextmanager
def folder():
    with tempfile.TemporaryDirectory() as made:
        yield Path(made)


def write(path: Path, entries: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(entries, sort_keys=False), encoding='utf-8')
    return path


def refused(entry: object, *said: str) -> None:
    with folder() as tmp:
        try:
            lessons.read(write(tmp / 'lessons.yaml', [GOOD, entry]))
        except lessons.LessonError as error:
            for part in ('lessons.yaml', 'entry 2', *said):
                assert part in str(error), (part, str(error))
            return
    raise AssertionError(f'accepted: {entry}')


def lesson(**changed) -> lessons.Lesson:
    said = {f: GOOD[f] for f in lessons.TEXT_FIELDS} | {'pieces': ('job-1',), 'checked_by': None, 'where': 'x:1'}
    return lessons.Lesson(**(said | changed))


def test_a_good_file_and_an_empty_one_are_read():
    with folder() as tmp:
        read = lessons.read(write(tmp / 'lessons.yaml', [GOOD]))
        assert read[0].pieces == ('job-1',) and read[0].where.endswith('lessons.yaml:1'), read
        assert read[0].status == 'seen once' and not read[0].checked
        assert lessons.read(write(tmp / 'none.yaml', [])) == []


def test_missing_and_unknown_fields_are_refused():
    for field in lessons.TEXT_FIELDS:
        refused({k: v for k, v in GOOD.items() if k != field}, f'field {field}')
    refused({**GOOD, 'customer': 'x'}, 'field customer')
    refused({k: v for k, v in GOOD.items() if k != 'piece'}, 'field piece')
    refused({**GOOD, 'pieces': ['job-2']}, 'field piece')
    refused({**GOOD, 'piece': 'Jane Doe'}, 'field piece', 'opaque')
    refused('just a line', 'mapping')


def test_a_proof_without_a_number_is_refused():
    refused({**GOOD, 'proof': 'it looked better'}, 'field proof', 'number')


def test_an_unknown_element_is_refused_with_the_nearest_names():
    refused({**GOOD, 'element': 'pave.bead'}, 'field element', 'pave.bead_set')


def test_customer_and_order_details_are_refused():
    for detail in ('jane@example.com', 'see https://shop.example', 'myshop.com', 'IMG_2041.JPG', 'ring.png',
                   '+1 (555) 123-4567', '052-1234567', '555.123.4567', 'order #48213', 'invoice no. 992',
                   'the customer name is on it', 'for Mrs. Cohen'):
        for field in ('what', 'seen', 'cause', 'cure', 'proof'):
            refused({**GOOD, field: f'{GOOD[field]} {detail}'}, f'field {field}')


def test_measurements_are_not_taken_for_details():
    text = '600,000 faces, overlap 0.58-0.79, 1.3-1.9 mm, 16 deg at 0.08 mm, order 0.5 to 0.7, US 7, bench.coil'
    with folder() as tmp:
        assert lessons.read(write(tmp / 'lessons.yaml', [{**GOOD, 'proof': text}]))[0].proof == text


def test_checked_by_must_name_a_test_that_exists():
    for ref in ('engine/test_bench_lessons.py::test_nothing', 'engine/no_such.py::test_x', 'tools/lessons.py::test_x',
                'engine/test_bench_lessons.py'):
        refused({**GOOD, 'checked_by': ref}, 'field checked_by')


def test_a_file_that_is_no_list_is_refused():
    for text in ('', 'what: x\n', '- [unclosed\n'):
        with folder() as tmp:
            (tmp / 'lessons.yaml').write_text(text, encoding='utf-8')
            try:
                lessons.read(tmp / 'lessons.yaml')
            except lessons.LessonError as error:
                assert 'lessons.yaml' in str(error)
                continue
            raise AssertionError(f'accepted: {text!r}')


def test_the_same_cause_is_one_lesson_and_two_pieces_check_it():
    again = lesson(cause='The grain stood too low.', pieces=('job-2',), what='other words')
    merged = lessons.merge([lesson()], [again, again])
    assert len(merged) == 1 and merged[0].pieces == ('job-1', 'job-2') and merged[0].status == 'checked'
    assert merged[0].what == GOOD['what']


def test_one_piece_never_counts_twice():
    merged = lessons.merge([lesson()], [lesson(pieces=('JOB-1',))])
    assert len(merged) == 1 and merged[0].pieces == ('job-1',) and not merged[0].checked


def test_another_cause_or_element_stays_apart():
    for other in (lesson(cause='the grain stood too big'), lesson(element='chain.cable', pieces=('job-2',))):
        assert len(lessons.merge([lesson(cause='the grain stood too small')], [other])) == 2


def test_an_existing_test_checks_a_lesson():
    assert lesson(checked_by=TEST).status == 'checked'
    assert lesson(checked_by='engine/no_such.py::test_x').status == 'seen once'


def test_for_element_finds_parents_and_children_with_checked_first():
    once = lessons.for_element('pave')
    assert once and all(x.element.startswith('pave.') for x in once)
    assert lessons.for_element('pave.bead_set') == once
    assert lessons.for_element('pav') == []
    figures = lessons.for_element('relief.figurative')
    assert [x.checked for x in figures] == sorted((x.checked for x in figures), reverse=True) and figures[0].checked


def test_the_real_pool_loads():
    pool = lessons.pool()
    assert 5 <= len(pool) and lessons.merge(pool, []) == pool, 'the pool holds one lesson twice'
    assert all(x.where.startswith('agent/lessons/pool.yaml:') for x in pool)
    for x in pool:
        assert x.checked == (x.checked_by is not None or len(x.pieces) >= 2)


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = tool.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def test_collect_never_writes_the_pool_and_merge_promotes_by_a_second_piece():
    with folder() as tmp:
        pool, out_file = write(tmp / 'pool.yaml', [GOOD]), tmp / 'collected.yaml'
        write(tmp / 'jobs/a/lessons.yaml', [GOOD])
        write(tmp / 'jobs/b/bench/lessons.yaml', [{**GOOD, 'cause': 'the wire was thick', 'element': 'chain.cable'}])
        before = pool.read_text(encoding='utf-8')
        collect = ('--pool', str(pool), 'collect', str(tmp / 'jobs'), '--out', str(out_file))
        code, out, _ = run(*collect)
        assert code == 0 and 'seen once -> checked' in out and 'new (seen once) chain.cable' in out, out
        assert not out_file.exists()
        assert run(*collect, '--write')[0] == 0
        assert pool.read_text(encoding='utf-8') == before
        assert [x.pieces for x in lessons.read(out_file)] == [('a',), ('b',)]
        code, out, _ = run('--pool', str(pool), 'merge', str(out_file))
        assert code == 0 and 'seen once -> checked' in out and 'new (seen once) chain.cable' in out, out
        assert [(x.pieces, x.status) for x in lessons.read(pool)] == [(('job-1', 'a'), 'checked'),
                                                                      (('b',), 'seen once')]
        assert 'would not change' in run('--pool', str(pool), 'merge', str(out_file))[1]
        assert run(*collect, '--write')[0] == 0 and lessons.read(out_file) == []


def test_collect_refuses_a_file_git_tracks_or_would_take():
    with folder() as tmp:
        write(tmp / 'jobs/a/lessons.yaml', [GOOD])
        for target in (lessons.POOL, ROOT / 'agent/lessons/collected.yaml', ROOT / 'web/app/api/jobs/new.yaml'):
            before = target.read_bytes() if target.exists() else None
            code, _, err = run('collect', str(tmp / 'jobs'), '--write', '--out', str(target))
            assert code == 2 and str(target) in err, (target, err)
            assert (target.read_bytes() if target.exists() else None) == before
    assert tool.why_not_out(tool.COLLECTED) is None


def test_a_job_file_cannot_name_its_pieces_or_its_test():
    with folder() as tmp:
        claims = {k: v for k, v in GOOD.items() if k != 'piece'} | {'pieces': ['x', 'y'], 'checked_by': TEST}
        write(tmp / 'jobs/job-9/lessons.yaml', [claims])
        write(tmp / 'jobs/Jane Doe/lessons.yaml', [GOOD])
        found, bad = tool.read_jobs(tmp / 'jobs')
        assert [(x.pieces, x.checked_by, x.status) for x in found] == [(('job-9',), None, 'seen once')], found
        assert len(bad) == 1 and 'opaque' in bad[0], bad


def test_hostile_files_are_refused_shortly():
    hostile = {'alias': b'- &a [x]\n- *a\n', 'large': b'#' * 200_000, 'deep': b'[' * 50_000,
               'bytes': b'\xff\xfe\x00', 'date': b'- 2026-99-99\n', 'tag': b'- !!bool maybe\n',
               'long': yaml.safe_dump([{**GOOD, 'what': 'a ' * 5000}]).encode(),
               'nested': yaml.safe_dump([{**GOOD, 'seen': ['x' * 5000]}]).encode()}
    with folder() as tmp:
        for name, raw in hostile.items():
            (tmp / f'{name}.yaml').write_bytes(raw)
            try:
                lessons.read(tmp / f'{name}.yaml')
            except lessons.LessonError as error:
                assert f'{name}.yaml' in str(error) and len(str(error)) < 500, str(error)[:600]
                continue
            raise AssertionError(f'accepted: {name}')


def test_no_job_runs_the_collecting_tool():
    for path in (ROOT / 'engine/jeweller').rglob('*.py'):
        text = path.read_text(encoding='utf-8')
        assert not any(s in text for s in ('tools/lessons', 'tools.lessons', 'tools_lessons')), path


def test_a_bad_job_file_is_named_and_fails_the_run():
    with folder() as tmp:
        pool, out_file = write(tmp / 'pool.yaml', []), tmp / 'collected.yaml'
        write(tmp / 'jobs/good/lessons.yaml', [GOOD])
        broken = write(tmp / 'jobs/broken/lessons.yaml', [{**GOOD, 'proof': 'none'}])
        code, out, err = run('--pool', str(pool), 'collect', str(tmp / 'jobs'), '--write', '--out', str(out_file))
        assert code == 1 and 'broken/lessons.yaml' in err and 'field proof' in err, err
        assert len(lessons.read(out_file)) == 1, out
        code, _, err = run('--pool', str(pool), 'merge', str(broken))
        assert code == 1 and 'broken/lessons.yaml' in err and lessons.read(pool) == [], err
        assert run('--pool', str(pool), 'collect', str(tmp / 'nowhere'))[0] == 2


def test_propose_names_the_test_the_page_or_neither():
    with folder() as tmp:
        pool = write(tmp / 'pool.yaml', [
            {**GOOD, 'checked_by': TEST},
            {**{k: v for k, v in GOOD.items() if k != 'piece'}, 'element': 'enamel.champleve', 'pieces': ['a', 'b']},
            {**{k: v for k, v in GOOD.items() if k != 'piece'}, 'element': 'chain.byzantine', 'pieces': ['a', 'b']},
            {**GOOD, 'element': 'chain.cable', 'what': 'only once'}])
        code, out, _ = run('--pool', str(pool), 'propose')
        assert code == 0 and TEST in out and 'agent/skills/colour_and_finish.md' in out, out
        assert 'no page yet' in out and 'only once' not in out, out


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(name, 'ok')
