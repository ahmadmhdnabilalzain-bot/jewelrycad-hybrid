"""The sizes that decide a piece: each with its source, and each taken by build.py.

    PYTHONPATH=engine uv run --no-sync python engine/bench/test_sizes.py
"""
import tempfile
from pathlib import Path

from bench import sizes

RING = [{'name': 'finger', 'mm': 17.35, 'source': 'order'},
        {'name': 'thinnest wall', 'mm': 1.1, 'source': 'agent/CHECKLIST.md:40'},
        {'name': 'target weight', 'g': 4.8, 'source': 'own', 'why': 'a solid band of this section'}]
SEEN = [{'tool': 'ask', 'places': ['agent/CHECKLIST.md:40']},
        {'tool': 'read', 'path': 'agent/skills/shanks.md', 'first_line': 10, 'lines': 20}]
ALL = {r['name'] for r in RING}


def faults(rows, taken=ALL, stones=False, kind='ring'):
    return ' | '.join(sizes.faults(rows, taken, kind, stones, SEEN))


def test_a_full_record_passes():
    assert faults(RING) == ''
    assert faults(RING + [{'name': 'band width', 'mm': 3, 'source': 'agent/skills/shanks.md:29'}],
                  ALL | {'band width'}) == '', 'a line that was read'
    assert faults(RING + [{'name': 'light wall', 'mm': .8, 'source': 'photo'}]) == '', 'the light build takes its own'


def test_each_thing_missing_or_made_up_is_refused():
    assert 'never takes "finger"' in faults(RING, ALL - {'finger'})
    assert 'no row "thinnest wall"' in faults(RING[::2])
    assert 'no row "length"' in faults(RING, kind='pendant')
    with_stones = faults(RING, stones=True)
    assert '"stone' in with_stones and '"claw' in with_stones, with_stones
    more = lambda **row: faults(RING + [{'name': 'x', 'mm': 1, **row}], ALL | {'x'})
    assert 'not asked or opened' in more(source='agent/CHECKLIST.md:41'), 'forged'
    assert 'not asked or opened' in more(source='agent/skills/shanks.md:30'), 'past what was read'
    assert 'why' in more(source='own') and 'source' in more(source='a feeling') and 'source' in more()
    assert 'twice' in faults(RING + [RING[0]])
    assert 'mm or g' in faults(RING + [{'name': 'x', 'source': 'photo'}], ALL | {'x'})


def test_build_py_takes_a_size_from_the_file_beside_it():
    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / 'build.py'
        (Path(d) / 'sizes.yaml').write_text('- {name: claw wire, mm: 0.9, source: photo}\n')
        code = compile('from bench import sizes\ngot = sizes.size("claw wire")', str(script), 'exec')
        here: dict = {}
        sizes.TAKEN.clear()
        exec(code, here)
        assert here['got'] == .9 and sizes.TAKEN == {'claw wire'}
        try:
            exec(compile('from bench import sizes\nsizes.size("bead")', str(script), 'exec'), {})
        except ValueError as e:
            assert 'claw wire' in str(e), e
        else:
            raise AssertionError('a size that is not listed')


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name)
