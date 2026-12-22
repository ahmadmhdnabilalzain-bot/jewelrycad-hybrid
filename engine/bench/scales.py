"""Overlapping scales and faceted heads, and the pavé cut into them afterwards.

A scale lives in its own coordinates (u, x, h): u mm along the body (0 = the joint with the neighbour it lies on, -overlap
= its raised front edge, length = its far end), x mm across from the middle, h mm above the finger hole. `place(u, x, h)`
puts those on the piece: `flat` for a test coupon, `on_coil` for a coiled band.

    s = scales.Scale(length=4.0, width=5.0, width_back=4.6, top=3.0, ridge=0.5, lift=0.6, overlap=0.5)
    man = s.solid(place)                              # one closed body: roof face, rounded frame, raised front edge
    seats = s.sites(place, size=1.3)                  # [Seat(frame, d)]: rows along the side frame, gaps filled
    cuts, beads, stones = scales.setting(seats, depth=0.9)
    hole = s.opening(place, floor=1.1, skin=0.65)     # the side openings; their ceiling follows the roof

The next scale towards the tail is built with its u = 0 at this one's u = length: its front then stands `lift` mm over
this one's far end and `overlap` mm onto it. A pointed head is a convex hull (`head`): its outward faces
(`top_facets`) get raised edges (`arrises`) and pavé (`facet_sites`).
"""
from __future__ import annotations

from dataclasses import dataclass

import export
import manifold3d as m3d
import numpy as np
import seats
from cad import heads

from bench import coil

MIN_STONE = 0.8        # smaller than this is not set as pavé here
GAP = 0.08             # stone to stone
BITE = 0.95            # of the stone's radius: inside this the beads are cleared; the rest the setter cuts


@dataclass(frozen=True)
class Seat:
    frame: np.ndarray      # 4x4: origin on the metal's surface, z out of it
    d: float               # stone diameter, mm


def flat(u, x, h) -> np.ndarray:
    u, x, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (u, x, h)))
    return np.stack([u, x, h], -1)


def on_coil(spiral: coil.Coil, theta0: float, mid: float = 0.0, at_h: float = 2.5):
    """place(u, x, h) for a scale whose joint (u = 0) lies at theta0 on the coil."""
    deg = 1.0 / spiral.arc(0, 1, at_h)

    def place(u, x, h):
        return spiral.place(theta0 + deg * np.asarray(u, float), mid + np.asarray(x, float), h)
    return place


