"""Envelope fit and lattice regeneration for openwork heads the AI got wrong (issue #73 item 3).

Tripo keeps an openwork dome's topology but not its form: on CB11 (an oval bombé of diamond-shaped
cells with bright-cut bars) the cells stayed open, yet the dome came back as a tilted, nearly flat
plate (6 mm tall at the apex and leaning 12° along its length; the photo's bombé stands on a level rim).
Raising the gauge (lattice.enforce_gauges) cannot fix a form, so the head is rebuilt:

1. Envelope. The footprint (semi-axes along the shank's mid-plane and along the finger) is measured on
   the AI mesh; the cap's height comes from the photo: a short sweep of heights, each built and scored
   by judge.silhouette_match against the photo's mask; the best IoU wins. The envelope is a half-ellipsoid
   cap standing on a level base (CapEnvelope).
2. Pattern from the photo reading. A vision reading names the net and counts its holes rim to rim
   along the length and across the width (counts survive a 3/4 view; a period read off pixels does
   not: the dome foreshortens toward its rim). The counts and the cap's two principal arc lengths give
   the cell sizes on the surface (cell_sizes): for 'grid' (holes in aligned rows and columns, bars along
   and across the dome: CB11) the two wire spacings, for 'diamond' (staggered rows) the rhombus
   diagonals, then lattice.diamond's cell and crossing angle (diamond_cell).
3. Lattice. The cap is made as a thin shell (bar depth), its outer face is the lattice region, and
   lattice.lattice(..., mode='openwork') cuts the sheet through and lays the bars as flat strips
   (bright-cut faces) at the outline class, with a frame wire on the rim. The chart's u axis is turned
   onto the dome's long axis, so "along" in the reading is along the finger.
4. Fuse. The AI head is cut away inside the footprint (above the base, and below it where only the
   AI's tilted rim hangs, outside the shank bands), the new dome is united at the base plane, and
   loose chips are dropped. The shank is the AI's (or the engine's exact shank later in the job).

Coordinates are the judge's canonical ring frame: y up through the head, z along the finger (bore
axis), x across; mm throughout.

    env = fit_footprint(ai, y0=9.0)
    dome, rep = lattice_dome(CapEnvelope(env.a, env.c, h=7.0), along=11, across=13, pattern="grid")
    ring = replace_head(ai, dome, env)
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import manifold3d as m3d
import numpy as np
import trimesh

import lattice as L
import seats
import surface_pave as sp

# Bars of a structural openwork dome sit on the outline class (CONVENTIONS §4: 0.60–0.65); CB11's
# reading gives bars ≈ 0.6 wide × 0.8 deep, bright-cut, so a flat strip 0.62 deep × 0.62 wide by default.
BAR = {"depth": L.GAUGES["outline"], "width": L.GAUGES["outline"]}
RIM = 1.2  # frame wire Ø on the dome's rim (CONVENTIONS §4 frame 1.2–1.7, the lightest)
SHELL = 0.8  # the cap shell the lattice is cut from: deeper than any bar, so the cut goes through


@dataclass
class CapEnvelope:
    """Half-ellipsoid cap on a level base: semi-axes a (x, across), c (z, along the finger), h (height)."""
    a: float
    c: float
    h: float
    y0: float = 0.0  # base plane height in the ring frame (the cap's widest section)
    x0: float = 0.0
    z0: float = 0.0
    clip_r: float = 0.0  # > 0: the cap is cut by the shank's outer cylinder (radius about the bore axis),
    #                      so its rim follows the finger like a saddle instead of dipping into it

    def to_json(self):
        return {k: round(float(v), 3) for k, v in asdict(self).items()}


def bore_frame(mesh: trimesh.Trimesh, n: int = 600_000, iters: int = 4) -> tuple[np.ndarray, dict]:
    """The ring frame from the bore itself: 4×4 transform to z = bore axis, y = toward the head, origin on
    the axis. judge.find_bore's axis comes from the whole outline and leans toward a big head (CB11: 12°
    off), so it only seeds this. Refined on the inner surface: a cylinder's normals all lie ⟂ its axis,
    so the axis is the least eigenvector of Σ n nᵀ over samples on the bore facing it; the centre is an
    algebraic circle fit in the plane ⟂ the axis. Repeated as the inner band is re-selected."""
    import judge as J
    pts, nrm = J.sample_surface(mesh, n, 0)
    bore = J.find_bore(pts)
    if bore is None:
        raise ValueError("no bore found")
    ax, c, R = np.asarray(bore["axis"], float), np.asarray(bore["center"], float), float(bore["radius"])
    for _ in range(iters):
        d = pts - c
        radial = d - np.outer(d @ ax, ax)
        r = np.linalg.norm(radial, axis=1)
        u = radial / np.maximum(r[:, None], 1e-9)
        inner = (np.abs(r - R) < 0.4) & (np.einsum("ij,ij->i", nrm, -u) > 0.8)
        if inner.sum() < 200:
            break
        w, v = np.linalg.eigh(nrm[inner].T @ nrm[inner])
        ax = v[:, 0] * np.sign(v[:, 0] @ ax)
        e1 = np.cross(ax, [1.0, 0, 0] if abs(ax[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        q = pts[inner] - c
        x, y = q @ e1, q @ e2
        A = np.c_[x, y, np.ones_like(x)]
        sol = np.linalg.lstsq(A, x ** 2 + y ** 2, rcond=None)[0]
        cx, cy = sol[0] / 2, sol[1] / 2
        R = float(np.sqrt(sol[2] + cx ** 2 + cy ** 2))
        c = c + cx * e1 + cy * e2
        c = c + ax * float(np.median((pts[inner] - c) @ ax))  # mid-width of the band along the axis
    d = pts - c
    radial = d - np.outer(d @ ax, ax)
    far = np.linalg.norm(radial, axis=1) > R + 3.0  # the head stands off the band
    up = radial[far].mean(0) if far.sum() > 50 else radial.mean(0)
    up /= np.linalg.norm(up)
    x = np.cross(up, ax)
    F = np.stack([x, up, ax])
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = F, -F @ c
    tilt = math.degrees(math.acos(min(1.0, abs(float(ax @ np.asarray(bore["axis"], float))))))
    # the band's outer radius, read under the bore (opposite the head), where nothing but the band is
    rr, yy = np.linalg.norm(radial, axis=1), radial @ up
    under = (yy < -0.5 * R) & (rr > R - 0.2) & (rr < R + 4.0)
    outer = float(np.percentile(rr[under], 97)) if under.sum() > 50 else R + 1.2
    return T, {"bore_radius_mm": round(R, 3), "band_outer_mm": round(outer, 3), "axis": np.round(ax, 4).tolist(),
               "seed_axis_off_deg": round(tilt, 2), "inner_samples": int(inner.sum())}


def fit_footprint(mesh: trimesh.Trimesh, y0: float, band: float = 1.0, n: int = 400_000,
                  centred: bool = False) -> CapEnvelope:
    """The head's footprint on the base plane y0: the centre and semi-axes of the metal above y0 − band
    (robust 0.5/99.5 percentiles). Height is left at the AI's apex above y0, a lower bound only; the
    photo decides the real one (choose_height). centred: a mirror-symmetric design sits on the band's
    mid-plane and over the bore, so the AI's drift of the centre is dropped (x0 = z0 = 0)."""
    pts = np.asarray(mesh.sample(n, return_index=False))
    q = pts[pts[:, 1] > y0 - band]
    if len(q) < 100:
        raise ValueError("no head metal above the base plane")
    lo, hi = np.percentile(q[:, [0, 2]], [0.5, 99.5], axis=0)
    a, c = (hi - lo) / 2
    x0, z0 = (hi + lo) / 2
    h = float(np.percentile(q[:, 1], 99.9)) - y0
    if centred:
        a, c = max(hi[0], -lo[0]), max(hi[1], -lo[1])
        x0 = z0 = 0.0
    return CapEnvelope(a=float(a), c=float(c), h=h, y0=float(y0), x0=float(x0), z0=float(z0))


