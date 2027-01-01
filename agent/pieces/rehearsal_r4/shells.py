"""The chased skins as closed, hollow solids: one head-covered half of the ring, and the ball.

The inside follows the ornament at the wall's depth: each point of it lies `wall` under the lowest metal near it, so that no
groove comes nearer to it than that, and stays smooth, so that no ornament is a lump on a thin skin.
"""
from __future__ import annotations

import os

import manifold3d as m3d
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter, minimum_filter

import ball
import beak
import clasp
import hinge
import rubies
import tube

COARSE = float(os.environ.get('R4_COARSE', 1))            # 2: a quick look at half the fineness, never for a file
D_PHI, D_PSI = .12 * COARSE, .55 * COARSE      # degrees: about 0.07 mm each way on the outer face
CELL = D_PHI * .61, D_PSI * .124                # the same in mm
INSIDE = 4                                      # the hollow is smooth: every fourth point is enough
FIRST, LAST = 11., 180.                 # a half's ends before the cuts at the ball and the back joint
FOOT_R = 6.5                           # mm: the row of leaves round the ball's foot
PLATE = 1.0                            # mm: what shuts a head's end towards the ball
DEEPEST = 6.0                          # mm: the tallest relief the hollow climbs into: at 3.0 every turban stayed a solid lump
MOUTH = 7.4                            # mm from the middle: a head ends here at the latest; closer, its cut round the ball is a feather


def _closed(out: np.ndarray, inn: np.ndarray | None, name: str) -> m3d.Manifold:
    """out, inn [n, m, 3]: two skins round m, joined by a flat ring at each end (inn None: fanned shut)."""
    n, m, _ = out.shape
    i, j = np.arange(n - 1)[:, None], np.arange(m)[None]
    k = (j + 1) % m
    wall = lambda o: np.concatenate([np.stack(np.broadcast_arrays(o + i * m + j, o + (i + 1) * m + j, o + (i + 1) * m + k), -1).reshape(-1, 3),
                                     np.stack(np.broadcast_arrays(o + i * m + j, o + (i + 1) * m + k, o + i * m + k), -1).reshape(-1, 3)])
    j, k = np.arange(m), (np.arange(m) + 1) % m
    if inn is None:
        v = np.concatenate([out.reshape(-1, 3), out[:1].mean(1), out[-1:].mean(1)])
        end = [np.stack([np.full(m, n * m), j, k], -1), np.stack([np.full(m, n * m + 1), (n - 1) * m + k, (n - 1) * m + j], -1)]
        f = np.concatenate([wall(0), *end])
    else:
        v = np.concatenate([out.reshape(-1, 3), inn.reshape(-1, 3)])
        b, last = n * m, (n - 1) * m
        ring = lambda a, c, e, g: np.concatenate([np.stack([a, c, e], -1), np.stack([a, e, g], -1)])
        f = np.concatenate([wall(0), wall(b)[:, ::-1], ring(j, k, b + k, b + j), ring(last + j, b + last + j, b + last + k, last + k)])
    for order in (f, f[:, ::-1]):
        solid = m3d.Manifold(m3d.Mesh(np.asarray(v, np.float32), np.asarray(order, np.uint32)))
        if solid.status() == m3d.Error.NoError and solid.volume() > 0:
            return solid
    raise ValueError(f'{name}: not a closed solid ({solid.status()})')


def _under(h: np.ndarray, wall: float, near: tuple, wrap: tuple) -> np.ndarray:
    """Heights of the inner skin: `wall` under the lowest metal within about a wall's reach."""
    size = tuple(max(3, int(2 * wall * .8 / s)) for s in near)
    low = minimum_filter(np.minimum(h, DEEPEST), size, mode=wrap)
    return gaussian_filter(low, [wall * .5 / s for s in near], mode=wrap) - wall


def ring_half(wall: float, side: int) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(full, hollow) of the half drawn towards +X; side -1: the other half's heads, a little different."""
    phi, psi = np.meshgrid(np.linspace(FIRST, LAST, int((LAST - FIRST) / D_PHI) + 1), np.arange(-180, 180, D_PSI), indexing='ij')
    h = gaussian_filter(tube.heights(phi, psi, side=side), [.035 / c for c in CELL], mode=('nearest', 'wrap'))
    h = hinge.collar(phi, psi, h)
    return (_closed(tube.skin(phi, psi, h), None, 'half ring'),
            _closed(tube.skin(phi, psi, _under(h, wall, CELL, ('nearest', 'wrap')))[::INSIDE, ::INSIDE], None, 'hollow of the half ring'))


