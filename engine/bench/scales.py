"""Overlapping scales and solid faceted heads, and the faces that pavé is laid on afterwards.

A scale lives in its own coordinates (u, x, h): u mm along the body (0 = the joint with the neighbour it lies on, -overlap
= its raised front edge, length = its far end), x mm across from the middle, h mm above the finger hole. `place(u, x, h)`
puts those on the piece: `flat` for a test coupon, `on_coil` for a coiled band.

    s = scales.Scale(length=4.0, width=5.0, width_back=4.6, top=3.0, ridge=0.5, lift=0.6, overlap=0.5)
    man = s.solid(place)                              # one closed body: roof face, rounded frame, raised front edge
    hole = s.opening(place, floor=1.1, skin=0.65, web=0.6)    # side openings under the roof, a web between them
    laid = scales.pave_faces(metal, [('s1', s.field_points(place), 1.2, along)], order)        # bench.pave

The next scale towards the tail is built with its u = 0 at this one's u = length: its front then stands `lift` mm over
this one's far end and `overlap` mm onto it. A pointed head is one convex hull (`head`): a solid peak whose flat faces
are paved inside a polished border (`face_points`).
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import seats
import trimesh
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

from bench import clay, coil, pave

MIN_STONE = 0.8        # smaller than this is not set as pavé here
WALL_ROOM = 0.22       # girdle to the foot of a raised frame: under this the frame takes the beads' places


def flat(u, x, h) -> np.ndarray:
    u, x, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (u, x, h)))
    return np.stack([u, x, h], -1)


def on_coil(spiral: coil.Coil, theta0: float, mid: float = 0.0, at_h: float = 2.5):
    """place(u, x, h) for a scale whose joint (u = 0) lies at theta0 on the coil."""
    deg = 1.0 / spiral.arc(0, 1, at_h)

    def place(u, x, h):
        return spiral.place(theta0 + deg * np.asarray(u, float), mid + np.asarray(x, float), h)
    return place


@dataclass(frozen=True)
class Scale:
    length: float                  # joint to far end
    width: float                   # at the front edge
    width_back: float              # at the far end
    top: float                     # height of the field's side edge at the front
    ridge: float = 0.4             # the middle line stands this much over the side edges (the roof)
    lift: float = 0.6              # front edge over the far end: the visible step on the next joint
    overlap: float = 0.5           # the front edge reaches this far onto the neighbour
    point: float = 0.0             # the front edge's middle reaches this much further than its corners
    frame: float = 0.50            # polished frame at the sides
    front: float = 0.70            # and at the front edge
    back: float = 0.25
    proud: float = 0.36            # frame over the field
    bevel: float = 0.14            # slope from frame down to field
    round_r: float = 0.30          # the frame's outer edge
    base: float = 0.8              # underside (inside the shank under it)
    waist: float = 0.0             # the sides curve in by this much at mid length (concave flanks)
    flare: float = 0.0             # and flare out by this much at the front corners
    dome: float = 1.0              # the roof's section: 1 two flat slopes and a ridge line, 2 a round back
    lip: float = 0.0               # a rounded bead this much over the frame, along the front edge

    # ---- the shape -------------------------------------------------------------------------------------------
    def half(self, u):
        f = np.clip((np.asarray(u, float) + self.overlap) / (self.length + self.overlap), 0, 1)
        flare = self.flare * np.exp(-f * (self.length + self.overlap) / 0.6)
        return (self.width + (self.width_back - self.width) * f) / 2 - self.waist * np.sin(np.pi * f) + flare

    def start(self, x):
        """u of the front edge at x."""
        return -self.overlap - self.point * (1 - np.clip(np.abs(x) / (self.width / 2), 0, 1))

    def face(self, u, x):
        """The field's height (under the frame too): a roof falling from the front to the far end."""
        u = np.asarray(u, float)
        f = (u + self.overlap) / (self.length + self.overlap)
        return self.top - self.lift * f + self.ridge * (1 - np.clip(np.abs(x) / self.half(u), 0, 1) ** self.dome)

    def outer(self, u, x):
        """The top surface: field, frame and rounded edge."""
        u, x = np.asarray(u, float), np.asarray(x, float)
        side, fr, bk = self.half(u) - np.abs(x), u - self.start(x), self.length - u
        ramp = np.zeros(np.broadcast(u, x).shape)
        for d, w in ((side, self.frame), (fr, self.front), (bk, self.back)):
            ramp = np.maximum(ramp, np.clip((w - d) / self.bevel, 0, 1))
        edge = np.clip(np.minimum(np.minimum(side, fr), bk), 0, self.round_r)
        r = self.round_r
        raised = self.proud * ramp
        if self.lip > 0:                                 # half round across the front frame
            across = np.clip(1 - fr / (self.front / 2), -1, 1)
            raised = raised + self.lip * np.sqrt(1 - across * across) * (fr < self.front)
        return self.face(u, x) + raised - (r - np.sqrt(np.maximum(r * r - (r - edge) ** 2, 0)))

    def solid(self, place) -> m3d.Manifold:
        def samples(span, edges):
            r = self.round_r          # the rounded edge in equal turns of 4 degrees: a polished curve, not flats
            marks = list(r * (1 - np.cos(np.radians(np.arange(0.0, 90.1, 4.0)))))
            out = list(marks)
            for w in edges:
                out += [w - self.bevel, w]
            return [m for m in out if 0 <= m < span]

        hw = min(self.width, self.width_back) / 2 - self.waist
        near = [1 - m / hw for m in samples(hw * 0.9, (self.frame,))]
        half = np.unique(np.round(np.concatenate([near, np.linspace(0, 1, 25)]), 4))
        xi = np.unique(np.concatenate([-half, half]))
        total = self.length + self.overlap
        bead = self.front / 2 * (1 - np.cos(np.radians(np.arange(0.0, 180.1, 4.5)))) if self.lip > 0 else []
        v = np.unique(np.round(np.concatenate([
            np.asarray(bead) / total,
            [m / total for m in samples(total / 2, (self.front,))],
            [1 - m / total for m in samples(total / 2, (self.back,))],
            np.linspace(0, 1, max(12, int(total / 0.12)))]), 4))
        nu, nx = len(v), len(xi)
        u, x = np.zeros((nu, nx)), np.zeros((nu, nx))
        x_u0 = xi * self.width / 2
        for i, f in enumerate(v):
            u[i] = self.start(x_u0) * (1 - f) + self.length * f
            x[i] = xi * self.half(u[i])
        top = place(u, x, self.outer(u, x))
        low = place(u, x, np.full_like(u, self.base))
        return _grid_solid(top, low)

    def opening(self, place, floor: float, skin: float, wall=(0.35, 0.30), reach: float = 1.6, least: float = 0.4,
                web: float = 0.0):
        """The opening through both side walls, from `floor` up to `skin` under the field, following the roof. None where
        the scale is too low or short for one. web: a middle wall of this thickness is left standing, so that the two
        openings do not look through the piece."""
        a, b = wall[0], self.length - wall[1]

        def side_ceiling(u):
            return float(self.face(u, self.half(u))) - skin

        while a < b and side_ceiling(a) - floor < least:
            a += 0.2
        while a < b and side_ceiling(b) - floor < least:
            b -= 0.2
        if b - a < 0.8:
            return None
        rings = []
        for f in (1 - np.cos(np.linspace(0, np.pi, max(24, int((b - a) / 0.08))))) / 2:
            u = a + (b - a) * f
            top, hw = side_ceiling(u), float(self.half(u))
            r = (top - floor) / 2
            d = min(u - a, b - u)
            cut = min(r - np.sqrt(max(r * r - (r - min(d, r)) ** 2, 0.0)), 0.9 * r)    # rounded ends
            out = hw + reach
            low = top - cut - self.ridge * reach / hw
            low = max(low, floor + cut + 0.02)
            xs = [-out, out, out, 0.0, -out]
            hs = [floor + cut, floor + cut, low, max(top - cut + self.ridge, low), low]
            rings.append(place(np.full(5, u), np.array(xs), np.array(hs)))
        hole = coil.loft(rings)
        if web > 0:
            u = np.linspace(-self.overlap - 1.0, self.length + 1.0, max(8, int(self.length / 0.25)))
            hole -= coil.loft([place(np.full(4, v), np.array([-web / 2, web / 2, web / 2, -web / 2]),
                                     np.array([floor - 1.0, floor - 1.0, self.top + 2.0, self.top + 2.0])) for v in u])
        return hole

    # ---- the pavé ---------------------------------------------------------------------------------------------
    def field_points(self, place, under: Scale | None = None, inset: float = 0.0, step: float = 0.08) -> np.ndarray:
        """Places on the field inside the frame: where pavé may lie. under: the scale whose front lies on this one's far
        end. inset: mm further in than the foot of the frame's slope (negative: out on to it)."""
        side, fr, bk = self.frame + inset, self.front + inset, self.back + inset
        out = []
        widest = float(np.max(self.half(np.linspace(-self.overlap, self.length, 64))))
        for x in np.arange(-widest, widest + step, step):
            end = self.length - bk
            if under is not None:
                end = min(end, self.length + float(under.start(x)) - inset)
            u = np.arange(float(self.start(x)) + fr, end, step)
            u = u[self.half(u) - abs(x) >= side]
            if len(u):
                out.append(place(u, np.full(len(u), x), self.face(u, x)))
        return np.vstack(out)

    def stone_rows(self, place, size: float, under: Scale | None = None, step: float = 0.1) -> tuple[float, list]:
        """(stone_mm, one line per row) for `pave_faces`: rows that follow the side frames, as many as fit at about
        `size`, their stone the largest calibrated one that fits that many, frame to frame. Every other row starts half a
        stone later."""
        room = 2 * (float(self.half(0.45 * self.length)) - self.frame - WALL_ROOM)
        n = max(1, round((room + pave.GAP_MM) / (size + pave.GAP_MM)))
        d = max([m for m in seats.MELEE_MM if m <= (room + pave.GAP_MM) / n - pave.GAP_MM + 0.02] or [MIN_STONE])
        lines = []
        for k in range(n):
            share = 0.0 if n == 1 else 2 * k / (n - 1) - 1

            def across(u, share=share):
                return share * (self.half(u) - self.frame - WALL_ROOM - d / 2)

            start = float(self.start(across(0.0))) + self.front + (k % 2) * d / 2
            end = self.length - self.back
            if under is not None:
                end = min(end, self.length + float(under.start(across(self.length))) - 0.1)
            if end - start < d:
                continue
            u = np.arange(start, end + step, step)
            p = place(u, across(u), self.face(u, across(u)))
            normals = p - place(u, across(u), np.zeros_like(u))
            lines.append(clay.Line(p, normals / np.linalg.norm(normals, axis=1)[:, None], False))
        return d, lines


