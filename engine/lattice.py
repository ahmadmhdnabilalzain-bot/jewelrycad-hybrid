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


def diamond(lo, hi, cell: float, cross_deg: float = 60.0, step: float = 0.2):
    """Two families of straight wires at ±cross_deg/2 to the chart's u axis (lattice / trellis); the
    rhombus' long diagonal lies along u when cross_deg < 90. (Named cross_deg, not angle_deg, because
    lattice()'s own angle_deg rotates the whole pattern.)"""
    out = []
    span = np.linalg.norm(hi - lo) + 2 * cell
    c = (lo + hi) / 2
    for th in (math.radians(cross_deg / 2), -math.radians(cross_deg / 2)):
        d = np.array([math.cos(th), math.sin(th)])
        nrm = np.array([-d[1], d[0]])
        sp_ = cell / math.sin(math.radians(cross_deg))  # wire spacing so the cells are `cell` wide
        for o in np.arange(-span / 2, span / 2, sp_):
            a, b = c + o * nrm - span / 2 * d, c + o * nrm + span / 2 * d
            out.append(_densify(np.array([a, b]), step))
    return out, np.zeros((0, 2))


def grid(lo, hi, cell: float, cell_v: float | None = None, skew_deg: float = 0.0, step: float = 0.2):
    """Two families of straight wires: along u (spaced cell_v apart, default cell) and across it at
    90° + skew_deg (spaced cell apart along u). Holes in aligned rows and columns, as on a pierced dome
    whose bars run along and across it (CB11); a diamond net staggers them instead."""
    out = []
    cv = cell if cell_v is None else cell_v
    sk = math.radians(skew_deg)
    span = np.linalg.norm(hi - lo) + 2 * max(cell, cv)
    c = (lo + hi) / 2
    # along-u wires cut the v axis every cv; across wires (at 90° + skew) cut the u axis every cell
    for d, sp_ in ((np.array([1.0, 0.0]), cv), (np.array([-math.sin(sk), math.cos(sk)]), cell * math.cos(sk))):
        nrm = np.array([-d[1], d[0]])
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


def star(lo, hi, cell: float, step: float = 0.2):
    """Hemp-leaf stars (011): triangles of side `cell` and a spoke from the middle of each to its three corners, so
    twelve wires meet at every corner."""
    h = cell * math.sqrt(3) / 2
    out, cells = [], []
    rows = np.arange(lo[1] - h, hi[1] + 2 * h, h)
    xs = np.arange(lo[0] - 2 * cell, hi[0] + 2 * cell, cell)
    for j, y in enumerate(rows):
        for x in xs + (cell / 2 if j % 2 else 0):
            a = np.array((x, y))
            cells.append(a)
            for corners in ((a, a + (cell, 0), a + (cell / 2, h)), (a, a + (cell, 0), a + (cell / 2, -h))):
                middle = sum(corners) / 3
                out += [_densify(np.array([middle, c]), step) for c in corners]
            out += [_densify(np.array([a, a + d]), step) for d in ((cell, 0), (cell / 2, h), (-cell / 2, h))]
    return out, np.array(cells)


PATTERNS = {"flower_of_life": flower_of_life, "hex": hex_grid, "diamond": diamond, "grid": grid, "scales": scales,
            "hatch": hatch, "star": star}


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
_SPHERE_INSCRIBED = math.cos(math.pi / 12)  # Manifold.sphere(r, 12): its sections are 12-gons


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
    if not parts:
        return m3d.Manifold.hull_points((points[0] + S).tolist())
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]


