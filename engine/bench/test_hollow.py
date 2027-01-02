"""A thick band hollowed to a shell: even walls, no sealed cavity, the outside unmoved.

    uv run python engine/bench/test_hollow.py      # no Blender, no network; under a minute
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import clay as C
from bench import hollow as H
import final_check

STEP, BORE, OUTER, TALL, WALL = 0.12, 16.0, 26.0, 6.0, 1.0


def band() -> C.Clay:
    m = trimesh.creation.annulus(BORE / 2, OUTER / 2, TALL, sections=180)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))       # finger along Y
    return C._from_mesh(m, STEP, None)


def at(clay: C.Clay, point) -> float:
    return float(clay.distance(np.atleast_2d(point))[0])


def test_shell_is_drained_and_keeps_its_skin():
    solid = band()
    clay, rep = H.shell(solid, wall=WALL, bore_mm=BORE, vent=1.6, spacing=8.0)
    mid = (BORE + OUTER) / 4
    assert at(clay, (mid * np.cos(0.4), 0, mid * np.sin(0.4))) > 0, 'the core is out'
    assert at(clay, (OUTER / 2 - WALL / 2, 0, 0)) < 0 and at(clay, (mid, TALL / 2 - WALL / 2, 0)) < 0, 'walls stay'
    assert abs(at(clay, (OUTER / 2, 0, 0))) < 0.05, 'the outside has not moved'
    assert len(rep['vents']) >= 2
    air = ndimage.label(clay.field >= 0)[0]
    assert len(set(np.unique(air)) - {0}) == 1, 'every cavity opens to the outside air'


def test_a_shell_as_the_tool_drills_it_by_default_passes_the_drain_check():
    """cast.hollow.escape: two holes of 2.0 mm. The tool drilled 1.6 and its own check noted it."""
    clay, rep = H.shell(band(), wall=WALL, bore_mm=BORE)
    got = final_check.check_drain(clay.mesh())
    assert len(rep['vents']) >= 2 and got.status == 'pass', (got.status, got.reason)


def test_a_carved_clay_whose_field_lies_still_keeps_its_wall():
    solid = band()
    lying = C.Clay(np.where(solid.field < 0, np.minimum(solid.field * 3, solid.field), solid.field).astype(np.float32),
                   solid.lo, solid.step)                                 # deeper than the truth everywhere inside
    clay, _ = H.shell(lying, wall=WALL, bore_mm=BORE, spacing=8.0)
    assert at(clay, (OUTER / 2 - 0.8 * WALL, 0, 0)) < 0 and at(clay, (OUTER / 2 - 1.5 * WALL, 0.0, 0.3)) > 0


def test_kept_places_stay_solid():
    clay, _ = H.shell(band(), wall=WALL, bore_mm=BORE, keep=lambda p: p[:, 0] > 8.0)
    assert at(clay, ((BORE + OUTER) / 4, 0, 0)) < 0 and at(clay, (-(BORE + OUTER) / 4, 0, 0)) > 0


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
