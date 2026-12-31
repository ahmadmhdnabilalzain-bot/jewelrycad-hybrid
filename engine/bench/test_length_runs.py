"""Tennis, line and station bracelets from cad's builders: laid straight, pulled through their pins' and rings' play with
the clasp shut, they are as long as ordered, and the ruler reads it off the metal (bench.checklist.worn_length).

    python bench/test_length_runs.py"""
import json
import sys
from functools import lru_cache
from pathlib import Path

import trimesh

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import design_spec  # noqa: E402
import final_check  # noqa: E402
import seats  # noqa: E402
from bench import checklist  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad.bracelets import line  # noqa: E402

READINGS = json.loads((ENGINE.parent / 'analysis/understanding/readings.json').read_text())['readings']
ORDERED = 170.0


@lru_cache(maxsize=None)
def built(name: str):
    spec = READINGS[name]['spec']
    return K.build(K.read(design_spec.from_dict(spec), K.Order(length_mm=ORDERED), karat=18))


def copy(piece, **changes):
    from dataclasses import replace
    return replace(piece, **{'parts': list(piece.parts), 'hardware': list(piece.hardware), **changes})


def written(piece) -> trimesh.Trimesh:
    return seats.manifold_to_trimesh(piece.metal())


def check_as_long_as_ordered(name: str):
    piece = built(name)
    got = checklist.worn_length(piece, written(piece))
    assert got is not None, f'{name}: not measured'
    pulled, play = got
    assert abs(pulled - ORDERED) <= 0.3, (name, pulled, play)
    assert 1.0 < play < 8.0, (name, play)
    assert abs(piece.size_mm - ORDERED) < 1e-6, (name, piece.size_mm)


def test_a_tennis_bracelet_pulled_straight_is_as_long_as_ordered():
    check_as_long_as_ordered('glbr0031')


def test_a_line_bracelet_pulled_straight_is_as_long_as_ordered():
    check_as_long_as_ordered('glbr0013')


def test_a_station_bracelet_pulled_straight_is_as_long_as_ordered():
    check_as_long_as_ordered('glbr0020')


def test_a_run_built_to_the_ordered_length_as_it_lies_is_too_long():
    """Planted: the old layout, 170 mm before it is pulled. The order's size check fails it, with a figure."""
    spec = READINGS['glbr0013']['spec']
    long = line._build(K.read(design_spec.from_dict(spec), K.Order(length_mm=ORDERED), karat=18), ORDERED)
    got = checklist.loop_length(long, written(long))
    assert got is not None and got > ORDERED + 1.5, got
    order = checklist.Order('bracelet', length_mm=ORDERED)
    said = final_check.check_bracelet_size(written(long), checklist.expected(order, [], built_length_mm=got))
    assert [r.status for r in said] == ['fail'], said


def test_a_run_that_does_not_hold_together_is_not_measured():
    """Planted: a pin left out, a bought chain link left out, the clasp's end link missing from the written file."""
    line = built('glbr0013')
    pinless = copy(line, hardware=[(n, m) for n, m in line.hardware if n != 'pin_05'])
    assert checklist.worn_length(pinless) is None
    station = built('glbr0020')
    cut = copy(station, hardware=[(n, m) for n, m in station.hardware if n != 'chain_b_7'])
    assert checklist.worn_length(cut) is None
    short = copy(line, parts=line.parts[:-1])
    assert checklist.worn_length(line, written(short)) is None


def test_a_link_moved_in_the_written_file_is_not_measured():
    """Planted: the file's link stands 1 mm from where the assembly put it."""
    line = built('glbr0013')
    name, solid = line.parts[7]
    moved = copy(line, parts=[*line.parts[:7], (name, solid.translate([1.0, 0, 0])), *line.parts[8:]])
    assert checklist.worn_length(line, written(moved)) is None


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
