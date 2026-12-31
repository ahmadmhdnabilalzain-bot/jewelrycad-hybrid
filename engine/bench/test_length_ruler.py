"""The worn length of a curved linked bracelet: the line through its joints, held to the metal.

    python -P test_length_ruler.py        (from engine/bench, with engine on PYTHONPATH)
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np
import trimesh

import final_check
import seats
from bench import checklist
from cad.bracelets import model

N = 30
SLACK = 0.3      # how far each joint pulls out: the eye is 1.2 long inside, the round bar 0.6


def box(x, y, z):
    return m3d.Manifold.cube([x[1] - x[0], y[1] - y[0], z[1] - z[0]]).translate([x[0], y[0], z[0]])


def link(p: float) -> m3d.Manifold:
    """One link from its bar (x = 0) to the middle of its eye (x = p), where the next link's bar lies. Its stone bed
    stands far above the joint line, so a ruler through the links' middles reads long."""
    bar = m3d.Manifold.cylinder(3.0, 0.3, 0.3, 48, True).rotate([90, 0, 0])      # round, along the joint's axis
    arms = box((-0.3, p - 1.4), (0.9, 1.5), (-0.3, 0.3)) + box((-0.3, p - 1.4), (-1.5, -0.9), (-0.3, 0.3))
    cross = box((p - 2.0, p - 1.4), (-1.5, 1.5), (-0.3, 0.3))
    eye = box((p - 2.0, p + 0.95), (-0.5, 0.5), (-0.95, 0.95)) - box((p - 0.6, p + 0.6), (-1, 1), (-0.6, 0.6))
    bed = box((1.0, p - 2.2), (-1.5, 1.5), (0.0, 2.5))
    return bar + arms + cross + eye + bed


def bracelet(length: float, n: int = N):
    """n links closed round a circle whose joint polygon is `length`; the joints are where the builder says."""
    p = length / n
    radius = p / (2 * math.sin(math.pi / n))
    at = [np.array([radius * math.sin(2 * math.pi * i / n), 0.0, radius * math.cos(2 * math.pi * i / n)])
          for i in range(n)]
    parts = []
    for i in range(n):
        d = at[(i + 1) % n] - at[i]
        heading = math.degrees(math.atan2(-d[2], d[0]))
        parts.append((f'link_{i:02d}', link(p).rotate([0, heading, 0]).translate(at[i].tolist())))
    joints = [(f'link_{(i - 1) % n:02d}', f'link_{i:02d}', tuple(float(v) for v in at[i])) for i in range(n)]
    return model.Piece('tennis', parts, length, length, joints=joints)


def moved(built, by: float):
    """The same metal, its joints stated `by` mm further from the middle."""
    built.joints = [(a, b, tuple(np.array(c) * (1 + by / np.linalg.norm(c)))) for a, b, c in built.joints]
    return built


def test_the_length_is_read_pulled_straight_and_the_play_is_said():
    """A shop lays it flat, pulls it and measures end to end: the joint line and every joint's slack."""
    for length in (180.0, 190.0, 200.0):
        got = checklist.worn_length(bracelet(length - N * SLACK))
        assert got is not None, length
        pulled, play = got
        assert abs(pulled - length) <= 0.3 and abs(play - N * SLACK) <= 0.3, (length, pulled, play)
        assert checklist.loop_length(bracelet(length - N * SLACK)) == pulled
    assert checklist.play_line(179.96, 8.93) == '180 mm pulled straight; 8.9 mm play'


def test_a_joint_line_the_metal_does_not_bear_out_is_not_measured():
    none = bracelet(180.0)
    none.joints = []
    short = bracelet(180.0)
    short.joints = short.joints[1:]                 # the loop does not close
    for case, built in (('none stated', none), ('one missing', short), ('off the metal', moved(bracelet(180.0), 2.0)),
                        ('on the metal, on the wrong line', moved(bracelet(180.0), 0.6))):
        assert checklist.loop_length(built) is None, (case, checklist.loop_length(built))


def test_a_bracelet_is_held_to_one_and_a_half_mm():
    order = checklist.Order('bracelet', length_mm=180)
    metal = trimesh.creation.box((1, 1, 1))
    for got, wanted in ((181.45, 'pass'), (181.55, 'fail')):
        said = final_check.check_bracelet_size(metal, checklist.expected(order, [], built_length_mm=got))
        assert [r.status for r in said] == [wanted], (got, said)


def test_a_bangle_is_read_round_its_inside():
    tube = m3d.Manifold.cylinder(6, 32, 32, 512, True) - m3d.Manifold.cylinder(8, 30, 30, 512, True)
    got = final_check.inside_perimeter(seats.manifold_to_trimesh(tube))
    assert got is not None and abs(got - 60 * math.pi) <= 0.3, got


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
