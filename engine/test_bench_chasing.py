"""bench.chasing: cuts that are deep at the stem and gone at the tip, measured on the solid that comes out.

    cd engine && uv run --with pytest python -m pytest -q test_bench_chasing.py
    cd engine && uv run --with pytest python test_bench_chasing.py ../agent/skills/pictures/chasing.png

The second line draws the skill page's picture (Blender).
"""
import sys
import tempfile
import time

import manifold3d as m3d
import numpy as np
import pytest

import repair
from bench import clay
from bench import skin as sk
from bench.camera import facing
from bench.chasing import Stroke, chase, seen
from bench.clay import Line

TUBE = sk.tube(bore_r=30.0, section_r=4.0)
STRAIGHT = TUBE.line([(-5, 0), (0, 0), (5, 0)])
PITCH, CURL_R = 8.2, 2.55                     # the scroll band: mm between two curls, radius of a curl


@pytest.fixture(scope='module')
def bar():
    return TUBE.section(-8, 8)


def height(metal, s, v=0.0):
    """Of the metal over the bare tube, by a ray of the test's own."""
    foot, n = TUBE.place(s, v), TUBE.normal(s, v)
    hit = metal.ray_cast(tuple(foot + 2 * n), tuple(foot - 2 * n))[0]
    return 2 - 4 * hit.distance


def one_closed(metal):
    return metal.status() == m3d.Error.NoError and len(metal.decompose()) == 1 and metal.genus() == 0


# ---------------------------------------------------------------- the worked example: a running scroll with leaves

def scroll(centre, up):
    a = np.radians(np.linspace(170, -420, 24))
    r = CURL_R * np.linspace(1, .23, 24)
    way = [(centre - PITCH + .9, -CURL_R), (centre - PITCH * .62, -CURL_R * .93), *zip(centre + r * np.cos(a), r * np.sin(a))]
    return np.array([(s, up * v) for s, v in way])


def leaf(stem, share, side, turn, length):
    """From beside the stem at `share` of its length, leaving it at `turn` degrees and curling back to it."""
    sv = TUBE.read(TUBE.line(stem).points)[:, :2]
    i = int(share * (len(sv) - 1))
    ahead = sv[i + 3] - sv[i - 3]
    ahead /= np.linalg.norm(ahead)
    out = side * np.array([-ahead[1], ahead[0]])
    points = [sv[i] + .78 * out]
    for k in range(4):
        a = np.radians(turn - 16 * k)
        points.append(points[-1] + length / 4 * (np.cos(a) * ahead + np.sin(a) * out))
    return points


def band(curls):
    strokes = []
    for k in range(curls):
        up = 1 if k % 2 == 0 else -1
        stem = scroll((k - (curls - 1) / 2) * PITCH + .6, up)
        strokes.append(Stroke(TUBE.line(stem), width=.75, depth=.48, rise=.5, rise_width=1.35, rise_along=[1, 1, .9, .75, .7]))
        for share, side, turn, length in ((.10, 1, 24, 3.0), (.13, 1, 66, 2.5), (.13, -1, 8, 2.6), (.11, -1, 30, 1.4)):
            strokes.append(Stroke(TUBE.line(leaf(stem, share, side * up, turn, length)), width=.5, depth=.4, section='round',
                                  rise=.42, rise_width=1.15, rise_along=[.8, 1, .9, .5, .1]))
    return strokes


# ---------------------------------------------------------------- depth

@pytest.mark.parametrize('section', ['v', 'round'])
def test_a_stem_stroke_is_deep_at_the_stem_half_in_the_middle_and_gone_at_the_tip(bar, section):
    stroke = Stroke(STRAIGHT, width=.7, depth=.45, section=section)
    cut = chase(bar, [stroke])
    assert one_closed(cut)
    assert height(cut, -4) == pytest.approx(-.45, abs=.02)
    assert height(cut, .5) == pytest.approx(-.225, abs=.02)
    assert height(cut, 4.9) == pytest.approx(0, abs=.02)
    stem, middle, tip = seen(cut, stroke)
    assert stem == pytest.approx(.435, abs=.03) and middle == pytest.approx(.24, abs=.04) and tip < .03


def test_a_punch_leaves_a_round_floor_where_a_graver_leaves_a_v(bar):
    v, punch = (chase(bar, [Stroke(STRAIGHT, .8, .4, section=s, along='even')]) for s in ('v', 'round'))
    assert height(v, 0, .2) == pytest.approx(-.2, abs=.02)
    assert height(punch, 0, .2) == pytest.approx(-.4 * np.sqrt(.75), abs=.02)
    assert height(v, 0, .45) == pytest.approx(0, abs=.01) and height(punch, 0, .45) == pytest.approx(0, abs=.01)


