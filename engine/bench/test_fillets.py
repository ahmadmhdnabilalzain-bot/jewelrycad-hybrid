"""bench.fillets: a buried or missing fillet is refused, a real one passes. python -P engine/bench/test_fillets.py"""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]

import manifold3d as m3d
import numpy as np

import seats
from bench import fillets, wires

R = 0.2
JOINT = fillets.Joint('foot', (1.0, 0.5, 0.5))


def piece(post: float = 1.0, fillet_at: float | None = None):
    """A post from x = -1 to post and a foot on y 0..0.5 out to x = 3; the fillet is built for a post ending at fillet_at."""
    body = m3d.CrossSection.square([1 + post, 2]).translate([-1, -0.5]) + m3d.CrossSection.square([3, 0.5])
    if fillet_at is not None:
        body = body + (m3d.CrossSection.square([R, R]) - m3d.CrossSection.circle(R, 96).translate([R, R])).translate([fillet_at, 0.5])
    return seats.manifold_to_trimesh(body.extrude(1))


def test_a_real_fillet_passes():
    turned, r = fillets.hollow(piece(1.0, 1.0), JOINT, R)
    assert 80 < turned < 100 and abs(r - R) < 0.04, (turned, r)
    fillets.check(piece(1.0, 1.0), [JOINT], R)


def test_a_sharp_corner_is_refused():
    assert 'sharp corner' in fillets.problems(piece(1.0), [JOINT], R)[0]


def test_a_fillet_buried_in_a_wider_post_is_refused():
    got = fillets.problems(piece(1.0, 0.6), [JOINT], R)
    assert got and 'sharp corner' in got[0], got
    try:
        fillets.check(piece(1.0, 0.6), [JOINT], R)
    except fillets.FilletError:
        return
    raise AssertionError('a buried fillet went through')


def test_a_fillet_half_buried_is_refused():
    assert fillets.problems(piece(1.0, 0.86), [JOINT], R)


def test_a_wrong_place_is_no_pass():
    assert 'no hollow corner' in fillets.problems(piece(1.0, 1.0), [fillets.Joint('foot', (2.0, 0.5, 0.5))], R)[0]


def test_the_corner_of_a_hole_counts_the_other_way_round():
    plate = m3d.CrossSection.square([6, 6], True)
    sharp = seats.manifold_to_trimesh((plate - m3d.CrossSection.square([3, 3], True)).extrude(1))
    soft = m3d.CrossSection.square([3 - 2 * R, 3 - 2 * R], True).offset(R, m3d.JoinType.Round, 2.0, 96)
    j = fillets.Joint('corner of the hole', (1.5, 1.5, 0.5))
    assert fillets.problems(sharp, [j], R)
    assert not fillets.problems(seats.manifold_to_trimesh((plate - soft).extrude(1)), [j], R)


def test_a_fillet_that_runs_out_in_a_v_is_refused_and_a_blended_one_passes():
    """A foot and a post with rolled edges on top. The fillet is a straight strip up to the top: beside the rolled edges it stands
    alone and leaves Vs. The same as one distance field runs into them."""
    end = fillets.Joint('foot', (1.0, 0.5, 0.5), ends=((1.0, 0.5, 1.0),))

    def soft(x0, x1, y0, y1, r=0.25):
        ball = m3d.Manifold.sphere(r, 48)
        return m3d.Manifold.batch_hull([ball.translate([x, y, z]) for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r) for z in (-1 + r, 1 - r)])
    strip = (m3d.CrossSection.square([R, R]) - m3d.CrossSection.circle(R, 96).translate([R, R])).translate([1.0, 0.5]).extrude(1.9).translate([0, 0, -0.95])
    bars = soft(-1, 1, -1.5, 1.5) + soft(0, 3, -0.5, 0.5) + strip
    got = fillets.problems(seats.manifold_to_trimesh(bars), [end], R)
    assert len(got) == 1 and 'runs out in a V' in got[0], got

    axes = [np.arange(a, b, 0.04) for a, b in ((-1.1, 3.1), (-1.6, 1.6), (-1.1, 1.1))]
    p = np.stack(np.meshgrid(*axes, indexing='ij'), -1)

    def far(lo, hi, r=0.25):
        q = np.abs(p - (np.array(lo) + hi) / 2) - (np.array(hi) - lo) / 2 + r
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
    field = wires.blend(far((-1, -1.5, -1), (1, 1.5, 1)), far((0, -0.5, -1), (3, 0.5, 1)), 1.2 * R)
    assert not fillets.problems(wires.skin(field, [a[0] for a in axes], 0.04), [end], R)


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
            print('ok', name)
