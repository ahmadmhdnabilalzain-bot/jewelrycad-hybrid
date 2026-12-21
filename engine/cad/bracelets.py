"""Bracelet bodies (track K, ledger #65): flat strips to bend, rigid and hinged oval bangles, built at the designer
files' gauges (analysis/track_k/README.md; the A1/A2 notes on EE1/EE2, 91 and 20; CONVENTIONS §5 C12–C16).

Every body is built in a STRIP frame and bent onto its curve (`Curve`): X along the band (u, the neutral-axis
arc length), Y across the band (the arm axis on a bangle), Z out of the wrist (z = 0 is the inner, wrist face).
A flat strip is the identity curve; a bangle is the inner oval offset to the neutral layer, so the flat strip of
the same piece is exactly the length that bends to it (the bend allowance). The bent bangle lies in the XZ plane
with the band width along Y (engine/bracelet.py's frame).

Construction (EE1/EE2, measured again on sections in analysis/track_k):

- hollow U-channel: two side plates (0.42 thick, 5 mm tall) under the crown skin, edge rails (0.8 × 0.8) at the
  skin's feet, the wrist side open with 0.4 × 0.4 rails tied by a zigzag lattice (the designers' star lattice,
  simplified), end caps 0.52 on every open end;
- surfaces on the crown, one thick sheet built as a parametric grid (one watertight body by construction):
  `braid` (bundles of fused 0.26 mm strands plaited over and under: the EE skin), `rope` (one twisted family),
  `plain` (a smooth dome), `pave` (a pavé plate with drilled seats and shared beads);
- hinged: split at the major axis, alternating knuckles with a pin hole for a 0.8–1.0 pin, an opening relief
  so the halves swing open, and an arc box clasp (blade in a box swept about the hinge axis, so it slides in on
  the closing arc) at the opening; the designer's sprue runner (Ø 2.0, 4.2 inside, tapered gates every 7.5 mm,
  C12) as a sacrificial part.

    from cad import bracelets as K
    b = K.bangle(size="M", surface="braid", kind="hinged")
    b.parts            # [(name, Manifold)]: the cast parts (+ the runner, sacrificial)
    b.checks()         # clearances, pin, the closed and open positions
    s = K.flat_strip(length_mm=193.8, surface="braid")

Units mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np

# --- Designer gauges -------------------------------------------------------------------------------------------
# EE1/EE2 (A1 notes; analysis/track_k/measure.py on both files with the same tool as the engine's builds)
GAUGE = {
    # the plait skin: one fused sheet, 0.24-0.29 thick, its strands crease-free ridges 0.25 apart standing 0.05
    # proud on the outside, the hidden underside plain (EE: strands 0.22-0.27 across, separate round wires that only
    # touch where they cross). The quality gate's two polish reads set that: a fused skin thinner than about 0.24
    # puts both its faces inside finish_metrics' 0.25 quadric ball (40-70 µm against the 20 µm bar), and a ripple
    # shallower than 0.05 reads as wobbly plain metal on the bent band (finish_surface). So the engine's strands read
    # thicker in local thickness than the designer's (analysis/track_k/README.md, K2)
    "strand": 0.34,
    "strand_pitch": 0.735,  # x strand: 0.25 centre to centre
    "strand_profile": "cos",
    "inner": "smooth",      # the hidden underside plain at half the web: the strands stand on the outside only
    "web": 0.24,           # the sheet between two strands (castability wire fail 0.18)
    "bundle_strands": 21,  # strands per plaited bundle: a bundle ≈ 5 mm wide, two lobes across the crown
    "braid_angle": 37.0,   # strands run 37° to the band (oblique section widths 0.34 across, 0.45 along)
    "pillow": 1.10,        # a bundle's rise over the crossing creases (EE sections: crown 6.3, crease 4.5)
    "plate": 0.38,         # the stiffener plates under the crown (EE1 sections: p50 0.376, the A1 notes 0.4–0.5)
    "plate_h": 5.0,        # plate height over the wrist face
    "plate_y": 3.3,        # plates at ±3.3 of the centre
    "plate_len": 1.0,      # each plate's length along the band; one pair per gate pitch (the designer: local)
    "rail": 0.40,          # wrist rails 0.40 × 0.40–0.51
    "rail_y": (0.0, 1.6),  # rails at y = 0, ±1.6
    "edge_rail": 0.70,     # edge rails 0.6–0.7 square (0.79 × 1.0 with the skin's foot)
    "tie": 0.40,           # the wrist lattice
    "tie_pitch": 3.0,
    "end_cap": 0.52,       # end caps 0.52
    "band_w": 11.2,        # band 10.5–11.2 wide (EE1/EE2 11.22 over the strands)
    "depth": 6.9,          # radial depth 6.7–7.0
    "runner": 2.0,         # C12: runner Ø 2.0, 4.1–4.3 inside the band, gates every 7.5–8, 1.2 → 0.6–0.7
    "runner_in": 4.85,     # the runner's axis under the wrist face (EE1 sections: −4.85)
    "gate_pitch": 7.5,
    "gate": (1.2, 0.65),
    "pin": 1.0,            # K5: a 0.8–1.0 pin (the EE hinge took a 2.0 pin in a 2.21 hole)
    "pin_clear": 0.105,    # hole = pin + 2 × this (0.1 radial for 1.0; 0.2 for 0.8)
    "knuckle_wall": 0.9,   # C13: ≥ 0.9 wall round the pin
    "split_gap": 0.30,     # between the halves (K5 ≥ 0.1: the plait sheet bulges up to 0.05 past its end)
    "open_deg": 40.0,      # the hinge opens this far
    "pave_plate": 0.80,    # a pavé crown skin
    "pave_stone": 1.2,     # 20.stl's bead-set melee 1.1–1.3
    "plain": 0.60,         # a plain crown skin
}
CLEAR = 0.10  # K5: every working clearance ≥ 0.1
FOOT_RAMP = 2.5  # mm of arch over which the plait's lobes die into the sheet's feet (a 1.0 ramp folded the skin)


def _manifold(V, F) -> m3d.Manifold:
    m = m3d.Manifold(m3d.Mesh(vert_properties=np.array(V, np.float32, order="C", copy=True),
                              tri_verts=np.array(F, np.uint32, order="C", copy=True)))
    if m.status() != m3d.Error.NoError:
        raise ValueError(f"not a closed solid: {m.status()}")
    return m


def _union(parts) -> m3d.Manifold:
    parts = [p for p in parts if p is not None and not p.is_empty()]
    if not parts:
        return m3d.Manifold()
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]


def solid(parts, speck: float = 0.1) -> m3d.Manifold:
    """The union, without the zero-volume shards a union can leave where faces touch."""
    m = _union(parts)
    bodies = m.decompose()
    keep = [b for b in bodies if abs(b.volume()) >= speck]
    if len(keep) < len(bodies):
        m = _concat(keep)  # (a hollow part's cavities decompose as negative bodies: kept, never re-unioned)
    return m


def _concat(bodies) -> m3d.Manifold:
    V, F, o = [], [], 0
    for b in bodies:
        mesh = b.to_mesh()
        v = np.asarray(mesh.vert_properties)[:, :3]
        V.append(v)
        F.append(np.asarray(mesh.tri_verts) + o)
        o += len(v)
    return _manifold(np.vstack(V), np.vstack(F))


def touching_points(m: m3d.Manifold, decimals: int = 6) -> np.ndarray:
    """Where the solid only touches itself (two surfaces meeting along an edge or at a point): the edges that turn
    non-manifold once the mesh is welded, as an STL reader welds it."""
    mesh = m.to_mesh()
    V = np.round(np.asarray(mesh.vert_properties)[:, :3].astype(np.float64), decimals)
    _, inv = np.unique(V, axis=0, return_inverse=True)
    F = inv.reshape(-1)[np.asarray(mesh.tri_verts)]
    E = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1)
    E = E[E[:, 0] != E[:, 1]]
    u, c = np.unique(E, axis=0, return_counts=True)
    bad = u[c != 2]
    if not len(bad):
        return np.zeros((0, 3))
    Vu = np.zeros((inv.max() + 1, 3))
    Vu[inv.reshape(-1)] = V
    return (Vu[bad[:, 0]] + Vu[bad[:, 1]]) / 2


def fuse_contacts(m: m3d.Manifold, r: float = 0.12, rounds: int = 3) -> m3d.Manifold:
    """A last weld: a Ø0.24 bead of metal at every touching contact a union left (invisible at the bench, never a
    bridge under the 0.2 print floor, and the delivered STL is one closed 2-manifold)."""
    for k in range(rounds):
        P = touching_points(m)
        if not len(P):
            break
        rk = r * (1 + 0.25 * k)  # a contact a bead only moved: a larger bead next round
        P = np.unique(np.round(P / (rk / 2)) * (rk / 2), axis=0)
        m = solid([m] + [m3d.Manifold.sphere(rk, 12).translate(list(map(float, p))) for p in P])
    return m


MAX_EDGE = 0.5  # no delivered edge longer (K6: 91 ships 183 mm slivers along its rails)


def finish(m: m3d.Manifold) -> m3d.Manifold:
    """A delivered part: contacts welded, no long sliver triangles."""
    return fuse_contacts(m).refine_to_length(MAX_EDGE)


def vent_sealed(m: m3d.Manifold, vent: float = 0.5, fill_below: float = 0.3) -> m3d.Manifold:
    """Every sealed cavity drained: a Ø0.5 vent drilled from it straight down through the underside (resin and
    investment out, castability's sealed-cavity check); slivers of void under fill_below mm³ are filled instead
    (a filled pocket that size is not a hot spot)."""
    voids = [b for b in m.decompose() if b.volume() < 0]
    small = [b for b in voids if -b.volume() < fill_below]
    if small:
        m = fill_sealed(m, small)
    drills = []
    for v in voids:
        if -v.volume() < fill_below:
            continue
        mesh = v.to_mesh()
        P = np.asarray(mesh.vert_properties)[:, :3]
        c = P.mean(0)
        z0 = float(m.bounding_box()[2]) - 1.0
        drills.append(m3d.Manifold.cylinder(float(c[2]) - z0, vent / 2, vent / 2, 16).translate([float(c[0]), float(c[1]), z0]))
    if drills:
        m = solid([m - _union(drills)])
    return m


def fill_sealed(m: m3d.Manifold, voids=None) -> m3d.Manifold:
    """Fill every sealed cavity (a closed void with no way out: trapped investment and resin, castability FAIL);
    a designed hollow is vented and so is never one."""
    voids = [b for b in m.decompose() if b.volume() < 0] if voids is None else voids
    if not voids:
        return m
    fills = []
    for v in voids:
        mesh = v.to_mesh()
        tri = np.asarray(mesh.tri_verts)[:, ::-1]
        fills.append(_manifold(np.asarray(mesh.vert_properties)[:, :3], tri))
    return solid([m] + fills)


def _box(lo, hi) -> m3d.Manifold:
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return m3d.Manifold.cube(list(hi - lo)).translate(list(lo))


# --- Curves: the strip frame bent onto the band's curve ---------------------------------------------------------

class Curve:
    """The neutral curve of a band, by arc length u ∈ [0, L]: point, outward normal (strip +Z), the width axis
    (strip +Y) and the tangent turning angle Θ(u) (so a layer z off the neutral one is u + (z − zn)·Θ long).
    `zn`: the neutral layer's height over the wrist face (the strip's z = zn maps onto the curve itself)."""

    def __init__(self, P, closed: bool, zn: float, B=(0.0, 1.0, 0.0), up=None):
        """up: a constant crown direction instead of a constant width axis (a link lying flat: its crown up, its
        width across the curve in the plane)."""
        P = np.asarray(P, float)
        self.closed, self.zn, self.B = closed, float(zn), np.asarray(B, float)
        Q = np.vstack([P, P[:1]]) if closed else P
        seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
        self.s = np.r_[0.0, np.cumsum(seg)]
        self.Q = Q
        self.L = float(self.s[-1])
        T = np.gradient(Q, self.s, axis=0) if not closed else self._closed_grad(Q)
        T /= np.linalg.norm(T, axis=1)[:, None]
        if up is not None:
            N = np.broadcast_to(np.asarray(up, float), T.shape).copy()
            self.Bp = np.cross(N, T)
            self.Bp /= np.linalg.norm(self.Bp, axis=1)[:, None]
            self.T, self.N = T, N
            self.theta = np.zeros(len(Q))
            return
        N = np.cross(T, self.B)
        N /= np.linalg.norm(N, axis=1)[:, None]
        self.T, self.N = T, N
        self.Bp = np.broadcast_to(self.B, T.shape)
        ang = np.arctan2(np.einsum("ij,ij->i", np.cross(T[:-1], T[1:]), np.broadcast_to(self.B, T[:-1].shape)),
                         np.einsum("ij,ij->i", T[:-1], T[1:]))
        self.theta = np.r_[0.0, np.cumsum(ang)]

    @staticmethod
    def _closed_grad(Q):
        P = Q[:-1]
        T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
        return np.vstack([T, T[:1]])

    def _interp(self, u, A):
        u = np.asarray(u, float)
        if self.closed:
            u = np.mod(u, self.L)
        return np.stack([np.interp(u, self.s, A[:, k]) for k in range(A.shape[1])], -1)

    def turning(self, u):
        u = np.asarray(u, float)
        if self.closed:
            k, r = np.floor_divide(u, self.L), np.mod(u, self.L)
            return np.interp(r, self.s, self.theta) + k * self.theta[-1]
        return np.interp(u, self.s, self.theta)

    def map(self, X) -> np.ndarray:
        """Strip points (x = u, y, z) → space."""
        X = np.asarray(X, float)
        sh = X.shape
        X = X.reshape(-1, 3)
        P, N = self._interp(X[:, 0], self.Q), self._interp(X[:, 0], self.N)
        N /= np.linalg.norm(N, axis=1)[:, None]
        Bv = self._interp(X[:, 0], self.Bp)
        out = P + (X[:, 2] - self.zn)[:, None] * N + X[:, 1:2] * Bv
        return out.reshape(sh)

    def frame(self, u):
        """(point on the wrist face, T, B, N) at u."""
        P = self.map(np.array([[u, 0.0, 0.0]]))[0]
        T = self._interp(np.array([u]), self.T)[0]
        N = self._interp(np.array([u]), self.N)[0]
        B = self._interp(np.array([u]), self.Bp)[0]
        return P, T / np.linalg.norm(T), B, N / np.linalg.norm(N)


class Flat(Curve):
    """The identity: a flat strip along +X, wrist face at z = 0, crown up."""

    def __init__(self, L: float):
        self.closed, self.zn, self.L, self.B = False, 0.0, float(L), np.array([0.0, 1.0, 0.0])

    def turning(self, u):
        return np.zeros_like(np.asarray(u, float))

    def map(self, X):
        return np.asarray(X, float).copy()

    def frame(self, u):
        return np.array([u, 0.0, 0.0]), np.array([1.0, 0, 0]), self.B, np.array([0, 0, 1.0])


def ellipse_perimeter(a: float, b: float) -> float:
    h = ((a - b) / (a + b)) ** 2
    return math.pi * (a + b) * (1 + 3 * h / (10 + math.sqrt(4 - 3 * h)))


def oval_curve(inner: tuple, zn: float, n: int = 4000, start_deg: float = 0.0) -> Curve:
    """The inner oval (major along X, minor along Z, in the XZ plane), offset outward by zn: the neutral curve.
    u = 0 at `start_deg` (0: the +X end of the major axis), running over the top (+Z) first."""
    a, b = inner[0] / 2, inner[1] / 2
    t = np.radians(start_deg) + np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = np.c_[a * np.cos(t), np.zeros_like(t), b * np.sin(t)]
    nrm = np.c_[b * np.cos(t), np.zeros_like(t), a * np.sin(t)]
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    # T = d/dt (counter-clockwise in XZ seen from -Y) → N = T × B points outward with B = -Y
    return Curve(P + zn * nrm, True, zn, B=(0.0, -1.0, 0.0))


def neutral_length(inner_perimeter: float, depth: float, k: float = 0.5) -> float:
    """The bend allowance: a flat strip `depth` thick bent to an inner perimeter keeps its neutral layer's length,
    the layer k × depth over the wrist face (k = 0.5 for a hollow, symmetric section)."""
    return inner_perimeter + 2 * math.pi * k * depth


# --- Meshing ----------------------------------------------------------------------------------------------------

def _grid_faces(nu: int, nv: int, wrap_u: bool, wrap_v: bool, flip: bool = False) -> np.ndarray:
    """Quads (two triangles) of an nu × nv vertex grid (row-major, index = i * nv + j)."""
    iu = np.arange(nu if wrap_u else nu - 1)
    jv = np.arange(nv if wrap_v else nv - 1)
    I, J = np.meshgrid(iu, jv, indexing="ij")
    I, J = I.ravel(), J.ravel()
    a = I * nv + J
    b = ((I + 1) % nu) * nv + J
    c = ((I + 1) % nu) * nv + (J + 1) % nv
    d = I * nv + (J + 1) % nv
    F = np.r_[np.c_[a, b, c], np.c_[a, c, d]]
    return F[:, ::-1] if flip else F


def _cap(ring_idx: np.ndarray, pts2d: np.ndarray, flip: bool) -> np.ndarray:
    tri = np.asarray(m3d.triangulate([np.asarray(pts2d, float)]), int)
    F = ring_idx[tri]
    return F[:, ::-1] if flip else F


def sweep(curve: Curve, section, u0: float, u1: float, step: float = 0.25, closed: bool | None = None) -> m3d.Manifold:
    """A section (a CCW polygon in strip (y, z)) swept along the curve from u0 to u1 (closed: the whole loop)."""
    closed = curve.closed and closed is not False and u1 - u0 >= curve.L - 1e-9
    n = max(2, int(math.ceil((u1 - u0) / step)) + (0 if closed else 1))
    us = np.linspace(u0, u1, n, endpoint=not closed)
    # off the crown sheet's rows: two sweeps sampled at the same u leave seams their union cannot weld
    if closed:
        us = us + 0.371 * (u1 - u0) / n
    elif n > 2:
        us[1:-1] += 0.371 * (u1 - u0) / (n - 1)
    if callable(section):  # a section that changes along the sweep (same vertex count)
        secs = np.stack([np.asarray(section(u), float) for u in us])
        sec = secs[0]
    else:
        sec = np.asarray(section, float)
        secs = np.broadcast_to(sec, (n,) + sec.shape)
    X = np.empty((n, len(sec), 3))
    X[:, :, 0] = us[:, None]
    X[:, :, 1] = secs[:, :, 0]
    X[:, :, 2] = secs[:, :, 1]
    V = curve.map(X).reshape(-1, 3)
    m = len(sec)
    # strip frame (x, y, z) is right-handed; a CCW (y, z) section seen from +x faces out with this winding
    F = _grid_faces(n, m, closed, True, flip=True)
    if not closed:
        F = np.r_[F, _cap(np.arange(m), sec, flip=True), _cap((n - 1) * m + np.arange(m), sec, flip=False)]
    return _orient(V, F)


def _orient(V, F) -> m3d.Manifold:
    """A closed mesh in either winding → a solid (signed volume positive)."""
    tri = V[F]
    vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
    return _manifold(V, F if vol > 0 else F[:, ::-1])


def prism(curve: Curve, corners) -> m3d.Manifold:
    """A small convex solid given by its strip-frame corners (hull after bending)."""
    return m3d.Manifold.hull_points(curve.map(np.asarray(corners, float)).tolist())


def strip_box(curve, x0, x1, y0, y1, z0, z1) -> m3d.Manifold:
    c = [[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    return prism(curve, c)


# --- The crown: an arch and a thick sheet on it -------------------------------------------------------------------

@dataclass
class Arch:
    """The crown's cross-section: a superellipse dome from the foot at y = -w/2 over the top to +w/2, its feet at
    z_foot over the wrist face, its top at z_top. Parametrised by arc length s ∈ [0, S]."""
    w: float
    z_foot: float
    z_top: float
    power: float = 2.6
    n: int = 721

    def __post_init__(self):
        phi = np.linspace(-np.pi / 2, np.pi / 2, self.n)
        e = 2.0 / self.power
        y = self.w / 2 * np.sign(np.sin(phi)) * np.abs(np.sin(phi)) ** e
        z = self.z_foot + (self.z_top - self.z_foot) * np.abs(np.cos(phi)) ** e
        P = np.c_[y, z]
        d = np.linalg.norm(np.diff(P, axis=0), axis=1)
        self.s = np.r_[0.0, np.cumsum(d)]
        self.S = float(self.s[-1])
        self.P = P
        T = np.gradient(P, self.s, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        self.Nn = np.c_[-T[:, 1], T[:, 0]]  # left of the travel from -y to +y: up / outward

    def at(self, s):
        s = np.asarray(s, float)
        P = np.stack([np.interp(s, self.s, self.P[:, k]) for k in range(2)], -1)
        N = np.stack([np.interp(s, self.s, self.Nn[:, k]) for k in range(2)], -1)
        return P, N / np.linalg.norm(N, axis=-1, keepdims=True)


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def braid_field(U, s, g: dict, families: int = 2):
    """The plait's sheet on the crown, at pattern coordinates (U along the band, s across the arch): the mid-sheet
    rise hc and the half thickness tau. Two families of bundles (±angle) of fused strands cross over and under in
    a checkerboard (a flat plait read from the top: diamonds); a bundle rises into a pillow between its crossings.
    families=1: a rope (one twisted family, pillows between the bundle creases)."""
    d = g["strand"]
    p = d * g["strand_pitch"]
    k = g["bundle_strands"]
    Wb = k * p
    th = math.radians(g["braid_angle"])
    qa = -U * math.sin(th) + s * math.cos(th)
    qb = U * math.sin(th) + s * math.cos(th)

    def ridge(q):
        dl = q - p * np.round(q / p)
        if g.get("strand_profile", "round") == "cos":  # a crease-free ridge between the web and the strand's crown
            return g["web"] / 2 + (d / 2 - g["web"] / 2) * np.cos(np.pi * dl / p) ** 2
        return np.sqrt(np.clip((d / 2) ** 2 - dl ** 2, 0.0, None))

    ra = ridge(qa)
    if families == 1:
        fa = qa / Wb - np.floor(qa / Wb) - 0.5
        hc = g["pillow"] * np.cos(np.pi * fa) ** 2
        tau = np.maximum(g["web"] / 2, ra)
        return hc, tau
    rb = ridge(qb)
    ia, ib = np.floor(qa / Wb), np.floor(qb / Wb)
    fa, fb = qa / Wb - ia - 0.5, qb / Wb - ib - 0.5
    a_top = (np.mod(ia + ib, 2) == 0)
    edge = np.minimum(0.5 - np.abs(fa), 0.5 - np.abs(fb)) * Wb  # distance to the crossing crease
    w = 0.5 + 0.5 * _smooth(edge / g.get("blend", 0.25))
    wa = np.where(a_top, w, 1 - w)
    tau = np.maximum(g["web"] / 2, wa * ra + (1 - wa) * rb)
    # each bundle a rounded lobe, the crossings creased (the EE sections: lobes 6.3 over a 4.5 crease)
    # (c + e)^0.6 - e^0.6: a crease with a finite slope (a bare power 0.6 folds the sheet into 0.05 fins there)
    c = np.cos(np.pi * fa) * np.cos(np.pi * fb)
    e = 0.05
    hc = g["pillow"] * ((c + e) ** 0.6 - e ** 0.6) / ((1 + e) ** 0.6 - e ** 0.6)
    return hc, tau


def surface_field(Ul, S, surface: str, g: dict):
    if surface in ("braid", "rope"):
        return braid_field(Ul, S, g, families=2 if surface == "braid" else 1)
    if surface == "plain":
        return np.zeros_like(Ul), np.full_like(Ul, g["plain"] / 2)
    if surface == "pave":
        return np.zeros_like(Ul), np.full_like(Ul, g["pave_plate"] / 2)
    raise ValueError(f"surface {surface!r}")


def skin_underside(curve: Curve, arch: Arch, u: float, y: float, surface: str, g: dict, du: float = 1.0,
                   dy: float = 0.6) -> float:
    """The crown sheet's lowest point over (u..u+du, y ± dy) in strip z (where a plate under it must reach)."""
    g = {**GAUGE, **(g or {})}
    s0 = float(np.interp(y, arch.P[:, 0], arch.s))
    ss = s0 + np.linspace(-dy, dy, 11)
    us = u + np.linspace(0, du, 5)
    Ug, Sg = np.meshgrid(us, ss, indexing="ij")
    A, An = arch.at(Sg)
    hc, tau = surface_field(Ug + (A[..., 1] - curve.zn) * curve.turning(Ug), Sg, surface, g)
    hc = hc * _smooth(np.minimum(Sg, arch.S - Sg) / FOOT_RAMP)
    return float((A[..., 1] + (hc - tau) * An[..., 1]).min())