def test_swell_even_and_explicit_mm(bar):
    swell = chase(bar, [Stroke(STRAIGHT, .6, .4, along='swell')])
    assert height(swell, 0) == pytest.approx(-.4, abs=.02) and height(swell, -4.9) > -.06 and height(swell, 4.9) > -.06
    even = chase(bar, [Stroke(STRAIGHT, .6, .3, along='even')])
    assert [height(even, s) for s in (-4, 0, 4)] == pytest.approx([-.3] * 3, abs=.02)
    listed = chase(bar, [Stroke(STRAIGHT, .6, [.1, .4, .2])])
    assert [height(listed, s) for s in (-2.5, 0, 2.5)] == pytest.approx([-.25, -.4, -.3], abs=.02)


# ---------------------------------------------------------------- rise

def test_the_motif_stands_off_the_ground_and_the_cut_is_as_deep_on_it(bar):
    stroke = Stroke(STRAIGHT, .6, .35, rise=.4, rise_width=2.0, along='even')
    metal = chase(bar, [stroke])
    assert one_closed(metal)
    assert height(metal, 0) == pytest.approx(.4 - .35, abs=.02)
    assert height(metal, 0, .5) == pytest.approx(.4 * .75, abs=.03)
    assert height(metal, 0, 1.2) == pytest.approx(0, abs=.01), 'the ground beside it is untouched'


def test_a_swelling_beside_the_cut_lies_on_the_side_that_was_asked(bar):
    metal = chase(bar, [Stroke(STRAIGHT, .4, .3, rise=.4, rise_width=1.6, rise_side='left', along='even')])
    assert height(metal, 0, .8) == pytest.approx(.4, abs=.03)              # drawn towards +s, seen from outside: left is +v
    assert height(metal, 0, -.8) == pytest.approx(0, abs=.01)
    assert height(metal, 0) < -.2


def test_a_vein_is_cut_into_the_leaf_another_stroke_raised(bar):
    body = Stroke(STRAIGHT, .5, 0, rise=.5, rise_width=2.4, along='even')
    vein = Stroke(TUBE.line([(-3, .1), (3, .1)]), .5, .3, along='even')
    metal = chase(bar, [vein, body])
    assert height(metal, 0, .1) == pytest.approx(.5 - .3, abs=.03)


# ---------------------------------------------------------------- many strokes

def test_a_scroll_band_is_one_closed_body_with_fading_depth():
    strokes = band(3)
    metal = chase(TUBE.section(-17, 17), strokes)
    assert one_closed(metal)
    stem, middle, tip = seen(metal, strokes[0])
    assert stem > .2 and .1 < middle < stem and tip < .03


def test_eighty_strokes_on_a_whole_bangle_in_seconds():
    strokes = band(16)
    assert len(strokes) == 80
    start = time.monotonic()
    metal = chase(TUBE.section(0, TUBE.girth), strokes)
    assert time.monotonic() - start < 40
    assert metal.status() == m3d.Error.NoError and len(metal.decompose()) == 1 and metal.genus() == 1       # the wrist hole


def test_a_closed_line_and_a_mesh_in_a_mesh_out(bar):
    a = np.linspace(0, 2 * np.pi, 13)[:-1]
    ring = TUBE.line(np.stack([2 * np.cos(a), 2 * np.sin(a)], 1), closed=True)
    metal = chase(repair.from_manifold(bar), [Stroke(ring, .5, .3, along='even')])
    assert metal.is_watertight and metal.body_count == 1
    solid = repair.to_manifold(metal)
    assert [height(solid, 2 * np.cos(q), 2 * np.sin(q)) for q in (0, 2, 4)] == pytest.approx([-.3] * 3, abs=.03)


def test_a_line_traced_on_clay_cuts_the_finished_solid():
    step = .08
    g = clay._grid(np.array([[-4.0] * 3, [4.0] * 3]), step)
    p = np.stack(np.meshgrid(*(g.lo[k] + np.arange(g.shape[k]) * step for k in range(3)), indexing='ij'), -1)
    ball = clay.Clay((np.linalg.norm(p, axis=-1) - 4).astype(np.float32), g.lo, step)
    line = clay.trace_line(ball, facing((400, 400), 1 / 40, (200, 200)), [(120, 200), (160, 170), (240, 230), (280, 200)])
    metal = chase(clay.finish(ball)[0], [Stroke(line, .6, .4)])
    assert metal.is_watertight and metal.body_count == 1
    k = len(line.points) // 10
    floor = repair.to_manifold(metal).ray_cast(tuple(line.points[k] * 1.5), (0, 0, 0))[0].position
    assert 4 - np.linalg.norm(floor) == pytest.approx(.4, abs=.04)


