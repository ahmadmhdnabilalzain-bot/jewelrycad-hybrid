"""Openwork, lattice and filigree regeneration on a sculpted surface.

Image-to-3D keeps the form of an openwork piece but not its wires: Phase 0 and the complex bench
(issue #73) show lattices returned as 0.2–0.45 mm webs, melted petals and flattened domes. This module
clears the melted region and rebuilds it as crisp wire work at the designers' gauges
(CONVENTIONS §4: infill 0.25–0.30 → outline 0.6–0.65 → frame/rim 1.2–1.7):

1. The region's surface S (surface_pave.SurfaceRegion) is flattened to a conformal chart (LSCM, mm
   scale), so a pattern drawn in the plane flows along the surface.
2. Patterns in the chart: flower of life, hex, diamond, fish scales, parallel hatch; on curves: rope
   (2–3 twisted strands) and milgrain (a bead row).
3. Every curve is lifted back onto S and swept as round wire (capsule chains, manifold3d hulls).
   The region border becomes the frame wire, so every infill wire ends on metal.
4. mode='openwork': the melted sheet is cut away (S − depth … S + clearance) and the wires carry the
   region, their outer face flush with S. mode='relief': a skin stays (0.6–0.9) and the wires stand
   proud on it (scale rims, raised outlines).
5. Optional one stone per cell (the mermaid's tail: a seat and two beads in each scale), with the
   seat cutter and bead pins of seats.py.

Everything comes back as a seats.Setting, so seats.apply_settings / surface_pave.apply do the
booleans; nothing here re-implements a seat, bead, skin or shell.

    region = SurfaceRegion(mesh, face_mask)
    st = lattice(region, "flower_of_life", cell=1.6)          # openwork at 0.28 / 0.62 / 1.4
    metal, _ = surface_pave.apply(mesh, [st])

All dimensions are mm.
"""

from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np
import scipy.sparse as sps
from scipy.sparse.linalg import lsqr
from scipy.spatial import cKDTree

import seats
import surface_pave as sp
from seats import RULES, Setting, StoneSlot

# --- Measured rules -------------------------------------------------------------------------------

GAUGES = {
    # CONVENTIONS §4 gauge hierarchy within a piece (KOCANLı, 50/51, 91, 011): infill 0.25–0.30 →
    # outline 0.6–0.65 → frame/rim 1.2–1.7. The engine floor is what designers ship: filigree ≥ 0.25.
    "infill": 0.28,
    "infill_range": (0.25, 0.30),
    "outline": 0.62,
    "outline_range": (0.60, 0.65),
    "frame": 1.4,
    "frame_range": (1.2, 1.7),
    "floor": 0.25,
    # GROUP_figurative §4.4: scale skin 0.3 thick, 0.35–0.4 proud; relief 0.4–0.65.
    "relief_proud": 0.38,
    # CONVENTIONS §4: milgrain/granule 0.6 (sunflower granule), rope = twisted pair of infill wire.
    "milgrain": 0.6,
}


# --- Conformal chart ------------------------------------------------------------------------------