def crown_sheet(curve: Curve, arch: Arch, u0: float, u1: float, surface: str = "braid", g: dict | None = None,
                step: float = 0.06, periodic: bool = False) -> m3d.Manifold:
    """The crown as one thick sheet: a grid over (u, s), the mid surface on the arch lifted by hc, ± tau along the
    arch normal, closed along its two feet and (open bands) its two ends. surface: braid | rope | plain | pave."""
    g = {**GAUGE, **(g or {})}
    closed = periodic and curve.closed
    span = u1 - u0
    nu = max(3, int(math.ceil(span / step)) + (0 if closed else 1))
    us = np.linspace(u0, u1, nu, endpoint=not closed)
    nv = max(8, int(math.ceil(arch.S / step)) + 1)
    ss = np.linspace(0.0, arch.S, nv)
    A, An = arch.at(ss)
    U, S = np.meshgrid(us, ss, indexing="ij")
    # pattern coordinate: the length of each arch layer, so strands keep their gauge at every height
    h = A[None, :, 1] - curve.zn
    Ul = U + h * curve.turning(U)
    if closed:  # stretch each layer to a whole number of pattern repeats round the loop (seamless)
        Ll = curve.L + h * curve.turning(np.array([curve.L]))[0]
        Ul = (U - u0) * (Ll / span)
    hc, tau = surface_field(Ul, S, surface, g)
    foot = _smooth(np.minimum(S, arch.S - S) / FOOT_RAMP)
    hc = hc * foot
    if surface in ("braid", "rope"):  # the strands die into plain metal at the feet, as the lobes do
        tau = g["web"] / 2 + (tau - g["web"] / 2) * foot
    mid_y = A[None, :, 0] + hc * An[None, :, 0]
    mid_z = A[None, :, 1] + hc * An[None, :, 1]

    # the underside: the strands' own relief (mirror) or a smooth inner face at the sheet's mean half thickness
    smooth_in = g.get("inner", "mirror") == "smooth" and surface in ("braid", "rope")
    tau_in = np.full_like(tau, g["web"] / 2) if smooth_in else tau

    # offset along the mid-surface's own normal, not the arch's: where a lobe climbs steeply off the arch an offset
    # along the arch normal thins the sheet to cos(slope) of its gauge (0.06 webs at the creases)
    M = np.stack([U, mid_y, mid_z], -1)
    Mu = np.gradient(M, axis=0) / max(span / max(nu - 1, 1), 1e-9)
    Ms = np.gradient(M, axis=1) / (arch.S / (nv - 1))
    Nm = np.cross(Mu, Ms)
    Nm /= np.linalg.norm(Nm, axis=-1, keepdims=True)
    if not closed:  # square to the band at its two ends, so the end faces stay planar under the end caps
        Na = np.zeros_like(Nm)
        Na[..., 1], Na[..., 2] = An[None, :, 0], An[None, :, 1]
        wend = _smooth(np.minimum(U - u0, u1 - U) / 0.4)[..., None]
        Nm = wend * Nm + (1 - wend) * Na
        Nm /= np.linalg.norm(Nm, axis=-1, keepdims=True)

    def layer(sign):
        t = tau if sign > 0 else tau_in
        X = M + sign * t[..., None] * Nm
        return curve.map(X.reshape(-1, 3))

    Vo, Vi = layer(+1.0), layer(-1.0)
    n = nu * nv
    V = np.r_[Vo, Vi]
    F = [_grid_faces(nu, nv, closed, False), _grid_faces(nu, nv, closed, False, flip=True) + n]
    # the two feet (j = 0 and j = nv-1): outer row to inner row
    iu = np.arange(nu if closed else nu - 1)
    for j, fl in ((0, True), (nv - 1, False)):
        a, b = iu * nv + j, ((iu + 1) % nu) * nv + j
        f = np.r_[np.c_[a, b, b + n], np.c_[a, b + n, a + n]]
        F.append(f[:, ::-1] if fl else f)
    if not closed:  # the ends: the outer row and the inner row joined across
        for i, fl in ((0, True), (nu - 1, False)):
            jj = np.arange(nv - 1)
            a, b = i * nv + jj, i * nv + jj + 1
            f = np.r_[np.c_[a, b + n, b], np.c_[a, a + n, b + n]]
            F.append(f[:, ::-1] if fl else f)
    return _orient(V, np.concatenate(F))


