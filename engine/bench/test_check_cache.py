"""bench.check_cache (PC-11): a sign-off keeps each finished check, resumes after a stop, and never reuses one made for
another solid, another order or other code.

    uv run python engine/bench/test_check_cache.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import castability  # noqa: E402
from bench import check_cache, checklist, machines  # noqa: E402


def band(height: float = 3.0) -> trimesh.Trimesh:
    metal = trimesh.creation.annulus(r_min=8.675, r_max=10.3, height=height, sections=128)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return metal


ORDER = checklist.Order('ring', '18k', inner_diameter_mm=17.35, design='p1')


def counting(module, name: str, calls: list):
    real = getattr(module, name)

    def seen(*a, **kw):
        calls.append(name)
        return real(*a, **kw)
    setattr(module, name, seen)


def test_keys_are_exact():
    key = check_cache.key
    assert key(band(), ORDER) == key(band(), ORDER)
    moved = band()
    moved.vertices[0, 0] += 1e-9
    big = np.zeros(5000)
    other = big.copy()
    other[2500] = 1
    for a, b in ((band(), moved), (ORDER, checklist.Order('ring', '14k', inner_diameter_mm=17.35, design='p1')),
                 (big, other), ([1, 2], (1, 2)), (1, 1.0), ({'a': 1}, {'a': '1'})):
        assert key(a) != key(b), (a, b)
    try:
        key(object())
    except TypeError as e:
        assert 'object' in str(e), e
    else:
        raise AssertionError('a thing that cannot be told apart was hashed')


def test_a_sign_off_resumes_and_never_reuses_a_stale_check(tmp: Path):
    calls: list = []
    counting(castability, 'analyse', calls)
    counting(machines, 'table', calls)

    def sign(metal, order=ORDER):
        calls.clear()
        return checklist.sign_off(metal, [], order, tmp / 'out', photo_stones=[]), sorted(calls)

    real_table = machines.table

    def stopped(*a, **kw):
        raise KeyboardInterrupt
    machines.table = stopped
    try:
        sign(band())
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError('the stop did not reach the sign-off')
    machines.table = real_table

    first, ran = sign(band())                    # resumed: the casting analysis finished before the stop
    assert ran == ['table'], ran
    again, ran = sign(band())
    assert ran == [] and again == first, (ran, again, first)

    _, ran = sign(band(3.2))
    assert ran == ['analyse', 'table'], ran
    _, ran = sign(band(), checklist.Order('ring', '14k', inner_diameter_mm=17.35, design='p1'))
    assert ran == ['analyse', 'table'], ran
    for old in (tmp / 'out').glob('*_14Y_*'):       # as a person must: a second karat's files in the folder are refused
        old.unlink()

    stl = Path(first['files']['stl'])
    sign(band())
    stl.write_bytes(stl.read_bytes()[:-50])        # the written file is not the one that was checked
    mended, _ = sign(band())
    assert mended['castable'] == first['castable'] and mended['grams'] == first['grams'], mended

    real_code, check_cache.CODE = check_cache.CODE, 'other code'
    try:
        _, ran = sign(band())
        assert ran == ['analyse', 'table'], ran
    finally:
        check_cache.CODE = real_code


if __name__ == '__main__':
    test_keys_are_exact()
    print('ok keys')
    with tempfile.TemporaryDirectory() as t:
        test_a_sign_off_resumes_and_never_reuses_a_stale_check(Path(t))
    print('ok resume')
