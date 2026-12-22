"""The oval dome / signet-cocktail head (FULL-CAD track J, template head.dome): a bombé or saddle oval plate over a
flared gallery onto a tapered shank, the plate pierced or carved with a relief motif, a rosette centrepiece, the
gallery openwork or textured. One closed solid per part (manifold3d), unioned by the plan.

    plate     an oval plate on a SaddleChart (z = z0 + k x y - x^2/2rx - y^2/2ry): pierced with a flower-of-life
              lattice (relief.FlowerOfLife), or a solid plate with a raised / sunk motif or a texture
              (relief.relief_plate); a round rim wire on its edge and a skirt wall under it with a bead at its foot
    gallery   two fans (relief.GraphXChart: x = f(y, z)) from the skirt down onto the shank's shoulders, each a
              sheet that flares from the shank's width to the plate's length; openwork (the same lattice) or a
              plain / pebbled / hammered / bark skin; a solid foot band where it lands on the shank
    shank     a tapered band round the finger (relief.BandChart): wide at the shoulders, narrow at the bottom, its
              outside a rounded court, hollowed from the finger side into a U channel (skin `skin`, lips `lip`
              where it bears on the finger) except over a solid sizing bar at the bottom (CONV §2 resize rule)
    rosette   cad.rosette.ribbed_rosette on the plate (n petals, ribbed cages, star cone, bead or seat)

The defaults are the TAKIM 6 R designer ring's, measured on its sections (analysis/track_j/README.md): ID 18.6, plate
24.2 x 30.8 (semi-axes 12.1 x 15.4) at z 10.9-11.2 twisted k 0.013, sheet 0.26 (reads ~0.29 on sections: the edge rounding), rim Ø 0.65
(TAKIM's fans meet the rim directly: no skirt; skirt_h > 0 adds a wall with a foot bead), gallery from z 1 on the
shank's skin (y ± 2.7) to the rim, shank W 4.4 bottom → 5.4 shoulders, T 1.2 bottom → 1.25, skin 0.26 and lips 0.42
(the designer's 0.3-0.45 / 0.6, thinned so the ring weighs within 15 % of the designer's), sizing bar ± 20°, a
10-petal rosette at (0.37, 0.68).

    parts, meta = dome_head(DOME)            # [(name, role, Manifold)], meta
"""
from __future__ import annotations

import math

import numpy as np

from cad import relief as RL

DOME = {
    "id_mm": 18.6,
    # plate
    "a": 12.1, "b": 15.4, "z0": 10.9, "k": 0.013, "rx": None, "ry": None, "sheet": 0.26,
    "plate": "pierce",            # pierce | relief | texture | plain
    "motif": "flower_of_life",    # flower_of_life | petals | scales | hex | diamond
    "relief_depth": 0.30, "texture": "pebble", "texture_scale": 1.0, "plate_t": 0.5,
    "rim_d": 0.65, "skirt_h": 0.0, "skirt_t": 0.30, "foot_d": 0.70,
    # gallery
    "gallery": "openwork",        # openwork | pebble | hammered | bark | plain
    "zb": 1.0, "xb": 10.35, "yb": 2.7, "a_in": 11.85, "fan_t": 0.28, "fan_foot": 0.7,
    # shank
    "w_bottom": 4.4, "w_shoulder": 5.4, "t_bottom": 1.2, "t_shoulder": 1.25, "skin": 0.26, "lip": 0.42,
    "bar_deg": 20.0, "shoulder_deg": 80.0, "hollow": True,
    # rosette
    "rosette": True, "n_petals": 10, "centre": "bead", "stone_d": None, "rosette_at": (0.37, 0.68),
    "rosette_scale": 1.0,
    # lattice
    "R": RL.FOL["R"], "line_w": RL.FOL["line_w"], "voxel": 0.03,
}
SOURCE = "TAKIM 6 R designer ring (sections, track J)"
MAX_EDGE_MM = 0.09     # delivered facets: none wider than the printer's 0.1 mm detail edge (detail_metrics.PRINTER)
END_SOLID_DEG = 10.0   # the shank is solid over this much arc below each shoulder (it runs on into the fan's foot)
FOOT_INSET = 0.0       # a fan's foot is as wide as the band where it stands on it   # the shank's channel walls thin away over this much arc before the shoulder: it ends as a skin


def plate_chart(p) -> RL.SaddleChart:
    return RL.SaddleChart(p["z0"], p["k"], p["rx"], p["ry"])


def _motif(p, kind: str | None = None):
    kind = kind or p["motif"]
    if kind == "flower_of_life":
        return RL.FlowerOfLife(R=p["R"], line_w=p["line_w"], rot_deg=30.0, triangles="up")
    raise ValueError(f"the pierced plate takes the flower-of-life lattice, not {kind!r}")