# --- The U-channel under the crown --------------------------------------------------------------------------------

def _rect(y0, y1, z0, z1):
    return [(y0, z0), (y1, z0), (y1, z1), (y0, z1)]


def channel(curve: Curve, arch: Arch, u0: float, u1: float, g: dict | None = None, step: float = 0.3,
            ties: bool = True, surface: str = "braid") -> list:
    """The hollow band's inside (EE): two side plates, edge rails at the skin's feet, the wrist rails and a
    zigzag lattice tying them; every member overlaps its neighbours so the band is one body."""
    g = {**GAUGE, **(g or {})}
    out = []
    t, py, ph = g["plate"], g["plate_y"], g["plate_h"]
    w2 = arch.w / 2
    er, r = g["edge_rail"], g["rail"]
    # the plates rise into the crown's sheet (0.1 into it at their y)
    pl, pp = g["plate_len"], g["gate_pitch"]
    for sgn in (-1, 1):
        y0, y1 = sorted((sgn * (py - t / 2), sgn * (py + t / 2)))
        for x in np.arange(u0 + pp / 2, u1 - pl, pp):
            # its top follows the sheet over it (the sheet rises and falls with the plait), 0.15 into it
            tops = {}

            def sec(u, y0=y0, y1=y1):
                # each top corner under the sheet at its own y (the arch slopes across the plate): 0.15 into it
                if u not in tops:
                    tops[u] = [skin_underside(curve, arch, u - 0.1, y, surface, g, 0.2, 0.05) + 0.15 for y in (y0, y1)]
                return [(y0, 0.0), (y1, 0.0), (y1, tops[u][1]), (y0, tops[u][0])]
            out.append(sweep(curve, sec, x, x + pl, pl / 6, closed=False))
            # and a tie from its foot to the nearest wrist rail
            yr = sgn * max(g["rail_y"])
            out.append(strip_box(curve, x + 0.1, x + pl - 0.1, *sorted((yr, sgn * (py - 0.05))), 0.0, g["tie"]))
        y0, y1 = sorted((sgn * (w2 - er + 0.05), sgn * (w2 + 0.05)))
        out.append(sweep(curve, _rect(y0, y1, arch.z_foot - er + 0.25, arch.z_foot + 0.25), u0, u1, step))
    ys = sorted({s * y for y in g["rail_y"] for s in (-1, 1)})
    for y in ys:
        out.append(sweep(curve, _rect(y - r / 2, y + r / 2, 0.0, r), u0, u1, step))
    if ties:
        # zigzag: plate → rail → rail → … → plate, one leg per tie pitch, alternating direction
        stations = [-py] + ys + [py]
        tp, tw = g["tie_pitch"], g["tie"]
        n = int((u1 - u0) // tp)
        for i in range(n + 1):
            x = u0 + i * tp
            for k in range(len(stations) - 1):
                ya, yb = stations[k], stations[k + 1]
                xa, xb = (x, x + tp / 2) if (i + k) % 2 == 0 else (x + tp / 2, x)
                if max(xa, xb) > u1 - 0.05 or min(xa, xb) < u0 + 0.05:
                    continue
                ya, yb = ya - math.copysign(0.05, yb - ya), yb + math.copysign(0.05, yb - ya)
                c = [[xa + dx, ya, z] for dx in (-tw / 2, tw / 2) for z in (0.0, tw)]
                c += [[xb + dx, yb, z] for dx in (-tw / 2, tw / 2) for z in (0.0, tw)]
                out.append(prism(curve, c))
    return out


def envelope_section(arch: Arch, grow: float = 0.0, n: int = 96) -> np.ndarray:
    """The band's filled cross-section (the arch closed by the wrist face), grown by `grow` along the arch normal;
    a negative grow is an exact inset (a cavity keeps a wall of -grow everywhere, its floor included)."""
    ss = np.linspace(0, arch.S, n)
    P, N = arch.at(ss)
    if grow < 0:
        poly = np.r_[P, [[P[-1, 0], 0.0], [P[0, 0], 0.0]]][::-1]
        cs = m3d.CrossSection([poly]).offset(grow, m3d.JoinType.Round, 2.0, 24)
        pts = max(cs.to_polygons(), key=lambda q: Polygon_area(q))
        return np.asarray(pts, float)
    P = P + grow * N
    P[0, 1] = P[-1, 1] = min(P[0, 1], 0.0)
    pts = np.r_[P, [[P[-1, 0], -grow], [P[0, 0], -grow]]][::-1]
    return np.r_[[p for p in pts]]


def Polygon_area(q) -> float:
    q = np.asarray(q, float)
    return abs(0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))