def ellipse_arc(p: float, q: float, n: int = 2000) -> float:
    """Length of the half ellipse with semi-axes p (chord half) and q (height): the cap's section."""
    t = np.linspace(0, math.pi, n)
    xy = np.stack([p * np.cos(t), q * np.sin(t)], 1)
    return float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum())


def diamond_cell(d_along: float, d_across: float) -> tuple[float, float]:
    """Rhombus diagonals (mm on the surface) → lattice.diamond's (cell, cross_deg) with the long
    diagonal on the chart's u axis. Wires at ±θ to u, spacing s: d_u = s / sin θ, d_v = s / cos θ."""
    th = math.atan2(d_across, d_along)
    s = d_along * math.sin(th)
    return s * math.sin(2 * th), math.degrees(2 * th)


def cell_sizes(env: CapEnvelope, along: float, across: float) -> tuple[float, float]:
    """Hole counts read off the photo (rim to rim, along the length and across the width) → the cell
    size on the surface each way (mm), from the cap's two principal arc lengths. For a diamond net
    count cells, not rows: its rows are staggered, two per cell."""
    return ellipse_arc(env.c, env.h) / along, ellipse_arc(env.a, env.h) / across


def _finger(env: CapEnvelope, r: float, length: float) -> m3d.Manifold:
    """The cylinder of radius r about the bore axis, in the cap's local frame (base centre at the origin)."""
    return m3d.Manifold.cylinder(length, r, r, 192).translate([0, 0, -length / 2]) \
        .translate([-env.x0, -env.y0, -env.z0])