def relief_height(kind: str, U, V, du: float, depth: float, p=None):
    """A raised (depth > 0) / sunk (< 0) relief motif on a (u, v) grid: petals (the flower-of-life's vesicas), scales,
    a hex or diamond grid's lines, or the flower-of-life's outlines as raised wires."""
    if kind in ("flower_of_life", "petals"):
        M = RL.FlowerOfLife(R=(p or DOME)["R"], rot_deg=30.0)
        inside = M.petals(U, V, inset=0.12) if kind == "petals" else M.lines(U, V) - 0.17
        return RL.motif_relief(inside, du, depth, soft=0.05)
    if kind == "scales":
        return RL._soft(RL.scales(U, V, 2.4, abs(depth)) * np.sign(depth), du, 0.03)
    if kind in ("hex", "diamond", "square"):
        return RL.motif_relief(RL.geometric(U, V, 2.0, 0.35, kind), du, depth, soft=0.05)
    raise ValueError(f"unknown relief motif {kind!r}")


def build_rim(p, t: float):
    """The rim wire on the plate's edge, the skirt wall under it and the bead at its foot: one loop solid swept round
    the oval (relief.loop_solid), its profile across the edge in the plate's normal (v) and outward (w)."""
    ch = plate_chart(p)
    a, b = p["a"], p["b"]
    rim_r, sk_t, sk_h, foot_r = 0.5 * p["rim_d"], p["skirt_t"], p["skirt_h"], 0.5 * p["foot_d"]
    wc = t - rim_r + 0.08                     # the wire's axis: proud of the sheet by 0.08 + its radius - t

    def curve(tt):
        ph = 2 * np.pi * tt
        x, y = (a - rim_r) * np.cos(ph), (b - rim_r) * np.sin(ph)
        return ch.xyz(x, y, np.full_like(x, wc))

    def up(tt):
        ph = 2 * np.pi * tt
        return ch.normal((a - rim_r) * np.cos(ph), (b - rim_r) * np.sin(ph))
    drop = sk_h + wc if sk_h > 0 else rim_r   # from the wire's axis down to the skirt's foot

    def profile(V, W):
        wire = np.hypot(V, W) - rim_r
        if sk_h <= 0:
            return wire
        skirt = RL.rounded_slab(np.abs(W) - 0.5 * sk_t, V, -drop, 0.0, 0.08)
        foot = np.hypot(V + drop - foot_r, W) - foot_r
        return RL.smooth_union(RL.smooth_union(wire, skirt, 0.06), foot, 0.06)
    if sk_h <= 0:  # the wire alone: an exact tube
        return RL.tube_loop(curve, up, rim_r)
    r = max(rim_r, foot_r) + 0.1
    # the ellipse runs counter-clockwise seen from +Z: T x up points outward
    return RL.loop_solid(curve, up, profile, (-drop - 0.1, -r), (rim_r + 0.1, r), p["voxel"], outward=1.0)


def build_plate(p):
    """The oval plate (pierced, relief, texture or plain) and its rim / skirt: [Manifold, Manifold]."""
    ch = plate_chart(p)
    a, b = p["a"], p["b"]
    rim_r = 0.5 * p["rim_d"]
    t = p["sheet"] if p["plate"] == "pierce" else p["plate_t"]
    lo, hi = [-a + rim_r - 0.3, -b + rim_r - 0.3], [a - rim_r + 0.3, b - rim_r + 0.3]

    def outline(U, V):
        return RL.ellipse_sdf(U, V, a - rim_r, b - rim_r)   # the field's edge runs along the rim wire's axis
    rim = build_rim(p, t)
    if p["plate"] == "pierce":
        M = _Clipped(_motif(p), lambda U, V: outline(U, V) + 0.15)   # no hole within 0.15 of the rim wire
        return [RL.pierced_plate(ch, outline, M, lo, hi, thickness=t, voxel=p["voxel"]), rim]
    u, v, _ = RL.grid(lo + [0], hi + [1], p["voxel"])
    U2, V2 = np.meshgrid(u, v, indexing="ij")
    du = p["voxel"]
    if p["plate"] == "relief":
        H = relief_height(p["motif"], U2, V2, du, p["relief_depth"], p)
    elif p["plate"] == "texture":
        H = RL.texture_field(p["texture"], U2, V2, du, p["texture_scale"])
        H = H - (H.max() if H.max() <= 0 else 0)
    else:
        H = np.zeros_like(U2)
    d = outline(U2, V2)
    H = H * np.clip(-d / 0.5, 0, 1)            # the motif fades out before the rim
    return [RL.relief_plate(ch, outline, H, lo, hi, t, 0.1, p["voxel"]), rim]