class Chart:
    """Least-squares conformal map of the region's patch on S (surface_pave._shell_patch), scaled so
    the chart area equals the surface area. uv in mm; lift(uv) gives the point and normal on S."""

    def __init__(self, region: sp.SurfaceRegion):
        patch = sp._shell_patch(region)
        if patch is None:
            raise ValueError("region has no clean patch to flatten")
        P, N, F, _ = patch
        self.P, self.N, self.F = P, N, F
        # one LSCM per connected piece of the patch (two pins only hold their own piece), laid side by
        # side in the chart with a gap so one pattern covers them all
        import scipy.sparse.csgraph as csg
        E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        g = sps.coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(len(P), len(P)))
        ncomp, lab = csg.connected_components(g, directed=False)
        self.uv = np.zeros((len(P), 2))
        keep = np.zeros(len(F), bool)
        x0 = 0.0
        for k in range(ncomp):
            fk = np.where(lab[F[:, 0]] == k)[0]
            if len(fk) < 20:
                continue
            vk = np.unique(F[fk])
            remap = -np.ones(len(P), int)
            remap[vk] = np.arange(len(vk))
            Fk = remap[F[fk]]
            uv = _lscm(P[vk], Fk)
            uv *= math.sqrt(_areas(P[vk], Fk).sum() / max(np.abs(_signed_areas(uv, Fk)).sum(), 1e-12))
            if np.median(_signed_areas(uv, Fk)) < 0:  # keep each piece counter-clockwise
                uv[:, 1] *= -1
            uv += [x0 - uv[:, 0].min(), -uv[:, 1].min()]
            x0 = uv[:, 0].max() + 5.0
            self.uv[vk] = uv
            keep[fk] = True
        self.F = F = F[keep]
        self.pieces = int(ncomp)
        s2 = _signed_areas(self.uv, F)
        self.flipped = int((s2 <= 0).sum())
        stretch = np.sqrt(np.abs(s2) / np.maximum(_areas(P, F), 1e-12))
        self.stretch_p10_p90 = np.percentile(stretch, [10, 90]).round(3).tolist()
        self.tree = cKDTree(self.uv[F].mean(1))
        self.lo, self.hi = self.uv.min(0), self.uv.max(0)

    def lift(self, q, k: int = 12):
        """Points (n, 2) in the chart → (points (n, 3), normals (n, 3), inside mask)."""
        q = np.atleast_2d(np.asarray(q, float))
        _, cand = self.tree.query(q, k=min(k, len(self.F)))
        X = np.zeros((len(q), 3))
        Nn = np.zeros((len(q), 3))
        ok = np.zeros(len(q), bool)
        for i, (p, cs) in enumerate(zip(q, cand)):
            for t in np.atleast_1d(cs):
                a, b, c = self.uv[self.F[t]]
                m = np.array([b - a, c - a]).T
                det = np.linalg.det(m)
                if abs(det) < 1e-14:
                    continue
                l1, l2 = np.linalg.solve(m, p - a)
                if l1 >= -1e-6 and l2 >= -1e-6 and l1 + l2 <= 1 + 1e-6:
                    w = np.array([1 - l1 - l2, l1, l2])
                    X[i] = w @ self.P[self.F[t]]
                    n = w @ self.N[self.F[t]]
                    Nn[i] = n / np.linalg.norm(n)
                    ok[i] = True
                    break
        return X, Nn, ok

    def boundary_loops(self):
        """Border loops of the patch as vertex index lists (longest first)."""
        return sorted(sp._border_loops(self.F), key=len, reverse=True)


def _areas(P, F):
    return 0.5 * np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1)


def _signed_areas(uv, F):
    a, b, c = uv[F[:, 0]], uv[F[:, 1]], uv[F[:, 2]]
    return 0.5 * ((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))