def cap_solid(env: CapEnvelope, t: float = SHELL, segs: int = 160) -> m3d.Manifold:
    """The cap as a shell t thick, standing on its base at the origin (base plane y = 0), cut by the
    shank's outer cylinder when env.clip_r is set."""
    outer = m3d.Manifold.sphere(1.0, segs).scale([env.a, env.h, env.c])
    inner = m3d.Manifold.sphere(1.0, segs).scale([env.a - t, env.h - t, env.c - t])
    half = m3d.Manifold.cube([4 * env.a, 2 * env.h, 4 * env.c]).translate([-2 * env.a, 0, -2 * env.c])
    cap = (outer - inner) ^ half
    if env.clip_r > 0:
        cap = cap - _finger(env, env.clip_r, 8 * env.c)
    return cap


def cap_region(tm: trimesh.Trimesh, env: CapEnvelope, rim: float = 0.15) -> sp.SurfaceRegion:
    """The cap's outer face (all of it but a sliver at the base and along the finger cut) as the lattice
    region."""
    x = tm.triangles_center
    e = (x[:, 0] / env.a) ** 2 + (x[:, 1] / env.h) ** 2 + (x[:, 2] / env.c) ** 2
    keep = (e > 0.97) & (x[:, 1] > rim)
    if env.clip_r > 0:
        keep &= np.hypot(x[:, 0] + env.x0, x[:, 1] + env.y0) > env.clip_r + rim
    return sp.SurfaceRegion(tm, keep, smooth=0.8)


def _chart_turn(region: sp.SurfaceRegion) -> float:
    """Rotation (deg) that puts the pattern's u axis on the dome's long axis (z): the direction of
    z's gradient in the chart, fitted over the cap's central third."""
    ch = L.Chart(region)
    P, uv = ch.P, ch.uv
    core = np.abs(P[:, 2]) < np.ptp(P[:, 2]) / 6
    A = np.c_[uv[core], np.ones(core.sum())]
    g = np.linalg.lstsq(A, P[core, 2], rcond=None)[0][:2]
    return math.degrees(math.atan2(g[1], g[0]))


def lattice_dome(env: CapEnvelope, along: float, across: float, pattern: str = "grid", skew_deg: float = 0.0,
                 bar_depth: float = BAR["depth"], bar_width: float = BAR["width"], rim: float = RIM,
                 profile: str = "strip", segs: int = 160) -> tuple[trimesh.Trimesh, dict]:
    """The openwork dome rebuilt on the envelope: the photo's net ('grid' or 'diamond') at the counted
    cell sizes, strip bars (bright-cut faces) at the outline class, a rim frame. Returned at the base
    plane y = 0 (centred); replace_head moves it onto the ring."""
    d_along, d_across = cell_sizes(env, along, across)
    tm = seats.manifold_to_trimesh(cap_solid(env, segs=segs))
    turn = _chart_turn(cap_region(tm, env))
    if pattern == "grid":
        kw, extra = {"cell": d_along, "cell_v": d_across, "skew_deg": skew_deg}, {}
    elif pattern == "diamond":
        cell, cross = diamond_cell(d_along, d_across)
        kw, extra = {"cell": cell, "cross_deg": cross}, {"cross_deg": round(cross, 2)}
    else:
        raise ValueError("pattern must be 'grid' or 'diamond'")
    st = L.lattice(cap_region(tm, env), pattern, angle_deg=turn, infill=bar_depth, frame=rim, mode="openwork",
                   profile=profile, strip_width=bar_width, **kw)
    out, chips = sp.apply(tm, [st])
    rep = dict(st.meta["report"], envelope=env.to_json(), holes={"along": along, "across": across},
               cell_mm={"along": round(d_along, 3), "across": round(d_across, 3)},
               chart_turn_deg=round(turn, 2), chips_dropped=chips, **extra)
    return out, rep