class _Clipped:
    """A motif whose holes stop short of an outline (a border of plain metal)."""

    def __init__(self, motif, border):
        self.m, self.border = motif, border

    def holes(self, U, V):
        return np.maximum(self.m.holes(U, V), self.border(U, V) + 0.5 * self.m.line_w)

    def lines(self, U, V):
        return self.m.lines(U, V)

    def plain_petal_outlines(self, U, V):
        return self.m.plain_petal_outlines(U, V)

    @property
    def line_w(self):
        return self.m.line_w


def fan_geometry(p, side: float):
    """The fan of one side: (f(y, z) -> x, top(y) -> z, outline sdf(y, z), chart). At its foot it lies on the middle
    of the shank's skin, so the band's skin runs on as the fan."""
    a, b, ch = p["a"], p["b"], plate_chart(p)
    # its foot lies inside the band's rounded outer corners (half width less FOOT_INSET) and its outer face
    # just inside the band's outer face, so the band runs on into the fan without a ledge
    p = dict(p, xb=0.5 * p["id_mm"] + p["t_shoulder"] - 0.5 * p["fan_t"],
             yb=min(p["yb"], 0.5 * p["w_shoulder"] - FOOT_INSET))
    rim_r = 0.5 * p["rim_d"]
    a_in = min(p["a_in"], a - rim_r)

    def x_rim(y):
        return side * (a - rim_r) * np.sqrt(np.clip(1 - (y / (b - rim_r)) ** 2, 0, None))

    def top(y):  # the skirt's foot under the rim (or the rim itself), plus a little: the fan's top sinks into it
        return ch.f(x_rim(y), y) - p["skirt_h"] + (0.45 if p["skirt_h"] > 0 else 0.1)

    zb = p["zb"]

    def tau(y, z):
        return np.clip((z - zb) / np.maximum(top(y) - zb, 0.5), 0, 1.2)

    def f(y, z):
        ta = np.clip(tau(y, z), 0, 1)
        A = p["xb"] + (a_in - p["xb"]) * np.sin(0.5 * np.pi * ta) ** 1.3
        return side * A * np.sqrt(np.clip(1 - (y / (b - rim_r)) ** 2, 0.02, None))

    r0, T = 0.5 * p["id_mm"], p["t_shoulder"]
    ths = math.radians(p["shoulder_deg"])
    z_end = (r0 + T) * math.cos(ths)

    def band_half_width(z):
        """The shank's half width where its outside reaches height z (its taper: W grows to the shoulders)."""
        th = np.arccos(np.clip(z / (r0 + T), -1, 1))
        tt = np.clip((math.pi - th) / (math.pi - ths), 0, 1)
        return 0.5 * (p["w_bottom"] + (p["w_shoulder"] - p["w_bottom"]) * tt ** 2)

    def outline(y, z):
        ta = np.clip(tau(y, z), 0, 1)
        y_edge = p["yb"] + ((b - rim_r) * 0.985 - p["yb"]) * ta ** 1.5
        y_edge = np.where(z < z_end, np.minimum(y_edge, band_half_width(z)), y_edge)   # the foot never overhangs
        return np.maximum.reduce([(zb - 0.6) - z, z - top(y), np.abs(y) - y_edge])
    return f, top, outline, RL.GraphXChart(f, side=side)