# ---------------------------------------------------------------- what is refused

def circle(r):
    a = np.linspace(0, 1.6 * np.pi, 20)
    return TUBE.line(np.stack([r * np.cos(a), r * np.sin(a)], 1))


@pytest.mark.parametrize('stroke, words', [
    (Stroke(STRAIGHT, .2, .2), 'CD-040'),
    (Stroke(STRAIGHT, .5, .1), 'reads as flat'),
    (Stroke(STRAIGHT, .9, .7), 'give the stroke a `rise`'),
    (Stroke(STRAIGHT, .35, .45), 'deeper than wide'),
    (Stroke(STRAIGHT, .8, .3, rise=.9, rise_width=3), 'CD-041'),
    (Stroke(STRAIGHT, .5, 0), 'does nothing'),
    (Stroke(STRAIGHT, .5, .3, section='u'), 'section'),
    (Stroke(STRAIGHT, .5, .3, along='fade'), 'profile'),
    (Stroke(STRAIGHT, .5, .3, along=[1, 2]), 'from 0 to 1'),
    (Stroke(STRAIGHT, float('nan'), .3), 'width'),
    (Stroke(circle(.3), .7, .4, along='even'), 'folds over itself'),
    (Stroke(TUBE.line([(-4, -1), (3, 1), (3, -1), (-4, 1)]), .5, .3, along='even'), 'runs into itself'),
    (Stroke(TUBE.line([(0, 0), (12, 0)]), .5, .3), 'off the metal'),
    (Stroke(Line(STRAIGHT.points + [0, 0, 1], STRAIGHT.normals), .5, .3), 'off the metal'),
    (Stroke(Line(STRAIGHT.points[:, :2], STRAIGHT.normals), .5, .3), 'outward normal'),
])
def test_bad_strokes_are_refused_in_plain_words(bar, stroke, words):
    with pytest.raises(ValueError, match=words):
        chase(bar, [stroke])


def test_a_cut_that_leaves_too_thin_a_wall_is_refused_and_a_rise_saves_it(bar):
    inside = sk.tube(bore_r=30.9, section_r=3.1).section(-9, 9)            # 0.9 mm of wall
    hollow = bar - inside
    with pytest.raises(ValueError, match='0.6 must stay'):
        chase(hollow, [Stroke(STRAIGHT, .6, .4)])
    assert chase(hollow, [Stroke(STRAIGHT, .6, .4, rise=.3, rise_width=1.6)]).volume() > 0


def test_a_cut_along_the_edge_of_a_plate_is_refused():
    plate = m3d.Manifold.cube((20, 4, 3), True).translate((0, 0, -1.5))
    x = np.linspace(-6, 6, 60)
    at = lambda y: Line(np.stack([x, 0 * x + y, 0 * x], 1), np.tile([0.0, 0, 1], (60, 1)))
    with pytest.raises(ValueError, match='beside'):
        chase(plate, [Stroke(at(1.7), .5, .3)])
    assert one_closed(chase(plate, [Stroke(at(0), .5, .3)]))


def test_every_fault_is_named_at_once(bar):
    with pytest.raises(ValueError) as e:
        chase(bar, [Stroke(STRAIGHT, .2, .2, name='vein'), Stroke(STRAIGHT, .5, .3), Stroke(STRAIGHT, .5, .1)])
    assert 'stroke 1 (vein)' in str(e.value) and 'stroke 3' in str(e.value) and 'stroke 2' not in str(e.value)


def test_two_bodies_or_no_strokes_are_refused(bar):
    with pytest.raises(ValueError, match='separate bodies'):
        chase(bar + m3d.Manifold.cube((1, 1, 1)), [Stroke(STRAIGHT, .5, .3)])
    with pytest.raises(ValueError, match='no strokes'):
        chase(bar, [])


def draw(path):
    """The band polished, as a photo shows it, over the same metal matt under one low light."""
    from PIL import Image

    from bench import look
    metal = repair.from_manifold(chase(TUBE.section(-17, 17), band(3)))
    cam = facing((1300, 400), 28 / 1300, (650, 200))
    with tempfile.TemporaryDirectory() as tmp:
        shots = [look.render(metal, [], cam, tmp + '/a', views=('photo',), size=1300)['photo'],
                 look.raking(metal, cam, tmp + '/b', clock=10, above_deg=24, views=('photo',), size=1300)['photo']]
        shots = [look.on_white(s) for s in shots]
    sheet = Image.new('RGB', (1300, 820), 'white')
    for k, shot in enumerate(shots):
        sheet.paste(shot, (0, 420 * k))
    sheet.resize((1000, 631), Image.LANCZOS).quantize(128).save(path, optimize=True)


if __name__ == '__main__':
    draw(sys.argv[1])