def replace_head(ai: trimesh.Trimesh, dome: trimesh.Trimesh, env: CapEnvelope, margin: float = 0.06,
                 band_pad: float = 0.4, band_under: bool = True, min_chip_mm3: float = 0.5
                 ) -> tuple[trimesh.Trimesh, dict]:
    """Cut the AI head away inside the footprint and fuse the rebuilt dome at the base plane.

    Cut 1: inside the footprint (grown by `margin`, relative) above y0 − 0.2, so the dome's rim wire
    lands on fresh shank metal. Cut 2: the AI's tilted rim that sags below y0 at the ends, i.e. inside
    the footprint, outside the shank bands (|z − z0| > band half-width + band_pad, the width measured on
    the ring's sides, |y| < R/2, where there is nothing but shank), down to the top of the bore. With
    env.clip_r and band_under (the reading: the shank runs on under the head), the band within that
    half-width and the shank's outer cylinder is spared from both cuts; a split shank that ends on the
    head's rim (CB11) has no band there, and whatever the AI left on the finger's top goes.

    The ring is one part: after the union only the main body stays. Loose AI rim fragments go (their
    volume is reported); if what would go is more than a quarter of the metal, the dome did not fuse
    and this raises instead of dropping it."""
    man = seats.trimesh_to_manifold(ai)
    sx, sz = env.a * (1 + margin), env.c * (1 + margin)
    tall = 4 * env.h + 40
    cyl = m3d.Manifold.cylinder(tall, 1.0, 1.0, 128).scale([sx, sz, 1.0])  # along +z → turn onto +y
    cyl = cyl.rotate([-90, 0, 0]).translate([env.x0, env.y0 - 0.2, env.z0])
    pts = np.asarray(ai.sample(200_000, return_index=False))
    r_side = env.clip_r or float(np.percentile(np.hypot(pts[:, 0], pts[:, 1]), 5))
    sh = pts[np.abs(pts[:, 1]) < r_side / 2]
    half = float(np.percentile(np.abs(sh[:, 2] - env.z0), 99.5)) + band_pad if len(sh) else env.c
    report = {"band_half_width_mm": round(half, 3), "band_under": band_under}
    cut = cyl
    if half < env.c * 0.8:
        low = m3d.Manifold.cylinder(tall, 1.0, 1.0, 128).scale([sx, sz, 1.0]).rotate([-90, 0, 0])
        low = low.translate([env.x0, env.y0 - 6.0, env.z0])
        slab = m3d.Manifold.cube([4 * sx, 4 * env.h + 46, 2 * sz]).translate([-2 * sx, env.y0 - 6.0, half])
        ends = (slab + slab.mirror([0, 0, 1])).translate([env.x0, 0, env.z0])
        cut = cut + (low ^ ends)
    if env.clip_r > 0 and band_under:
        cut = cut - m3d.Manifold.cylinder(2 * half, env.clip_r, env.clip_r, 192).translate([0, 0, env.z0 - half])
    body = man - cut
    new = seats.trimesh_to_manifold(dome).translate([env.x0, env.y0, env.z0])
    fused = body + new
    parts = sorted(fused.decompose(), key=lambda p: -p.volume())
    dropped = float(sum(p.volume() for p in parts[1:]))
    if dropped > 0.25 * fused.volume():
        raise ValueError(f"the rebuilt head did not fuse: {len(parts)} bodies, {dropped:.1f} mm³ apart")
    fused = parts[0]
    report.update(ai_removed_mm3=round(man.volume() - body.volume(), 2), dome_mm3=round(new.volume(), 2),
                  chips_dropped=len(parts) - 1, dropped_mm3=round(dropped, 2),
                  chips_over_min=sum(p.volume() >= min_chip_mm3 for p in parts[1:]), bodies=1,
                  genus=int(fused.genus()), volume_mm3=round(fused.volume(), 2))
    return seats.manifold_to_trimesh(fused), report


def choose_height(score, heights) -> tuple[float, list]:
    """Pick the cap height whose build scores best against the photo: score(h) → IoU (higher wins).
    Ties go to the lower height (lighter metal)."""
    rows = [(float(h), float(score(h))) for h in heights]
    best = max(rows, key=lambda r: (round(r[1], 3), -r[0]))
    return best[0], rows