def surface_frame(place, u: float, x: float, height) -> np.ndarray:
    """4x4 frame on h = height(u, x): z out of the surface, x along u."""
    e = 0.03
    p = place(u, x, height(u, x))
    a = place(u + e, x, height(u + e, x)) - place(u - e, x, height(u - e, x))
    b = place(u, x + e, height(u, x + e)) - place(u, x - e, height(u, x - e))
    n = np.cross(a, b)
    if n @ (p - place(u, x, 0.0)) < 0:
        n = -n
    return seats.frame_at(p, n, a)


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

    # ---- the shape -------------------------------------------------------------------------------------------
    def half(self, u):
        f = np.clip((np.asarray(u, float) + self.overlap) / (self.length + self.overlap), 0, 1)
        return (self.width + (self.width_back - self.width) * f) / 2

    def start(self, x):
        """u of the front edge at x."""
        return -self.overlap - self.point * (1 - np.clip(np.abs(x) / (self.width / 2), 0, 1))

    def face(self, u, x):
        """The field's height (under the frame too): a roof falling from the front to the far end."""
        u = np.asarray(u, float)
        f = (u + self.overlap) / (self.length + self.overlap)
        return self.top - self.lift * f + self.ridge * (1 - np.clip(np.abs(x) / self.half(u), 0, 1))

    def outer(self, u, x):
        """The top surface: field, frame and rounded edge."""
        u, x = np.asarray(u, float), np.asarray(x, float)
        side, fr, bk = self.half(u) - np.abs(x), u - self.start(x), self.length - u
        ramp = np.zeros(np.broadcast(u, x).shape)
        for d, w in ((side, self.frame), (fr, self.front), (bk, self.back)):
            ramp = np.maximum(ramp, np.clip((w - d) / self.bevel, 0, 1))
        edge = np.clip(np.minimum(np.minimum(side, fr), bk), 0, self.round_r)
        r = self.round_r
        return self.face(u, x) + self.proud * ramp - (r - np.sqrt(np.maximum(r * r - (r - edge) ** 2, 0)))

    def solid(self, place) -> m3d.Manifold:
        def samples(span, edges):
            marks = [0.0, 0.02, 0.06, 0.12, self.round_r]
            out = list(marks)
            for w in edges:
                out += [w - self.bevel, w]
            return [m for m in out if 0 <= m < span]

        hw = min(self.width, self.width_back) / 2
        near = [1 - m / hw for m in samples(hw * 0.9, (self.frame,))]
        half = np.unique(np.round(np.concatenate([near, np.linspace(0, 1, 13)]), 4))
        xi = np.unique(np.concatenate([-half, half]))
        total = self.length + self.overlap
        v = np.unique(np.round(np.concatenate([
            [m / total for m in samples(total / 2, (self.front,))],
            [1 - m / total for m in samples(total / 2, (self.back,))],
            np.linspace(0, 1, max(12, int(total / 0.3)))]), 4))
        nu, nx = len(v), len(xi)
        u, x = np.zeros((nu, nx)), np.zeros((nu, nx))
        x_u0 = xi * self.width / 2
        for i, f in enumerate(v):
            u[i] = self.start(x_u0) * (1 - f) + self.length * f
            x[i] = xi * self.half(u[i])
        top = place(u, x, self.outer(u, x))
        low = place(u, x, np.full_like(u, self.base))
        return _grid_solid(top, low)

    def opening(self, place, floor: float, skin: float, wall=(0.35, 0.30), reach: float = 1.6, least: float = 0.4):
        """The opening through both side walls, from `floor` up to `skin` under the field, following the roof. None where
        the scale is too low or short for one."""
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
        for f in (1 - np.cos(np.linspace(0, np.pi, max(8, int((b - a) / 0.25))))) / 2:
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
        return coil.loft(rings)

    # ---- the pavé ---------------------------------------------------------------------------------------------
    def rows(self, size: float) -> tuple[int, float]:
        """Rows across the whole field, frame to frame, and their stone at the front half of the scale: as many as fit
        at about `size`."""
        room = 2 * (float(self.half(0.35 * self.length)) - self.frame)
        n = max(1, round((room + GAP) / (size + GAP)))
        return n, (room + GAP) / n - GAP

    def sites(self, place, size: float, largest: float | None = None, under: Scale | None = None,
              smallest: float = MIN_STONE) -> list[Seat]:
        """Seats in rows that follow the side frames (they close up as the scale narrows), then every gap that holds a
        stone filled. under: the scale whose front lies on this one's far end; no seat goes under it."""
        largest = largest or size * 1.15
        n, d0 = self.rows(size)
        room0 = float(self.half(0.35 * self.length)) - self.frame
        found: list[tuple[float, float, float]] = []

        def end(x):
            if under is None:
                return self.length - self.back
            return min(self.length - self.back, self.length + float(under.start(x)) - 0.08)

        def fits(u, x, d):
            r = d / 2
            if not (self.half(u) - abs(x) - self.frame >= r - 1e-6 and u - self.start(x) - self.front >= r - 1e-6
                    and end(x) - u >= r - 1e-6):
                return False
            p = place(u, x, self.face(u, x))
            return all(np.linalg.norm(p - place(a, b, self.face(a, b))) >= (d + c) / 2 + GAP - 0.01
                       for a, b, c in found)

        def add(u, x, d):
            if fits(u, x, d):
                found.append((u, x, d))
                return True
            return False

        columns = sorted(range(n), key=lambda k: -abs(k - (n - 1) / 2))          # the rows on the frames first
        for k in columns:
            u = float(self.start(0.0)) + self.front + (min(k, n - 1 - k) % 2) * d0 / 2
            while u < self.length:
                room = float(self.half(u)) - self.frame
                d = float(np.clip(d0 * room / room0, smallest, largest))
                x = 0.0 if n == 1 else (2 * k / (n - 1) - 1) * (room - d / 2)
                if add(u + d / 2, x, d):
                    u += d + GAP
                else:
                    u += 0.08
        for d in (min(d0, largest), 1.1, 1.0, 0.9, MIN_STONE):       # fill what is left, larger first
            if not smallest <= d <= largest:
                continue
            for u in np.arange(self.start(0) + self.front, self.length, 0.1):
                for x in np.arange(0, float(self.half(u)), 0.1):
                    add(float(u), float(x), float(d))
                    add(float(u), -float(x), float(d))
        return [Seat(surface_frame(place, u, x, self.face), d) for u, x, d in found]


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


