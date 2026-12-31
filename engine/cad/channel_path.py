"""Channel setting along any path: two walls with a groove at the girdle, following a line drawn in 3D.

    part = channel_path.build(points, up, "round", 2.0)                     # as many stones as the path holds
    part = channel_path.build(points, up, "baguette", 4.0, along=2.0, count=5)
    part = channel_path.build(ring_top_points, outward_normals, "princess", 2.0, drill_mm=1.5)

points: (n, 3), the middle of the channel at the WALL TOP, which is where the stones' tables end up. up: one vector, or
one per point (on a band, its outward normal). across: the girdle across the channel; along: the girdle along it (None:
the same, a round or square stone). closed=True joins the path's ends (an eternity). drill_mm: how far under the channel
floor the light holes go, to open them through the metal the channel is set on. Returns a cad.types.Part: the channel
bar itself (union it with its host), the seats as cutters, the stones. Open paths get an end wall at both ends.

The section is channel_band's (bench_setting channel.grooved_channel): opening 0.93 x the stone, groove 0.02 over it at
the girdle, table flush with the wall top, 0.15 between girdles, walls 0.55, 0.8 from 2.5 mm stones (BZ-029, BZ-036).
Proven for stones 1.3 to 5 mm (cad/test_channel_path.py, on the exported STL). Check the piece before delivering:
cad.setting_proof.problems(assembly)."""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

import channel_band as CB
from cad import contour as K
from cad import heads as H
from cad.types import Part, PlanGap, StonePlacement

CUTS = ("round", "princess", "asscher", "emerald", "radiant", "baguette")  # rounds, and cuts with straight sides
WIDTHS_MM = (1.3, 5.0)   # the proven range of the girdle's shorter side
STEP_MM = 0.15           # the path is sampled this finely
HOLE_RATIO = 0.5         # light hole, x the girdle outline (CONVENTIONS §3: 0.3-0.5)


def _stations(points, up, closed: bool):
    """The path resampled every STEP_MM: (points, unit tangents, unit side, unit up, arc length of each, length)."""
    p = np.asarray(points, float)
    z = np.broadcast_to(np.asarray(up, float), p.shape).copy()
    if closed:
        p, z = np.vstack([p, p[:1]]), np.vstack([z, z[:1]])
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    length = float(s[-1])
    n = max(8, math.ceil(length / STEP_MM))
    at = np.linspace(0.0, length, n, endpoint=not closed) if closed else np.linspace(0.0, length, n)
    q = np.column_stack([np.interp(at, s, p[:, i]) for i in range(3)])
    z = np.column_stack([np.interp(at, s, z[:, i]) for i in range(3)])
    t = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    if not closed:
        t[0], t[-1] = q[1] - q[0], q[-1] - q[-2]
    t /= np.linalg.norm(t, axis=1)[:, None]
    z -= t * (z * t).sum(1)[:, None]
    if np.linalg.norm(z, axis=1).min() < 0.2:
        raise PlanGap("up runs along the path somewhere: give the normal of the surface the channel lies on")
    z /= np.linalg.norm(z, axis=1)[:, None]
    return q, t, np.cross(z, t), z, at, length


def _tightest(t, at, side) -> float:
    """The least radius (mm) the path turns sideways at, read over 1 mm."""
    k = max(1, round(1.0 / STEP_MM))
    turn = ((t[k:] - t[:-k]) * side[:-k]).sum(1)
    worst = float(np.abs(turn).max()) if len(turn) else 0.0
    return (at[k] - at[0]) / worst if worst > 1e-9 else math.inf


def _sweep(profile, q, side, z, closed: bool) -> m3d.Manifold:
    """The closed solid of a (u across, v up) polygon carried along the stations."""
    n, k = len(q), len(profile)
    u, v = np.asarray(profile, float).T
    verts = (q[:, None] + u[None, :, None] * side[:, None] + v[None, :, None] * z[:, None]).reshape(-1, 3)
    i, j = np.arange(k), (np.arange(k) + 1) % k
    faces = []
    for r in range(n if closed else n - 1):
        a, b = r * k, ((r + 1) % n) * k
        faces += [np.c_[a + i, a + j, b + j], np.c_[a + i, b + j, b + i]]
    if not closed:
        caps = np.asarray(m3d.triangulate([np.asarray(profile, float)]))
        faces += [caps[:, ::-1], caps + (n - 1) * k]
    faces = np.vstack(faces)
    out = m3d.Manifold(m3d.Mesh64(verts, faces.astype(np.uint64)))
    if out.volume() < 0:
        out = m3d.Manifold(m3d.Mesh64(verts, faces[:, ::-1].astype(np.uint64)))
    if out.status() != m3d.Error.NoError or out.volume() <= 0:
        raise PlanGap(f"the channel folds over itself ({out.status()}): open the bend, or smooth the path")
    return out


