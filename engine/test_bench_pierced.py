"""bench.pierced: openings that cast, solid places where asked, a bent sheet that stays one watertight body.
Run: python engine/test_bench_pierced.py"""
import numpy as np
import shapely
from bench import pierced
from shapely.geometry import Point, Polygon

EDGE = pierced.closed_curve([(6, 0), (0, 8), (-6, 0), (0, -8)])


def test_openings_cast_and_keep_the_rim_and_the_seats_solid():
    holes = pierced.openings(EDGE, pitch=1.35, web=0.28, rim=0.5, keep_out=[(0, 0, 1.0)])
    assert len(holes) > 50
    edge = Polygon(EDGE)
    seat = Point(0, 0).buffer(1.0)
    for h in holes:
        assert 2 * shapely.maximum_inscribed_circle(h, 0.01).length >= pierced.HOLE_MIN
        assert edge.buffer(-0.49).contains(h)
        assert h.intersection(seat).area < 0.01
    gaps = [a.distance(b) for i, a in enumerate(holes) for b in holes[i + 1:]]
    assert min(gaps) >= pierced.WEB_MIN - 0.005


def test_the_same_seed_gives_the_same_sheet():
    a, b = (pierced.openings(EDGE, 1.35, 0.28, 0.5, seed=3) for _ in range(2))
    assert shapely.equals_exact(a, b, 1e-9).all()


def test_what_cannot_be_cast_is_refused():
    for pitch, web in ((1.35, 0.2), (0.6, 0.28)):
        try:
            pierced.openings(EDGE, pitch, web, rim=0.5)
        except ValueError:
            continue
        raise AssertionError(f'pitch {pitch}, web {web} was not refused')


def test_the_bent_sheet_is_one_body_with_its_front_on_the_pillow():
    pillow = pierced.Pillow(EDGE, rise=1.8, roll=3.0)
    metal = pierced.bend(pierced.sheet(EDGE, pierced.openings(EDGE, 1.35, 0.28, 0.5), 0.5), pillow)
    assert len(metal.decompose()) == 1
    v = np.asarray(metal.to_mesh().vert_properties)[:, :3]
    under = v[:, 2] - pillow.height(v[:, :2])
    assert np.all((under > -0.5 - 0.02) & (under < 0.02))
    assert abs(v[:, 2].max() - 1.8) < 0.02
    assert np.allclose(pillow.normal(0, 0), [0, 0, 1])
    assert pillow.normal(5.0, 0)[0] > 0.2          # the right side faces right


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
    print('ok')
