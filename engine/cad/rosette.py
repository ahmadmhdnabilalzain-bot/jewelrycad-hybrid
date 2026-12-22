"""A ribbed multi-petal rosette (FULL-CAD track J): the centrepiece of an oval dome / cocktail head, a pendant plate
or a band, built as one closed manifold3d solid.

    n petals, each a ribbed cage over a pillow: a frame wire round the petal's outline at its foot, a spine wire
    along its axis and ribs every `rib_pitch` across it, each rib an arch over the pillow from foot to foot;
    an inner star: a folded sheet cone of `star_points` points rising to the centre;
    a centre: a polished dome bead (`centre="bead"`) or a round seat for a stone (`centre="seat"`, a collet with a
    culet hole and a StonePlacement).

The defaults are the TAKIM 6 R designer ring's (top height map, analysis/track_j/README.md): 10 petals, tips at r 8.0,
neighbours touching at r 6.7, the pillow rising from r 3.6 to its top 2.05 mm over the plate at r 6.2 and back down
by r 8.3, ribs ~0.42 apart, an 8-point star from r 3.6 to the centre 1.4 high, a Ø 1.0 bead. Every wire is >= the
0.25 filigree floor (castability), ribs 0.30, frame 0.40.

Frame: the rosette's own: centre at the origin, its plate (the surface it stands on) at z = 0, up +Z. `place` maps
it onto any chart point with a 4x4 matrix.

    man, meta = ribbed_rosette(n_petals=10)
"""
from __future__ import annotations

import math

import numpy as np

ROSETTE = {"n_petals": 10, "r_root": 3.0, "r_tip": 8.15, "half_w": 2.1, "rise": 2.05, "rise_at": 0.62,
           "rib_pitch": 0.42, "rib_d": 0.30, "frame_d": 0.40, "spine_d": 0.32, "star_points": 8, "star_r": 3.6,
           "star_h": 1.4, "star_t": 0.30, "bead_d": 1.0, "seg": 18}
SOURCE = "TAKIM 6 R designer ring, top height map and sections (track J)"
OVERLAP = 1.25  # a petal may be this x wider than its angular half pitch: neighbours overlap at the foot, as drawn


def _ball(c, r, seg):
    import manifold3d as m3d
    return m3d.Manifold.sphere(r, seg).translate([float(c[0]), float(c[1]), float(c[2])])


def wire(points, d: float, seg: int = ROSETTE["seg"], step: float | None = None):
    """A round wire of Ø d through 3-D points: capsule hulls between consecutive points (smooth joints: each joint
    is a whole sphere), as one Manifold."""
    import manifold3d as m3d
    P = np.asarray(points, float)
    if step:
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        n = max(2, int(math.ceil(L[-1] / step)) + 1)
        s = np.linspace(0, L[-1], n)
        P = np.stack([np.interp(s, L, P[:, i]) for i in range(3)], 1)
    r = 0.5 * d
    balls = [_ball(p, r, seg) for p in P]
    hulls = [m3d.Manifold.batch_hull([a, b]) for a, b in zip(balls[:-1], balls[1:])]
    return m3d.Manifold.batch_boolean(hulls, m3d.OpType.Add) if len(hulls) > 1 else hulls[0]


def _beta(t, peak):
    """A bump on [0, 1] that is 0 at both ends and 1 at `peak` (a skewed sine)."""
    t = np.clip(t, 0, 1)
    p = math.log(0.5) / math.log(peak)
    return np.sin(np.pi * t ** p)


def petal_half_width(r, p=ROSETTE):
    """The petal outline's half width at radius r: an oval from its root (under the star) to its round tip,
    widest at 55 % of its length."""
    t = np.clip((r - p["r_root"]) / (p["r_tip"] - p["r_root"]), 0, 1)
    q = np.where(t < 0.55, t / 0.55, (1 - t) / 0.45)
    return p["half_w"] * np.sqrt(np.clip(1 - (1 - q) ** 2, 0, None))


def pillow(r, s, p=ROSETTE):
    """Height of a petal's pillow over the plate at radius r and across-offset s (0 on the axis)."""
    t = (r - p["r_root"]) / (p["r_tip"] - p["r_root"])
    hw = petal_half_width(r, p)
    q = np.clip(1 - (s / np.maximum(hw, 1e-6)) ** 2, 0, None)
    return p["rise"] * np.clip(_beta(t, p["rise_at"]), 0, None) * q ** 0.5