def strip(points, normals, width: float, thickness: float, roll=None) -> m3d.Manifold:
    """Flat filigree strip along a polyline on S: `width` across the surface, `thickness` along the
    normal (TAKIM 6 / 6 R lattices are 0.25–0.3 strips, not round wire). Each segment is the hull of
    its two end sections, stretched by half a width so the joints close. roll: per-point angle (rad)
    the section turns about the tangent (bright-cut facets, brightcut_roll)."""
    t = np.gradient(points, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    n = normals - t * np.einsum("ij,ij->i", normals, t)[:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    b = np.cross(t, n)
    if roll is not None:
        ca, sa = np.cos(roll)[:, None], np.sin(roll)[:, None]
        n, b = n * ca + b * sa, b * ca - n * sa
    parts = []
    for i in range(len(points) - 1):
        a, c = points[i] - t[i] * width / 2, points[i + 1] + t[i + 1] * width / 2
        corners = [p + sb * width / 2 * bb + sn * thickness / 2 * nn
                   for p, bb, nn in ((a, b[i], n[i]), (c, b[i + 1], n[i + 1]))
                   for sb in (-1, 1) for sn in (-1, 1)]
        parts.append(m3d.Manifold.hull_points(np.array(corners).tolist()))
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]


def brightcut_roll(points, pitch: float, facet_deg: float, phase: float = 0.0):
    """Bright-cut on a strip bar: its flat face tilts one way, then the other, every half `pitch` (a
    triangle wave of ±facet_deg about the bar's axis), so each cell's sides catch the light as cut facets
    and the holes read as the photo's twisted, arrow-like openings (CB11). Shape only: the section stays
    width × thickness, so the bar keeps its gauge class."""
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    u = (s / pitch + phase) % 1.0
    return np.radians(facet_deg) * (4 * np.abs(u - 0.5) - 1)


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
            strip_width: float | None = None, facet_deg: float = 30.0, **pattern_kw) -> Setting:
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
    `strip_width`, default 1.4 × gauge) or 'brightcut' (a strip whose face rolls ±facet_deg once per
    cell: brightcut_roll): the pattern wires only; the frame stays round."""
    if profile not in ("round", "strip", "brightcut"):
        raise ValueError("profile must be 'round', 'strip' or 'brightcut'")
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
            if profile == "round":
                parts.append(wire(Xo, pat_g))
            else:
                roll = brightcut_roll(X, cell, facet_deg, phase=0.25 * (len(paths) % 2)) \
                    if profile == "brightcut" else None
                parts.append(strip(Xo, Nn, sw, pat_g, roll))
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


# --- Gauge enforcement on an AI lattice (issue #73) -----------------------------------------------
#
# When the AI kept the lattice's topology (its cells open, its pattern right) but not its gauge (H7's
# filigree at 0.06–0.25, CB11's bars p5 0.20), the pattern is the AI's own and only the wires are wrong.
# So the region is voxelised, its curve skeleton taken (Lee 1994, skimage), and every skeleton branch is
# read for its gauge (2 × the inscribed radius). Each branch below its designer class gets a round wire
# of that class swept along its centre line and added to the metal: the cells stay open, the outer
# silhouette stays, and no wire is left under the floor. Where castability's flow check finds tiles
# hanging on thin necks (CB02), the necks are widened along the same skeleton until every mass is fed
# from its neighbour (FEED_RATIO), the "continuous inner spine" of issue #73.

FEED_RATIO = 1.3  # castability.FEED_RATIO: a section may be fed through a neck down to 1/1.3 of its own
CLASS_EDGES = (0.42, 0.88)  # infill | outline | frame: the geometric means between the class ranges


def gauge_class(t: float) -> tuple[str, float]:
    """The designer gauge class a measured bar thickness belongs to (CONVENTIONS §4 hierarchy)."""
    if t < CLASS_EDGES[0]:
        return "infill", GAUGES["infill"]
    if t < CLASS_EDGES[1]:
        return "outline", GAUGES["outline"]
    return "frame", GAUGES["frame_range"][0]


def voxelize(man: m3d.Manifold, pitch: float, lo=None, hi=None):
    """Solid occupancy of a manifold on a grid of `pitch` (voxel centres), slice by slice (even-odd
    fill of manifold3d's cross-sections). Returns (bool grid [x, y, z], origin of voxel 0's centre)."""
    from skimage.draw import polygon as fill_polygon
    bb = np.array(man.bounding_box())
    lo = bb[:3] if lo is None else np.maximum(np.asarray(lo, float), bb[:3])
    hi = bb[3:] if hi is None else np.minimum(np.asarray(hi, float), bb[3:])
    origin = lo - pitch
    shape = np.ceil((hi - lo) / pitch).astype(int) + 3
    occ = np.zeros(shape, bool)
    for k in range(shape[2]):
        z = origin[2] + k * pitch
        sl = np.zeros(shape[:2], bool)
        for poly in man.slice(z).to_polygons():
            q = (np.asarray(poly) - origin[:2]) / pitch
            if len(q) < 3:
                continue
            rr, cc = fill_polygon(q[:, 0], q[:, 1], shape[:2])
            sl[rr, cc] ^= True
        occ[:, :, k] = sl
    return occ, origin


_NB = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)
                if (i, j, k) > (0, 0, 0)])  # 13 half-neighbourhood offsets of the 26-neighbourhood


def _surface_samples(man: m3d.Manifold, spacing: float):
    mm = man.to_mesh()
    V, F = np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts)
    a = _areas(V, F)
    k = np.minimum(np.ceil(a / spacing ** 2).astype(int), 400)
    rng = np.random.default_rng(0)
    f = np.repeat(np.arange(len(F)), k)
    u, v = rng.random((2, len(f)))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    A, B, C = V[F[f, 0]], V[F[f, 1]], V[F[f, 2]]
    return np.concatenate([V, A + u[:, None] * (B - A) + v[:, None] * (C - A)])


def skeleton_graph(occ, pitch: float, origin, man: m3d.Manifold | None = None, tree=None):
    """Curve skeleton of a voxel solid as a graph. Returns positions (n, 3), local gauge t (n,) = the
    Ø of the largest inscribed ball there, and the 26-neighbour edges (m, 2). With `man`, the ball is
    measured to the true surface (dense samples), taken as the largest within one voxel of the skeleton
    (the voxel skeleton sits up to half a voxel off the medial axis); without, from the voxel distance
    transform (biased about one voxel low on round wire)."""
    from scipy import ndimage
    from skimage.morphology import skeletonize
    sk = skeletonize(occ)
    ijk = np.argwhere(sk)
    if (man is not None or tree is not None) and len(ijk):
        tree = tree if tree is not None else cKDTree(_surface_samples(man, pitch / 2))
        near = np.argwhere(ndimage.binary_dilation(sk, np.ones((3, 3, 3), bool)) & occ)
        d, _ = tree.query(origin + near * pitch)
        grid = np.zeros(occ.shape, np.float32)
        grid[tuple(near.T)] = d
        best = np.zeros(len(ijk), np.float32)
        start = ijk.copy()
        for off in np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]):
            q = np.clip(ijk + off, 0, np.array(occ.shape) - 1)
            v = grid[tuple(q.T)]
            start[v > best] = q[v > best]
            best = np.maximum(best, v)
        # sub-voxel: climb the distance to the surface (it peaks on the medial axis) from the best voxel
        p = origin + start * pitch
        best, _ = tree.query(p)
        step = pitch / 2
        for _ in range(8):
            d, i = tree.query(p)
            g = p - tree.data[i]
            q = p + step * g / np.maximum(d, 1e-9)[:, None]
            dq, _ = tree.query(q)
            up = dq > d
            p[up] = q[up]
            best = np.maximum(best, np.where(up, dq, d))
            step *= 0.6
        t = 2 * best.astype(float)
        pos = p
    else:
        dt = ndimage.distance_transform_edt(occ).astype(np.float32)
        # Ø of the inscribed ball: centre-to-nearest-empty-centre distance less half a voxel, on both sides
        t = np.maximum(2 * dt[tuple(ijk.T)] - 1.0, 1.0) * pitch
        pos = origin + ijk * pitch
    lin = np.ravel_multi_index(ijk.T, occ.shape)
    order = np.argsort(lin)
    lin_s = lin[order]
    edges = []
    for d in _NB:
        q = ijk + d
        ok = np.all((q >= 0) & (q < occ.shape), axis=1)
        ql = np.ravel_multi_index(q[ok].T, occ.shape)
        at = np.searchsorted(lin_s, ql)
        at = np.minimum(at, len(lin_s) - 1)
        hit = lin_s[at] == ql
        edges.append(np.stack([np.flatnonzero(ok)[hit], order[at[hit]]], 1))
    E = np.concatenate(edges) if edges else np.zeros((0, 2), int)
    return pos, t, E


def skeleton_branches(n: int, E):
    """Split a skeleton graph at its junctions: each branch is an ordered node path that includes the
    junction (or end) nodes it starts and stops at."""
    from scipy.sparse.csgraph import connected_components
    deg = np.bincount(E.ravel(), minlength=n)
    adj = [[] for _ in range(n)]
    for a, b in E:
        adj[a].append(b)
        adj[b].append(a)
    junction = deg >= 3
    keep = ~junction[E[:, 0]] & ~junction[E[:, 1]]
    Ek = E[keep]
    g = sps.coo_matrix((np.ones(len(Ek)), (Ek[:, 0], Ek[:, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    out = []
    chains = {}
    for v in np.flatnonzero(~junction):
        chains.setdefault(lab[v], []).append(v)
    for nodes in chains.values():
        s = set(nodes)
        ends = [v for v in nodes if sum(u in s for u in adj[v]) <= 1]
        start = ends[0] if ends else nodes[0]
        path, prev, cur = [start], -1, start
        while True:
            nxt = [u for u in adj[cur] if u in s and u != prev and u not in path[-2:]]
            if not nxt or len(path) > len(nodes):
                break
            prev, cur = cur, nxt[0]
            path.append(cur)
        js = [u for u in adj[path[0]] if junction[u]]
        je = [u for u in adj[path[-1]] if junction[u]]
        out.append(([js[0]] if js else []) + path + ([je[0]] if je and (len(path) > 1 or not js or je[0] != js[0]) else []))
    # junction-to-junction links (two junctions next to each other) are branches too
    for a, b in E[junction[E[:, 0]] & junction[E[:, 1]]]:
        out.append([a, b])
    return out


def _resample(X, step: float):
    seg = np.linalg.norm(np.diff(X, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    if s[-1] < 1e-9:
        return X[:1]
    ss = np.linspace(0, s[-1], max(2, math.ceil(s[-1] / step) + 1))
    return np.stack([np.interp(ss, s, X[:, k]) for k in range(3)], 1)


def enforce_gauges(man: m3d.Manifold, pitch: float = 0.04, region=None, max_class: str = "outline",
                   min_len: float = 0.0, box=None, max_voxels: float = 30e6, overlap: float = 1.0):
    """Raise every lattice/filigree bar of `man` to its designer gauge class, keeping the AI's pattern.

    pitch: voxel size (≤ 1/5 of the thinnest bar that must survive, 0.03–0.05 on filigree).
    region: optional predicate on points (n, 3) → bool; only branches whose centre line is inside count.
    max_class: 'infill' (only raise sub-floor wire to 0.28), 'outline' (also 0.42–0.88 bars → 0.62) or
    'frame' (also 0.88–1.2 rails → 1.2). box: (lo, hi) to voxelise only part of the piece.
    A piece over `max_voxels` is done in tiles that overlap by `overlap` mm: each tile reads whole
    branches (their class) but lays wire only on the part inside its own core.
    Returns (manifold, report). Bars already on their class (within 5 %) are untouched (union)."""
    classes = ["infill", "outline", "frame"][: ["infill", "outline", "frame"].index(max_class) + 1]
    bb = np.array(man.bounding_box())
    lo = bb[:3] if box is None else np.maximum(np.asarray(box[0], float), bb[:3])
    hi = bb[3:] if box is None else np.minimum(np.asarray(box[1], float), bb[3:])
    n_tiles = np.ones(3, int)
    while np.prod((hi - lo) / n_tiles / pitch + 2 * overlap / pitch) > max_voxels:
        n_tiles[np.argmax((hi - lo) / n_tiles)] += 1
    tree = cKDTree(_surface_samples(man, pitch / 2))
    rep = {"pitch": pitch, "tiles": int(np.prod(n_tiles)), "skeleton_nodes": 0, "classes": {}, "wire_mm": {}}
    wires, t_all = [], []
    edges = [np.linspace(lo[k], hi[k], n_tiles[k] + 1) for k in range(3)]
    for ix in range(n_tiles[0]):
        for iy in range(n_tiles[1]):
            for iz in range(n_tiles[2]):
                c_lo = np.array([edges[0][ix], edges[1][iy], edges[2][iz]])
                c_hi = np.array([edges[0][ix + 1], edges[1][iy + 1], edges[2][iz + 1]])
                last = np.array([ix, iy, iz]) == n_tiles - 1
                occ, origin = voxelize(man, pitch, c_lo - overlap, c_hi + overlap)
                P, t, E = skeleton_graph(occ, pitch, origin, tree=tree)
                del occ
                if not len(P):
                    continue
                rep["skeleton_nodes"] += len(P)
                in_core = np.all((P >= c_lo) & ((P < c_hi) | last), axis=1)
                t_all.append(t[in_core])
                inside = in_core if region is None else in_core & np.asarray(region(P), bool)
                wires += _class_wires(P, t, E, inside, classes, min_len, pitch, rep)
    t_all = np.concatenate(t_all) if t_all else np.zeros(0)
    rep["t_before_p5_p50"] = [round(float(x), 3) for x in np.percentile(t_all, [5, 50])] if len(t_all) else None
    rep["wires_added"] = len(wires)
    if not wires:
        return man, rep
    return m3d.Manifold.batch_boolean([man] + wires, m3d.OpType.Add), rep


CLASS_LO = {"infill": GAUGES["floor"], "outline": GAUGES["outline_range"][0], "frame": GAUGES["frame_range"][0]}


def _class_wires(P, t, E, inside, classes, min_len, pitch, rep):
    """The wires of one skeleton (tile): each branch is classed on its whole length and gets its class
    wire on the runs of nodes that are `inside` and under the class (5 % tolerance above the infill
    floor)."""
    out = []
    for br in skeleton_branches(len(P), E):
        br = np.asarray(br)
        core = br[1:-1] if len(br) > 2 else br  # the junction ends read the node's other branches too
        if not inside[core].any():
            continue
        name, g = gauge_class(float(np.median(t[core])))
        if name not in classes:
            continue
        X = P[br]
        length = float(np.linalg.norm(np.diff(X, axis=0), axis=1).sum()) if len(X) > 1 else 0.0
        if length < min_len:
            continue
        rep["classes"][name] = rep["classes"].get(name, 0) + 1
        lo_ok = CLASS_LO[name] * (1.0 if name == "infill" else 0.95)
        if t[core].min() >= lo_ok - 1e-6:
            continue  # already on its class everywhere along the branch
        if len(X) > 3:  # take the voxel staircase out of the centre line, ends kept
            X = np.vstack([X[:1], np.stack([np.convolve(X[:, k], np.ones(3) / 3, "valid") for k in range(3)], 1),
                           X[-1:]])
        # only the part inside this tile (one node of margin so neighbouring tiles' wires overlap)
        keep = inside[br].copy()
        keep |= np.roll(keep, 1) | np.roll(keep, -1)
        idx = np.flatnonzero(keep)
        for run in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1):
            if not len(run):
                continue
            Xr = _resample(X[run], max(0.5 * g, 1.5 * pitch)) if len(run) > 1 else X[run]
            out.append(wire(Xr, g / _SPHERE_INSCRIBED))  # the gauge is the inscribed Ø of the 12-gon section
        rep["wire_mm"][name] = round(rep["wire_mm"].get(name, 0.0) + length, 1)
    return out


def widen_necks(man: m3d.Manifold, pitch: float = 0.08, ratio: float = FEED_RATIO, margin: float = 1.05,
                min_mass_t: float = 1.0, box=None):
    """Feed every repeated mass from its neighbours: on the skeleton's widest-path tree (rooted at the
    thickest node), each node is widened to (the thickest mass beyond it) / ratio × margin. The widening
    runs along the skeleton, inside the masses, so only the necks between them grow (CB02's tiles get a
    continuous inner spine). Masses thinner than `min_mass_t` (filigree, beads) are not fed this way.
    Returns (manifold, report)."""
    from scipy.sparse.csgraph import breadth_first_order, minimum_spanning_tree
    lo, hi = (None, None) if box is None else box
    occ, origin = voxelize(man, pitch, lo, hi)
    P, t, E = skeleton_graph(occ, pitch, origin, man)
    n = len(P)
    rep = {"pitch": pitch, "skeleton_nodes": int(n)}
    if n < 2:
        return man, rep
    # maximum spanning tree on the bottleneck width = minimum spanning tree on −min(t_a, t_b)
    w = -np.minimum(t[E[:, 0]], t[E[:, 1]]) - 1e-3
    T = minimum_spanning_tree(sps.coo_matrix((w, (E[:, 0], E[:, 1])), shape=(n, n))).tocsr()
    T = T + T.T
    from scipy.sparse.csgraph import connected_components
    ncomp, lab = connected_components(T, directed=False)
    need = np.zeros(n)
    for k in range(ncomp):
        nodes = np.flatnonzero(lab == k)
        root = nodes[np.argmax(t[nodes])]
        order, pred = breadth_first_order(T, root, directed=False)
        # the thickest mass in each node's subtree, leaves up
        sub = np.where(t >= min_mass_t, t, 0.0)
        for v in order[::-1]:
            p = pred[v]
            if p >= 0:
                sub[p] = max(sub[p], sub[v])
        need[nodes] = sub[nodes] / ratio * margin
    widen = need > t + pitch / 2
    rep.update({"nodes_widened": int(widen.sum()),
                "neck_t_before_p5": round(float(np.percentile(t[widen], 5)), 3) if widen.any() else None,
                "neck_t_after_min": round(float(need[widen].min()), 3) if widen.any() else None})
    if not widen.any():
        return man, rep
    parts = []
    tree_e = np.array(sps.triu(T).nonzero()).T
    for a, b in tree_e:
        if widen[a] or widen[b]:
            ra, rb = max(need[a], t[a]) / 2, max(need[b], t[b]) / 2
            S = _unit_sphere()
            parts.append(m3d.Manifold.hull_points(np.concatenate([P[a] + S * ra, P[b] + S * rb]).tolist()))
    rep["capsules"] = len(parts)
    out = m3d.Manifold.batch_boolean([man] + parts, m3d.OpType.Add)
    return out, rep


def bridge_bodies(man: m3d.Manifold, max_gap: float = 1.0, gauge: float = GAUGES["infill"], links: int = 3,
                  min_volume: float = 0.5):
    """Re-join pieces of one design that the AI (or a coarse repair) cut apart, e.g. H7's inner flower
    that lost its 0.1 links to the outer lattice: each smaller body gets `links` wires of `gauge` to the
    nearest other metal across gaps under `max_gap`, at well-spread closest points.
    Returns (manifold, report)."""
    bodies = sorted([b for b in man.decompose() if b.volume() > 1e-3], key=lambda b: -b.volume())
    rep = {"bodies_before": len(bodies), "links": 0}
    if len(bodies) < 2:
        rep["bodies_after"] = len(bodies)
        return man, rep
    pts = [_surface_samples(b, 0.1) for b in bodies]
    joined = [0]
    parts = [bodies[0]]
    pending = list(range(1, len(bodies)))
    while pending:
        tree = cKDTree(np.concatenate([pts[j] for j in joined]))
        best = None
        for i in pending:
            d, _ = tree.query(pts[i])
            if best is None or d.min() < best[0]:
                best = (float(d.min()), i, d)
        gap, i, d = best
        pending.remove(i)
        if gap > max_gap or bodies[i].volume() < min_volume:
            parts.append(bodies[i])
            joined.append(i)
            continue
        # `links` well-spread contact points among the closest 2 % of the small body's vertices
        close = np.flatnonzero(d <= max(gap + 0.15, np.percentile(d, 2)))
        chosen = [close[np.argmin(d[close])]]
        while len(chosen) < links:
            dd = np.min(np.linalg.norm(pts[i][close][:, None] - pts[i][chosen][None], axis=2), axis=1)
            if dd.max() < 1.0:
                break
            chosen.append(close[np.argmax(dd)])
        _, idx = tree.query(pts[i][chosen])
        other = np.concatenate([pts[j] for j in joined])[idx]
        for a, b in zip(pts[i][chosen], other):
            u = (b - a) / max(np.linalg.norm(b - a), 1e-9)
            parts.append(wire(np.array([a - u * gauge, b + u * gauge]), gauge))  # into both bodies
            rep["links"] += 1
        parts.append(bodies[i])
        joined.append(i)
    out = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    rep["bodies_after"] = len([b for b in out.decompose() if b.volume() > 1e-3])
    return out, rep



def kept_out(points: np.ndarray, keep_out) -> np.ndarray:
    """Which points fall in a keep-out ball: keep_out (k, 4) rows of centre xyz and radius, e.g. the seat cups
    of a pavé field (seat centre, 0.37 × D: the cone's rim). None or empty: nothing is kept out."""
    pts = np.asarray(points, float).reshape(-1, 3)
    if keep_out is None or not len(keep_out):
        return np.zeros(len(pts), bool)
    ko = np.asarray(keep_out, float)
    d, i = cKDTree(ko[:, :3]).query(pts, k=min(4, len(ko)))
    d, i = d.reshape(len(pts), -1), i.reshape(len(pts), -1)
    return np.any(d <= ko[i, 3], axis=1)


def pad_thin(man: m3d.Manifold, gauge: float = GAUGES["infill"], below: float = GAUGES["floor"],
             max_points: int = 1_500_000, keep_out=None):
    """Second pass after enforce_gauges, on castability's own thickness field: wherever a surface sample
    is still under `below` (fins, tips and rims the voxel skeleton is too coarse to see), a ball of Ø
    `gauge` goes on its medial centre (the inscribed ball's centre, castability.thickness_field), so the
    section there reads at least `gauge`. keep_out (k, 4: xyz, radius): no ball where the sample or its centre
    is inside one, e.g. a stone's seat cup, which a pad fills or splits (#223, #279). Returns (manifold, report)."""
    import castability as CA
    bodies = [b for b in man.decompose() if b.volume() > 1e-3]
    F = CA.thickness_field(bodies, max_points=max_points)
    # thin samples whose own inscribed ball is thin too: an unconverged ball (centre up to r_cap away)
    # would throw the pad off the piece
    thin = (F["T"] < below) & (F["R"] <= below / 2 + 0.05) & \
        (np.linalg.norm(F["C"] - F["P"], axis=1) <= below / 2 + 0.05)
    ko = thin & (kept_out(F["P"], keep_out) | kept_out(F["C"], keep_out))
    thin &= ~ko
    rep = {"thin_samples": int(thin.sum()), "thin_area_mm2": round(float(F["A"][thin].sum()), 2),
           "kept_out_samples": int(ko.sum())}
    if not thin.any():
        rep["balls"] = 0
        return man, rep
    C = F["C"][thin]
    # one ball per cell of a gauge / 4 grid: overlapping balls make a smooth ridge, not beads
    key = np.floor(C / (gauge / 4)).astype(np.int64)
    _, first = np.unique(key, axis=0, return_index=True)
    r = gauge / 2 / math.cos(math.pi / 16)  # Manifold.sphere(r, 16): inscribed Ø = gauge
    ball = m3d.Manifold.sphere(r, 16)
    balls = [ball.translate(list(c)) for c in C[first]]
    rep["balls"] = len(balls)
    out = m3d.Manifold.batch_boolean([man] + balls, m3d.OpType.Add)
    parts = [b for b in out.decompose() if b.volume() > 1e-3]  # zero-volume slivers of the union
    return (m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]), rep