@dataclass(frozen=True)
class Snout(Scale):
    """A blunt domed head as one long scale with its own outline: stations = ((u, half_width, top), ...) from the nose
    (u = 0) to the neck, drawn through smoothly. Give it length = the last u, width = twice the first half width,
    overlap = point = lift = 0. The pavé, the openings and the solid follow as for any scale."""
    stations: tuple = ()

    def _curve(self, u, column: int):
        at = np.array(self.stations, float)
        return PchipInterpolator(at[:, 0], at[:, column])(np.clip(np.asarray(u, float), at[0, 0], at[-1, 0]))

    def half(self, u):
        return self._curve(u, 1)

    def face(self, u, x):
        return self._curve(u, 2) + self.ridge * (1 - np.clip(np.abs(x) / self.half(u), 0, 1) ** self.dome)


def _grid_solid(top: np.ndarray, low: np.ndarray) -> m3d.Manifold:
    """A closed solid between two grids of points of the same shape."""
    nu, nx = top.shape[:2]
    v = np.vstack([top.reshape(-1, 3), low.reshape(-1, 3)])
    at = np.arange(nu * nx).reshape(nu, nx)
    faces = []

    def quads(a, b, c, d):
        faces.append(np.stack([a.ravel(), b.ravel(), c.ravel()], 1))
        faces.append(np.stack([a.ravel(), c.ravel(), d.ravel()], 1))

    n = nu * nx
    quads(at[:-1, :-1], at[1:, :-1], at[1:, 1:], at[:-1, 1:])
    quads(at[:-1, :-1] + n, at[:-1, 1:] + n, at[1:, 1:] + n, at[1:, :-1] + n)
    loop = np.concatenate([at[0, :], at[1:, -1], at[-1, -2::-1], at[-2:0:-1, 0]])
    nxt = np.roll(loop, -1)
    quads(loop, nxt, nxt + n, loop + n)
    f = np.vstack(faces)
    t = v[f]
    if np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() < 0:
        f = f[:, ::-1]
    man = m3d.Manifold(m3d.Mesh64(v, f.astype(np.uint64)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f'scale: not a solid ({man.status()})')
    return man


def head(points) -> m3d.Manifold:
    """A faceted head: the convex hull of its corner points, so that its faces are flat and meet in sharp edges."""
    return m3d.Manifold.hull_points(np.asarray(points, float))


def face_points(corners, inset: float = 0.45, step: float = 0.08) -> np.ndarray:
    """Places on one flat convex face (corners in order), `inset` mm in from its edges: a head's pavé face inside its
    polished border."""
    c = np.asarray(corners, float)
    mid = c.mean(0)
    _, _, vt = np.linalg.svd(c - mid)
    ex, ey, _ = vt
    q = np.stack([(c - mid) @ ex, (c - mid) @ ey], 1)
    e = np.roll(q, -1, 0) - q
    inward = np.stack([-e[:, 1], e[:, 0]], 1) / np.linalg.norm(e, axis=1)[:, None]
    if np.einsum('ij,ij->i', inward, -q).sum() < 0:
        inward = -inward
    grid = np.stack(np.meshgrid(*[np.arange(q[:, k].min(), q[:, k].max(), step) for k in (0, 1)]), -1).reshape(-1, 2)
    ok = (np.einsum('ik,jk->ij', grid, inward) - np.einsum('jk,jk->j', q, inward) >= inset).all(1)
    return mid + grid[ok, :1] * ex + grid[ok, 1:] * ey


@dataclass(frozen=True, eq=False)
class Spots:
    """A part of a `bench.clay` form for `bench.pave.Field`: the skin within `reach` mm of the given places."""
    points: np.ndarray
    reach: float = 0.14

    @property
    def bounds(self) -> np.ndarray:
        return np.stack([self.points.min(0) - self.reach, self.points.max(0) + self.reach])

    def weight(self, points) -> np.ndarray:
        d = cKDTree(self.points).query(np.asarray(points, float), distance_upper_bound=2 * self.reach)[0]
        return np.clip((self.reach - d) / 0.04 + 0.5, 0.0, 1.0)


def pave_faces(metal, faces, order, step: float = 0.06, **kw):
    """`bench.pave` over faces of a finished solid: faces = [(name, points, stone_mm, along)] with the points from
    `Scale.field_points` or `face_points`, along = the direction of the rows, or the row lines of `Scale.stone_rows`. metal: the solid with its openings and
    finger hole; the stones are placed on a voxel copy of it and the seats cut into the solid itself.
    Returns pave.Laid; its report['problems'] must be empty."""
    mesh = metal if isinstance(metal, trimesh.Trimesh) else seats.manifold_to_trimesh(metal)
    form = clay._from_mesh(mesh, step, None)
    fields = []
    for name, points, size, along in faces:
        sizes = tuple(sorted({seats.snap_stone(d) for d in (size, size - 0.1, size - 0.2, 1.1, 1.0) if d <= size},
                             reverse=True))
        rows = isinstance(along, list) and bool(along)
        fields.append(pave.Field(name, (Spots(np.asarray(points)),), sizes, lay='rows' if rows else 'honeycomb',
                                 along=None if rows else along, lines=tuple(along) if rows else ()))
    return pave.pave(form, fields, order, metal=mesh, **{'normal_mm': 0.45, 'leave_out': True, **kw})