def end_cap(curve: Curve, arch: Arch, u: float, inward: int, g: dict | None = None, surface: str = "plain",
            n: int = 96) -> m3d.Manifold:
    """A 0.52 plate closing the hollow band at u (inward = +1: the band runs to +u from here). Its outline follows
    the crown sheet's mid-surface there (the plait's lobes rise up to 1.1 off the arch), so it seals the band and
    never stands proud of the sheet."""
    g = {**GAUGE, **(g or {})}
    t = g["end_cap"]
    a, b = (u, u + t) if inward > 0 else (u - t, u)
    ss = np.linspace(0, arch.S, n)
    P, N = arch.at(ss)

    def section(uu):
        h = P[:, 1] - curve.zn
        hc, _ = surface_field(np.full(n, uu) + h * curve.turning(np.full(n, uu)), ss, surface, g)
        hc = hc * _smooth(np.minimum(ss, arch.S - ss) / FOOT_RAMP)
        Q = P + (hc - 0.03)[:, None] * N
        Q[0, 1] = Q[-1, 1] = min(Q[0, 1], 0.0)
        return np.r_[Q, [[Q[-1, 0], 0.0], [Q[0, 0], 0.0]]][::-1]
    return sweep(curve, section, a, b, step=t / 4, closed=False)


# --- Pavé on the crown ------------------------------------------------------------------------------------------

def _local(n):
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(n, a)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(n, e1), n


def _placed(m: m3d.Manifold, c, n) -> m3d.Manifold:
    e1, e2, e3 = _local(n)
    M = np.c_[e1, e2, e3, np.asarray(c, float)]
    return m.transform(M.tolist())