def _beaks(wall: float) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(full, hollow) of the beak: the hollow opens into the ring's and ends where the beak gets slender."""
    full = _closed(beak.skin(True, int(300 / COARSE), int(300 / COARSE))[:, :-1], None, 'beak')
    p = beak.skin(False, 160, 180)[:, :-1]
    mid = p.mean(1, keepdims=True)
    reach = np.linalg.norm(p - mid, axis=-1, keepdims=True)
    keep = reach.min(1)[:, 0] > wall + .15 + .7                                # a core thinner than 1.4 mm would break
    last = int(np.argmin(keep)) if not keep.all() else len(p)
    q = mid + (p - mid) * np.clip(1 - (wall + .15) / reach, 0, 1)             # .15: the carving's depth below the plain form
    return full, _closed(q[:last], None, 'hollow of the beak')


def _spun(r, radius, name: str) -> m3d.Manifold:
    """A plain solid turned round the ball's axis, as flat as the ball."""
    a = np.radians(np.arange(0, 360, 2.))
    return _closed(np.stack([radius[:, None] * np.cos(a), -np.repeat(r[:, None], len(a), 1), radius[:, None] * np.sin(a) * ball.TALL], -1), None, name)


def ball_shells(wall: float) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(full, hollow). The hollow keeps `wall` from the ornament, and a full disc of it from the plain form: the parasol's
    edge is sharper than the wall, and a skin moved along its normals folds there."""
    _, r, radius, n = ball._line()
    p, h = ball.skin(.35)
    hollow = _closed(_turned(r, radius, n, _under(h, wall, (.05, .05), ('nearest', 'wrap')))[10:-int(wall / .05)][::INSIDE, ::INSIDE], None, 'hollow of the ball')
    high, d = np.arange(r.min() + wall, r.max() - wall, .1), np.linspace(-wall, wall, 41)
    edge = (np.interp(high[:, None] + d, r[::-1], radius[::-1]) - np.sqrt(wall ** 2 - d ** 2)).min(1)
    high, edge = high[edge > .3], edge[edge > .3]
    return _closed(p, None, 'ball'), hollow ^ _spun(high, edge, 'deepest hollow of the ball')


def _core_holes() -> m3d.Manifold:
    """Two holes through the plate behind the ball, hidden by it: the core stands on them and comes out there."""
    one = m3d.Manifold.cylinder(6, 1.5, 1.5, 64).rotate([0, 90, 0])
    return one.translate([8.5, -25.2, 0]) + one.translate([8.5, -33.6, 0])


def _turned(r, radius, n, lift):
    az = np.radians(np.arange(0, 360, .35))
    rr, rho = r[:, None] + lift * n[:, :1], np.maximum(radius[:, None] + lift * n[:, 1:], .05)
    return np.stack([rho * np.cos(az), -rr, rho * np.sin(az) * ball.TALL], -1)


def room(grow: float) -> m3d.Manifold:
    """The ball fatter by `grow` over its tallest ornament near by: the space a head must leave it."""
    _, r, radius, n = ball._line()
    _, h = ball.skin(.35)
    top = gaussian_filter(maximum_filter(h, (31, 61), mode=('nearest', 'wrap')), (8, 16), mode=('nearest', 'wrap'))
    foot = np.array([12., r.min() + 1.5])                     # and under its foot: no flap of a head may reach below it
    return (_closed(_turned(r, radius, n, top + grow)[::INSIDE, ::INSIDE], None, 'room round the ball')
            + _spun(foot, np.full(2, FOOT_R + grow), 'room under the ball'))


def castings(wall: float) -> tuple[dict, dict, list]:
    """({'half_ball', 'half_head'}, {'hinge_pin', 'clasp_pin', 'clasp_cap'}, the rubies' seats)."""
    free, plate = room(beak.PLAY), room(beak.PLAY + PLATE)
    beak_full, beak_void = _beaks(wall)
    parts, settings = {}, []
    for side, name in ((1, 'half_head'), (-1, 'half_ball')):
        full, void = ring_half(wall, side)
        cups = [rubies.setting(up) for up in (1, -1)]
        solid = m3d.Manifold.batch_boolean([full, beak_full, *(c.metal for c in cups)], m3d.OpType.Add)
        void = (void + beak_void) - plate - m3d.Manifold.batch_boolean([c.keep for c in cups], m3d.OpType.Add)
        out = hinge.join(solid, void, side) - free - _core_holes() - m3d.Manifold.cube([MOUTH + 5, 26, 40]).translate([-5, -36, -20])
        if side > 0:
            out = out + clasp.tongue()
        out = out - m3d.Manifold.batch_boolean([c.cut for c in cups], m3d.OpType.Add)
        settings += [(side, c) for c in cups]
        parts[name] = out if side > 0 else out.mirror([1, 0, 0])
    full, void = ball_shells(wall)
    void = void - clasp.sleeve()
    hub, core = clasp.hub(), clasp.hub(-1.2)
    orb = full - void - clasp.bores() - clasp.way()
    parts['half_ball'] = (parts['half_ball'] + orb + (hub - void)) - core - (void ^ hub)
    pin, cap = clasp.pin_and_cap()
    return parts, {'hinge_pin': hinge.pin(), 'clasp_pin': pin, 'clasp_cap': cap}, settings
