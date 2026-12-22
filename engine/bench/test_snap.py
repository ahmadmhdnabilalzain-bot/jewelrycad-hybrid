"""uv run python engine/bench/test_snap.py — snapping on rendered wires whose middle and width are known."""
from __future__ import annotations

import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, snap, trace, wires

SIZE = 900
SUPER = 4                    # the render is drawn this much larger and averaged down
PPM = 80                     # px per mm
GOLD, SHADE, SHINE = (214, 160, 130), (110, 60, 45), (255, 250, 240)


def _camera(tilt_deg=(0.0, 0.0), look_at=(0.0, 0.0, 0.0)) -> camera.Camera:
    rot = Rotation.from_euler('xy', tilt_deg, degrees=True).as_matrix()
    q = rot @ np.asarray(look_at, float)
    dist = 200.0
    s = PPM * dist / (dist - q[2])
    return camera.Camera(rot, dist, PPM * dist, SIZE / 2 - q[0] * s, SIZE / 2 + q[1] * s, SIZE, SIZE)


def _loops(chart, wire: wires.Wire, shrink=1.0, shift=0.0) -> np.ndarray:
    """Section ellipses along the wire; shrink and shift (towards one side) draw the shading and the highlight."""
    c = wire.curve()
    p = chart.place(c[:, 0], c[:, 1], c[:, 4])
    up = chart.normal(c[:, 0], c[:, 1])
    side = np.cross(up, np.gradient(p, axis=0))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    a = np.linspace(0, 2 * np.pi, 33)[None, :, None]
    ring = np.cos(a) * (c[:, 2] * shrink)[:, None, None] * side[:, None] + np.sin(a) * (c[:, 3] * shrink)[:, None, None] * up[:, None]
    return p[:, None] + ring + (shift * c[:, 2])[:, None, None] * side[:, None]


def _fill(draw: ImageDraw.ImageDraw, cam, loops: np.ndarray, colour) -> None:
    u = cam.project(loops)[0] * SUPER
    for a, b in pairwise(u):
        for i in range(len(a) - 1):
            draw.polygon([tuple(a[i]), tuple(a[i + 1]), tuple(b[i + 1]), tuple(b[i])], fill=colour)


def render(cam, chart, drawn: list[wires.Wire]) -> Image.Image:
    """A cut-out photo of the wires with a dark flank and a bright stripe inside each."""
    im = Image.new('RGBA', (SIZE * SUPER, SIZE * SUPER))
    d = ImageDraw.Draw(im)
    for w in drawn:
        _fill(d, cam, _loops(chart, w), (*GOLD, 255))
        alpha = im.getchannel('A')
        inner = Image.new('RGBA', im.size)
        _fill(ImageDraw.Draw(inner), cam, _loops(chart, w, 0.45, 0.4), (*SHADE, 255))
        _fill(ImageDraw.Draw(inner), cam, _loops(chart, w, 0.2, -0.25), (*SHINE, 255))
        inner.putalpha(ImageChops.darker(inner.getchannel('A'), alpha))
        im.alpha_composite(inner)
        d = ImageDraw.Draw(im)
    return im.resize((SIZE, SIZE), Image.BOX)


def _errors(s: snap.Snapped, truth: wires.Wire) -> tuple[float, float, float]:
    """(worst and mean distance of the snapped middle from the true one, mm; worst width error, mm)."""
    c = truth.curve()
    dense = np.stack([np.interp(np.linspace(0, len(c) - 1, 8000), np.arange(len(c)), c[:, k]) for k in (0, 1, 2)], 1)
    ok = s.read
    d = np.linalg.norm(s.points[ok][:, None] - dense[None, :, :2], axis=-1)
    true_w = 2 * dense[d.argmin(1), 2]
    return float(d.min(1).max()), float(d.min(1).mean()), float(np.abs(s.width_mm[ok] - true_w).max())


def _arc(n: int = 9, r: float = 3.0) -> np.ndarray:
    a = np.radians(np.linspace(20, 160, n))
    return np.stack([r * np.cos(a), r * np.sin(a) - 2], 1)


def _offset_pixels(cam, chart, wire: wires.Wire, mm: float) -> np.ndarray:
    """A hand trace: points on the wire, all `mm` to one side and each a little unsteady."""
    p = np.asarray(wire.points, float)
    out = p / np.linalg.norm(p - (0, -2), axis=1, keepdims=True) - (0, -2) / np.linalg.norm(p - (0, -2), axis=1, keepdims=True)
    noise = np.random.default_rng(1).normal(0, 0.03, p.shape)
    q = p + mm * out + noise
    return cam.project(chart.place(q[:, 0], q[:, 1]))[0]


