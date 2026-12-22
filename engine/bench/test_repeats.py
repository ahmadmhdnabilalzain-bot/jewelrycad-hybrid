"""bench/repeats.py: the build's domes and beads against the photo's.  uv run python engine/bench/test_repeats.py"""
import sys
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, repeats
from bench.repeats import Mark

ROWS = {name: [Mark(x, y, 20) for x in range(40, 180, 22)] for name, y in (('upper', 50), ('lower', 120))}
ALL = [m for row in ROWS.values() for m in row]


def problems(built: list[Mark]) -> list[str]:
    return repeats.compare(ROWS, built)['problems']


def test_the_same_rows_are_no_problem_even_half_a_step_along():
    assert problems(ALL) == [] and problems([Mark(m.x + 9, m.y + 3, m.width) for m in ALL]) == []


def test_a_missing_row_is_named_with_its_place():
    found = problems(ROWS['upper'])
    assert len(found) == 1 and '"lower"' in found[0] and 'missing' in found[0] and '120' in found[0], found


def test_elements_of_another_size_are_named():
    found = problems([Mark(m.x, m.y, 14) for m in ALL])
    assert len(found) == 2 and all('too small (0.70' in p for p in found), found


def test_a_row_packed_into_a_cluster_is_named():
    second_file = [Mark(m.x + 11, m.y + 16, 20) for m in ROWS['upper']]
    found = problems([*ALL, *second_file])
    assert len(found) == 1 and '"upper"' in found[0] and 'a cluster' in found[0], found


def test_elements_off_every_row_are_extra():
    found = problems([*ALL, Mark(70, 155, 20), Mark(100, 155, 20)])
    assert len(found) == 1 and '2 extra' in found[0], found
    assert problems([*ALL, Mark(400, 400, 20), Mark(430, 400, 20)]) == []         # far from all that was marked


def test_an_empty_row_is_refused():
    try:
        repeats.compare({'none': []}, ALL)
    except ValueError as err:
        assert 'read the elements' in str(err)
    else:
        raise AssertionError('accepted an empty row')


def test_what_faces_away_or_lies_behind_metal_is_not_seen():
    cam = camera.facing((200, 200), .05, (100, 100))                              # looks along -Z, 20 px per mm
    elements = [((0, 0, 1.0), (0, 0, 1), 1.0), ((0, 0, -1.0), (0, 0, -1), 1.0), ((2, 0, -1.0), (0, 0, 1), 1.0)]
    plate = trimesh.creation.box((2, 2, 0.2)).apply_translation((2, 0, 0))        # in front of the third
    built = repeats.seen(cam, elements, plate)
    assert len(built) == 1 and abs(built[0].width - 20) < 1 and abs(built[0].x - 100) < 1, built


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
