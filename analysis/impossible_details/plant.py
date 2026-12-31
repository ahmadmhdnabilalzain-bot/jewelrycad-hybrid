"""Our own plain pieces drawn by our own renderer, six with one planted fault and three clean twins.

    .venv/bin/python analysis/impossible_details/plant.py      # writes pictures/r1.png .. r9.png

The files carry no hint of what is in them; which is which is in key.md, which a reader is never given.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'engine'))
from bench import look                      # noqa: E402
from bench.camera import Camera             # noqa: E402


def tube(points, r, closed=True):
    p = np.asarray(points, float)
    if closed:
        p = np.vstack([p, p[:1]])
    parts = [trimesh.creation.cylinder(radius=r, segment=[a, b], sections=24) for a, b in zip(p[:-1], p[1:])]
    parts += [trimesh.creation.icosphere(subdivisions=2, radius=r).apply_translation(q) for q in p]
    return trimesh.util.concatenate(parts)


def ellipse(cx, cy, a, b, turn=0.0, n=48, z=0.0, span=(0.0, 2 * np.pi)):
    t = np.linspace(*span, n, endpoint=span[1] - span[0] < 2 * np.pi)
    c, s = np.cos(turn), np.sin(turn)
    x, y = a * np.cos(t), b * np.sin(t)
    return np.stack([cx + c * x - s * y, cy + s * x + c * y, np.full(len(t), z)], 1)


def stood(cx, cy, a, b, turn, n=32):
    """A link on edge: its length lies along `turn` in the picture, its width stands up."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    along = np.array([np.cos(turn), np.sin(turn), 0])
    return np.array([cx, cy, 0]) + np.outer(a * np.cos(t), along) + np.outer(b * np.sin(t), [0, 0, 1])