def _lscm(P, F):
    """Least-squares conformal map (Lévy et al. 2002), two far-apart vertices pinned."""
    n, m = len(P), len(F)
    x0, x1, x2 = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    e1 = x1 - x0
    e1 /= np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-12)
    nrm = np.cross(x1 - x0, x2 - x0)
    dA = np.linalg.norm(nrm, axis=1)
    nrm /= np.maximum(dA[:, None], 1e-12)
    e2 = np.cross(nrm, e1)
    # local 2D coordinates of the three corners
    loc = [np.zeros((m, 2)), np.stack([np.einsum("ij,ij->i", x1 - x0, e1), np.zeros(m)], 1),
           np.stack([np.einsum("ij,ij->i", x2 - x0, e1), np.einsum("ij,ij->i", x2 - x0, e2)], 1)]
    s = 1.0 / np.sqrt(np.maximum(dA, 1e-12))
    rows, cols, vr, vi = [], [], [], []
    for j in range(3):
        a, b = loc[(j + 2) % 3], loc[(j + 1) % 3]  # W_j = (x_k − x_i) for the opposite edge
        w = (a - b) * s[:, None]
        rows.append(np.arange(m))
        cols.append(F[:, j])
        vr.append(w[:, 0])
        vi.append(w[:, 1])
    r, c = np.concatenate(rows), np.concatenate(cols)
    wr, wi = np.concatenate(vr), np.concatenate(vi)
    Mr = sps.coo_matrix((wr, (r, c)), shape=(m, n)).tocsc()
    Mi = sps.coo_matrix((wi, (r, c)), shape=(m, n)).tocsc()
    A = sps.bmat([[Mr, -Mi], [Mi, Mr]]).tocsc()
    # pin the two vertices farthest apart (approximately)
    p0 = int(np.argmax(np.linalg.norm(P - P.mean(0), axis=1)))
    p1 = int(np.argmax(np.linalg.norm(P - P[p0], axis=1)))
    pins = {p0: (0.0, 0.0), p1: (float(np.linalg.norm(P[p1] - P[p0])), 0.0)}
    free = np.setdiff1d(np.arange(n), list(pins))
    fix_idx = np.array([k for k in pins] + [k + n for k in pins])
    fix_val = np.array([pins[k][0] for k in pins] + [pins[k][1] for k in pins])
    free2 = np.concatenate([free, free + n])
    rhs = -A[:, fix_idx] @ fix_val
    sol = lsqr(A[:, free2], rhs, atol=1e-10, btol=1e-10, iter_lim=20000)[0]
    uv = np.zeros(2 * n)
    uv[free2], uv[fix_idx] = sol, fix_val
    return np.stack([uv[:n], uv[n:]], 1)


# --- Patterns in the chart ------------------------------------------------------------------------

def _circle(c, r, step):
    k = max(12, int(math.ceil(2 * math.pi * r / step)))
    a = np.linspace(0, 2 * math.pi, k + 1)
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1)


def _arc(c, r, a0, a1, step):
    k = max(4, int(math.ceil(abs(a1 - a0) * r / step)))
    a = np.linspace(a0, a1, k + 1)
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1)


def flower_of_life(lo, hi, cell: float, step: float = 0.2):
    """Circles of radius `cell` centred on a hex lattice of spacing `cell` (TAKIM 6 / 6 R, 011): every
    circle passes through six neighbours' centres, drawing the vesica petals."""
    out, cells = [], []
    h = cell * math.sqrt(3) / 2
    for j, y in enumerate(np.arange(lo[1] - cell, hi[1] + cell, h)):
        for x in np.arange(lo[0] - cell + (cell / 2 if j % 2 else 0), hi[0] + cell, cell):
            out.append(_circle((x, y), cell, step))
            cells.append((x, y))
    return out, np.array(cells)


def hex_grid(lo, hi, cell: float, step: float = 0.2):
    """Hexagonal cells of flat-to-flat width `cell` (honeycomb openwork)."""
    out, cells = [], []
    r = cell / math.sqrt(3)
    for j, y in enumerate(np.arange(lo[1] - cell, hi[1] + cell, 1.5 * r)):
        for x in np.arange(lo[0] - cell + (cell / 2 if j % 2 else 0), hi[0] + cell, cell):
            a = np.radians(np.arange(30, 391, 60))
            out.append(_densify(np.stack([x + r * np.cos(a), y + r * np.sin(a)], 1), step))
            cells.append((x, y))
    return out, np.array(cells)