def painted(im: Image.Image) -> Image.Image:
    """The same photo as a cut-out that painted the background black and left it opaque."""
    black = Image.new('RGBA', im.size, (0, 0, 0, 255))
    black.alpha_composite(im)
    return black


def check(label: str, cam, chart, truth: wires.Wire, others=(), offset=0.22, ratio=1.0, min_read=0.9,
          limit=(0.03, 0.04), cut=lambda im: im) -> snap.Snapped:
    photo = cut(render(cam, chart, [truth, *others]))
    s = snap.snap(photo, cam, chart, _offset_pixels(cam, chart, truth, offset), height_ratio=ratio)
    worst, mean, width = _errors(s, truth)
    got = s.read.mean()
    print(f'{label}: read {got:.0%}; middle worst {worst:.3f} mm ({worst * PPM:.1f} px), mean {mean:.3f} mm; '
          f'width worst {width:.3f} mm ({width * PPM:.1f} px)')
    assert got >= min_read, s.summary()
    assert worst <= limit[0] and width <= limit[1], (worst, width)
    return s


def test_flat_round_wire() -> None:
    check('flat, round, highlight', _camera(), trace.Flat(), wires.Wire('A', _arc(), 0.7, 0.7))


def test_taper() -> None:
    check('taper 0.9 to 0.45', _camera(), trace.Flat(), wires.Wire('A', _arc(), np.linspace(0.9, 0.45, 9), np.linspace(0.9, 0.45, 9)))


def test_neighbour() -> None:
    truth = wires.Wire('A', _arc(), 0.7, 0.7)
    other = wires.Wire('B', _arc(r=3.0 + 0.95), 0.7, 0.7)           # a gap of 0.25 mm
    s = check('neighbour, gap 0.25 mm', _camera(), trace.Flat(), truth, [other])
    assert np.nanmax(s.width_mm) < 0.8


def test_holes_painted_black() -> None:
    check('background painted black', _camera(), trace.Flat(), wires.Wire('A', _arc(), 0.7, 0.7), cut=painted,
          limit=(0.03, 0.05))


def test_oblique_on_a_finger() -> None:
    chart = trace.Finger(9.66)
    cam = _camera((-40, 0), chart.place(0.0, 0.5))
    check('finger, 40 deg, section 0.70 x 0.92', cam, chart, wires.Wire('A', _arc(), 0.70, 0.92), ratio=0.92 / 0.70,
          limit=(0.04, 0.05))


def test_joint_is_said_not_guessed() -> None:
    truth = wires.Wire('A', _arc(), 0.7, 0.7)
    cross = wires.Wire('X', [(0, -1), (0, 3)], 0.7, 0.7)
    s = check('crossed by another wire', _camera(), trace.Flat(), truth, [cross], min_read=0.6)
    near = np.abs(s.trace_px[:, 0] - SIZE / 2) < 0.3 * PPM
    assert near.any() and not s.read[near].any(), 'the crossing was read'
    assert np.isnan(s.width_mm[~s.read]).all() and np.isnan(s.points[~s.read]).all()


def test_touching_wires_are_not_one_wide_wire() -> None:
    cam, chart = _camera(), trace.Flat()
    truth, other = wires.Wire('A', _arc(), 0.7, 0.7), wires.Wire('B', _arc(r=3.6), 0.7, 0.7)    # they overlap 0.1 mm
    photo = render(cam, chart, [truth, other])
    lines = {w.name: _offset_pixels(cam, chart, w, 0.0) for w in (truth, other)}
    both = snap.snap_all(photo, cam, chart, lines)
    assert not any(s.read.any() for s in both), [s.summary() for s in both]
    assert 'another traced wire' in both[0].summary() and 'Trace within' in both[0].summary()


def test_errors_say_what_to_do() -> None:
    cam, chart = _camera(), trace.Flat()
    photo = render(cam, chart, [wires.Wire('A', _arc(), 0.7, 0.7)])
    empty = snap.snap(photo, cam, chart, [(20, 20), (200, 20)])
    assert not empty.read.any() and 'Trace within' in empty.summary()
    for args, words in [((photo.convert('RGB'), cam, chart, [(20, 20), (200, 20)]), 'cut the piece out'),
                        ((photo.resize((450, 450)), cam, chart, [(20, 20), (200, 20)]), 'camera was fitted'),
                        ((photo, cam, chart, [(20, 20)]), 'at least two')]:
        try:
            snap.snap(*args)
        except ValueError as e:
            assert words in str(e), e
        else:
            raise AssertionError(f'no error for: {words}')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
    print('ok')
