"""Crisp straps and turned stems: what a drawn or milled design has where a scroll has a round wire.

    star = strap(corners, bevelled(.8, 1.2), closed=True)       # one mitred ring, exact corners, a manifold3d solid
    star = lift(star, dome(6.5, .95))                           # laid over a domed head, still closed
    stem = turned(read_profile(photo, cam, (-6.4, -29.8), 'left'))

`bench.wires` rounds every corner: right for a scroll, wrong for a star or a lattice with mitred corners (neck10010). A
strap keeps its corners, so its section is written out: (offset from the middle line, height) pairs, anticlockwise.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from PIL import Image

MITRE_MAX = 4.0              # a corner sharper than about 29 degrees would throw its point this many half widths out
PIECE_MM = 0.2               # a straight run is cut this fine, so that it can follow a dome
TURN_SEGMENTS = 128
LINK_BLUNT = 0.75            # 1 = an ellipse, 0 = a rectangle
OUT_OF_PIECE = 0.5           # alpha under this is background


def bevelled(width: float, depth: float, top: float | None = None, bevel: float = 0.2) -> np.ndarray:
    """A strap's section: `depth` deep under its flat top at height 0, the top `top` wide, its edges bevelled."""
    top = width - 2 * bevel if top is None else top
    if not 0 < top <= width or not 0 < bevel < depth:
        raise ValueError(f'section: top {top} of {width} mm wide, bevel {bevel} of {depth} mm deep')
    w, t = width / 2, top / 2
    return np.array([(-w, -depth), (w, -depth), (w, -bevel), (t, 0), (-t, 0), (-w, -bevel)])


def rounded(width: float, depth: float, crown: float, n: int = 40) -> np.ndarray:
    """A border's section: a rounded rib that stands `crown` over height 0 and reaches `depth` under it."""
    a = np.linspace(0, np.pi, n + 1)
    return np.vstack([[-width / 2, -depth], [width / 2, -depth], np.stack([np.cos(a) * width / 2, np.sin(a) * crown], 1)])


def oval_link(length: float, width: float, wire: float) -> m3d.Manifold:
    """One oval link of round wire, flat in XY, its length (outside) along X."""
    a = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    round_wire = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    c, q = np.cos(a), np.sin(a)             # blunter than an ellipse: in a pointed end the next link's wire has no room
    path = np.stack([np.sign(c) * abs(c) ** LINK_BLUNT * (length - wire) / 2,
                     np.sign(q) * abs(q) ** LINK_BLUNT * (width - wire) / 2], 1)
    return strap(path, np.stack([np.cos(round_wire), np.sin(round_wire)], 1) * wire / 2, closed=True)


def spaced(line, start, step: float) -> np.ndarray:
    """Points `step` apart along a traced line, counted both ways from `start`, one of its points, which stays a link of
    the first kind (an even number of steps goes to the left of it)."""
    p = np.asarray(line, float)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    at = run[np.linalg.norm(p - start, axis=1).argmin()]
    left, right = 2 * int(at / step / 2), int((run[-1] - at) / step)
    want = at + step * np.arange(-left, right + 1)
    return np.stack([np.interp(want, run, p[:, k]) for k in range(p.shape[1])], 1)


def cable(middles, length: float, width: float, wire: float) -> list[m3d.Manifold]:
    """A cable chain through the middles of its links, every second one turned on edge, the first lying flat."""
    p = np.asarray(middles, float)
    along = np.gradient(p, axis=0)
    return [oval_link(length, width, wire).rotate([90.0 * (i % 2), 0, 0])
            .rotate([0, 0, float(np.degrees(np.arctan2(t[1], t[0])))]).translate(q.tolist())
            for i, (q, t) in enumerate(zip(p, along))]