def build_fan(p, side: float):
    """One gallery fan, as a sheet fan_t thick about its surface."""
    f, top, outline, ch = fan_geometry(p, side)
    b, vox, t = p["b"], p["voxel"], p["fan_t"]
    z_hi = float(np.max(top(np.linspace(-b, b, 200)))) + 0.2
    lo, hi = [-b, p["zb"] - 0.8], [b, z_hi]
    u, v, w = RL.grid(lo + [-t], hi + [t], vox)
    U2, V2 = np.meshgrid(u, v, indexing="ij")
    d_out = outline(U2, V2)
    if p["gallery"] == "openwork":
        # the pattern in arc length along the fan (p, z): the fan's slope across y stretches it
        fy = np.gradient(f(U2, V2), u, axis=0)
        ds = np.sqrt(1 + fy ** 2)
        P = np.cumsum(ds, axis=0) * vox
        P -= P[np.argmin(np.abs(u))][None, :]
        M = RL.FlowerOfLife(R=p["R"], line_w=p["line_w"], rot_deg=30.0, triangles="all")
        holes = M.holes(P, V2)
        z_end = (0.5 * p["id_mm"] + p["t_shoulder"]) * math.cos(math.radians(p["shoulder_deg"]))
        foot = (V2 - z_end) - p["fan_foot"]
        holes = np.maximum.reduce([holes, d_out + 0.35 + 0.5 * p["line_w"], -foot])
        d2 = np.maximum(d_out, -holes)
        H = None
    else:
        d2 = d_out
        H = None
        if p["gallery"] in RL.TEXTURES:
            H = RL.texture_field(p["gallery"], U2, V2, vox, p.get("texture_scale", 1.0))
            H = H - (H.max() if H.max() <= 0 else 0)
            H = H * np.clip(-d_out / 0.5, 0, 1)
    tt = t if H is None else 0.40   # a textured fan is a solid wall that carries its texture
    # the foot: as thick as the band where it stands on the shank (down to the bore), thinning into the sheet over
    # fan_foot, so the band's end and its channel's mouth sit inside one smooth foot (no step at the shoulder)
    band_in = p["t_shoulder"] - tt + 0.05                           # from the sheet's inner face down past the bore
    z_end = (0.5 * p["id_mm"] + p["t_shoulder"]) * math.cos(math.radians(p["shoulder_deg"]))  # the band's end
    s_ = np.clip((z_end + p["fan_foot"] - V2) / p["fan_foot"], 0, 1)
    # its inner face follows the bore's circle where it stands on the band (no jog where the band's inside ends)
    r0 = 0.5 * p["id_mm"]
    xb = r0 + p["t_shoulder"] - 0.5 * tt
    w_in = np.sqrt(np.clip(r0 * r0 - V2 * V2, 0, None)) - xb - 0.03
    W_LO = -0.5 * tt + (w_in + 0.5 * tt) * (s_ * s_ * (3 - 2 * s_))  # smoothstep: tangent into the sheet
    band_in = max(band_in, float(-W_LO.min()) - 0.5 * tt)

    R_FOOT = 0.06 + (0.45 * p["t_shoulder"] - 0.06) * s_            # the foot rounds like the band it stands on

    def field(U, V, W, sl):
        w0 = W_LO[sl][:, :, None]
        w1 = 0.5 * tt + (0 if H is None else 0.35)
        r = np.minimum(R_FOOT[sl][:, :, None], 0.49 * (w1 - w0))
        qx = d2[sl][:, :, None] + r
        qw = np.abs(W - 0.5 * (w0 + w1)) - (0.5 * (w1 - w0) - r)
        base = np.hypot(np.maximum(qx, 0), np.maximum(qw, 0)) + np.minimum(np.maximum(qx, qw), 0) - r
        if H is not None:
            base = np.maximum(base, W - (0.5 * tt + H[sl][:, :, None]))
        return base
    hi_w = 0.5 * tt + (0.4 if H is not None else 0.1)
    return RL.chart_solid(ch, field, [lo[0], lo[1], -0.5 * tt - band_in - 0.1], [hi[0], hi[1], hi_w], vox)


def build_shank(p):
    """The tapered U-channel band from shoulder to shoulder through the bottom."""
    r0 = 0.5 * p["id_mm"]
    ch = RL.BandChart(r0)
    ths = math.radians(p["shoulder_deg"])
    vox = p["voxel"]
    lo = [r0 * ths, -0.5 * p["w_shoulder"] - 0.1, -0.1]
    hi = [r0 * (2 * math.pi - ths), 0.5 * p["w_shoulder"] + 0.1, p["t_shoulder"] + 0.1]

    def field(U, V, W, sl):
        th = U / r0
        tt = np.clip((math.pi - th) / (math.pi - ths), -1, 1)      # 0 at the bottom, ±1 at the shoulders
        Wd = p["w_bottom"] + (p["w_shoulder"] - p["w_bottom"]) * tt ** 2
        T = p["t_bottom"] + (p["t_shoulder"] - p["t_bottom"]) * tt ** 2
        hw = 0.5 * Wd
        # the outside: a court section, its outer corners rounded 0.45 T, the bore edges 0.12
        rc = 0.45 * T
        qx = np.abs(V) - (hw - rc)
        qw = W - (T - rc)
        outer = np.hypot(np.maximum(qx, 0), np.maximum(qw, 0)) + np.minimum(np.maximum(qx, qw), 0) - rc
        outer = np.maximum(outer, -W)                                # flat on the finger (the bore)
        ends = r0 * (np.abs(th - math.pi) - (math.pi - ths))         # the band stops at the shoulders
        body = np.maximum(outer, ends)
        if not p["hollow"]:
            return body
        # the U channel from the finger side: skin over it, lips each side, solid over the sizing bar and over the
        # last END_SOLID_DEG before the shoulders, where the band runs on solid into the fans' feet
        cw = hw - p["lip"]
        rcc = 0.25
        cx = np.abs(V) - (cw - rcc)
        cz = W - (T - p["skin"] - rcc)
        chan = np.hypot(np.maximum(cx, 0), np.maximum(cz, 0)) + np.minimum(np.maximum(cx, cz), 0) - rcc
        bar = r0 * (math.radians(p["bar_deg"]) - np.abs(th - math.pi))
        chan = -RL.smooth_union(-chan, -bar, 0.3)                    # the channel ends round over the bar
        end = r0 * (np.abs(th - math.pi) - ((math.pi - ths) - math.radians(END_SOLID_DEG)))
        chan = -RL.smooth_union(-chan, -end, 0.3)                    # ... and before the shoulders
        return -RL.smooth_union(-body, chan, 0.12)                    # body minus channel, its edges rounded
    return RL.chart_solid(ch, field, lo, hi, vox)