def build(points, up, shape: str, across: float, along: float | None = None, *, count: int | None = None,
          closed: bool = False, wall: float | None = None, karat: int = 18, material: str = "diamond",
          drill_mm: float = 1.0, name: str = "channel") -> Part:
    """Channel walls along a 3D path for rounds or straight-sided stones: points at the wall top, up the surface's
    normal, across/along the girdle in mm. See the module's notes."""
    if shape not in CUTS:
        raise PlanGap(f"a channel holds rounds and cuts with straight sides ({', '.join(CUTS)}), not a {shape}: "
                      "bezel or prong it")
    along = across if along is None or shape in ("round", "asscher") else float(along)
    L, W = max(across, along), min(across, along)
    if not (WIDTHS_MM[0] <= W and W <= WIDTHS_MM[1]):
        raise PlanGap(f"channels are proven for stones {WIDTHS_MM[0]:g} to {WIDTHS_MM[1]:g} mm wide, not {W:g}: "
                      "change the stone size")
    least = max(CB._floors(karat)[0], CB.WALL_LARGE if L >= CB.LARGE_STONE else CB.WALL_MIN)
    wall = least if wall is None else float(wall)
    if wall < least - 1e-9:
        raise PlanGap(f"a {wall:g} mm channel wall is under {least:g} for this stone and karat: widen the wall")
    pr = H.proportions(shape, W)
    zt, zf = -pr["crown"], -pr["crown"] - pr["girdle"]        # girdle top and bottom under the wall top
    floor = zf - pr["pavilion"] - CB.FLOOR
    opening, groove = CB.OPEN_RATIO * across, across + 2 * CB.GIRDLE_CLEAR
    outer = opening + 2 * wall

    q, t, side, z, at, length = _stations(points, up, closed)
    radius = _tightest(t, at, side)
    if radius < outer:
        raise PlanGap(f"the path turns on a {radius:.1f} mm radius, under the channel's width {outer:.1f}: open the "
                      "bend, or use a smaller stone")
    pitch = along + CB.STONE_GAP
    most = int(length // pitch) if closed else int((length + CB.STONE_GAP) // pitch)
    n = most if count is None else int(count)
    if not 1 <= n <= most:
        raise PlanGap(f"{count if count is not None else 1} stones of {along:g} mm along do not fit a {length:.1f} mm "
                      f"path: at most {most}; lengthen the path or use smaller stones")
    step = length / n if closed else pitch
    centres = [step * i for i in range(n)] if closed else [(length - step * (n - 1)) / 2 + step * i for i in range(n)]

    def stretch(path_q, path_t, a, b):
        """Stations carried on past both ends by a and b mm, for end walls and for cutters that must run out."""
        head = q[0] - path_t[0] * a
        tail = q[-1] + path_t[-1] * b
        return np.vstack([head, path_q, tail]), np.vstack([side[0], side, side[-1]]), np.vstack([z[0], z, z[-1]])

    box = [(-outer / 2, floor), (outer / 2, floor), (outer / 2, 0.0), (-outer / 2, 0.0)]
    slot = [(-groove / 2, zf - 0.02), (groove / 2, zf - 0.02), (groove / 2, zt + 0.02), (opening / 2, zt + 0.02),
            (opening / 2, 1.0), (-opening / 2, 1.0), (-opening / 2, zt + 0.02), (-groove / 2, zt + 0.02)]
    if closed:
        body = _sweep(box, q, side, z, True) - _sweep(slot, q, side, z, True)
    else:
        lead = max(0.0, centres[0] - along / 2)   # the path beyond the first stone already is end wall
        add = max(0.0, wall - lead)
        bq, bs, bz = stretch(q, t, add, add) if add > 0 else (q, side, z)
        inside = (at >= centres[0] - along / 2 - 0.02) & (at <= centres[-1] + along / 2 + 0.02)
        a, b = centres[0] - along / 2 - 0.02, centres[-1] + along / 2 + 0.02
        ends = [np.array([np.interp(x, at, v) for v in q.T]) for x in (a, b)]
        sq = np.vstack([ends[0], q[inside], ends[1]])
        k0, k1 = np.searchsorted(at, [a, b]).clip(0, len(at) - 1)
        ss = np.vstack([side[k0], side[inside], side[k1]])
        sz = np.vstack([z[k0], z[inside], z[k1]])
        body = _sweep(box, bq, bs, bz, False) - _sweep(slot, sq, ss, sz, False)

    cutters, stones = [], []
    seat_z = zf - H.girdle_z(shape, W)
    seat = H.seat_cutter(shape, L, W, depth=seat_z - floor + drill_mm, hole_ratio=HOLE_RATIO)
    for c in centres:
        p, tan, up_at = (np.array([np.interp(c, at, v, period=length if closed else None) for v in m.T])
                         for m in (q, t, z))
        tan /= np.linalg.norm(tan)
        up_at -= tan * (up_at @ tan)
        up_at /= np.linalg.norm(up_at)
        x = np.cross(up_at, tan) if across >= along else tan        # the stone's length axis
        y = np.cross(up_at, x)
        frame = np.column_stack([x, y, up_at, p + up_at * seat_z])
        cutters.append(seat.transform(frame))
        size = (W,) if shape == "round" else (L, W)
        stones.append(StonePlacement(shape, size, tuple(p + up_at * (zf + pr["girdle"] / 2)), tuple(up_at), "channel",
                                     None if shape == "round" else tuple(x), material, name))
    return Part(name, "setting", body, stones, cutters=cutters,
                meta={"kind": "channel_path", "shape": shape, "stone_mm": (across, along), "stones": n,
                      "wall_mm": round(wall, 3), "opening_mm": round(opening, 3), "outer_mm": round(outer, 3),
                      "depth_mm": round(-floor, 3), "length_mm": round(length, 2), "closed": closed,
                      "girdle_gap_mm": round(step - along, 3)})