def star(tip_radius: float, points: int = 8, turn_deg: float = 0.0) -> np.ndarray:
    """The outline of two (or more) equal squares laid crosswise: `points` tips, inner corners where the sides cross."""
    a = np.radians(turn_deg) + np.arange(2 * points) * np.pi / points
    inner = tip_radius * np.cos(2 * np.pi / points) / np.cos(np.pi / points)
    return np.stack([np.cos(a), np.sin(a)], 1) * np.where(np.arange(2 * points) % 2, inner, tip_radius)[:, None]


def _mitres(p: np.ndarray, closed: bool) -> np.ndarray:
    """Per point: the step that moves both neighbouring sides 1 mm to the left."""
    along = np.diff(np.vstack([p, p[:1]]) if closed else p, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    left = np.stack([-along[:, 1], along[:, 0]], 1)
    a, b = (np.roll(left, 1, 0), left) if closed else (np.vstack([left[:1], left]), np.vstack([left, left[-1:]]))
    m = (a + b) / (1 + (a * b).sum(1, keepdims=True) + 1e-12)
    if np.linalg.norm(m, axis=1).max() > MITRE_MAX:
        raise ValueError(f'strap: corner {int(np.linalg.norm(m, axis=1).argmax())} is too sharp to mitre')
    return m


def strap(path, section, closed: bool = False) -> m3d.Manifold:
    """The section drawn along straight sides with mitred corners. path: (x, y) mm; the section's height is z."""
    p, sec = np.asarray(path, float), np.asarray(section, float)
    if len(p) < (3 if closed else 2):
        raise ValueError(f'strap: {len(p)} points')
    m = _mitres(p, closed)
    rows = np.concatenate([p[:, None] + m[:, None] * sec[None, :, :1],
                           np.broadcast_to(sec[None, :, 1:], (len(p), len(sec), 1))], 2)
    ends = np.concatenate([rows, rows[:1]]) if closed else rows
    cut = []
    for a, b in zip(ends[:-1], ends[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a, axis=1).max() / PIECE_MM)))
        cut += [a + (b - a) * i / n for i in range(n)]
    v = np.array(cut if closed else [*cut, ends[-1]])
    n, k = v.shape[:2]
    i = np.arange(n if closed else n - 1)[:, None]
    j = np.arange(k)[None]
    at = [((i + di) % n * k + (j + dj) % k).ravel() for di, dj in ((0, 0), (0, 1), (1, 1), (1, 0))]
    f = [np.stack([at[0], at[2], at[1]], 1), np.stack([at[0], at[3], at[2]], 1)]
    if not closed:                                  # a convex section closes with a fan
        q = np.arange(1, k - 1)
        f += [np.stack([0 * q, q, q + 1], 1), (n - 1) * k + np.stack([0 * q, q + 1, q], 1)]
    solid = _solid(v.reshape(-1, 3), np.concatenate(f))
    if solid.volume() <= 0:
        solid = _solid(v.reshape(-1, 3), np.concatenate(f)[:, ::-1])
    if solid.status() != m3d.Error.NoError or solid.volume() <= 0:
        raise ValueError(f'strap: no closed solid ({solid.status()}): the section must be convex, the path must not cross itself')
    return solid


def _solid(v, f) -> m3d.Manifold:
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(v, np.float32), tri_verts=np.asarray(f, np.uint32)))


def dome(radius: float, rise: float):
    """Height over the rim's plane of a head `radius` wide that rises `rise` in its middle; flat outside it."""
    return lambda x, y: rise * np.maximum(0.0, 1 - (x * x + y * y) / radius ** 2)


def lift(solid: m3d.Manifold, height) -> m3d.Manifold:
    """The solid moved up by height(x, y) at each of its corners: a flat strap laid over a dome."""
    def move(v):
        return np.column_stack([v[:, 0], v[:, 1], v[:, 2] + height(v[:, 0], v[:, 1])])
    return solid.warp_batch(move)