def rosette_frame(p) -> np.ndarray:
    """Where the rosette sits: on the plate's top at rosette_at, along the plate's normal."""
    ch = plate_chart(p)
    cx, cy = p["rosette_at"]
    t = p["sheet"] if p["plate"] == "pierce" else p["plate_t"]
    n = ch.normal(np.array([cx]), np.array([cy]))[0]
    o = ch.xyz(np.array([cx]), np.array([cy]), np.array([t - 0.05]))[0]
    x = np.cross([0, 1.0, 0], n)
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, n, o
    return M


TURN_REFINE_DEG = 1.0   # facets beside an edge turning more than this are split to MAX_EDGE_MM (refine_turning)


KISS_MM = 2e-4   # separate_kisses: how far two touching sheets' shared positions are pulled apart (0.2 um)


def separate_kisses(mesh, d: float = KISS_MM):
    """Where two parts of the union only touch (a wire tangent to a plate), manifold3d keeps two vertices at one
    position: right in memory, but an STL reader welds them into an edge of four faces. Every such vertex moves d
    inward along its own normal (or, where the copies share a normal, towards its own faces' centroid), so the
    touching sheets sit apart and the delivered STL stays watertight."""
    import trimesh
    V = np.asarray(mesh.vertices, np.float64).copy()
    F = np.asarray(mesh.faces)
    for it in range(4):
        key = np.ascontiguousarray(V.astype(np.float32)).view(np.dtype((np.void, 12))).ravel()
        _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
        dup = np.nonzero(cnt[inv] > 1)[0]
        if not len(dup):
            break
        m = trimesh.Trimesh(V, F, process=False)
        if it == 0:
            V[dup] -= d * m.vertex_normals[dup]
        else:  # towards the centroid of its own faces: two copies never share their faces
            cen = m.triangles_center
            acc = np.zeros((len(V), 3))
            n = np.zeros(len(V))
            for k in range(3):
                np.add.at(acc, F[:, k], cen)
                np.add.at(n, F[:, k], 1)
            to = acc[dup] / n[dup, None] - V[dup]
            V[dup] += d * to / np.maximum(np.linalg.norm(to, axis=1, keepdims=True), 1e-12)
    return trimesh.Trimesh(V, F, process=False)


def finish_mesh(mesh):
    """The dome's tessellation as delivered: refine_turning, then separate_kisses (cad.plan.to_mesh's mesh_post)."""
    return separate_kisses(refine_turning(mesh))


def _faces_by_turning_edges(V: np.ndarray, F: np.ndarray, turn_deg: float) -> np.ndarray:
    """Faces on either side of an edge turning more than turn_deg. trimesh's face_adjacency held over 1 GB on 4 M
    faces; this keeps one edge number per face corner and one float32 normal per face."""
    import texture as T
    uniq, inv = T._edges(F, len(V))
    corner = np.argsort(inv.ravel(), kind="stable")
    count = np.bincount(inv.ravel(), minlength=len(uniq))
    first = (np.cumsum(count) - count)[count == 2]
    a, b = corner[first] // 3, corner[first + 1] // 3
    del corner, count, inv
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]).astype(np.float32)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-20)
    turn = np.einsum("ij,ij->i", N[a], N[b]) < math.cos(math.radians(turn_deg))
    near = np.zeros(len(F), bool)
    near[a[turn]] = near[b[turn]] = True
    return near


def refine_turning(mesh, max_edge: float = MAX_EDGE_MM, turn_deg: float = TURN_REFINE_DEG):
    """Split (conforming longest-edge bisection, texture.bisect_local) every facet longer than max_edge that meets
    a turning edge: a big flat facet beside a rounded edge then turns into it over facets the printer resolves
    (detail_metrics' wide pairs), while flat fields keep their few big facets. Watertight in, watertight out."""
    import texture as T
    import trimesh
    for _ in range(3):
        V, F = np.asarray(mesh.vertices, np.float64), np.asarray(mesh.faces, np.int64)
        longest = np.maximum.reduce([np.linalg.norm(V[F[:, k]] - V[F[:, (k + 1) % 3]], axis=1) for k in range(3)])
        mask = _faces_by_turning_edges(V, F, turn_deg) & (longest > max_edge)
        if not mask.any():
            break
        mesh, _ = T.bisect_local(mesh, mask, max_edge)
        mesh = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False)
    return mesh


