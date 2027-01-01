"""The chased skins as closed, hollow solids: one head-covered half of the ring, and the ball.

The inside follows the ornament at the wall's depth: each point of it lies `wall` under the lowest metal near it, so that no
groove comes nearer to it than that, and stays smooth, so that no ornament is a lump on a thin skin.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy.ndimage import gaussian_filter, minimum_filter

import ball
import hinge
import tube

D_PHI, D_PSI = .09, .42                # degrees: about 0.05 mm each way on the outer face
FIRST, LAST = 4., 180.                 # a half's ends before the cuts at the ball and the back joint
DEEPEST = 3.0                          # mm: the tallest relief the hollow climbs into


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


def half(wall: float | None, side: int = 1) -> m3d.Manifold:
    """The half towards +X (side -1: the other, its heads a little different), hollow (wall None: solid)."""
    phi, psi = np.meshgrid(np.linspace(FIRST, LAST, int((LAST - FIRST) / D_PHI) + 1), np.arange(-180, 180, D_PSI), indexing='ij')
    h = gaussian_filter(tube.heights(phi, psi, side=side), .7, mode=('nearest', 'wrap'))
    h = hinge.collar(phi, psi, h)
    out = tube.skin(phi, psi, h)
    solid = full = _closed(out, None, 'half ring')
    if wall is not None:
        solid = _closed(out, tube.skin(phi, psi, _under(h, wall, (.055, .052), ('nearest', 'wrap'))), 'hollow half ring')
    solid = hinge.join(solid, full, side)
    return solid if side > 0 else solid.mirror([1, 0, 0])


def orb(wall: float | None, grow: float = 0.) -> m3d.Manifold:
    """The ball; grow: fatter by that much, plain heights kept, as the room it needs."""
    p, h = ball.skin(.35)
    if grow or wall is not None:
        _, r, radius, n = ball._line()
    def moved(lift):
        az = np.radians(np.arange(0, 360, .35))
        rr, rho = r[:, None] + lift * n[:, :1], np.maximum(radius[:, None] + lift * n[:, 1:], .05)
        return np.stack([rho * np.cos(az), -rr, rho * np.sin(az) * ball.TALL], -1)
    if grow:
        return _closed(moved(h + grow), None, 'room round the ball')
    return _closed(p, None if wall is None else moved(_under(h, wall, (.05, .05), ('nearest', 'wrap'))), 'ball')


if __name__ == '__main__':
    import sys
    for wall in map(float, sys.argv[1:] or ('.9',)):
        a, c, b = half(wall), half(wall, -1), orb(wall)
        low, high = np.array([s.bounding_box() for s in (a, c, b)])[:, :3].min(0), np.array([s.bounding_box() for s in (a, c, b)])[:, 3:].max(0)
        print(f'wall {wall}: halves {a.volume() * .01558:.1f} and {c.volume() * .01558:.1f} g, ball {b.volume() * .01558:.1f} g; '
              f'over all {(high - low).round(2)} mm; {[s.status().name for s in (a, c, b)]}', flush=True)