def read_profile(photo, cam, y, side: str = 'both', reach: float = 4.0, smooth_px: float = 1.5) -> np.ndarray:
    """(y, radius) mm of a turned part that stands on the piece's Y axis, from its outline in the cut-out photo.
    y: from, to; side: the side that nothing else stands in front of ('left' = -X, 'right', 'both'). The outline's pixel
    stairs are taken out first: turned as they are, every stair is a groove round the metal."""
    from scipy.ndimage import map_coordinates
    alpha = np.asarray((photo if isinstance(photo, Image.Image) else Image.open(photo)).getchannel('A'), float) / 255
    px = 1 / cam.px_per_mm
    rows, r = np.linspace(*y, max(3, int(abs(y[1] - y[0]) / px))), np.arange(0, reach, px / 20)
    # the edge that is seen stands square to the view, not along X: a turned camera would read the radius too large
    out = np.cross([0, 1, 0], cam.towards_viewer)
    out = out / np.linalg.norm(out)
    found = []
    for s in {'left': (-1,), 'right': (1,), 'both': (-1, 1)}[side]:
        rr, yy = np.meshgrid(r * s, rows)
        u = cam.project(rr[..., None] * out + yy[..., None] * [0, 1, 0])[0] - 0.5         # pixel 0 has its middle at 0.5
        off = map_coordinates(alpha, [u[..., 1], u[..., 0]], order=1) < OUT_OF_PIECE
        if off[:, 0].any() or not off.any(1).all():
            bad = rows[off[:, 0] | ~off.any(1)]
            raise ValueError(f'no {side} edge within {reach} mm of the axis at y {bad.min():.2f} to {bad.max():.2f}')
        found.append(_without_stairs(r[off.argmax(1)], px))
    return np.stack([rows, _smooth(np.mean(found, 0), smooth_px, px)], 1)


def _smooth(r: np.ndarray, sigma: float, px: float) -> np.ndarray:
    """Long sweeps smoothed 6 times as much as beads: a pixel's error shows on a polished sweep, a bead must stay."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    bead, sweep = (gaussian_filter1d(r, k * sigma, mode='nearest') for k in (1, 6))
    detail = maximum_filter1d((np.abs(bead - sweep) > 0.5 * px).astype(float), int(6 * sigma) | 1)
    w = gaussian_filter1d(detail, 2 * sigma)
    return bead * w + sweep * (1 - w)


def _without_stairs(r: np.ndarray, px: float) -> np.ndarray:
    """A line read off whole pixels: through the middle of every step, and through the middle of a run that is a crest or
    a valley, so that beads keep their height."""
    from scipy.interpolate import PchipInterpolator
    at = np.flatnonzero(np.abs(np.diff(r)) > 0.4 * px)
    if len(at) < 2:
        return np.full(len(r), r.mean())
    knots = {0.0: r[0], len(r) - 1.0: r[-1]} | {i + .5: (r[i] + r[i + 1]) / 2 for i in at}
    for a, b in zip(at[:-1], at[1:]):
        if (r[a + 1] - r[a]) * (r[b + 1] - r[b]) < 0:
            knots[(a + 1 + b) / 2] = r[(a + 1 + b) // 2]
    k = sorted(knots)
    return PchipInterpolator(k, [knots[q] for q in k])(np.arange(len(r)))


def turned(profile) -> m3d.Manifold:
    """A solid turned on the Y axis from (y, radius) rows."""
    q = np.asarray(profile, float)
    q = q[np.argsort(q[:, 0])]
    if (q[:, 1] < 0).any() or len(q) < 2:
        raise ValueError('turned: at least two rows, no radius under 0')
    outline = np.vstack([[0, q[0, 0]], np.stack([q[:, 1], q[:, 0]], 1), [0, q[-1, 0]]])
    # revolve turns the drawing's upright into Z: laid back so that it is Y again
    return m3d.CrossSection([outline], m3d.FillRule.NonZero).revolve(TURN_SEGMENTS).rotate([-90, 0, 0])