def _petal_wires(p, k: int):
    """The wires of petal k (axis at angle 2 pi k / n): frame, spine, ribs, in the rosette frame."""
    a = 2 * math.pi * k / p["n_petals"]
    ax, ay = math.cos(a), math.sin(a)
    nx, ny = -ay, ax

    def pt(r, s, lift=0.0):
        z = pillow(r, s, p) + lift
        return np.stack([r * ax + s * nx, r * ay + s * ny, z], -1)
    out = []
    # the frame: round the outline at the foot, its centre a radius above the plate (it sits on the plate)
    rr = np.linspace(p["r_root"], p["r_tip"], 60)
    hw = np.maximum(petal_half_width(rr, p) - 0.5 * p["frame_d"], 0)
    loop_r = np.r_[rr, rr[::-1]]
    loop_s = np.r_[hw, -hw[::-1]]
    F = np.stack([loop_r * ax + loop_s * nx, loop_r * ay + loop_s * ny, np.full(len(loop_r), 0.5 * p["frame_d"])], 1)
    out.append(("frame", F, p["frame_d"]))
    # the spine along the axis, on the pillow
    rs = np.linspace(p["r_root"] + 0.2, p["r_tip"] - 0.25, 40)
    S = pt(rs, np.zeros_like(rs), 0.5 * p["rib_d"])
    S[:, 2] = np.maximum(S[:, 2], 0.5 * p["spine_d"])
    out.append(("spine", S, p["spine_d"]))
    # ribs: arches across the pillow, rib_pitch apart, from the frame on one side to the other
    r0, r1 = p["r_root"] + 0.45, p["r_tip"] - 0.35
    n = max(2, int(round((r1 - r0) / p["rib_pitch"])) + 1)
    for r in np.linspace(r0, r1, n):
        h = float(petal_half_width(r, p)) - 0.5 * p["frame_d"]
        if h < 0.35:
            continue
        ss = np.linspace(-h, h, 17)
        R = pt(np.full_like(ss, r), ss, 0.5 * p["rib_d"])
        R[:, 2] = np.maximum(R[:, 2], 0.5 * p["frame_d"])
        out.append(("rib", R, p["rib_d"]))
    return out


def star_field(p=ROSETTE):
    """The inner star as a height field over its outline: a cone folded into star_points ridges (each point's axis
    a ridge, a valley between): (outline_sdf(U, V), top(U, V))."""
    n, R, H = p["star_points"], p["star_r"], p["star_h"]

    def outline(U, V):
        rho = np.hypot(U, V)
        th = np.arctan2(V, U)
        f = np.abs(((th * n / (2 * np.pi)) % 1.0) - 0.5) * 2   # 1 on a point's axis, 0 between points
        r_edge = R * (0.55 + 0.45 * f ** 1.5)
        return (rho - r_edge) * np.minimum(1.0, 1.0)

    def top(U, V):
        rho = np.hypot(U, V)
        th = np.arctan2(V, U)
        f = np.abs(((th * n / (2 * np.pi)) % 1.0) - 0.5) * 2
        cone = H * np.clip(1 - rho / R, 0, None) ** 1.1
        return cone + 0.18 * (f - 0.5) * np.clip(rho / R, 0, 1) * np.clip(1 - rho / R, 0, 1) * 4
    return outline, top


def inner_star(p=ROSETTE, voxel: float = 0.025):
    """The folded star cone as a sheet star_t thick under its top surface, edges rounded: a Manifold."""
    from cad import relief as RL
    outline, top = star_field(p)
    R, H, t = p["star_r"], p["star_h"], p["star_t"]
    ch = RL.PlaneChart()
    u, v, w = RL.grid([-R, -R, -t - 0.2], [R, R, H + 0.4], voxel)
    U2, V2 = np.meshgrid(u, v, indexing="ij")
    D2, T2 = outline(U2, V2), top(U2, V2)

    def field(U, V, W, sl):
        d2 = D2[sl][:, :, None]
        tt = T2[sl][:, :, None]
        # a sheet t thick under the top surface (to the plate at z = 0 under its rim), rounded 0.08 on its edge
        sheet = np.maximum(W - tt, (tt - t) - W)
        r = 0.08
        q = np.stack(np.broadcast_arrays(d2 + r, sheet + r), 0)
        return np.hypot(np.maximum(q[0], 0), np.maximum(q[1], 0)) + np.minimum(np.maximum(q[0], q[1]), 0) - r
    return RL.chart_solid(ch, field, [-R, -R, -t - 0.2], [R, R, H + 0.4], voxel)


