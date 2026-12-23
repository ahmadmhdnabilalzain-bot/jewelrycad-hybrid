"""bench.skin: the chart of a turned skin, and the lines and sections it hands to the ornament tools."""
import numpy as np
import pytest

from bench import skin as sk

BANGLE = sk.tube(bore_r=30.0, section_r=4.0)


def test_place_and_read_are_inverses():
    s, v, h = np.array([-20.0, 0.0, 7.5]), np.array([-2.0, 0.0, 3.0]), np.array([0.0, 0.4, -0.3])
    np.testing.assert_allclose(BANGLE.read(BANGLE.place(s, v, h)), np.stack([s, v, h], 1), atol=2e-3)


def test_outer_point_and_top_of_the_tube():
    np.testing.assert_allclose(BANGLE.place(0, 0), [0, 0, 38], atol=1e-3)
    quarter = np.pi * 4 / 2
    np.testing.assert_allclose(BANGLE.place(0, quarter), [0, 4, 34], atol=2e-3)
    np.testing.assert_allclose(BANGLE.normal(0, quarter), [0, 1, 0], atol=2e-3)


def test_line_lies_on_the_skin_with_outward_normals():
    line = BANGLE.line([(-6, 0), (0, 2), (6, 0)])
    assert np.abs(BANGLE.read(line.points)[:, 2]).max() < 2e-3
    assert np.allclose(np.linalg.norm(line.normals, axis=1), 1)
    assert np.diff(line.at_mm).max() <= sk.LINE_STEP_MM + 1e-3


def test_hit_finds_the_skin_and_misses_beside_it():
    origin = np.array([0.0, 0.0, 500.0])
    hit, miss = BANGLE.hit(origin, np.array([[0.0, 2.0, -462.0], [0.0, 60.0, -462.0]]))
    assert abs(BANGLE.read(hit)[2]) < 1e-3 and hit[2] > 35
    assert np.isnan(miss).all()


def test_section_is_a_closed_solid_where_the_chart_says():
    part = BANGLE.section(-8, 12)
    mesh = part.to_mesh()
    points = np.asarray(mesh.vert_properties)[:, :3]
    s, _, h = BANGLE.read(points).T
    assert s.min() == pytest.approx(-8, abs=.01) and s.max() == pytest.approx(12, abs=.01)
    assert h.max() < .01
    want = np.pi * 4 ** 2 * (2 * np.pi * 34) * 20 / BANGLE.girth            # Pappus: area x the centroid's path
    assert part.volume() == pytest.approx(want, rel=.01)


@pytest.mark.parametrize('bad', [lambda: sk.tube(0, 4), lambda: BANGLE.line([(0, 0)]),
                                 lambda: BANGLE.section(0, BANGLE.girth + 1),
                                 lambda: sk.Skin([(10, -1), (11, 0), (10, 1)]).place(0, 9)])
def test_bad_input_raises(bad):
    with pytest.raises(ValueError):
        bad()
