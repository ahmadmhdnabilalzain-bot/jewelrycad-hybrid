"""A linked piece's length at the sign-off: read off the assembly, pulled straight, never taken from the build script.

    uv run python engine/bench/test_sign_off_length.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import seats  # noqa: E402
from bench import checklist  # noqa: E402
from bench import test_sign_off_complete as common  # noqa: E402
from bench.test_length_ruler import bracelet  # noqa: E402


def loop_of_links(length: float, open_by: int = 0):
    """Interlocked links closed round that length, their joints stated; open_by links left out."""
    built, k = bracelet(171.0), length / 180          # pulls out to 180 (30 joints of 0.3); scaled whole
    built.parts = [(n, m.scale([k, k, k])) for n, m in built.parts]
    built.joints = [(x, y, tuple(k * v for v in c)) for x, y, c in built.joints]
    if open_by:
        built.parts = built.parts[:-open_by]
        names = {n for n, _ in built.parts}
        built.joints = [j for j in built.joints if j[0] in names and j[1] in names]
    return built.metal(), built, len(built.parts)


def test_a_length_is_measured_on_the_assembly_not_taken_from_the_script():
    for kind in ('necklace', 'bracelet'):
        for built, open_by, wanted in ((180, 0, []), (60, 0, [f'{kind}.length']), (180, 8, ['size: not measured'])):
            man, assembly, n = loop_of_links(built, open_by=open_by)
            order = checklist.Order(kind, bodies=n, length_mm=180, built_length_mm=180)    # the script's claim
            found = common.about(common.signed(man, order, assembly=assembly), f'{kind}.length', 'size: not measured')
            assert [f.startswith(w) for f, w in zip(found, wanted)] == [True] * len(wanted) and len(found) == len(wanted), (
                kind, built, open_by, found)


def test_the_sheet_says_the_pulled_length_and_the_play():
    man, assembly, n = loop_of_links(180)
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(seats.manifold_to_trimesh(man), [], checklist.Order('bracelet', bodies=n, length_mm=180), d,
                                 assembly=assembly, photo_stones=[])
    assert '180 mm pulled straight; 9.0 mm play' in rep['remarks'], rep['remarks']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