def centre_piece(p=ROSETTE, kind: str = "bead", stone_d: float | None = None):
    """The centre: a dome bead on the star's apex, or a round collet seat for a stone of Ø stone_d. Returns
    (Manifold, stone placement dict or None, cutters)."""
    import manifold3d as m3d
    z = p["star_h"]
    if kind == "seat":
        d = float(stone_d or 2.0)
        wall, depth = 0.35, 0.6 * d
        outer = m3d.Manifold.cylinder(depth + 0.3, 0.5 * d + wall, 0.5 * d + wall, 48).translate([0, 0, z - depth + 0.15])
        cut = m3d.Manifold.cylinder(depth + 1.0, 0.5 * d + 0.02, 0.5 * d + 0.02, 48).translate([0, 0, z - 0.25])
        culet = m3d.Manifold.cylinder(3.0, 0.3 * d, 0.3 * d, 32).translate([0, 0, z - depth - 1.0])
        stone = {"shape": "round", "size_mm": (d,), "position": (0.0, 0.0, z + 0.15 - 0.03 * d),
                 "direction": (0.0, 0.0, 1.0), "setting": "bezel"}
        return outer, stone, [cut, culet]
    r = 0.5 * p["bead_d"]
    return m3d.Manifold.sphere(r, 40).translate([0, 0, z - 0.25 * r]), None, []


def ribbed_rosette(n_petals: int | None = None, centre: str = "bead", stone_d: float | None = None, scale: float = 1.0,
                   **overrides):
    """The rosette in its own frame (plate z = 0): (Manifold, meta). n_petals / overrides change ROSETTE; scale
    multiplies every radius and height (never the wire gauges: a smaller rosette keeps castable wires)."""
    import manifold3d as m3d
    p = dict(ROSETTE, **overrides)
    if n_petals:
        p["n_petals"] = int(n_petals)
    for k in ("r_root", "r_tip", "half_w", "rise", "star_r", "star_h", "bead_d"):
        p[k] = p[k] * scale
    # neighbours may touch but never overlap far: a petal's half width under its angular half pitch at its widest
    widest = float(np.max(petal_half_width(np.linspace(p["r_root"], p["r_tip"], 200), p)
                          / np.linspace(p["r_root"], p["r_tip"], 200)))
    half_pitch = math.sin(math.pi / p["n_petals"])
    if widest > OVERLAP * half_pitch:
        p["half_w"] *= OVERLAP * half_pitch / widest
    p["rib_pitch"] = max(p["rib_pitch"], p["rib_d"] + 0.1)   # a gap of 0.1 between ribs at least (no bridged pair)
    parts = []
    counts = {"frame": 0, "spine": 0, "rib": 0}
    for k in range(p["n_petals"]):
        for kind, P, d in _petal_wires(p, k):
            parts.append(wire(P, d))
            counts[kind] += 1
    # the petals' roots run in under the star's sheet: star and petals are one piece
    parts.append(inner_star(p))
    c, stone, cutters = centre_piece(p, centre, stone_d)
    parts.append(c)
    man = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    for cut in cutters:
        man = man - cut
    meta = {"n_petals": p["n_petals"], "ribs": counts["rib"], "rib_pitch": round(p["rib_pitch"], 3),
            "rib_d": p["rib_d"], "frame_d": p["frame_d"], "r_tip": round(p["r_tip"], 2), "rise": round(p["rise"], 2),
            "star_points": p["star_points"], "centre": centre, "stone": stone, "source": SOURCE}
    return man, meta


def place(man, M):
    """The rosette moved by a 4x4 frame (rows 0-2 used)."""
    return man.transform(np.asarray(M, float)[:3])