def dome_head(params: dict | None = None):
    """Every part of the dome ring: ([(name, role, Manifold)], meta). Deterministic."""
    import time

    from cad import rosette as RO
    p = dict(DOME, **(params or {}))
    out, secs = [], {}
    t0 = time.time()
    plate, rim = build_plate(p)
    out.append(("dome_plate", "head", plate))
    out.append(("dome_rim", "head", rim))
    secs["plate"] = round(time.time() - t0, 1)
    for side, nm in ((-1.0, "gallery_left"), (1.0, "gallery_right")):
        t0 = time.time()
        out.append((nm, "gallery", build_fan(p, side)))
        secs[nm] = round(time.time() - t0, 1)
    t0 = time.time()
    out.append(("shank", "shank", build_shank(p)))
    secs["shank"] = round(time.time() - t0, 1)
    stones, meta_r = [], None
    if p["rosette"]:
        t0 = time.time()
        man, meta_r = RO.ribbed_rosette(p["n_petals"], p["centre"], p["stone_d"], p["rosette_scale"])
        M = rosette_frame(p)
        out.append(("rosette", "ornament", RO.place(man, M)))
        if meta_r.get("stone"):
            s = dict(meta_r["stone"])
            s["position"] = tuple((M @ np.r_[s["position"], 1.0])[:3])
            s["direction"] = tuple(M[:3, 2])
            stones.append(s)
        secs["rosette"] = round(time.time() - t0, 1)
    meta = {"params": {k: v for k, v in p.items()}, "rosette": meta_r, "stones": stones, "seconds": secs,
            "source": SOURCE}
    return out, meta


def union(parts):
    import manifold3d as m3d
    return m3d.Manifold.batch_boolean([m for _, _, m in parts], m3d.OpType.Add)


# ---------------------------------------------------------------------------------------------------------
# The design intent of a dome ring (cad.intent.design_intent's hook) and the plan's builder (cad.plan.build)
# ---------------------------------------------------------------------------------------------------------

DOME_TYPES = ("ring.cocktail.dome", "ring.signet")
DOME_MOTIFS = ("motif.flower_of_life", "motif.ribbed_rosette")
TEXTURE_TECH = {"texture.pebble": "pebble", "texture.hammered": "hammered", "texture.bark": "bark"}


def is_dome(spec) -> bool:
    """A reading the dome builder takes: head.dome_plate, or a dome / signet piece read with the dome's motifs."""
    hs = spec.head.style if spec.head is not None else None
    if hs == "head.dome_plate":
        return True
    return spec.piece.type in DOME_TYPES and hs in (None, "head.signet_table") and \
        any(m in DOME_MOTIFS for m in spec.motifs)


def _petal_count(spec, overrides) -> int:
    import re
    if (overrides or {}).get("petals"):
        return int(overrides["petals"])
    m = re.search(r"(\d+)[- ]?petal", spec.notes or "")
    if m:
        return int(m.group(1))
    words = {"eight": 8, "nine": 9, "ten": 10, "twelve": 12, "six": 6, "seven": 7, "five": 5}
    m = re.search(r"(" + "|".join(words) + r")[- ]petal", (spec.notes or "").lower())
    return words[m.group(1)] if m else DOME["n_petals"]


