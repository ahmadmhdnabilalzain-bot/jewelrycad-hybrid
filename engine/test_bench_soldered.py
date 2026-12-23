"""bench.soldered: what lays on the skin stands as high as said, casts as one with it, and bad input is refused."""
import manifold3d as m3d
import numpy as np
import pytest
from scipy.spatial import cKDTree

from bench import skin as sk
from bench import soldered as so
from bench.clay import Line

SKIN = sk.tube(bore_r=30.0, section_r=4.0)
BODY = SKIN.section(-9.0, 9.0)
PATH = [(-6.0, 0.5), (0.0, 1.6), (6.0, 0.5)]


def heights(metal):
    """(s, v, h) of the mesh's points."""
    return SKIN.read(np.asarray(metal.to_mesh().vert_properties)[:, :3])


def closed_and_one(metal):
    assert metal.status() == m3d.Error.NoError and metal.volume() > 0
    assert len(metal.decompose()) == 1


@pytest.mark.parametrize('kind, d', [('plain', 0.25), ('plain', 0.6), ('twist', 0.46), ('twist', 0.8),
                                     ('grain', 0.4), ('grain', 0.8)])
@pytest.mark.parametrize('sink', [None, 0.35, 0.6])
def test_height_over_the_skin_and_one_body(kind, d, sink):
    sink = so.SINK[kind][0] if sink is None else sink          # None: the lowest allowed, where gaps would open
    wire = so.lay(SKIN.line(PATH), d, kind, sink)
    h = heights(wire)[:, 2]
    assert h.max() == pytest.approx((1 - sink) * d, abs=0.02)
    assert h.min() == pytest.approx(-sink * d, abs=0.04)       # a twist's underside waves with its turns
    metal = so.join(BODY, [wire])
    closed_and_one(metal)
    assert metal.genus() == 0                                  # no tunnel between the line and the skin
    assert metal.volume() > BODY.volume()


def test_plain_wire_is_round_not_twelve_sided():
    line = SKIN.line([(-4, 0), (4, 0)])
    points = np.asarray(so.lay(line, 0.8).to_mesh().vert_properties)[:, :3]
    middle = SKIN.place(np.linspace(-4, 4, 2000), 0, 0.15 * 0.8)            # the wire's middle line
    off = cKDTree(middle).query(points)[0]
    assert off.min() > 0.397 and off.max() < 0.403


@pytest.mark.parametrize('kind', so.KINDS)
def test_closed_line(kind):
    ring = SKIN.line([(-3, 0), (0, 2), (3, 0), (0, -2)], closed=True)
    wire = so.lay(ring, 0.6, kind)
    closed_and_one(wire)
    closed_and_one(so.join(BODY, [wire]))


@pytest.mark.parametrize('kind', ['plain', 'twist'])
def test_run_out_ends_in_the_skin(kind):
    wire = so.lay(SKIN.line(PATH), 0.6, kind, run_out_mm=1.5)
    p = heights(wire)
    assert p[np.abs(p[:, 0]) > 5.95, 2].max() < 0.12           # the ends are down at the skin
    assert p[np.abs(p[:, 0]) < 1, 2].max() == pytest.approx(0.65 * 0.6, abs=0.02)
    closed_and_one(so.join(BODY, [wire]))


def test_several_lines_join_and_a_clay_line_works():
    wires = [so.lay(SKIN.line([(-7, v), (7, v)]), 0.7, 'twist') for v in (-2.0, 2.0)]
    s = np.linspace(-4, 4, 200)
    clay = Line(SKIN.place(s, 0 * s), SKIN.normal(s, 0 * s))   # as clay.trace_line returns them
    metal = so.join(BODY, [*wires, so.lay(clay, 0.6, 'grain')])
    closed_and_one(metal)


@pytest.mark.parametrize('args, words', [
    ({'wire_mm': 0.2}, 'casting floor'),
    ({'wire_mm': 0.4, 'kind': 'twist'}, 'casting floor'),
    ({'wire_mm': 0.35, 'kind': 'grain'}, 'casting floor'),
    ({'wire_mm': 0.5, 'sink': 0.1}, 'floats'),
    ({'wire_mm': 0.5, 'sink': 0.8}, 'vanishes'),
    ({'wire_mm': 0.5, 'sink': 0.25, 'kind': 'twist'}, 'floats'),
    ({'wire_mm': 0.5, 'kind': 'braid'}, 'one of'),
    ({'wire_mm': 0.5, 'kind': 'grain', 'run_out_mm': 1}, 'open ends'),
    ({'wire_mm': 0.5, 'run_out_mm': 20}, 'half the line')])
def test_refuses_bad_input(args, words):
    with pytest.raises(ValueError, match=words):
        so.lay(SKIN.line(PATH), **args)


def test_refuses_a_line_shorter_than_its_thickness():
    with pytest.raises(ValueError, match='too short'):
        so.lay(SKIN.line([(0, 0), (0.5, 0)]), 0.6)


def test_join_names_what_floats():
    other = sk.tube(bore_r=31.0, section_r=4.0)                # a line made on another skin: 1 mm above this one
    with pytest.raises(ValueError, match='floats'):
        so.join(BODY, [so.lay(other.line(PATH), 0.5)])


def test_join_refuses_a_line_off_the_section_a_buried_one_and_a_body_in_two():
    with pytest.raises(ValueError, match='floats'):
        so.join(BODY, [so.lay(SKIN.line([(11, 0), (15, 0)]), 0.6, 'grain')])
    deep = m3d.Manifold.sphere(0.3, 24).translate(SKIN.place(0, 0, -2).tolist())
    with pytest.raises(ValueError, match='vanishes'):
        so.join(BODY, [deep])
    apart = SKIN.section(-9, -3) + SKIN.section(3, 9)
    with pytest.raises(ValueError, match='not one body'):
        so.join(apart, [so.lay(SKIN.line([(4, 0), (8, 0)]), 0.6)])