def diamond(lo, hi, cell: float, angle_deg: float = 60.0, step: float = 0.2):
    """Two families of straight wires crossing at `angle_deg` (lattice / trellis)."""
    out = []
    span = np.linalg.norm(hi - lo) + 2 * cell
    c = (lo + hi) / 2
    for th in (math.radians(angle_deg / 2), -math.radians(angle_deg / 2)):
        d = np.array([math.cos(th), math.sin(th)])
        nrm = np.array([-d[1], d[0]])
        sp_ = cell / math.sin(math.radians(angle_deg))  # wire spacing so the cells are `cell` wide
        for o in np.arange(-span / 2, span / 2, sp_):
            a, b = c + o * nrm - span / 2 * d, c + o * nrm + span / 2 * d
            out.append(_densify(np.array([a, b]), step))
    return out, np.zeros((0, 2))


def scales(lo, hi, width: float, height: float | None = None, step: float = 0.2):
    """Fish scales: rows of half-circle arcs of diameter `width`, every other row shifted by half a
    scale (the mermaid tail, the dragon skin). Returns the arcs and the scale centres (one stone
    each on the mermaid)."""
    h = height or width * 0.5
    r = width / 2
    out, cells = [], []
    for j, y in enumerate(np.arange(lo[1] - width, hi[1] + width, h)):
        for x in np.arange(lo[0] - width + (r if j % 2 else 0), hi[0] + width, width):
            out.append(_arc((x, y), r, math.pi, 2 * math.pi, step))
            cells.append((x, y - r * 0.45))
    return out, np.array(cells)


def hatch(lo, hi, pitch: float, angle_deg: float = 0.0, step: float = 0.2):
    """Parallel wires (the ribbed petals of TAKIM 6 R)."""
    th = math.radians(angle_deg)
    d = np.array([math.cos(th), math.sin(th)])
    nrm = np.array([-d[1], d[0]])
    span = np.linalg.norm(hi - lo)
    c = (lo + hi) / 2
    return [_densify(np.array([c + o * nrm - span / 2 * d, c + o * nrm + span / 2 * d]), step)
            for o in np.arange(-span / 2, span / 2, pitch)], np.zeros((0, 2))


PATTERNS = {"flower_of_life": flower_of_life, "hex": hex_grid, "diamond": diamond, "scales": scales,
            "hatch": hatch}


def _densify(poly, step):
    out = [poly[0]]
    for a, b in zip(poly[:-1], poly[1:]):
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        out += [a + (b - a) * t for t in np.linspace(0, 1, k + 1)[1:]]
    return np.array(out)


# --- Lifting and sweeping -------------------------------------------------------------------------

def _clip_lift(chart: Chart, poly2d, keep3d=None, min_len: int = 2):
    """Lift a chart polyline onto S, split where it leaves the chart or the keep test."""
    X, Nn, ok = chart.lift(poly2d)
    if keep3d is not None:
        ok &= keep3d(X)
    runs, cur = [], []
    for x, n, o in zip(X, Nn, ok):
        if o:
            cur.append((x, n))
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    out = []
    for r in runs:
        if len(r) < min_len:
            continue
        X, Nn = np.array([p for p, _ in r]), np.array([n for _, n in r])
        # normals averaged along the run (5 points): a strip turns with the surface, not with its noise
        k = np.ones(5) / 5
        pad = np.pad(Nn, ((2, 2), (0, 0)), mode="edge")
        Nn = np.stack([np.convolve(pad[:, j], k, mode="valid") for j in range(3)], 1)
        out.append((X, Nn / np.linalg.norm(Nn, axis=1, keepdims=True)))
    return out


_SPHERE = None


def _unit_sphere():
    global _SPHERE
    if _SPHERE is None:
        mesh = m3d.Manifold.sphere(1.0, 12).to_mesh()
        _SPHERE = np.asarray(mesh.vert_properties)[:, :3]
    return _SPHERE


