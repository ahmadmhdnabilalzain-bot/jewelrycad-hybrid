"""bench/repeats.py: the build's domes and beads against the photo's.  uv run python engine/bench/test_repeats.py"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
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


def domed_plate(rise: float) -> trimesh.Trimesh:
    """A flat plate, top at z = 0, with one dome of a ball of radius 0.7 standing `rise` mm over it."""
    plate = trimesh.creation.box((6, 6, 1)).apply_translation((0, 0, -.5))
    ball = trimesh.creation.icosphere(subdivisions=5, radius=.7).apply_translation((0, 0, rise - .7))
    return trimesh.boolean.union([plate, ball])


def dome(rise: float) -> tuple:
    return (0, 0, rise), (0, 0, 1), 2 * (0.49 - (0.7 - rise) ** 2) ** .5              # top, normal, mm across its foot


def view(turn: float):
    """20 px per mm at the plate, looking down, turned `turn` degrees about Y."""
    cam = camera.facing((200, 200), .05, (100, 100))
    about_y = trimesh.transformations.rotation_matrix(np.radians(turn), (0, 1, 0))[:3, :3]
    return replace(cam, rot=cam.rot @ about_y)


def test_a_dome_shows_as_wide_as_it_stands_over_the_skin():
    (mark,) = repeats.seen(view(0), [dome(.5)], domed_plate(.5))
    over = 2 * (0.49 - (0.2 + repeats.FOOT_SHARE * .5) ** 2) ** .5 * 20
    assert abs(mark.width - over) < 1.0 and abs(mark.x - 100) < 1, (mark, over)


def test_a_dome_seen_from_the_side_shows_smaller_than_its_footprint():
    (flat,) = repeats.seen(view(0), [dome(.25)], domed_plate(.25))
    (side,) = repeats.seen(view(65), [dome(.25)], domed_plate(.25))
    assert side.width < 0.85 * flat.width, (flat, side)


def test_what_is_not_there_or_lies_behind_metal_is_not_seen():
    bare = trimesh.creation.box((6, 6, 1)).apply_translation((0, 0, -.5))
    assert repeats.seen(view(0), [dome(.5)], bare) == []
    cover = trimesh.creation.box((3, 3, .2)).apply_translation((0, 0, 2))
    assert repeats.seen(view(0), [dome(.5)], trimesh.util.concatenate([domed_plate(.5), cover])) == []


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