def top_facets(solid: m3d.Manifold, outward, least_area: float = 3.0, least_cos: float = 0.35) -> list[tuple]:
    """The flat faces of a head that look away from the finger: [(corners in order, normal)]. outward(point): the unit
    direction away from the finger there."""
    mesh = seats.manifold_to_trimesh(solid)
    planes: list[tuple[np.ndarray, float, list]] = []          # (normal, offset, corner indices)
    for f, normal, area in zip(mesh.faces, mesh.face_normals, mesh.area_faces):
        if area < 1e-4:
            continue
        offset = float(normal @ mesh.vertices[f[0]])
        for n, o, ids in planes:
            if n @ normal > 0.9998 and abs(o - offset) < 0.03:
                ids.extend(f)
                break
        else:
            planes.append((np.asarray(normal, float), offset, list(f)))
    out = []
    for normal, _, ids in planes:
        pts = mesh.vertices[np.unique(ids)]
        mid = pts.mean(0)
        ex = pts[0] - mid
        ex /= np.linalg.norm(ex)
        ey = np.cross(normal, ex)
        around = np.argsort(np.arctan2((pts - mid) @ ey, (pts - mid) @ ex))
        c = pts[around]
        area = 0.5 * np.linalg.norm(np.cross(c - mid, np.roll(c, -1, 0) - mid).sum(0))
        if area >= least_area and normal @ outward(mid) >= least_cos:
            out.append((c, normal))
    return out


def arrises(facets, r: float = 0.3) -> m3d.Manifold:
    """Raised polished edges round flat facets: a rounded bar of radius r along every edge (the head's frames)."""
    ball = m3d.Manifold.sphere(r, 80)
    bars, seen = [], set()
    for corners, _ in facets:
        for a, b in zip(corners, np.roll(corners, -1, 0)):
            key = tuple(sorted([tuple(np.round(a, 2)), tuple(np.round(b, 2))]))
            if key not in seen:
                seen.add(key)
                bars.append(m3d.Manifold.batch_hull([ball.translate(list(a)), ball.translate(list(b))]))
    return m3d.Manifold.batch_boolean(bars, m3d.OpType.Add)


def facet_sites(corners, size: float, rim: float = 0.3, toward=None, keep=None,
                smallest: float = MIN_STONE) -> list[Seat]:
    """Seats on one flat facet (its corners in order, convex): staggered rows along its longest edge, `rim` mm of polished
    edge all round, gaps filled with smaller stones. `toward`: a point the facet faces (default: away from the origin).
    keep(point) -> bool: False where something else lies over the facet."""
    c = np.asarray(corners, float)
    mid = c.mean(0)
    _, _, vt = np.linalg.svd(c - mid)
    n = vt[2]
    if n @ (mid if toward is None else np.asarray(toward, float) - mid) < 0:
        n = -n
    edges = np.roll(c, -1, 0) - c
    long = int(np.argmax(np.linalg.norm(edges, axis=1)))
    ex = edges[long] / np.linalg.norm(edges[long])
    ex -= n * (ex @ n)
    ex /= np.linalg.norm(ex)
    ey = np.cross(n, ex)
    flat2 = np.stack([(c - mid) @ ex, (c - mid) @ ey], 1)
    e2 = np.roll(flat2, -1, 0) - flat2
    inward = np.stack([-e2[:, 1], e2[:, 0]], 1) / np.linalg.norm(e2, axis=1)[:, None]
    if np.einsum('ij,ij->i', inward, -flat2).sum() < 0:
        inward = -inward

    def room(p):
        return float(np.einsum('ij,ij->i', inward, p - flat2).min())

    found: list[tuple[np.ndarray, float]] = []

    def add(p, d):
        if keep is not None and not keep(mid + p[0] * ex + p[1] * ey):
            return False
        if room(p) >= d / 2 + rim - 1e-6 and all(np.linalg.norm(p - q) >= (d + e) / 2 + GAP - 0.01 for q, e in found):
            found.append((p, d))
            return True
        return False

    base_y = float((c[long] - mid) @ ey)
    up = 1.0 if (0 - base_y) > 0 else -1.0
    lo, hi = flat2.min(0), flat2.max(0)
    row = 0
    y = base_y + up * (rim + size / 2)
    while lo[1] - size < y < hi[1] + size:
        x = lo[0] + (row % 2) * size / 2
        while x < hi[0]:
            x += size + GAP if add(np.array([x, y]), size) else 0.08
        y += up * (size + GAP) * 0.9
        row += 1
    for d in (size, 1.1, 1.0, 0.9, MIN_STONE):
        if not smallest <= d <= size:
            continue
        for x in np.arange(lo[0], hi[0], 0.1):
            for y in np.arange(lo[1], hi[1], 0.1):
                add(np.array([x, y]), float(d))
    return [Seat(seats.frame_at(mid + p[0] * ex + p[1] * ey, n, ex), d) for p, d in found]