def pad_locations(man: m3d.Manifold, locations: list, margin: float = 0.1, extra: float = 0.02,
                  max_points: int = 1_500_000, keep_out=None):
    """Pad the patches castability reports under the engine floor (its thickness `locations`, below 'engine
    floor') to their own class floor: a prong-class patch (bead, claw; warn 0.50) is padded to 0.52, a wire to
    0.27. pad_thin pads below the filigree floor only, so a 0.45 bead read as a prong stays. Only the samples in
    the patch's box (+ margin) and under its floor get a ball, on their medial centre, so nothing else changes.
    keep_out as in pad_thin. Returns (manifold, report)."""
    import castability as CA
    locs = [l for l in locations if l.get("below") == "engine floor" and l.get("floor_mm")]
    rep = {"patches": len(locs), "balls": 0}
    if not locs:
        return man, rep
    bodies = [b for b in man.decompose() if b.volume() > 1e-3]
    F = CA.thickness_field(bodies, max_points=max_points)
    balls = []
    for l in locs:
        fl = float(l["floor_mm"])
        lo, hi = np.array(l["bbox_min"]) - margin, np.array(l["bbox_max"]) + margin
        sel = np.all((F["P"] >= lo) & (F["P"] <= hi), axis=1) & (F["T"] < fl) & (F["R"] <= fl / 2 + 0.05) & \
            (np.linalg.norm(F["C"] - F["P"], axis=1) <= fl / 2 + 0.05)
        sel &= ~(kept_out(F["P"], keep_out) | kept_out(F["C"], keep_out))
        if not sel.any():
            continue
        g = fl + extra
        C = F["C"][sel]
        _, first = np.unique(np.floor(C / (g / 4)).astype(np.int64), axis=0, return_index=True)
        ball = m3d.Manifold.sphere(g / 2 / math.cos(math.pi / 16), 16)
        balls += [ball.translate(list(c)) for c in C[first]]
    rep["balls"] = len(balls)
    if not balls:
        return man, rep
    out = m3d.Manifold.batch_boolean([man] + balls, m3d.OpType.Add)
    parts = [b for b in out.decompose() if b.volume() > 1e-3]
    return (m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]), rep