def reading_params(spec, id_mm: float, overrides: dict | None = None) -> tuple[dict, list]:
    """The dome's parameters from the reading, at the designer's proportions over the finger (DOME is TAKIM 6 R at
    ID 18.6): (params, report rows)."""
    k = id_mm / DOME["id_mm"]
    p = dict(DOME)
    for key in ("a", "b", "z0", "a_in", "yb", "zb"):
        p[key] = DOME[key] * k
    p["id_mm"] = id_mm
    p["k"] = DOME["k"] / k ** 2
    p["rosette_at"] = tuple(v * k for v in DOME["rosette_at"])
    rows = []
    tech, motifs = set(spec.techniques), set(spec.motifs)
    tex = [TEXTURE_TECH[t] for t in spec.techniques if t in TEXTURE_TECH]
    if "openwork.pierced_sheet" in tech or ("motif.flower_of_life" in motifs and spec.openwork and
                                            "relief.repousse_style" not in tech):
        p["plate"], why = "pierce", "a pierced flower-of-life sheet (openwork in the reading)"
    elif "relief.repousse_style" in tech or "engraving.relief_cast" in tech:
        p["plate"] = "relief"
        p["relief_depth"] = 0.30 if "relief.repousse_style" in tech else -0.30
        p["motif"] = "flower_of_life" if "motif.flower_of_life" in motifs else \
            "scales" if "texture.scale" in tech else "petals"
        why = f"a {'raised' if p['relief_depth'] > 0 else 'sunk'} {p['motif']} relief {abs(p['relief_depth'])} mm"
    elif tex and not motifs - set(DOME_MOTIFS):
        p["plate"], p["texture"] = "texture", tex[0]
        why = f"a {tex[0]} texture over the plate"
    else:
        p["plate"], why = "plain", "a plain polished plate"
    rows.append({"element": "head", "photo": f"{spec.piece.type} {sorted(motifs)} {sorted(tech)}", "sketch": "-",
                 "intent": f"oval dome plate {2 * p['a']:.1f} x {2 * p['b']:.1f}, {why}", "why": SOURCE})
    if p["plate"] != "texture" and tex:
        p["gallery"], gw = tex[0], f"{tex[0]} sides"
    elif spec.openwork:
        p["gallery"], gw = "openwork", "openwork flower-of-life fans"
    else:
        p["gallery"], gw = "plain", "plain fans"
    rows.append({"element": "gallery", "photo": "the sides under the plate", "sketch": "-",
                 "intent": f"two flared fans onto the shoulders: {gw}", "why": SOURCE})
    p["rosette"] = "motif.ribbed_rosette" in motifs or any(w in (spec.notes or "").lower() for w in ("rosette", "flower"))
    p["n_petals"] = _petal_count(spec, overrides)
    main = spec.main_stone()
    if main is not None and main.role == "centre":
        p["centre"], p["stone_d"] = "seat", float(main.size_mm_est or max(1.5, 0.12 * id_mm))
    elif "seat" in (spec.notes or "").lower():   # "a small centre seat": a seat for a small stone (0.08 x ID)
        p["centre"], p["stone_d"] = "seat", round(0.08 * id_mm, 2)
    if p["rosette"]:
        rows.append({"element": "rosette", "photo": "the centre flower", "sketch": "-",
                     "intent": f"{p['n_petals']}-petal ribbed rosette, centre {p['centre']}", "why": SOURCE})
    taper = spec.shank.taper if spec.shank is not None else "tapered"
    if taper == "none":
        p["w_bottom"] = p["w_shoulder"]
    elif taper == "reverse_tapered":
        p["w_bottom"], p["w_shoulder"] = p["w_shoulder"], p["w_bottom"]
    rows.append({"element": "shank", "photo": f"taper {taper}", "sketch": "-",
                 "intent": f"W {p['w_bottom']} bottom -> {p['w_shoulder']} shoulders, T {p['t_bottom']} -> "
                           f"{p['t_shoulder']}, hollowed U channel, sizing bar ±{p['bar_deg']}°",
                 "why": "TAKIM 6 R's shank; CONV §2 resize rule (a solid bar at the bottom)"})
    return p, rows


HEAD_KEYS = ("a", "b", "z0", "k", "rx", "ry", "sheet", "plate", "motif", "relief_depth", "texture", "texture_scale",
             "plate_t", "rim_d", "skirt_h", "skirt_t", "foot_d", "R", "line_w", "voxel")
GALLERY_KEYS = ("gallery", "zb", "xb", "yb", "a_in", "fan_t", "fan_foot")
SHANK_KEYS = ("w_bottom", "w_shoulder", "t_bottom", "t_shoulder", "skin", "lip", "bar_deg", "shoulder_deg", "hollow")
ROSETTE_KEYS = ("rosette", "n_petals", "centre", "stone_d", "rosette_at", "rosette_scale")