def clear(places: list[Seat], solid: m3d.Manifold, tolerance: float = 0.03) -> list[Seat]:
    """The seats whose stone has room: no more than `tolerance` of the space over its girdle is taken by metal of `solid`
    (the forms before the seats are cut: a neighbour's raised front, a frame, an arris)."""
    out = []
    for s in places:
        probe = m3d.Manifold.cylinder(0.3, 0.47 * s.d, 0.47 * s.d, 32).translate([0, 0, 0.16])
        if (seats.place(probe, s.frame) ^ solid).volume() <= tolerance * probe.volume():
            out.append(s)
    return out


def _bur(d: float, zs: float, kw: dict, depth: float) -> m3d.Manifold:
    """The seat as it is cast for setting by hand: the bur's cone and a through hole, nothing closed over the crown.
    The beads stand straight up past the girdle; the setter cuts them and pushes them over (bench.stone_plan)."""
    z_rim, rim_ratio, cone = kw['bur']
    z_rim, rim, hole = z_rim + zs, rim_ratio * d / 2, kw['hole_ratio'] * d / 2
    return m3d.Manifold.batch_boolean([
        m3d.Manifold.cylinder(cone, hole, rim, 48).translate([0, 0, z_rim - cone]),
        m3d.Manifold.cylinder(0.3, rim, rim, 48).translate([0, 0, z_rim]),
        m3d.Manifold.cylinder(depth, hole, hole, 32).translate([0, 0, z_rim - cone - depth + 0.02]),
        # the beads are relieved to just inside the stone, leaving the bite that the setter's bur takes
        heads.gem_solid('round', d, d, grow=0.0, pav_grow=0.0).scale([BITE, BITE, 1.0]).translate(
            [0, 0, zs + heads.girdle_z('round', d)]),
    ], m3d.OpType.Add)


def setting(places: list[Seat], depth: float, over: float = 0.20):
    """(seat cutters, beads, stones) for seats on a surface, set after casting: a bur cone per stone and shared beads
    left upright at its corners.
    depth: the hole under each seat (to reach the opening below); over: the bead's top over the girdle top."""
    cutters, beads, stones, taken = [], [], [], []
    centres = [(s.frame[:3, 3], s.d) for s in places]
    pins: list[np.ndarray] = []
    def reaches(q, c, d) -> bool:
        return float(np.linalg.norm(q - c)) < d / 2 + 0.14

    for s in places:                        # shared beads: four to a stone where there is room, at least two
        f = s.frame
        have = sum(reaches(q, f[:3, 3], s.d) for q in pins)
        for turn, room in ((45, 0.8), (15, 0.8), (75, 0.8), (0, 0.6), (30, 0.6), (60, 0.6)):
            for k in range(4):
                if have >= (4 if turn == 45 else 3):
                    break
                a = np.radians(turn + 90 * k)
                q = f[:3, 3] + (s.d / 2 + 0.11) * (np.cos(a) * f[:3, 0] + np.sin(a) * f[:3, 1])
                if (all(np.linalg.norm(q - p) > room * _bead(s.d) for p in pins)
                        and all(np.linalg.norm(q - c) > e / 2 - 0.04 for c, e in centres)):
                    pins.append(q)
                    taken.append((q, f))
                    have += 1
    made = {}
    for s in places:
        d = round(float(s.d), 1)
        f = s.frame
        if sum(np.linalg.norm(q - f[:3, 3]) < s.d / 2 + 0.14 for q in pins) < 2:
            continue                        # a stone that no two beads can reach is not set
        if d not in made:
            zs, kw = heads.pave_seat(d)
            girdle = zs + heads.girdle_z('round', d) + heads.proportions('round', d)['girdle']
            bd = _bead(d)
            bead = seats.cq_to_manifold(seats.bead_pin(bd, max(0.40, girdle + over), 0.45), *seats.bead_tess(bd))
            made[d] = (_bur(d, zs, kw, depth), bead, girdle)
        cut, _, girdle = made[d]
        cutters.append(seats.place(cut, f))
        at = f[:3, 3] + f[:3, 2] * (girdle - heads.proportions('round', d)['girdle'] / 2)
        stones.append(export.Stone('round', (d,), tuple(at), tuple(f[:3, 2]), 'pave'))
    for q, f in taken:
        near = [(c, e) for c, e in centres if np.linalg.norm(q - c) < e / 2 + 0.14 and round(float(e), 1) in made]
        if near:
            g = f.copy()
            g[:3, 3] = q
            beads.append(seats.place(made[round(float(near[0][1]), 1)][1], g))
    return cutters, beads, stones


def _bead(d: float) -> float:
    return max(0.46, min(0.55, 0.45 * d))