def brilliant(at, r):
    ring = lambda k, z, off=0: [[k * r * np.cos(a + off), k * r * np.sin(a + off), z * r]
                                for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
    pts = ring(0.55, 0.32) + ring(0.85, 0.2, np.pi / 8) + ring(1.0, 0.0) + [[0, 0, -0.85]]
    m = trimesh.convex.convex_hull(np.array(pts)).apply_translation(at)
    m.metadata['material'] = 'diamond'
    return m


def bracelet(fused: bool, gate: bool):
    """A cable bracelet of 30 links, lying flat and on edge by turns, closed by a lobster clasp at the bottom."""
    out, R, n = [], 28.0, 30
    start = -np.pi / 2
    for i in range(1, n):                                   # place 0 is the clasp's
        a = start + 2 * np.pi * i / n
        x, y, turn = R * np.cos(a), R * np.sin(a), a + np.pi / 2
        if fused and i in (20, 21):
            continue
        out.append(tube(ellipse(x, y, 3.7, 2.4, turn), 0.75) if i % 2 == 0 else tube(stood(x, y, 3.7, 2.4, turn), 0.75))
    if fused:                                               # two flat links run through each other, no link between
        for k in (20.2, 20.8):
            a = start + 2 * np.pi * k / n
            out.append(tube(ellipse(R * np.cos(a), R * np.sin(a), 3.9, 2.5, a + np.pi / 2), 0.75))
    y = -R
    span = (np.radians(35), np.radians(325)) if gate else (0.0, 2 * np.pi)
    body = ellipse(0.4, y, 4.6, 3.0, span=span, n=64)
    out.append(tube(body, 1.05, closed=not gate))
    if gate:
        out.append(tube([body[0], [body[-1][0] - 0.6, body[-1][1] + 0.5, 0]], 0.45, closed=False))
        out.append(tube([[2.0, y - 3.0, 0], [3.2, y - 5.0, 0]], 0.55, closed=False))       # the thumb piece
    out.append(tube(ellipse(-5.3, y, 1.6, 1.6), 0.6))                                      # the swivel ring
    return trimesh.util.concatenate(out), [], (0, 90)


def solitaire(claws, lift=0.0):
    band = tube([[9.5 * np.cos(t), 0, 9.5 * np.sin(t)] for t in np.linspace(0, 2 * np.pi, 90, endpoint=False)], 1.0)
    top, r = 13.2, 3.2
    out = [band, tube(ellipse(0, 0, 2.4, 2.4, z=top - 2.0), 0.55), tube(ellipse(0, 0, 1.7, 1.7, z=10.6), 0.6)]
    for a in np.radians([45, 135, 225, 315]):
        out.append(tube([[1.6 * np.cos(a), 1.6 * np.sin(a), 10.4], [2.4 * np.cos(a), 2.4 * np.sin(a), top - 2.0]], 0.55,
                        closed=False))
    for deg in claws:
        a = np.radians(deg)
        foot = [2.4 * np.cos(a), 2.4 * np.sin(a), top - 2.0]
        girdle = [3.45 * np.cos(a), 3.45 * np.sin(a), top + 0.1]
        tip = [2.75 * np.cos(a), 2.75 * np.sin(a), top + 1.05]
        out.append(tube([foot, girdle, tip], 0.55, closed=False))
    return trimesh.util.concatenate(out), [brilliant([0, 0, top + lift], r)], None


def bangle(pin: bool):
    """A flat bangle in two halves, lying flat: the hinge's three knuckles on the left, the catch on the right."""
    def half(a0, a1):
        t = np.linspace(a0, a1, 80)
        outer = np.stack([32 * np.cos(t), 27 * np.sin(t)], 1)
        inner = np.stack([29 * np.cos(t), 24 * np.sin(t)], 1)[::-1]
        from shapely.geometry import Polygon
        return trimesh.creation.extrude_polygon(Polygon(np.vstack([outer, inner])), 9.0)
    g = np.radians(4.2)
    out = [half(g, np.pi - g), half(np.pi + g, 2 * np.pi - g)]
    for k, (z0, z1) in enumerate(((0, 2.9), (3.05, 5.95), (6.1, 9.0))):
        barrel = trimesh.creation.annulus(r_min=1.15, r_max=2.3, height=z1 - z0, sections=40)
        barrel.apply_translation([-30.5, 0, (z0 + z1) / 2])
        out.append(barrel)
        way = 1 if k != 1 else -1                           # the outer two belong to one half, the middle to the other
        out.append(trimesh.creation.box((1.5, 2.4, z1 - z0)).apply_translation([-30.5, way * 2.6, (z0 + z1) / 2]))
    if pin:
        out.append(trimesh.creation.cylinder(radius=1.2, segment=[[-30.5, 0, -0.1], [-30.5, 0, 9.2]], sections=40))
        head = trimesh.creation.icosphere(subdivisions=3, radius=1.45).apply_scale([1, 1, 0.45])
        out.append(head.apply_translation([-30.5, 0, 9.3]))
    out.append(trimesh.creation.box((3.4, 6.0, 9.0)).apply_translation([30.5, 0, 4.5]))       # the catch, closed
    out.append(trimesh.creation.box((1.6, 1.8, 1.2)).apply_translation([30.5, 0, 9.4]))       # its push piece
    return trimesh.util.concatenate(out), [], (0, 60)


def earrings(right_rays: int):
    out = []
    for x, rays in ((-11, 5), (11, right_rays)):
        out.append(tube(ellipse(x, 9, 4.2, 5.0), 0.9))
        out.append(tube(ellipse(x, 2.9, 1.0, 1.4), 0.4))
        for a in np.linspace(-0.66, 0.66, rays):
            end = [x + 14 * np.sin(a), 1.4 - 14 * np.cos(a), 0]
            out.append(tube([[x, 1.4, 0], end], 0.5, closed=False))
            out.append(trimesh.creation.icosphere(subdivisions=3, radius=1.2).apply_translation(end))
    return trimesh.util.concatenate(out), [], (0, 90)


PIECES = {
    'r1': lambda: solitaire([45, 135, 225, 315]),
    'r2': lambda: bracelet(fused=False, gate=False),        # planted: the clasp has no opening
    'r3': lambda: earrings(3),                              # planted: an unlike pair
    'r4': lambda: solitaire([45, 135, 225, 315], lift=3.4),  # planted: the stone floats
    'r5': lambda: bangle(pin=True),
    'r6': lambda: bracelet(fused=True, gate=True),          # planted: merged links
    'r7': lambda: solitaire([45, 135, 225]),                # planted: a claw is missing
    'r8': lambda: bracelet(fused=False, gate=True),
    'r9': lambda: bangle(pin=False),                        # planted: a hinge without its pin
}


def camera(metal, stones, el, size=1024):
    """Looking down at `el` degrees from level (90 = straight down on a piece lying in x, y)."""
    pts = np.vstack([metal.vertices, *[s.vertices for s in stones]])
    mid = (pts.min(0) + pts.max(0)) / 2
    e = np.radians(el)
    rot = np.array([[1, 0, 0], [0, np.sin(e), np.cos(e)], [0, -np.cos(e), np.sin(e)]], float)
    dist = 300.0
    half = max(np.abs((pts - mid) @ rot[0]).max(), np.abs((pts - mid) @ rot[1]).max())
    return mid, Camera(rot, dist, 0.41 * size * dist / half, size / 2, size / 2, size, size)


def main(only=()):
    out = HERE / 'pictures'
    out.mkdir(exist_ok=True)
    for name, make in PIECES.items():
        if only and name not in only:
            continue
        metal, stones, view = make()
        el = view[1] if view else 38          # a ring stands: seen from the front and a little above
        if view is None:
            el = 38
        mid, cam = camera(metal, stones, el)
        metal.apply_translation(-mid)
        for s in stones:
            s.apply_translation(-mid)
        with tempfile.TemporaryDirectory() as tmp:
            made = look.render(metal, stones, cam, tmp, views=('photo',), size=1024, room='tent')
            look.on_white(Image.open(made['photo'])).convert('RGB').save(out / f'{name}.png', optimize=True)
        print(name, flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
