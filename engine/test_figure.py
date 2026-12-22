"""engine/bench forms and figure: the clay solids, landmarks on a photo, lines laid on the clay, inner lines compared.

    python test_figure.py           # from engine/, no Blender, no network, under two minutes
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image

from bench import camera, figure, forms
from bench.forms import Ball, Facets, Half, Limb, Stroke

BORE = 17.35
CAM = camera.Camera(camera._rotation(0.95, 1.9, 0.6), 150.0, 150 * 25.0, 400.0, 380.0, 800, 760)


def raises(make, words: str) -> None:
    try:
        make()
    except ValueError as e:
        assert words in str(e), e
        return
    raise AssertionError(f'no error about: {words}')


def test_a_ball_has_its_size_and_volume():
    m = forms.solid([Stroke(Ball((1, 2, 3), (2, 1.5, 1)))], .08)
    assert m.is_watertight and np.abs(m.extents - [4, 3, 2]).max() < .06, m.extents
    assert abs(m.volume / (4 / 3 * np.pi * 3) - 1) < .02, m.volume


def test_a_bent_limb_keeps_its_thickness():
    a = np.radians(np.linspace(0, 120, 9))
    m = forms.solid([Stroke(Limb(np.c_[5 * np.cos(a), 5 * np.sin(a), 0 * a], .6))], .07)
    v = m.vertices[np.degrees(np.arctan2(m.vertices[:, 1], m.vertices[:, 0])).clip(20, 100) ==
                   np.degrees(np.arctan2(m.vertices[:, 1], m.vertices[:, 0]))]
    r = np.hypot(np.hypot(v[:, 0], v[:, 1]) - 5, v[:, 2])
    assert abs(r - .6).max() < .03, (r.min(), r.max())


def test_blend_fills_and_a_narrow_one_stays_crisp():
    two = lambda b: forms.solid([Stroke(Ball((0, 0, 0), (1, 1, 1))), Stroke(Ball((1.4, 0, 0), (1, 1, 1)), blend=b)], .08)
    soft, crisp = two(.6), two(.12)
    waist = lambda m: np.abs(m.vertices[np.abs(m.vertices[:, 0] - .7) < .05][:, 2]).max()
    assert waist(soft) > waist(crisp) + .05, (waist(soft), waist(crisp))
    assert waist(crisp) < np.sqrt(1 - .49) + .06, waist(crisp)


def test_cut_and_keep_take_metal_away():
    whole = [Stroke(Ball((0, 0, 0), (2, 2, 2)))]
    full = forms.solid(whole, .09).volume
    groove = forms.solid(whole + [Stroke(Limb([(-1, 0, 2), (1, 0, 2)], .3), 'cut', .2)], .09)
    top = groove.vertices[np.hypot(groove.vertices[:, 0], groove.vertices[:, 1]) < .12][:, 2].max()
    assert groove.volume < full and abs(top - 1.7) < .09, top
    half = forms.solid(whole + [Stroke(Half((0, 0, 0), (0, 0, 1), [[-3] * 3, [3] * 3]), 'keep', .2)], .09)
    assert abs(half.volume / full - .5) < .03, half.volume / full


def prism(angle: float, edge: float) -> Facets:
    """A long roof along Y whose ridge (at the origin, pointing up) has `angle` degrees between its two planes."""
    a = np.radians(angle / 2)
    planes = [((0, 0, 0), (s * np.cos(a), 0, np.sin(a))) for s in (1, -1)]
    planes += [((0, 0, -1.6), (0, 0, -1)), ((0, 1, 0), (0, 1, 0)), ((0, -1, 0), (0, -1, 0))]
    return Facets(planes, edge, [[-4] * 3, [4] * 3])


def ridge_radius(m, angle: float, edge: float) -> float:
    """The radius of the ridge, read back from the solid: a circle through its vertices near the middle of the roof."""
    v = m.vertices[np.abs(m.vertices[:, 1]) < .5]
    middle = -edge / np.sin(np.radians(angle / 2))                              # of the circle the design asks for
    turn = np.degrees(np.abs(np.arctan2(v[:, 0], v[:, 2] - middle)))
    v = v[turn < .7 * (90 - angle / 2)][:, [0, 2]]
    k = np.linalg.lstsq(np.c_[2 * v, np.ones(len(v))], (v ** 2).sum(1), rcond=None)[0]
    return float(np.sqrt(k[2] + k[:2] @ k[:2]))


def test_a_faceted_edge_keeps_the_radius_it_was_given():
    # not 120 degrees at 0.08: its arc stands 0.012 mm off the sharp corner, less than half a grid step tells apart
    for angle, edge in ((60, .05), (70, .08), (70, .15), (90, .08), (90, .15), (120, .15)):
        got = ridge_radius(forms.solid([Stroke(prism(angle, edge))], .03), angle, edge)
        assert abs(got - edge) < .012, (angle, edge, got)


def test_a_faceted_form_is_flat_and_can_cut():
    m = forms.solid([Stroke(prism(90, .1))], .04)
    side = m.vertices[(m.vertices[:, 0] > .3) & (m.vertices[:, 0] < 1.2) & (np.abs(m.vertices[:, 1]) < .7) & (m.vertices[:, 2] > -1.3)]
    assert np.abs(side[:, 0] + side[:, 2]).max() < .004, np.abs(side[:, 0] + side[:, 2]).max()
    assert abs(m.volume / (2 * 1.6 ** 2) - 1) < .03, m.volume                      # sharp, less its edges
    ball = [Stroke(Ball((0, 0, 0), (1.5, 1.5, 1.5)))]
    cut, kept = (forms.solid(ball + [Stroke(prism(90, .1), op, .05)], .06).volume for op in ('cut', 'keep'))
    assert abs(cut + kept - forms.solid(ball, .06).volume) < .15, (cut, kept)
    raises(lambda: forms.solid([Stroke(Facets(prism(90, .1).planes[:2], .1, [[-4] * 3, [4] * 3]))], .06), '3 to 16 planes')
    raises(lambda: forms.solid([Stroke(prism(90, .9))], .06), 'no room for edges')


def test_a_faceted_form_comes_from_its_corners():
    corners = [(x, y, z) for x in (0, 2) for y in (0, 1.5) for z in (0, 1)]
    form = Facets.around(corners, .1)
    assert len(form.planes) == 6, len(form.planes)
    m = forms.solid([Stroke(form)], .05)
    assert np.abs(m.bounds - [[0, 0, 0], [2, 1.5, 1]]).max() < .01, m.bounds
    gap = form.distance(np.array([[3.0, 2.5, .5], [3, .7, .5], [1, .7, .5]]))    # past an edge, past a face, inside
    assert np.abs(gap - [np.hypot(1.1, 1.1) - .1, 1, -.5]).max() < 1e-6, gap
    raises(lambda: Facets.around(corners[:3], .1), 'enclose no faceted form')


def test_what_cannot_be_cast_or_built_is_refused():
    raises(lambda: forms.solid([Stroke(Ball((0, 0, 0), (1, 1, 1))), Stroke(Ball((4, 0, 0), (1, 1, 1)))], .09), '2 separate')
    raises(lambda: forms.solid([Stroke(Limb([(0, 0, 0), (1, 0, 0)], [.5, 0.0]))], .09), 'thick at point 1')
    raises(lambda: forms.solid([Stroke(Limb([(0, 0, 0), (0, 2, 0)], .5))], .09), 'own `side`')
    raises(lambda: forms.solid([Stroke(Ball((0, 0, 0), (1, 1, 1)), 'cut')], .09), 'nothing is added')
    raises(lambda: forms.solid([Stroke(Ball((0, 0, 0), (1, 1, 1)))], .3), 'too coarse')
    raises(lambda: forms.solid([Stroke(Ball((0, 0, 0), (40, 40, 40)))], .05), 'grid cells')


def test_place_returns_the_point_behind_a_pixel():
    p = np.array([3.0, 4.5, 11.0])
    px = CAM.project(p)[0]
    for k, v in zip('xyz', p):
        assert np.linalg.norm(figure.place(CAM, px, **{k: v}) - p) < 1e-6
    raises(lambda: figure.place(CAM, px, x=1, y=2), 'exactly one')
    raises(lambda: figure.place(CAM, (5, 5), r=2.0), 'passes the cylinder')


def test_pose_finds_a_turned_head():
    model = dict(nose=(1.6, 0, -.4), eyeL=(1, .5, .1), eyeR=(1, -.5, .1), earL=(-.2, .8, 1.1), earR=(-.2, -.8, 1.1), chin=(1.2, 0, -1))
    turn = np.array([[np.cos(.5), np.sin(.5), 0], [-np.sin(.5), np.cos(.5), 0], [0, 0, 1]])
    at = np.array([2.0, 1.0, 12.0])
    px = {n: tuple(CAM.project(at + 2.0 * np.array(v) @ turn)[0]) for n, v in model.items()}
    q = figure.pose(CAM, model, px, near=at + .3, start=(0, 0, 20))
    assert max(q.miss_px.values()) < 1.0, q.miss_px
    off = np.array([(q(v) - (at + 2 * np.array(v) @ turn)) @ CAM.rot.T for v in model.values()])
    assert np.abs(off[:, :2]).max() < .06, off                                 # in the picture's plane: exact
    assert np.abs(off[:, 2]).max() < .6, off                                   # its depth is only as good as `near`
    raises(lambda: figure.pose(CAM, model, dict(nose=(1, 1)), at), '5 landmarks')


def test_a_photo_line_lies_on_the_clay_and_cuts_there():
    clay = [Stroke(Ball((0, 0, 0), (3, 3, 3)))]
    px = [CAM.project(np.zeros(3))[0] + d for d in ((-25, 0), (0, 8), (25, 0))]
    line = figure.on_surface(CAM, clay, px)
    assert np.abs(np.linalg.norm(line, axis=1) - 3).max() < 2e-3
    assert np.abs(CAM.project(line)[0] - px).max() < .01
    raises(lambda: figure.on_surface(CAM, clay, [(20, 20)]), 'beside the clay')
    m = forms.solid(clay + [Stroke(Limb(line, .25), 'cut', .15)], .08)
    rep = figure.compare_lines(Image.new('RGB', (800, 760)), CAM, m, dict(cut=px))
    assert rep['lines']['cut']['mean_mm'] < .3, rep['lines']
    far = figure.compare_lines(Image.new('RGB', (800, 760)), CAM, m, dict(cut=[np.add(p, (0, -45)) for p in px]))
    assert far['lines']['cut']['mean_mm'] > 2 * rep['lines']['cut']['mean_mm'], far['lines']


def test_an_opening_has_the_photos_outline():
    c = CAM.project(np.zeros(3))[0]
    square = [c + d for d in ((-20, -20), (20, -20), (20, 20), (-20, 20))]
    m = forms.solid([Stroke(Ball((0, 0, 0), (3, 3, 3))), Stroke(figure.through(CAM, square, [[-5] * 3, [5] * 3]), 'cut', .02)], .08)
    hole = ~np.isfinite(figure.see(CAM, m, 1).depth)
    i, j = np.nonzero(hole[int(c[1]) - 40:int(c[1]) + 40, int(c[0]) - 40:int(c[0]) + 40])
    assert abs(np.ptp(i) - 40) <= 3 and abs(np.ptp(j) - 40) <= 3, (np.ptp(i), np.ptp(j))
    raises(lambda: figure.through(CAM, square[:2], [[-5] * 3, [5] * 3]), 'three corners')


def test_landmarks_are_measured_in_mm():
    p = (0.0, 0.0, 0.0)
    px = CAM.project(np.array(p))[0]
    assert abs(figure.landmark_table(CAM, dict(eye=p), dict(eye=px + [25, 0]))['eye'] - 1) < .01
    raises(lambda: figure.landmark_table(CAM, {}, dict(eye=px)), "no ['eye']")


def test_the_camera_comes_back_from_the_two_rims():
    true = camera.Camera(camera._rotation(1.05, 2.0, .5), 150.0, 150 * 25.0, 400.0, 400.0, 800, 800)
    a, w = np.radians(np.arange(0, 360, 20)), 2.5
    rim = lambda y, r=BORE / 2, b=a: np.stack([r * np.sin(b), 0 * b + y, r * np.cos(b)], 1)
    band = forms.solid([Stroke(forms.Shape(lambda p: np.maximum(np.abs(p[:, 1]) - w, np.abs(np.hypot(p[:, 0], p[:, 2]) - 9.4) - .75),
                                           [[-10.2, -w, -10.2], [10.2, w, 10.2]]))], .09)
    mask = np.isfinite(figure.see(true, band, 1).depth)
    near, far = true.project(rim(w))[0], true.project(rim(-w))[0]
    cam = figure.ring_from_rims(mask, BORE, near, far)[0]
    assert cam.band['rim_px'] < 3, cam.band
    tilt = np.degrees(np.arccos(np.clip(abs(cam.rot[2] @ [0, 1, 0]), -1, 1)))
    want = np.degrees(np.arccos(abs(true.rot[2] @ [0, 1, 0])))
    assert abs(tilt - want) < 4, (tilt, want)
    raises(lambda: figure.ring_from_rims(mask, BORE, near[:3], far), 'at least 6')


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed')
    sys.exit(0)