def pave_crown(curve: Curve, arch: Arch, u0: float, u1: float, g: dict | None = None, rows: int | None = None):
    """Round melee in a hexagonal pavé over the crown (20.stl: 1.1–1.3 stones, seat hole 65–70 % of the stone,
    drilled through; CONVENTIONS §3 beads Ø 0.43–0.65). Returns (cutters, beads, StonePlacements)."""
    from cad.types import StonePlacement
    g = {**GAUGE, **(g or {})}
    d = g["pave_stone"]
    pitch = d + 0.22
    row = pitch * math.sqrt(3) / 2
    tau = g["pave_plate"] / 2
    usable = arch.S - 2 * 1.4                      # the feet stay plain (the edge rails)
    rows = rows or max(1, int(usable // row) + 1)
    s_rows = arch.S / 2 + (np.arange(rows) - (rows - 1) / 2) * row
    cut_proto = _union([
        m3d.Manifold.cylinder(1.2, d / 2 * 1.03, d / 2 * 1.03, 32).translate([0, 0, -0.05]),
        m3d.Manifold.cylinder(0.44 * d, 0.06, d / 2 * 1.03, 32).translate([0, 0, -0.44 * d]),
        m3d.Manifold.cylinder(3.0, 0.33 * d, 0.33 * d, 20).translate([0, 0, -3.0]),
    ])
    bead_r = 0.27

    def surf(u, s_):
        P, N = arch.at(np.array([s_]))
        X0 = np.array([u, P[0, 0] + tau * N[0, 0], P[0, 1] + tau * N[0, 1]])
        a, b = curve.map(np.array([X0, X0 + 0.01 * np.array([0, N[0, 0], N[0, 1]])]))
        return a, (b - a) / np.linalg.norm(b - a)

    cuts, beads, stones, rows_uc = [], [], [], []
    for k, s_ in enumerate(s_rows):
        off = 0.0 if k % 2 == 0 else pitch / 2
        us = list(np.arange(u0 + 1.2 + off, u1 - 1.2, pitch))
        rows_uc.append(us)
        for u in us:
            c, n = surf(u, s_)
            girdle = c - 0.18 * n
            cuts.append(_placed(cut_proto, girdle, n))
            stones.append(StonePlacement("round", (d,), tuple(girdle), tuple(n), "pave", material="diamond"))
    # a shared bead in every triangle of three neighbours, and on the outer rows against the plain feet
    pts = []
    for k in range(len(s_rows) - 1):
        for A, B, sa, sb in ((rows_uc[k], rows_uc[k + 1], s_rows[k], s_rows[k + 1]),
                             (rows_uc[k + 1], rows_uc[k], s_rows[k + 1], s_rows[k])):
            for i in range(len(A) - 1):
                um = (A[i] + A[i + 1]) / 2
                if any(abs(um - x) < 1e-6 for x in B):
                    pts.append((um, sa + (sb - sa) / 3))
    for us, s_, sg in ((rows_uc[0], s_rows[0], -1), (rows_uc[-1], s_rows[-1], 1)):
        for i in range(len(us) - 1):
            pts.append(((us[i] + us[i + 1]) / 2, s_ + sg * row / 3))
    for u, s_ in pts:
        c, n = surf(u, s_)
        beads.append(m3d.Manifold.sphere(bead_r, 16).translate(list(c + 0.10 * n)))
    return cuts, beads, stones


def apply_surface(body: m3d.Manifold, curve: Curve, spec: "BandSpec", u0: float, u1: float):
    """The surface's own cuts and retainers on a built band (pavé: seats, light holes, beads). → (body, stones)."""
    if spec.surface != "pave":
        return body, []
    cuts, beads, stones = pave_crown(curve, spec.arch(), u0, u1, spec.gauges)
    body = solid([body - _union(cuts), _union(beads)])
    return body, stones


# --- The body: crown + channel ------------------------------------------------------------------------------------

@dataclass
class BandSpec:
    w: float = GAUGE["band_w"]
    depth: float = GAUGE["depth"]
    surface: str = "braid"         # braid | rope | plain | pave
    hollow: bool = True            # the U-channel (False: a solid band of the crown's section)
    gauges: dict = field(default_factory=dict)

    def arch(self) -> Arch:
        g = {**GAUGE, **self.gauges}
        sk = {"pave": g["pave_plate"], "plain": g["plain"]}.get(self.surface, g["strand"])
        rise = g["pillow"] if self.surface in ("braid", "rope") else 0.0
        return Arch(self.w - sk - 2 * rise, g["edge_rail"] * 0.85, self.depth - sk / 2 - rise)


def band_body(curve: Curve, spec: BandSpec, u0: float, u1: float, step: float = 0.06, caps: bool = True) -> list:
    """The band from u0 to u1 as a list of solids (crown sheet, channel members, end caps)."""
    arch = spec.arch()
    periodic = curve.closed and (u1 - u0) >= curve.L - 1e-9
    parts = [crown_sheet(curve, arch, u0, u1, spec.surface, spec.gauges, step=step, periodic=periodic)]
    e = 0.0 if periodic else 0.03  # inside the end caps: no member's end face on the sheet's end face
    if spec.hollow:
        parts += channel(curve, arch, u0 + e, u1 - e, spec.gauges, surface=spec.surface)
    else:
        parts.append(sweep(curve, envelope_section(arch, -0.02), u0 + e, u1 - e, 0.3, closed=None if periodic else False))
    if caps and not periodic:
        parts += [end_cap(curve, arch, u0 + 0.01, +1, spec.gauges, spec.surface),
                  end_cap(curve, arch, u1 - 0.01, -1, spec.gauges, spec.surface)]
    return parts


# --- Hinge, clasp, runner ------------------------------------------------------------------------------------------

def _cyl_y(c, r, y0, y1, n=96) -> m3d.Manifold:
    """A cylinder along Y from y0 to y1 centred at c (x, z)."""
    return (m3d.Manifold.cylinder(y1 - y0, r, r, n).rotate([-90.0, 0.0, 0.0])
            .translate([float(c[0]), float(y0), float(c[1])]))


def knuckles(axis_xz, length: float, n: int = 3, g: dict | None = None, axial_gap: float = 0.3):
    """Alternating hinge knuckles on a pin axis along Y at axis_xz (FCW-073: an odd count ≥ 3), split between leaf
    A (0, 2, …: the outer ones) and leaf B; the pin hole fits a 0.8–1.0 pin with ≥ 0.1 radial play (K5)."""
    g = {**GAUGE, **(g or {})}
    hole = g["pin"] + 2 * g["pin_clear"]
    od = hole + 2 * g["knuckle_wall"]
    seg = (length - (n - 1) * axial_gap) / n
    leaves, ranges = ([], []), ([], [])
    y = -length / 2
    for i in range(n):
        k = _cyl_y(axis_xz, od / 2, y, y + seg)  # solid: the pin hole is drilled once, through the assembled half
        leaves[i % 2].append(k)
        ranges[i % 2].append((y, y + seg))
        y += seg + axial_gap
    dims = {"n": n, "od": round(od, 3), "hole": round(hole, 3), "pin": g["pin"], "knuckle_len": round(seg, 3),
            "axial_gap": axial_gap, "wall": g["knuckle_wall"], "length": length}
    return _union(leaves[0]), _union(leaves[1]), ranges, dims


def _clear_cutter(axis_xz, ranges, od, clear):
    return _union([_cyl_y(axis_xz, od / 2 + clear, a - clear, b + clear) for a, b in ranges])


def _revolve_about_y(section_rz, H, deg0: float, deg: float, n: int = 180) -> m3d.Manifold:
    """A section (pts (radial, y)) revolved about the Y axis through H (x, z) from angle deg0 (0 = +X, toward
    +Z positive) through deg (may be negative)."""
    sec = np.asarray(section_rz, float)
    cs = m3d.CrossSection([sec])
    seg = max(8, int(abs(deg) / 360 * n * 4))
    m = m3d.Manifold.revolve(cs, seg, abs(deg))   # about +Z from +X counter-clockwise; 2-D y → Z
    if deg < 0:
        m = m.mirror([0.0, 1.0, 0.0])            # sweep clockwise instead
    # Z (the 2-D y) → Y, the revolution plane XY → XZ; X stays, Y → -Z
    m = m.rotate([90.0, 0.0, 0.0])
    # rotate about Y so angle 0 lands on deg0 (positive toward +Z)
    return m.rotate([0.0, -deg0, 0.0]).translate([float(H[0]), 0.0, float(H[1])])


def _rot_about(m: m3d.Manifold, H, deg: float) -> m3d.Manifold:
    """Rotate about the Y axis through H (x, z) by deg, positive lifting +X toward +Z."""
    return m.translate([-H[0], 0.0, -H[1]]).rotate([0.0, -deg, 0.0]).translate([H[0], 0.0, H[1]])


def runner(curve: Curve, u0: float, u1: float, g: dict | None = None, gate_y: float = 0.0) -> m3d.Manifold:
    """C12: the designer's built-in runner for an open C-shape: a Ø2.0 rod under the wrist face, joined to the band
    by gates every 7.5 mm that taper 1.2 → 0.65 where they meet it (they snap off clean). Sacrificial."""
    g = {**GAUGE, **(g or {})}
    r, zr = g["runner"] / 2, -g["runner_in"]
    circ = [(r * math.cos(t), zr + r * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 72, endpoint=False)]
    rod = sweep(curve, circ, u0, u1, 0.4, closed=False)
    ends = [m3d.Manifold.sphere(r * 1.04, 72).translate(list(curve.map(np.array([[u, 0.0, zr]]))[0])) for u in (u0, u1)]
    gates = []
    ga, gb = g["gate"]
    for u in np.arange(u0 + g["gate_pitch"] / 2, u1, g["gate_pitch"]):
        ring = lambda rr, z: [[u + rr * math.cos(t), gate_y + rr * math.sin(t), z]  # noqa: E731
                              for t in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
        gates.append(prism(curve, ring(ga / 2, zr) + ring(gb / 2, 0.2)))
    return _union([rod] + ends + gates)


# --- Pieces --------------------------------------------------------------------------------------------------------

@dataclass
class Bracelet:
    kind: str
    parts: list                       # (name, Manifold): the cast parts, each one body
    dims: dict
    sacrificial: list = field(default_factory=list)  # (name, Manifold): runners (the casting tree, not metal sold)
    stones: list = field(default_factory=list)
    bought: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    mech: dict = field(default_factory=dict)          # the hinge / clasp geometry, for checks()

    def part(self, name: str) -> m3d.Manifold:
        return dict(self.parts)[name]

    def cast(self, name: str) -> m3d.Manifold:
        """A part as it goes into the flask: with its runner when it has one."""
        extra = [m for n, m in self.sacrificial if n.startswith(name)]
        return finish(solid([self.part(name)] + extra)) if extra else self.part(name)

    def volume(self, gross: bool = False) -> float:
        return float(sum((self.cast(n) if gross else m).volume() for n, m in self.parts))

    def checks(self, angles=(5.0, 15.0, 25.0)) -> dict:
        """K5: the working clearances. Closed: the halves' smallest gap; the pin's radial play for a 0.8 and a 1.0
        pin; opening: the top half (with its knuckles and blade) turned about the pin axis, gap to the bottom."""
        out = {}
        if "H" not in self.mech:
            return out
        top, bot = self.part("bangle_top"), self.part("bangle_bottom")
        H, hole = self.mech["H"], self.mech["hinge"]["hole"]
        # the halves only meet at their ends: measure there (min_gap on the whole halves is needlessly heavy)
        ends = lambda m, x: m ^ _box([x - 12, -20, -12], [x + 12, 20, 12])  # noqa: E731
        xs = (H[0], self.mech["C"][0])
        out["closed_gap"] = round(min(ends(top, x).min_gap(ends(bot, x), 1.0) for x in xs), 3)
        out["pin_play_1.0"] = round((hole - 1.0) / 2, 3)
        out["pin_play_0.8"] = round((hole - 0.8) / 2, 3)
        out["open"] = {}
        for a in tuple(angles) + (self.dims.get("open_deg", GAUGE["open_deg"]),):
            r = _rot_about(ends(top, H[0]) , H, a)
            out["open"][a] = round(r.min_gap(ends(bot, H[0]), 1.0), 3)
        out["pass"] = (out["closed_gap"] >= CLEAR - 1e-3 and out["pin_play_1.0"] >= CLEAR - 1e-3
                       and min(out["open"].values()) >= CLEAR - 1e-3)
        return out


def wrist_oval(size: str | None = None, wrist_mm: float | None = None) -> tuple:
    import bracelet as BR
    return BR.oval_for_wrist(wrist_mm, size)


def bangle(size: str | None = "M", inner: tuple | None = None, kind: str = "hinged", surface: str = "braid",
           w: float = GAUGE["band_w"], depth: float = GAUGE["depth"], clasp: str = "box", runner_on: bool = True,
           hollow: bool = True, gauges: dict | None = None, step: float = 0.06, knuckle_n: int = 3) -> Bracelet:
    """An oval bangle (inner oval exact, XZ plane, width along Y). kind: 'rigid' (one closed band) or 'hinged' (two
    halves split at the major axis, knuckles at −X, the arc box clasp at +X)."""
    g = {**GAUGE, **(gauges or {})}
    inner = tuple(inner or wrist_oval(size))
    zn = depth / 2
    curve = oval_curve(inner, zn)
    spec = BandSpec(w, depth, surface, hollow, gauges or {})
    arch = spec.arch()
    L = curve.L
    dims = {"inner": inner, "inner_perimeter": round(ellipse_perimeter(inner[0] / 2, inner[1] / 2), 2),
            "band_w": w, "depth": depth, "surface": surface, "kind": kind, "neutral_length": round(L, 2),
            "size": size}
    if kind == "rigid":
        body, stones = apply_surface(solid(band_body(curve, spec, 0.0, L, step)), curve, spec, 0.0, L)
        return Bracelet("bangle_rigid", [("bangle", finish(body))], dims, stones=stones)
    if kind == "cuff":
        import bracelet as BR
        gap = BR.CUFF_GAP
        ub = 0.75 * L                                   # the wrist-side bottom (−Z): the cuff's opening
        du = gap / 2 * (L / (ellipse_perimeter(inner[0] / 2, inner[1] / 2) + 1e-9))
        u0, u1 = ub + du, ub - du + L
        body, stones = apply_surface(solid(band_body(curve, spec, u0, u1, step)), curve, spec, u0, u1)
        dims["gap"] = gap
        return Bracelet("cuff", [("cuff", finish(body))], dims, stones=stones)
    if kind != "hinged":
        raise ValueError(f"kind {kind!r}")
    gp = g["split_gap"] / 2
    a = inner[0] / 2
    H = (-(a + zn), 0.0)          # the pin axis: the neutral layer at the −X split
    C = (a + zn, 0.0)             # the clasp end
    rho = C[0] - H[0]
    # the halves, each to its split (u = 0 / L/2 / L are the +X, -X, +X splits)
    top = band_body(curve, spec, gp, L / 2 - gp, step)
    bot = band_body(curve, spec, L / 2 + gp, L - gp, step)
    top, st_top = apply_surface(solid(top), curve, spec, gp, L / 2 - gp)
    bot, st_bot = apply_surface(solid(bot), curve, spec, L / 2 + gp, L - gp)
    # hinge: knuckles inside the band's width, leaf A (outer) on the top half, B (centre) on the bottom
    hl = w - 2 * 0.3
    ka, kb, (ra, rb), hd = knuckles(H, hl, knuckle_n, g)
    od = hd["od"]
    # the opening relief: outboard of the axis the top half swings down as it opens; cut its end back along a
    # plane tilted by the opening angle (+3°), then close the cut with a 0.52 plate
    al = math.radians(g["open_deg"] + 3.0)
    big = 40.0

    def wedge(off):
        # half-space under the plane through (H.x, gp + off) rising outboard (−X) at al, limited to x < H.x
        hs = _box([-big, -big, -big], [big, big, 0.0]).rotate([0.0, math.degrees(al), 0.0])
        hs = hs.translate([H[0], 0.0, gp + off])
        return hs ^ _box([H[0] - big, -big, -big], [H[0], big, big])

    env = sweep(curve, envelope_section(arch, 0.01), L / 2 - 8.0, L / 2 + 8.0, 0.2, closed=False)
    top = top - wedge(0.0)
    plate = (wedge(g["end_cap"]) - wedge(0.0)) ^ env ^ _box([-big * 2, -big, gp], [H[0], big, big])
    top = solid([top, plate])
    # each leaf's knuckles carried by a solid block filling the band's end over their width (the hollow band
    # alone would hold them on its 0.52 end cap), then the other leaf's clearance, then the pin hole drilled
    # through everything (a block or a cap must never close it)
    blk = 2.4
    ya = [(a_ + 0.02, b_ - 0.02) for a_, b_ in ra]   # never flush with a knuckle's end face
    yb = [(a_ + 0.02, b_ - 0.02) for a_, b_ in rb]
    block_a = _union([env ^ _box([-big * 2, y0, gp], [big, y1, gp + blk]) for y0, y1 in ya]) - wedge(0.0)
    block_b = _union([env ^ _box([-big * 2, y0, -gp - blk], [big, y1, -gp]) for y0, y1 in yb])
    hole = _cyl_y(H, hd["hole"] / 2, -w, w, 48)
    top = solid([top, block_a]) - _clear_cutter(H, rb, od, 0.3)
    bot = solid([bot, block_b]) - _clear_cutter(H, ra, od, 0.3)
    top = solid([top, ka]) - hole
    bot = solid([bot, kb]) - hole
    top, bot = solid([top]), solid([bot])
    mech = {"H": H, "C": C, "hinge": hd, "rho": rho}
    notes = [f"hinge: {knuckle_n} knuckles Ø{od:.2f}, hole Ø{hd['hole']:.2f} for a 0.8–1.0 pin (bought, riveted "
             f"1.25 per side, FCW-077); opens {g['open_deg']:.0f}°"]
    bought = [{"item": "hinge pin wire", "spec": f"Ø{g['pin']:.2f} × {hl + 2.5:.1f} mm, hard", "qty": 1}]
    if clasp == "box":
        top, bot, cd = box_clasp_arc(curve, arch, top, bot, H, C, gp, g)
        mech["clasp"] = cd
        notes.append(f"arc box clasp: blade {cd['blade']} in a slot {cd['slot']}, swept about the pin axis "
                     f"(r {rho:.1f}) so it slides in on the closing arc; spring split {cd['split']}")
    parts = [("bangle_top", finish(top)), ("bangle_bottom", finish(bot))]
    sac = []
    if runner_on:
        sac = [("bangle_top_runner", runner(curve, gp + 6.0, L / 2 - gp - 6.0, g)),
               ("bangle_bottom_runner", runner(curve, L / 2 + gp + 6.0, L - gp - 6.0, g))]
        notes.append("C12 runner Ø2.0 with tapered gates on each half (sacrificial: cut off after casting)")
    dims.update({"hinge": hd, "split_gap": g["split_gap"], "open_deg": g["open_deg"]})
    for st in st_top:
        st.part = "bangle_top"
    for st in st_bot:
        st.part = "bangle_bottom"
    return Bracelet("bangle_hinged", parts, dims, sac, st_top + st_bot, bought, notes, mech)


def box_clasp_arc(curve, arch, top, bot, H, C, gp, g):
    """The box on the bottom half's +X end, the tongue on the top half's: both revolved about the pin axis, so the
    blade travels its own arc as the bangle closes. Slot 4.4 × 1.6 in a 0.5-walled box 6.0 long; blade 4.1 × 1.3
    (0.15 play every side) split 0.3 along 70 % of its length (the spring)."""
    rho = C[0] - H[0]
    Lb, wall, cl = 6.0, 0.5, 0.15
    sw, st = 4.4, 1.6                       # slot width (Y), radial height
    rc = rho                                # the slot's centre on the neutral layer
    bw, bt = sw - 2 * cl, st - 2 * cl
    sec = lambda r0, r1, y0, y1: [(r0, y0), (r1, y0), (r1, y1), (r0, y1)]  # noqa: E731
    dphi = math.degrees(Lb / rho)
    g0 = math.degrees(gp / rho)
    # the box: outer tube from the split down into the bottom half, closed at its far end; the slot opens at the split
    outer = _revolve_about_y(sec(rc - st / 2 - wall, rc + st / 2 + wall, -sw / 2 - wall, sw / 2 + wall), H,
                             -g0 - math.degrees(0.025 / rho), -dphi)  # inside the end cap, never flush
    slot = _revolve_about_y(sec(rc - st / 2, rc + st / 2, -sw / 2, sw / 2), H, 0.5, -(dphi - math.degrees(wall / rho)) - 0.5)
    bot = solid([solid([bot, outer]) - slot])  # one cut through both: no coincident slot faces
    # the tongue: from inside the top half's end cap down into the slot, short of its floor by the play
    t_end = dphi - math.degrees((wall + cl) / rho)
    blade = _revolve_about_y(sec(rc - bt / 2, rc + bt / 2, -bw / 2, bw / 2), H, g0 + math.degrees(0.5 / rho),
                             -(g0 + math.degrees(0.5 / rho) + t_end))
    split_len = 0.7 * Lb
    split = _revolve_about_y(sec(rc - 0.15, rc + 0.15, -bw / 2 - 1, bw / 2 + 1), H, -(t_end - math.degrees(split_len / rho)),
                             -math.degrees(split_len / rho) - 0.5)
    top = solid([top, blade - split])
    return top, bot, {"box": (Lb, round(sw + 2 * wall, 2), round(st + 2 * wall, 2)), "slot": (sw, st),
                      "blade": (round(bw, 2), round(bt, 2)), "play": cl, "split": 0.3, "wall": wall}


# --- Flat strips (91) -------------------------------------------------------------------------------------------

# 91.stl (A2 notes; analysis/track_k sections): a flat curb strip. Hollow twisted links at a 6.0 pitch, each spanning
# ±4.45 across, its two sides slid apart into the curb's S (two leaning almonds) and passing through its neighbours, the link wire a flat oval tube 3.1 × 1.6 with
# a 0.25 wall (vents at each link), two Ø2.0 rails at y = ±7.76 tied by rungs every 6.0 that taper Ø1.42 → 1.60 from
# the links to the rails (a ladder that feeds the hollow links: the designer's runner cage, its gates), a box clasp
# at one end, its tongue at the other. 197.6 × 17.5 × 4.7, 3,560 mm³.
CURB = {
    "pitch": 6.0,
    "tube": (3.1, 1.6),        # in-plane width × thickness of the link wire
    "wall": 0.27,              # 0.25 (the designer) → the engine floor for a hollow wall (castability plate warn 0.25)
    "vent": 0.5,               # a drain / vent per link end (resin and investment; ≥ 0.5)
    "link": (5.2, 2.9),        # a link loop's centreline semi-axes (along the strip, across): outer ±4.45 across
    "link_angle": 0.0,         # the long axis turned off the strip axis
    "shear": 1.8,              # the link's two sides slid apart along the strip: the curb's S, two leaning almonds
    "per_pitch": 1,
    "tilt": 0.55,              # z rise of a link's far end (they climb over their neighbour: a curb's twist)
    "rail_d": 2.0,
    "rail_y": 7.76,
    "rung_d": (1.42, 1.60),    # a gate: Ø1.42 at y = 5.5 → 1.60 at 6.5 (91, the same section tool as the engine)
}


def loop_curve(P, B) -> Curve:
    return Curve(P, True, 0.0, B=B)


def tube_ring(P, B, size, wall: float | None = None, n_sec: int = 20, step: float = 0.15, inner: bool = False):
    """A closed loop of oval tube (size: width in the loop's plane × thickness along B), hollow when wall
    (inner=True: (outer, cavity) for a caller that hollows a union of rings at once)."""
    cv = loop_curve(P, B)

    def oval(wi, th):
        t = np.linspace(0, 2 * np.pi, n_sec, endpoint=False)
        return np.c_[th / 2 * np.cos(t), wi / 2 * np.sin(t)]  # (y along B: thickness, z along N: width)

    outer = sweep(cv, oval(*size), 0.0, cv.L, step)
    if not wall:
        return outer
    if inner:
        return outer, sweep(cv, oval(size[0] - 2 * wall, size[1] - 2 * wall), 0.0, cv.L, step)
    return outer - sweep(cv, oval(size[0] - 2 * wall, size[1] - 2 * wall), 0.0, cv.L, step)


def curb_link(c, sign: float, g: dict) -> tuple:
    """One link of a row at x = c[0], y = c[1]: a tilted oval loop leaning by the curb angle (mirrored per row)."""
    A, Bm = g["link"]
    t = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    ang = math.radians(g["link_angle"]) * sign
    lx, ly = A * np.cos(t) + g.get("shear", 0.0) * np.sin(t) * sign, Bm * np.sin(t)
    z = g["tilt"] * np.cos(t)                                # one end up, the other down
    x = c[0] + lx * math.cos(ang) - ly * math.sin(ang)
    y = c[1] + lx * math.sin(ang) + ly * math.cos(ang)
    P = np.c_[x, y, z]
    # the loop's plane normal (tilted by the climb)
    nz = np.array([-g["tilt"] / A * math.cos(ang), -g["tilt"] / A * math.sin(ang), 1.0])
    nz /= np.linalg.norm(nz)
    return P, nz


def curb_strip(length: float, g: dict | None = None, rails: bool = True, hollow: bool = True) -> tuple:
    """The curb body from x = 0 to `length` (links fused into one rigid strip; 91's links merely touch, 150
    non-manifold edges), with its rail ladder. Returns (body, rails or None, dims)."""
    g = {**CURB, **(g or {})}
    p = g["pitch"]
    n = int(math.floor((length - 2 * g["link"][0] * 0.6) / p)) + 1
    x0 = (length - (n - 1) * p) / 2
    links, cavs, vents = [], [], []
    # one link per pitch (per_pitch 2: two, leaning opposite ways)
    per = g.get("per_pitch", 1)
    for i in range(per * (n - 1) + 1):
        for row in ((1,) if i % 2 == 0 else (-1,)):
            c = (x0 + i * p / per, 0.0)
            if c[0] > length - g["link"][0] * 0.6:
                continue
            P, B = curb_link(c, row, g)
            if hollow:  # each link hollow on its own (its walls cross its neighbours' cavities, as 91's do)
                links.append(tube_ring(P, B, g["tube"], g["wall"]))
            else:
                links.append(tube_ring(P, B, g["tube"]))
            if hollow:  # a vent through the underside at both ends
                for k in (0, len(P) // 2):
                    v = m3d.Manifold.cylinder(1.6, g["vent"] / 2, g["vent"] / 2, 16).translate(
                        [float(P[k, 0]), float(P[k, 1]), float(P[k, 2]) - 1.6])
                    vents.append(v)
    body = _union(links)
    if vents:
        body = body - _union(vents)
    # the pockets a neighbour's wall closes off: drained by their own vents (filled, they cast as hot spots)
    body = fill_sealed(vent_sealed(solid([body])))
    rl = None
    if rails:
        r = g["rail_d"] / 2
        rs = []
        for s in (-1, 1):
            rod = m3d.Manifold.cylinder(length, r, r, 32).refine_to_length(0.5).rotate([0.0, 90.0, 0.0]).translate([0.0, s * g["rail_y"], 0.0])
            rs += [rod] + [m3d.Manifold.sphere(r * 0.98, 32).translate([x, s * g["rail_y"], 0.0]) for x in (0.0, length)]
            for i in range(n):
                x = x0 + i * p + p / 4
                if x > length - 1:
                    continue
                y0 = 3.6                                     # inside the link's outer side
                d0, d1 = g["rung_d"]
                h = g["rail_y"] - y0
                k = (d1 - d0) / 1.0                          # the measured taper per mm
                r0, r1 = (d0 - k * (5.5 - y0)) / 2, (d0 + k * (g["rail_y"] - 5.5)) / 2
                rung = (m3d.Manifold.cylinder(h, r0, r1, 20)
                        .rotate([-90.0 * s, 0.0, 0.0]).translate([x, s * y0, 0.0]))
                rs.append(rung)
        rl = _union(rs)
    dims = {"links": len(links), "pitch": p, "tube": g["tube"], "wall": g["wall"], "rung": g["rung_d"]}
    return body, rl, dims


# --- End fittings ------------------------------------------------------------------------------------------------

def end_loop(at, axis, inner_d: float = 1.6, wire: float = 1.0, plate: tuple = (6.0, 3.0, 0.8)) -> m3d.Manifold:
    """An end cap with a loop (the strip's or link's end → a jump ring): a plate closing the end and a round-wire
    loop standing off it, ID 1.6 (CONVENTIONS §5 jump-ring ID 1.0–2.1)."""
    pw, ph, pt = plate
    cap = _box([-pt / 2, -pw / 2, -ph / 2], [pt / 2, pw / 2, ph / 2])
    R = inner_d / 2 + wire / 2
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(wire / 2, 32).translate([R, 0.0]), 96)  # in XY, about Z
    ring = ring.rotate([90.0, 0.0, 0.0]).translate([pt / 2 + R + wire / 2 - 0.3, 0.0, 0.0])  # stands in XZ
    m = solid([cap, ring])
    ang = math.degrees(math.atan2(axis[1], axis[0]))
    return m.rotate([0.0, 0.0, ang]).translate(list(map(float, at)))


def lobster_seat(at, axis, wire: float = 1.0) -> m3d.Manifold:
    """The loop a bought lobster clasp (10.25 mm, CONVENTIONS) hangs from: a jump ring ID 2.0, wire 1.0."""
    return end_loop(at, axis, inner_d=2.0, wire=wire)


def jump_ring(inner_d: float = 1.6, wire: float = 0.8) -> m3d.Manifold:
    import findings as F
    return F.jump_ring(inner_d, wire).manifold()


def strip_box_clasp(width: float, height: float, karat: int = 18, length: float | None = None):
    """findings.box_clasp sized to the strip (91: box ≈ 17 × 17.5 × 4.7 over the rails). Returns (box, tongue,
    clasp): the box with its open end on +X (z 0 … height), the tongue with its blade pointing −X and its cover
    plate on x ∈ [0, cover]."""
    import findings as F
    c = F.box_clasp(width - F.RULES["box_width_add"], karat, length=length, height=height)
    box = c["box"].manifold()
    tongue = c["tongue"].manifold().mirror([1.0, 0.0, 0.0])
    return box, tongue, c


def flat_strip(length_mm: float | None = None, size: str | None = "M", surface: str = "braid",
               w: float | None = None, depth: float | None = None, ends: str = "box", rails: bool | None = None,
               gauges: dict | None = None, step: float = 0.06, karat: int = 18) -> Bracelet:
    """A flat strip laid out to be bent (or a link strip that flexes). Its length is the neutral layer's: the bend
    allowance (`neutral_length`) on the wrist's inner perimeter, so bent to the oval it closes on the size.
    surface: braid | rope | plain | pave (a hollow U-channel band, EE construction) or curb (91: link rows and a
    rail ladder). ends: box (box clasp + tongue) | loops (end caps with loops) | lobster (one loop + a lobster seat)."""
    import bracelet as BR
    curb = surface == "curb"
    w = w or (2 * CURB["rail_y"] + CURB["rail_d"] if curb else GAUGE["band_w"])
    depth = depth or (4.7 if curb else GAUGE["depth"])
    if length_mm is None:
        if curb:  # a flexible link strip: the wrist plus a link bracelet's ease, M 165 → 179 (bracelet_params)
            inner = {"S": 158.65, "M": 165.0, "L": 171.35}[size or "M"] + 14.0
        else:     # a band laid flat to be bent into the size's oval: exactly the bangle's neutral length
            o = wrist_oval(size or "M")
            inner = ellipse_perimeter(o[0] / 2, o[1] / 2)
        length_mm = neutral_length(inner, depth)
    dims = {"length": round(length_mm, 2), "surface": surface, "width": w, "depth": depth, "ends": ends,
            "size": size}
    notes, bought = [], []
    z0 = -depth / 2 if curb else 0.0  # the curb strip is centred on z = 0, a band stands on its wrist face
    body_len, box = length_mm, None
    if ends == "box":
        # 91's box: 16.5 long (its crop 77–94.5 holds the box and the safety eyes); a band's: findings' ratio
        box, tongue, c = strip_box_clasp((w - 2 * CURB["rail_d"] - 0.6) if curb else w, depth, karat,
                                         16.5 if curb else None)
        Lb = c["dims"]["box"][0]
        tb = tongue.bounding_box()
        reach = -tb[0]                       # the blade's length outside the cover
        cover = tb[3]
        body_len = length_mm - (Lb - 0.4) - (reach + cover - 0.4)
        dims["clasp_box"] = c["dims"]["box"]
    if curb:
        body, rl, cd = curb_strip(body_len, gauges, rails=True if rails is None else rails)
        dims.update(cd)
        parts = [body] + ([rl] if rl is not None else [])
        if rl is not None:
            notes.append("rail ladder Ø2.0 / rungs Ø1.42 → 1.60 (91's frame; it feeds the hollow links in the flask)")
    else:
        spec = BandSpec(w, depth, surface, True, gauges or {})
        parts = band_body(Flat(body_len), spec, 0.0, body_len, step)
    if box is not None:
        parts.append(box.translate([body_len - 0.4, 0.0, z0]))
        parts.append(tongue.translate([-(cover - 0.4), 0.0, z0]))
        notes.append("box clasp (findings.box_clasp): the box on the +X end, the tongue on the −X end")
    elif ends in ("loops", "lobster"):
        zc = z0 + depth / 2
        parts.append(end_loop((0.0, 0.0, zc), (-1.0, 0.0)))
        parts.append((lobster_seat if ends == "lobster" else end_loop)((body_len, 0.0, zc), (1.0, 0.0)))
        if ends == "lobster":
            bought.append({"item": "lobster clasp", "spec": "10.25 mm", "qty": 1})
            bought.append({"item": "jump ring", "spec": "ID 1.6 × 0.8", "qty": 1})
    body = fill_sealed(solid(parts))
    stones = []
    if not curb:
        body, stones = apply_surface(body, Flat(body_len), spec, 0.0, body_len)
    bb = body.bounding_box()
    dims["extent"] = tuple(round(bb[i + 3] - bb[i], 2) for i in range(3))
    return Bracelet("strip_" + surface, [("strip", finish(body))], dims, [], stones, bought, notes)


def oval_link(outer: tuple = (12.8, 17.7), w: float = 2.3, depth: float = 1.8, wall: float = 0.34,
              surface: str = "pave", block_rad: float = 1.2, wire: float = 0.6, gauges: dict | None = None,
              step: float = 0.05) -> Bracelet:
    """20.stl's centre link, lying flat (XY), long along Y (outer 12.8 × 17.7, 2.29 deep): at each end of the long
    axis a hollow channel block (walls 0.3–0.4) bent on the oval with one bead-set stone on its crown, the two blocks
    joined along the sides by Ø0.6 wire. block_rad: each block's half span (rad of the oval's parameter)."""
    g = {**GAUGE, "pave_plate": 0.6, **(gauges or {})}
    a_, b_ = outer[0] / 2 - w / 2, outer[1] / 2 - w / 2
    n = 2000
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    curve = Curve(np.c_[a_ * np.cos(t), b_ * np.sin(t), np.zeros_like(t)], True, 0.0, up=(0.0, 0.0, 1.0))
    spec = BandSpec(w, depth, surface, False, g)
    arch = spec.arch()
    u_at = lambda tt: float(np.interp(np.mod(tt, 2 * np.pi), np.r_[t, 2 * np.pi], curve.s))  # noqa: E731
    parts, stones, cuts, beads = [], [], [], []
    for tc in (np.pi / 2, 3 * np.pi / 2):
        u0, u1 = u_at(tc - block_rad), u_at(tc + block_rad)
        uc = u_at(tc)
        blk = solid(band_body(curve, spec, u0, u1, step, caps=False))  # solid fill: no caps on its faces
        cav = sweep(curve, envelope_section(arch, -wall), u0 + wall + 0.53, u1 - wall - 0.53, 0.2, closed=False)
        parts.append(blk - cav)
        if surface == "pave":  # one stone at the block's crown, four beads round it (20: bead prongs)
            c, bd, st = pave_crown(curve, arch, uc - 1.21, uc + 1.21, g, rows=1)
            cuts += c
            stones += st
            d = g["pave_stone"]
            for du, ds in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                P, N = arch.at(np.array([arch.S / 2 + ds * 0.42 * d]))
                X0 = np.array([uc + du * 0.42 * d, P[0, 0] + g["pave_plate"] / 2 * N[0, 0],
                               P[0, 1] + g["pave_plate"] / 2 * N[0, 1]])
                beads.append(m3d.Manifold.sphere(0.27, 16).translate(list(curve.map(X0[None])[0])))
    # the side wires, from inside one block to inside the other
    circ = [(wire / 2 * math.cos(q), depth * 0.5 + wire / 2 * math.sin(q)) for q in np.linspace(0, 2 * np.pi, 20, endpoint=False)]
    for ta, tb in ((np.pi / 2 + block_rad, 3 * np.pi / 2 - block_rad), (3 * np.pi / 2 + block_rad, 2 * np.pi + np.pi / 2 - block_rad)):
        ua, ub = u_at(ta) - 0.6, u_at(tb) + 0.6
        if ub < ua:
            ub += curve.L
        parts.append(sweep(curve, circ, ua, ub, 0.15, closed=False))
    body = solid(parts)
    if cuts:
        body = solid([body - _union(cuts), _union(beads)])
    body = fill_sealed(body)
    dims = {"outer": outer, "w": w, "depth": depth, "wall": wall, "wire": wire, "stones": len(stones)}
    return Bracelet("oval_link", [("link", finish(body))], dims, stones=stones)


# --- Intent and plan (ledger #65: a reading of "bracelet / bangle, braided, hinged" builds it) ---------------------

BODIES = ("bangle_hinged", "bangle_rigid", "cuff", "strip", "link")
SURFACES = ("braid", "rope", "plain", "pave", "curb")
_WORDS = {
    "braid": ("braid", "braided", "plait", "plaited", "woven", "weave", "herringbone", "fishtail"),
    "rope": ("rope", "twisted", "cable", "twisted_wire.rope"),
    "curb": ("curb", "cuban", "chain.curb", "interlocking link"),
}


def _text(spec) -> str:
    bits = [spec.piece.type, *spec.piece.subtypes, *spec.techniques, *spec.motifs, spec.notes or ""]
    bits += [f.type + " " + (getattr(f, "detail", "") or "") for f in spec.findings]
    if spec.shank is not None:
        bits += [str(getattr(spec.shank, k, "") or "") for k in ("style", "profile")]
    return " ".join(map(str, bits)).lower()


def read_spec(spec, size: str | None = None, wrist_mm: float | None = None) -> dict:
    """The bracelet's intent from its reading (DesignSpec): body, surface, closure, size, each with why."""
    t = _text(spec)
    typ = spec.piece.type
    rep = []
    if "bangle.hinged" in typ or ("bangle" in typ and "hinge" in t):
        body, why = "bangle_hinged", "piece.type " + typ
    elif "cuff" in typ:
        body, why = "cuff", "piece.type " + typ
    elif "bangle" in typ:
        body, why = ("bangle_hinged", "a hinge in the reading") if "hinge" in t else ("bangle_rigid", "piece.type " + typ)
    else:
        body, why = "strip", f"piece.type {typ}: a band laid flat (bend allowance) with end fittings"
    rep.append({"element": "body", "intent": body, "why": why})
    surface = None
    for k in ("braid", "curb", "rope"):
        if any(w in t for w in _WORDS[k]):
            surface = k
            rep.append({"element": "surface", "intent": k, "why": f"the reading says {next(w for w in _WORDS[k] if w in t)!r}"})
            break
    pave = [g for g in spec.stones if (g.arrangement or "").startswith("pave") or g.setting in ("pave", "bead")]
    if surface is None:
        surface = "pave" if pave else "plain"
        rep.append({"element": "surface", "intent": surface,
                    "why": "pavé stones in the reading" if pave else "no surface technique read: a plain dome"})
    if surface == "curb" and body != "strip":
        body = "strip"
        rep.append({"element": "body", "intent": body, "why": "a curb is links: a flat link strip, not a rigid band"})
    ft = {f.type for f in spec.findings}
    ends = "box" if ("clasp.box" in ft or body == "strip" and "clasp.lobster" not in ft) else \
        ("lobster" if "clasp.lobster" in ft else "box")
    if body == "strip":
        rep.append({"element": "ends", "intent": ends, "why": "clasp in the reading" if ft & {"clasp.box", "clasp.lobster"}
                    else "a strip closes with a box clasp (91)"})
    size = size or "M"
    return {"piece": "bracelet", "type": typ, "body": body, "surface": surface, "size": size, "wrist_mm": wrist_mm,
            "ends": ends, "clasp": "box" if body == "bangle_hinged" else None, "report": rep}


def engineered(spec) -> bool:
    """A bracelet track K builds from its reading alone (no sketch, no Tripo credit): bangles, cuffs and banded
    strips (braid / rope / curb). Tennis, line and station bracelets stay with engine/bracelet.py's links."""
    if spec is None or spec.piece.category != "bracelet":
        return False
    typ = spec.piece.type
    if typ.startswith(("bracelet.tennis", "bracelet.line", "bracelet.station", "bracelet.charm", "bracelet.bolo")):
        return False
    if "bangle" in typ or "cuff" in typ:
        return True
    return read_spec(spec)["surface"] in ("braid", "rope", "curb")


def build_intent(it: dict, step: float = 0.06) -> Bracelet:
    """The bracelet intent (read_spec, or an intent element's params) → the built piece."""
    body, surface = it["body"], it["surface"]
    step = it.get("step", step)
    inner = it.get("inner") or (wrist_oval(None, it["wrist_mm"]) if it.get("wrist_mm") else None)
    if body in ("bangle_hinged", "bangle_rigid", "cuff"):
        if surface == "curb":
            raise ValueError("a curb surface is a link strip")
        kind = {"bangle_hinged": "hinged", "bangle_rigid": "rigid", "cuff": "cuff"}[body]
        return bangle(it.get("size"), inner, kind, surface, clasp=it.get("clasp") or "box",
                      runner_on=it.get("runner", True), step=step)
    if body == "strip":
        return flat_strip(it.get("length_mm"), it.get("size"), surface, ends=it.get("ends", "box"), step=step)
    if body == "link":
        return oval_link(surface=surface if surface in ("pave", "plain") else "pave")
    raise ValueError(f"body {body!r}")


def to_assembly(b: Bracelet):
    """A built bracelet as a cad.types Assembly (one Part per cast part, its stones on it; runners in meta)."""
    from cad.types import Assembly, Part
    asm = Assembly(meta={"intent": {"piece": "bracelet", "kind": b.kind}, "dims": b.dims, "bought": b.bought,
                         "notes": b.notes, "sacrificial": [n for n, _ in b.sacrificial]})
    for name, m in b.parts:
        asm.add(Part(name, "shank", m, [s for s in b.stones if (s.part or name) == name], meta={"cast": True}))
    return asm