def wire(points, diameter: float) -> m3d.Manifold:
    """Round wire along a 3D polyline: a chain of capsules (convex hulls of two balls)."""
    r = diameter / 2
    S = _unit_sphere() * r
    if len(points) == 1:
        return m3d.Manifold.hull_points((points[0] + S).tolist())
    parts = [m3d.Manifold.hull_points(np.concatenate([a + S, b + S]).tolist())
             for a, b in zip(points[:-1], points[1:]) if np.linalg.norm(b - a) > 1e-6]
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]


def strip(points, normals, width: float, thickness: float) -> m3d.Manifold:
    """Flat filigree strip along a polyline on S: `width` across the surface, `thickness` along the
    normal (TAKIM 6 / 6 R lattices are 0.25–0.3 strips, not round wire). Each segment is the hull of
    its two end sections, stretched by half a width so the joints close."""
    t = np.gradient(points, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    n = normals - t * np.einsum("ij,ij->i", normals, t)[:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    b = np.cross(t, n)
    parts = []
    for i in range(len(points) - 1):
        a, c = points[i] - t[i] * width / 2, points[i + 1] + t[i + 1] * width / 2
        corners = [p + sb * width / 2 * bb + sn * thickness / 2 * nn
                   for p, bb, nn in ((a, b[i], n[i]), (c, b[i + 1], n[i + 1]))
                   for sb in (-1, 1) for sn in (-1, 1)]
        parts.append(m3d.Manifold.hull_points(np.array(corners).tolist()))
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]


def rope(points, normals, diameter: float, strands: int = 2, twist: float | None = None) -> m3d.Manifold:
    """Twisted rope wire of overall Ø `diameter` along a polyline on S: `strands` round strands of
    Ø 0.55 × diameter turning once every `twist` (default 3 × diameter) about the path."""
    twist = twist or 3 * diameter
    sd, off = 0.55 * diameter, 0.225 * diameter
    seg = np.linalg.norm(np.diff(points, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.gradient(points, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    n = normals - t * np.einsum("ij,ij->i", normals, t)[:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    b = np.cross(t, n)
    # resample finely so the helix is smooth
    step = min(0.1, twist / 16)
    ss = np.arange(0, s[-1] + 1e-9, step)
    pts = np.stack([np.interp(ss, s, points[:, k]) for k in range(3)], 1)
    nn = np.stack([np.interp(ss, s, n[:, k]) for k in range(3)], 1)
    bb = np.stack([np.interp(ss, s, b[:, k]) for k in range(3)], 1)
    out = []
    for k in range(strands):
        ph = 2 * math.pi * (ss / twist + k / strands)
        out.append(wire(pts + off * (np.cos(ph)[:, None] * nn + np.sin(ph)[:, None] * bb), sd))
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add)


def milgrain(points, bead_d: float = GAUGES["milgrain"], pitch: float | None = None) -> list:
    """Bead positions along a polyline (milgrain): one bead every `pitch` (default 1.0 × bead Ø)."""
    pitch = pitch or bead_d
    seg = np.linalg.norm(np.diff(points, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    ss = np.arange(pitch / 2, s[-1], pitch)
    return [np.array([np.interp(x, s, points[:, k]) for k in range(3)]) for x in ss]


def _smooth_loop(X, iters: int = 6):
    for _ in range(iters):
        X = 0.5 * X + 0.25 * (np.roll(X, 1, 0) + np.roll(X, -1, 0))
    return X


# --- The lattice ----------------------------------------------------------------------------------

def _check(name, g):
    lo = GAUGES["floor"]
    if g < lo - 1e-9:
        raise ValueError(f"{name} gauge {g} below the designer floor {lo} (CONVENTIONS §4)")
    return float(g)


def lattice(region: sp.SurfaceRegion, pattern: str = "flower_of_life", cell: float = 1.6,
            infill: float = GAUGES["infill"], outline: float | None = None, frame: float = GAUGES["frame"],
            mode: str = "openwork", depth: float | None = None, skin: float = 0.6,
            seat_depth: float = 0.0, clearance: float = 0.45, angle_deg: float = 0.0, offset=(0.0, 0.0),
            border: str = "frame", milgrain_d: float | None = None,
            stone_d: float | None = None, hole_ratio: float = RULES["hole_ratio"], profile: str = "round",
            strip_width: float | None = None, **pattern_kw) -> Setting:
    """Rebuild the region as wire work. Returns a seats.Setting; meta['report'] has the numbers.

    pattern: flower_of_life | hex | diamond | scales | hatch; cell: its size (mm, on the surface).
    infill: pattern wire Ø (0.25–0.30); outline: optional second pass of the pattern's cell
    outlines at 0.6–0.65 (scales draw their arcs at this gauge); frame: border wire Ø (1.2–1.7).
    mode: 'openwork' cuts the melted sheet through (to `depth`, default the measured sheet + 0.2) and
    lets the wires carry the region, outer faces flush with S; 'relief' keeps a `skin` and stands the
    wires proud on it.
    border: 'frame' (round wire), 'rope', 'milgrain' (a bead row on the frame) or 'none'.
    stone_d: one seat per pattern cell (with two beads), e.g. the mermaid's scales.
    profile: 'round' wire (Ø = gauge) or 'strip' (thickness = gauge along the normal, width
    `strip_width`, default 1.4 × gauge): the pattern wires only; the frame stays round."""
    if mode not in ("openwork", "relief"):
        raise ValueError("mode must be 'openwork' or 'relief'")
    if pattern not in PATTERNS:
        raise ValueError(f"unknown pattern {pattern!r}; one of {list(PATTERNS)}")
    infill = _check("infill", infill)
    frame = _check("frame", frame)
    outline = None if outline is None else _check("outline", outline)
    chart = Chart(region)
    lo, hi = chart.lo, chart.hi
    c = (lo + hi) / 2
    curves, cells = PATTERNS[pattern](lo - c, hi - c, cell, **pattern_kw)
    th = math.radians(angle_deg)
    rot = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    place = lambda q: (np.asarray(q) @ rot.T) + c + np.asarray(offset)  # noqa: E731
    curves = [place(q) for q in curves]
    cells = place(cells) if len(cells) else cells

    # how deep the openwork cut goes: through the sheet the AI made
    if mode == "openwork" and depth is None:
        probe = chart.P[:: max(1, len(chart.P) // 300)]
        pn = chart.N[:: max(1, len(chart.N) // 300)]
        ivs = region.metal_intervals(probe + 0.5 * pn, -pn, reach=6.0)
        th_ = [iv[0][1] - 0.5 for iv in ivs if iv and iv[0][0] < 0.8]
        depth = float(np.percentile(th_, 90)) + 0.2 if th_ else 1.0
    # wire centre below S: openwork wires sit with their outer face on S; relief wires stand proud
    def centre_off(g):
        return -seat_depth - g / 2 if mode == "openwork" else -seat_depth + GAUGES["relief_proud"] - g / 2

    loops = chart.boundary_loops()
    border_pts = [_smooth_loop(chart.P[lp]) for lp in loops]
    border_nrm = [chart.N[lp] for lp in loops]
    btree = cKDTree(np.concatenate(border_pts)) if border_pts else None
    inner = frame / 2 * 0.5  # infill runs into the frame by half its radius

    def keep3d(X):
        if btree is None:
            return np.ones(len(X), bool)
        return btree.query(X)[0] > inner

    parts, lengths = [], {"infill": 0.0, "outline": 0.0, "frame": 0.0}
    pat_g = outline if (pattern == "scales" and outline) else infill
    sw = strip_width or 1.4 * pat_g
    paths = []  # (centre line, normals, gauge) of every wire, for checks
    for q in curves:
        for X, Nn in _clip_lift(chart, q, keep3d):
            Xo = X + centre_off(pat_g) * Nn
            parts.append(strip(Xo, Nn, sw, pat_g) if profile == "strip" else wire(Xo, pat_g))
            paths.append((Xo, Nn, pat_g))
            lengths["outline" if pat_g == outline else "infill"] += float(np.linalg.norm(np.diff(X, axis=0), axis=1).sum())
    if outline and pattern != "scales":  # outlines over the infill pattern, at the outline gauge
        for q in PATTERNS[pattern](lo - c, hi - c, cell * 2, **pattern_kw)[0]:
            for X, Nn in _clip_lift(chart, place(q), keep3d):
                parts.append(wire(X + centre_off(outline) * Nn, outline))
                lengths["outline"] += float(np.linalg.norm(np.diff(X, axis=0), axis=1).sum())
    beads = []
    for Xb, Nb in zip(border_pts, border_nrm):
        Xc = np.vstack([Xb, Xb[:1]])
        Nc = np.vstack([Nb, Nb[:1]])
        off = centre_off(frame)
        if border in ("frame", "milgrain"):
            parts.append(wire(Xc + off * Nc, frame))
            paths.append((Xc + off * Nc, Nc, frame))
        elif border == "rope":
            parts.append(rope(Xc + off * Nc, Nc, frame))
        if border == "milgrain" or milgrain_d:
            md = milgrain_d or GAUGES["milgrain"]
            for p in milgrain(Xc, md):
                j = int(np.argmin(np.linalg.norm(Xc - p, axis=1)))
                beads.append(m3d.Manifold.sphere(md / 2, 16).translate(list(p + (off + frame / 2) * Nc[j])))
        if border != "none":
            lengths["frame"] += float(np.linalg.norm(np.diff(Xc, axis=0), axis=1).sum())
    wires = m3d.Manifold.batch_boolean(parts + beads, m3d.OpType.Add)

    bases, cutters = [], []
    if mode == "openwork":
        cut = sp.region_shell(region, -seat_depth - depth, clearance)
    else:
        cut = sp.region_shell(region, -seat_depth, clearance)
        sk = sp.region_shell(region, -seat_depth - skin, -seat_depth)
        if sk is not None:
            bases.append(sk)
    if cut is None:
        raise ValueError("region patch could not be offset into a clean shell")
    cutters.append(cut)

    stones, retainers = [], [wires]
    if stone_d and len(cells):
        X, Nn, ok = chart.lift(cells)
        ok &= keep3d(X) if btree is not None else ok
        bd = 0.4
        bead = seats._cached("bead", bd, RULES["bead_height"], RULES["bead_embed"])
        for x, n in zip(X[ok], Nn[ok]):
            f = seats.frame_at(x - seat_depth * n, n)
            cutters.append(seats.place(seats._cached("seat_cutter", float(stone_d), skin + 0.05, hole_ratio, 1.0,
                                                     RULES["cone_half_angle_deg"]), f))
            stones.append(StoneSlot(float(stone_d), f, "seat"))
            for sx in (-1, 1):  # two beads beside each stone, as on the mermaid's scales
                retainers.append(seats.place(bead, seats.offset_frame(f, dx=sx * (stone_d / 2 + bd / 2 - 0.1))))

    report = {"pattern": pattern, "cell": cell, "mode": mode, "infill": infill, "outline": outline,
              "frame": frame, "border": border, "depth": None if depth is None else round(depth, 3),
              "wire_length_mm": {k: round(v, 1) for k, v in lengths.items()}, "curves": len(parts),
              "stones": len(stones), "profile": profile, "chart_pieces": chart.pieces,
              "chart_flipped_faces": chart.flipped,
              "chart_stretch_p10_p90": chart.stretch_p10_p90,
              "region_area_mm2": round(float(region.area), 2)}
    return Setting(kind="lattice", stone_d=float(stone_d or 0.0), bases=bases, cutters=cutters,
                   retainers=retainers, stones=stones,
                   meta={"report": report, "chart": chart, "cells_uv": cells, "paths": paths})