def dome_intent(spec, rec, id_mm: float, karat: int, report: list, overrides: dict | None = None):
    """The complete DesignIntent of a dome ring (cad.intent.DesignIntent): shank, plate head, gallery, rosette, their
    joints, the hidden sides and the centre stone if the reading has one."""
    from cad import intent as I
    p, rows = reading_params(spec, id_mm, overrides)
    report += rows
    it = I.DesignIntent(spec.piece.type, id_mm, int(karat), str(rec.metal["colour"].value), spec.symmetry,
                        report=report)
    r0 = id_mm / 2
    th = np.array(I.ANGLES, float)
    tt = np.clip((180 - th) / (180 - p["shoulder_deg"]), 0, 1)
    path = {"theta": th.tolist(), "w": (p["w_bottom"] + (p["w_shoulder"] - p["w_bottom"]) * tt ** 2).round(3).tolist(),
            "t": (p["t_bottom"] + (p["t_shoulder"] - p["t_bottom"]) * tt ** 2).round(3).tolist(),
            "y": [0.0] * len(th), "r_in": [r0] * len(th)}
    E = I.Element
    els = [E("shank", "shank", "shank.tapered", "dome", {k: p[k] for k in SHANK_KEYS} | {"profile": "profile.court"},
             path, {"kind": "flowing"}, ["U channel from the finger side, skin 0.35, lips 0.6"]),
           E("head", "head", "head.dome_plate", "dome", {k: p[k] for k in HEAD_KEYS}, None,
             {"kind": "crisp" if p["plate"] == "pierce" else "flowing"}, ["the plate's underside: open to the gallery"]),
           E("gallery", "gallery", "head.dome_plate.gallery", "dome", {k: p[k] for k in GALLERY_KEYS}, None,
             {"kind": "crisp" if p["gallery"] == "openwork" else "flowing"})]
    jts = [I.Joint("shank", "gallery", "shoulder_blend", 90.0, {}, "grammar.yaml joints.shoulder_blend"),
           I.Joint("gallery", "head", "weld", None, {}, "the fans sink into the skirt wall")]
    if p["rosette"]:
        els.append(E("rosette", "ornament", "ornament.ribbed_rosette", "dome", {k: p[k] for k in ROSETTE_KEYS},
                     None, {"kind": "flowing"}))
        jts.append(I.Joint("head", "rosette", "weld", 0.0, {}, "the rosette's frames sit on the plate"))
    stones = []
    if p["centre"] == "seat":
        from cad import rosette as RO
        M = rosette_frame(p)
        _, st, _ = RO.centre_piece(RO.ROSETTE, "seat", p["stone_d"])
        pos = (M @ np.r_[st["position"], 1.0])[:3]
        stones.append(I.StoneIntent("round", (p["stone_d"],), tuple(pos.round(4)), tuple(M[:3, 2].round(6)), "bezel",
                                    "rosette", 0))
    it.elements, it.joints, it.stones = els, jts, stones
    it.archetype = "dome"
    it.sides = {"back": {"element": "shank", "spec": f"plain sizing bar ±{p['bar_deg']}° at the bottom, solid "
                                                     f"{p['t_bottom']} thick (CONV §2 resize)"},
                "underside": {"parts": [{"element": "shank", "spec": "U channel open to the finger, lips 0.6"},
                                        {"element": "head", "spec": "the plate's underside open to the gallery"}]},
                "gallery": {"element": "gallery", "spec": f"two {p['gallery']} fans from the skirt to the shoulders"}}
    it.expect = {"id_mm": round(id_mm, 3), "bottom_w": p["w_bottom"], "bottom_t": p["t_bottom"],
                 "head_top": round(p["z0"] + p["sheet"] + (2.05 * p["rosette_scale"] + 0.5 if p["rosette"] else 0), 2),
                 "head_x": round(2 * p["a"], 2), "head_y": round(2 * p["b"], 2), "arms": 0, "stones": len(stones),
                 "main_stone_mm": p["stone_d"] or 0.0}
    return it


def params_of(d: dict) -> dict:
    """The dome's parameters back from a dome intent (as a dict)."""
    p = dict(DOME)
    for e in d["elements"]:
        if e.get("component") == "dome":
            p.update({k: (tuple(v) if k == "rosette_at" else v) for k, v in e["params"].items() if k in DOME})
    p["id_mm"] = d["id_mm"]
    if not any(e["template"] == "ornament.ribbed_rosette" for e in d["elements"]):
        p["rosette"] = False
    return p


def build_from_intent(d: dict, report: list):
    """cad.plan.build's dome branch: Parts (cad.types.Part) of every dome element and the stones they seat."""
    from cad.types import Part, StonePlacement
    p = params_of(d)
    parts, meta = dome_head(p)
    out = []
    for name, role, man in parts:
        st = []
        if name == "rosette":
            st = [StonePlacement(s["shape"], tuple(s["size_mm"]), tuple(s["position"]), tuple(s["direction"]),
                                 "bezel", None, "diamond", name) for s in meta["stones"]]
        out.append(Part(name, role, man, st, meta={"template": "head.dome_plate", "built_by": "cad.dome"}))
        report.append({"element": name, "built": f"cad.dome {name}", "stones": len(st)})
    report.append({"element": "head", "built": f"dome: plate {p['plate']}, gallery {p['gallery']}, "
                                               f"{p['n_petals'] if p['rosette'] else 0}-petal rosette",
                   "seconds": meta["seconds"]})
    return out
