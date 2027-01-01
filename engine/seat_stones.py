"""Stone seats on any metal mesh, and the gems that go in them (issue #194, founder 2026-10-21: "even the mermaid
render has many gaps": the renderer drew metal only, so every seat showed as a bare pit).

A delivered STL never models its stones (CONVENTIONS §1): each stone is represented by its seat. A render for the
customer must show the stones, so before rendering a gem goes into EVERY seat:
- from the job's `stone_placements` (export.Stone) when the engine built the seats itself;
- otherwise from `detect_seats` on the mesh (designer STLs, uploaded files).

`detect_seats` finds two kinds of seat:
1. **Cut seats** (pavé, bead-set, bezel cups, channel seats): the piece becomes height fields (a ring's outer
   radius unwrapped around its bore; other pieces one field per ±PCA axis), as `judge.pave_seat_layout` does
   (calibrated in analysis/JUDGE_COMPLEX.md §8). Every closed pit is a candidate; its rim (the top-most surface
   around it, in 3D) gives the seat plane, centre and opening. A seat is kept when the rim is a full circle
   (closed around ≥ 300°, circle-fit residual small), the opening is stone-sized and there is room under it for a
   pavilion (no metal in the axis cylinder under the girdle: a seat cup or a through-hole, never a texture dimple).
2. **Claw heads** (prong-set centre and accent stones): prong tips stand well above the local form. Tips that lie
   evenly spaced on one circle (≥ 3, the largest gap ≤ 150°) around empty space hold a stone; an ellipse through
   ≥ 5 tips gives an oval.

The constants that turn a measured rim or tip circle into a stone size and girdle height are calibrated on
engine-built seats of known stones (`seats.pave_field`, `seats.prong_head`; engine/test_seat_stones.py).

    stones, rep = seat_stones.fill(mesh, stones=job_stones, material="cubic_zirconia")
    rep["seats_found"], rep["stones_placed"], rep["empty_seats"]
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree

import judge as J
import rays
import seats as S
from export import Stone
import shells

PX_MM = 0.06  # height-field cell: a 0.8 mm melee seat is 13 cells across (judge PIT_PX_MM is 0.08)
DETREND_MM = 1.0  # judge PIT_DETREND_MM
OPEN_MM = 1.0  # beads and claw tips narrower than this are opened away before the form is taken
# (sigma, open, close) of the form per pass: a fine pass for melee next to tall neighbours (a halo round a raised
# centre head), a coarse one for cups and bezels, a wide one for centre galleries up to 12 mm
WIDE_SIGMA_MM = 4.0
SCALES = ((0.4, OPEN_MM, 3.0), (DETREND_MM, OPEN_MM, 0.0), (WIDE_SIGMA_MM, OPEN_MM, 0.0))
PIT_DEPTH_MM = 0.15  # a seat is at least this deep below its spill level
PIT_DYNAMIC_MM = 0.1
BASIN_MM = 0.02  # a cell belongs to a seat's basin when it is this far below the spill level
SEAT_D_MM = (0.6, 12.0)  # stone sizes a seat may hold (melee to a large centre)
RIM_COVER_DEG = 300.0  # the rim must close around the seat (a raised centre head may hide part of a halo seat's rim)
RIM_BAND_MM = 0.12  # rim cells lie within this of the opening's spill level
RIM_RESIDUAL = 0.14  # circle-fit RMS / radius
RIM_ELONG = 1.6  # rim ellipse axis ratio above which the seat is fancy (oval) rather than round (a seat inside a
# curved scale reads up to ~1.5 for a round stone)
# rim opening → stone: a cut seat opens to the stone's girdle at the top of its cup (cup OD = stone, CONVENTIONS §3),
# and the pit region (depth > PIT_DEPTH_MM) plus its 2-cell rim ring measures slightly inside it; calibrated on
# seats.pave_field seats (engine/test_seat_stones.py)
RIM_TO_STONE = 1.41
GIRDLE_OVER_RIM = 0.14  # × stone: the pavilion rests on the opening (0.71–0.74 × stone), so the girdle stands this
# far above it (calibrated on seats.pave_field: the engine's and the 50/51 designer pavé)
PAVILION_ROOM = 0.12  # × stone: metal-free depth needed under the girdle along the axis (blind pavé seats on a
# solid band leave only ~0.1 × stone before the band; a dimple in plain metal leaves none)
CROWN_ROOM = 0.16  # × stone: the crown's height over the girdle, checked free of metal
ROOM_RADIUS = 0.12  # × stone: radius of that axis cylinder (inside the 0.3–0.5 × stone through-hole)

TIP_HEIGHT_MM = 0.95  # a claw tip stands at least this far above the 2 mm form (pavé beads: 0.65-0.86)
TIP_DETREND_MM = 2.0
TIP_MAX_D_MM = 1.6  # a tip's top (G > peak - 0.3) fits in this circle; beads and claws, not ridges
CLAW_R_MM = (0.9, 6.5)  # tip circle radius
CLAW_MAX_GAP_DEG = 150.0
# claw tips → stone: the tips stand prong_height over the seat and lean on the girdle (seats.prong_head); calibrated
# on seats.prong_head heads
CLAW_STONE_RATIO = 1.0  # stone d = 2 R_tips × this − TIP_INSET × prong d
TIP_INSET = 0.55
CLAW_HEAD_ONLY_MM = 4.0  # a clawed stone this big sits on a ring's head (accent claws on the shoulders are smaller)
CLAW_MAX_ELONG = 1.55  # the longest common fancy cuts held in claws (oval 1.3-1.5, pear 1.5)
CLAW_TIP_MIN_MM = 0.45  # a claw holding a stone over 3 mm is at least 0.6-0.85 thick (CONVENTIONS §3)
CLAW_DROP_MAX = 0.45  # × stone: how far under the tip plane the girdle may sit

DEBUG: list | None = None  # set to [] to collect the rejection reason of every candidate
MATCH_TOL = 0.45  # × stone: a placed stone covers a seat when its girdle centre is this close


@dataclass
class Seat:
    kind: str  # "cut" or "claw"
    position: np.ndarray  # girdle centre
    normal: np.ndarray  # table normal, out of the seat
    d: float  # stone width (round: diameter)
    length: float | None = None  # oval: stone length
    x_axis: np.ndarray | None = None
    score: float = 0.0
    info: dict = field(default_factory=dict)

    @property
    def shape(self) -> str:
        return "oval" if self.length and self.length > 1.08 * self.d else "round"

    def stone(self, material: str = "diamond", setting: str | None = None) -> Stone:
        setting = setting or ("prong" if self.kind == "claw" else "pave")
        if self.shape == "round":
            return Stone("round", (round(self.d, 3),), tuple(map(float, self.position)), tuple(map(float, self.normal)),
                         setting, None, material)
        return Stone("oval", (round(self.length, 3), round(self.d, 3)), tuple(map(float, self.position)),
                     tuple(map(float, self.normal)), setting, tuple(map(float, self.x_axis)), material)

    def to_json(self) -> dict:
        return {"kind": self.kind, "shape": self.shape, "d_mm": round(self.d, 3),
                "length_mm": None if self.length is None else round(self.length, 3),
                "position": np.round(self.position, 3).tolist(), "normal": np.round(self.normal, 4).tolist(),
                "score": round(self.score, 3), **self.info}


# ---------------------------------------------------------------------------------------------------------
# Height fields with a 3D point per cell
# ---------------------------------------------------------------------------------------------------------

@dataclass
class Field:
    name: str
    H: np.ndarray  # top-most height per cell, -inf where empty
    P: np.ndarray  # (nu, nv, 3) the 3D point that gave each cell's height (nan where empty)
    out: np.ndarray | None  # (3,) outward direction for planar fields, None for the ring unwrap (radial)
    wrap: bool
    centre: np.ndarray | None = None  # ring: bore centre and axis
    axis: np.ndarray | None = None


def _fields(pts: np.ndarray, px: float = PX_MM) -> list[Field]:
    sub = pts[:: max(1, len(pts) // 120_000)]
    bore = J.find_bore(sub)
    specs = []
    if bore is not None and J.classify_bore(sub, bore) != "other":
        z = bore["axis"] / np.linalg.norm(bore["axis"])
        e1 = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(z, e1)
        q = pts - bore["center"]
        r = np.hypot(q @ e1, q @ e2)
        u = (np.arctan2(q @ e2, q @ e1) + np.pi) * np.quantile(r, 0.9)
        specs.append(("ring", np.stack([u, q @ z], 1), r, None, True, np.asarray(bore["center"], float), z))
        # the head of a ring also faces up/sideways from the shank's radial direction: claws and seats on the
        # top of a head and on its sides are also read in the planar fields
    c, vt = J._pca_frame(pts)
    for k in range(3):
        for s in (1.0, -1.0):
            ax = s * vt[k]
            others = [vt[i] for i in range(3) if i != k]
            uv = np.stack([(pts - c) @ others[0], (pts - c) @ others[1]], 1)
            specs.append((f"pca{'+-'[s < 0]}{'xyz'[k]}", uv, (pts - c) @ ax, ax, False, None, None))
    out = []
    for name, uv, h, ax, wrap, cen, zax in specs:
        ij = np.floor((uv - uv.min(0)) / px).astype(int)
        shape = tuple(ij.max(0) + 1)
        if shape[0] * shape[1] > 60_000_000:
            continue
        flat = ij[:, 0] * shape[1] + ij[:, 1]
        order = np.lexsort((h, flat))  # per cell, the last index is the highest sample
        last = np.r_[flat[order][1:] != flat[order][:-1], True]
        best = order[last]
        H = np.full(shape, -np.inf)
        P = np.full(shape + (3,), np.nan)
        H.flat[flat[best]] = h[best]
        P.reshape(-1, 3)[flat[best]] = pts[best]
        have = np.isfinite(H)
        gap = ndimage.binary_closing(have, iterations=1) & ~have
        if gap.any():
            H[gap] = ndimage.maximum_filter(np.where(have, H, -1e9), size=3)[gap]
        out.append(Field(name, H, P, ax, wrap, cen, zax))
    return out


def _detrend(H: np.ndarray, wrap: bool, sigma_mm: float, px: float = PX_MM, open_mm: float = 0.0,
             close_mm: float = 0.0) -> np.ndarray:
    """H minus its form: the metal cells' heights with the bumps narrower than open_mm removed (a grey opening:
    beads, claw tips) and then the dips narrower than close_mm filled (a grey closing: the seats themselves),
    smoothed by a Gaussian of sigma_mm. The opening keeps the plate between the beads of a pavé field from reading
    as pockets; the closing keeps a tall neighbour (a raised centre head next to its halo) from lifting the form."""
    f = np.isfinite(H)
    s = sigma_mm / px
    mode = "wrap" if wrap else "constant"
    base = np.where(f, H, 0.0)
    if open_mm > 0 or close_mm > 0:
        fill = ndimage.gaussian_filter(base, 2, mode=mode) / np.maximum(
            ndimage.gaussian_filter(f.astype(float), 2, mode=mode), 1e-6)
        base = np.where(f, H, fill)
        m = "wrap" if wrap else "nearest"
        if open_mm > 0:
            k = max(3, int(round(open_mm / px)) | 1)
            base = ndimage.grey_opening(base, size=(k, k), mode=m)
        if close_mm > 0:
            k = max(3, int(round(close_mm / px)) | 1)
            base = ndimage.grey_closing(base, size=(k, k), mode=m)
    trend = ndimage.gaussian_filter(np.where(f, base, 0.0), s, mode=mode) / np.maximum(
        ndimage.gaussian_filter(f.astype(float), s, mode=mode), 1e-6)
    return np.where(f, H - trend, np.nan)


def _outward(fd: Field, p: np.ndarray) -> np.ndarray:
    if fd.out is not None:
        return fd.out
    q = p - fd.centre
    q = q - fd.axis * (q @ fd.axis)
    return q / (np.linalg.norm(q) + 1e-12)


# ---------------------------------------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------------------------------------

def _plane(P: np.ndarray, toward: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(centroid, normal oriented toward `toward`, in-plane basis 2x3)."""
    c = P.mean(0)
    _, _, vt = np.linalg.svd(P - c, full_matrices=False)
    n = vt[2] if vt[2] @ toward >= 0 else -vt[2]
    return c, n, vt[:2]


def _circle_2d(xy: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Algebraic (Kasa) circle fit: centre, radius, RMS residual."""
    A = np.c_[2 * xy, np.ones(len(xy))]
    b = (xy ** 2).sum(1)
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    c = sol[:2]
    r = math.sqrt(max(sol[2] + c @ c, 1e-12))
    res = float(np.sqrt(np.mean((np.linalg.norm(xy - c, axis=1) - r) ** 2)))
    return c, r, res


def _ellipse_axes(xy: np.ndarray) -> tuple[float, float, np.ndarray]:
    """Axis lengths (major, minor) and the major direction of points spread around an ellipse."""
    q = xy - xy.mean(0)
    w, v = np.linalg.eigh(np.cov(q.T) + 1e-12 * np.eye(2))
    return math.sqrt(2 * w[1]) * 2, math.sqrt(2 * w[0]) * 2, v[:, 1]


def _angular_cover(xy: np.ndarray, c: np.ndarray, bins: int = 36) -> float:
    a = np.arctan2(xy[:, 1] - c[1], xy[:, 0] - c[0])
    h = np.unique(((a + np.pi) / (2 * np.pi) * bins).astype(int) % bins)
    return 360.0 * len(h) / bins


def _max_gap_deg(angles: np.ndarray) -> float:
    a = np.sort(np.mod(angles, 2 * np.pi))
    gaps = np.diff(np.r_[a, a[0] + 2 * np.pi])
    return float(np.degrees(gaps.max()))


def _room(tree: cKDTree, pts: np.ndarray, centre, normal, d, below=PAVILION_ROOM, radius=ROOM_RADIUS,
          start: float = 0.02) -> float:
    """Share of the axis cylinder under the girdle (radius × d, from start × d to below × d down) that is metal
    free, probed by surface samples: a cut seat has its cup and hole there, a dimple in plain metal has none."""
    n = np.asarray(normal, float)
    steps = np.linspace(start * d, below * d, 6)
    probe = np.asarray(centre)[None] - steps[:, None] * n
    r = max(radius * d, 0.08)
    dist, _ = tree.query(probe, k=1, distance_upper_bound=r)
    return float(np.mean(~np.isfinite(dist)))


STONE_CLEAR = 0.85  # share of probe points inside the stone's body that must be metal free


def _stone_clear(tree: cKDTree, girdle, normal, d, frac: float = 0.6) -> float:
    """Share of probe points inside a stone of width d at this girdle that have no metal within 0.035 × d: a stone
    never runs through the band or a neighbour. The probes sit at 60 % of the body's own radius at each height
    (crown, girdle, pavilion): beads and claws grip the girdle by a third of their width, and a cut seat hugs the
    pavilion along its length."""
    n = np.asarray(normal, float)
    a = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    probes = []
    tp = math.tan(math.radians(40.75))
    for h in (0.10, 0.03, -0.08, -0.20, -0.32):
        body = 0.5 - 0.62 * max(h - 0.015, 0) if h > 0 else 0.5 + h / tp  # crown 34.5° to the table, pavilion 40.75°
        r = frac * max(body, 0.02)
        for k in range(8):
            t = 2 * math.pi * k / 8
            probes.append(np.asarray(girdle) + d * (h * n + r * (math.cos(t) * a + math.sin(t) * b)))
        probes.append(np.asarray(girdle) + d * h * n)
    P = np.array(probes)
    dist, _ = tree.query(P, k=1, distance_upper_bound=max(0.035 * d, 0.03))
    return float(np.mean(~np.isfinite(dist)))


# ---------------------------------------------------------------------------------------------------------
# Cut seats
# ---------------------------------------------------------------------------------------------------------

def _why(fd, reason, **kw):
    if DEBUG is not None:
        DEBUG.append({"field": getattr(fd, "name", fd), "reason": reason,
                      **{k: round(float(v), 3) for k, v in kw.items()}})


def _cut_seats(fd: Field, tree: cKDTree, pts: np.ndarray, px: float = PX_MM, scale: tuple = None) -> list[Seat]:
    from skimage.measure import regionprops
    from skimage.morphology import h_maxima, reconstruction
    from skimage.segmentation import watershed
    H = fd.H
    f = np.isfinite(H)
    if f.sum() < 100:
        return []
    sig, op, cl = scale or SCALES[-1]
    G = _detrend(H, fd.wrap, sig, px, op, cl)
    G = np.where(f, G, np.nanmin(G) - 0.5)  # holes through the piece are the deepest level
    Gp = np.pad(G, 1, constant_values=G.min())
    seed = np.full_like(Gp, Gp.max())
    seed[[0, -1], :] = Gp[[0, -1], :]
    seed[:, [0, -1]] = Gp[:, [0, -1]]
    depth = (reconstruction(seed, Gp, method="erosion") - Gp)[1:-1, 1:-1]
    if sig >= WIDE_SIGMA_MM:
        # a centre gallery seen from above has a whole basement under it (gallery bars, the shank far below): one
        # closed basin, never split at its inner minima
        seg, n = ndimage.label(depth > PIT_DEPTH_MM)
        if n == 0:
            return []
    else:
        markers, n = ndimage.label(h_maxima(depth, PIT_DYNAMIC_MM) & (depth > PIT_DEPTH_MM))
        if n == 0:
            return []
        # the whole closed basin around each pit (its cone up to the plate, not only the deep through-hole): the
        # rim just outside it is the seat opening
        seg = watershed(-depth, markers, mask=depth > BASIN_MM)
    out = []
    for rp in regionprops(seg):
        d_eq = 2 * math.sqrt(rp.area * px * px / math.pi)
        if not 0.5 * SEAT_D_MM[0] <= d_eq <= SEAT_D_MM[1] or rp.solidity < 0.6:
            continue
        r0, c0, r1, c1 = rp.bbox
        pad = 3
        sl = (slice(max(r0 - pad, 0), r1 + pad), slice(max(c0 - pad, 0), c1 + pad))
        own = seg[sl] == rp.label
        ring = ndimage.binary_dilation(own, iterations=2) & ~own & f[sl]
        # a seat's basin may touch its neighbour's (pavé pitch = stone + 0.05): that border is not its rim
        shared = ring & (seg[sl] > 0)
        # beads and claws overlap the opening (a bead's edge reaches 0.36 × stone from the seat axis, the opening
        # 0.37): only the ring cells near the spill level are the rim; those under a bead are its flank
        g = G[sl]
        cand = ring & ~shared
        if cand.sum() < 12:
            continue
        spill = np.percentile(g[cand], 10)
        rim_cells = cand & (g < spill + RIM_BAND_MM)
        P = fd.P[sl][rim_cells]
        ok = np.isfinite(P).all(1)
        P = P[ok]
        if len(P) < 12:
            continue
        toward = _outward(fd, P.mean(0))
        c, nrm, basis = _plane(P, toward)
        if nrm @ toward < 0.5:
            _why(fd, "tilt", n=nrm @ toward)
            continue
        xy = (P - c) @ basis.T
        cc, r, res = _circle_2d(xy)
        Q = fd.P[sl][ring]
        Q = Q[np.isfinite(Q).all(1)]
        cover = _angular_cover((Q - c) @ basis.T, cc)
        if r <= 0 or res / r > RIM_RESIDUAL or cover < RIM_COVER_DEG:
            _why(fd, "rim", d=2 * r, res=res / max(r, 1e-9), cover=cover, x=c[0], y=c[1], z=c[2])
            continue
        major, minor, mdir = _ellipse_axes(xy)
        centre = c + cc @ basis
        rim_top = float(np.median((P - centre) @ nrm))
        rim = centre + rim_top * nrm
        dw = RIM_TO_STONE * 2 * r
        L = None
        xdir = None
        if major / max(minor, 1e-9) > RIM_ELONG:
            dw = RIM_TO_STONE * minor
            L = RIM_TO_STONE * major
            xdir = mdir @ basis
        if not SEAT_D_MM[0] <= dw <= SEAT_D_MM[1]:
            continue
        girdle = rim + GIRDLE_OVER_RIM * dw * nrm
        room = _room(tree, pts, rim, nrm, dw)
        if room < 0.65:
            _why(fd, "room", d=dw, room=room, x=centre[0], y=centre[1], z=centre[2])
            continue
        # the crown needs open air above the girdle: a through-hole seen from the far side of its plate has the
        # piece's own metal there
        crown = _room(tree, pts, girdle + CROWN_ROOM * dw * nrm, -nrm, dw, below=CROWN_ROOM, radius=0.3, start=0.0)
        if crown < 0.8:
            _why(fd, "crown", d=dw, crown=crown, x=centre[0], y=centre[1], z=centre[2])
            continue
        clear = _stone_clear(tree, girdle, nrm, dw)
        if clear < STONE_CLEAR:
            _why(fd, "body", d=dw, clear=clear, x=centre[0], y=centre[1], z=centre[2])
            continue
        out.append(Seat("cut", girdle, nrm, dw, L, xdir, score=room - res / r,
                        info={"field": fd.name, "rim_residual": round(res / r, 3), "room": round(room, 2)}))
    return out


# ---------------------------------------------------------------------------------------------------------
# Cut seats by normal voting (sculpted surfaces: scales, ribbons, figures)
# ---------------------------------------------------------------------------------------------------------

# A seat cone (and its through-hole) is a surface of revolution, so every outward surface normal on it crosses the
# seat's axis. Each surface sample votes along its outward normal; voxels on a seat axis collect the votes of the
# whole cone, while a flat or convex surface (plate, beads, prongs) spreads its votes thin. This needs no height
# field, so it finds seats on any curved or sculpted surface at any angle (the mermaid's scales face every way).
VOTE_VOXEL = 0.06  # mm
VOTE_T = (0.06, 2.4, 28)  # distances along the normal at which each sample votes: linspace(start, stop, n)
VOTE_MIN = 60.0  # votes per voxel (at VOTE_DENSITY samples per mm²) for a seat axis
VOTE_DENSITY = 1500.0
CONE_TILT = (0.25, 0.92)  # |normal · axis| of a seat cone's wall (40-50° cones: 0.64-0.77)
CONE_SHARE = 0.3  # share of the voters on the cone wall (the rest: the through-hole)


def _vote_seats(pts: np.ndarray, nrm: np.ndarray, tree: cKDTree) -> list[Seat]:
    t = np.linspace(*VOTE_T)
    h = VOTE_VOXEL
    lo = pts.min(0) - 3
    dims = np.ceil((pts.max(0) + 3 - lo) / h).astype(np.int64) + 1
    keys, idx = [], []
    for k in range(0, len(pts), 250_000):
        P, N = pts[k:k + 250_000], nrm[k:k + 250_000]
        q = np.floor((P[:, None, :] + t[None, :, None] * N[:, None, :] - lo) / h).astype(np.int64)
        keys.append(((q[..., 0] * dims[1] + q[..., 1]) * dims[2] + q[..., 2]).ravel())
        idx.append(np.repeat(np.arange(k, k + len(P)), len(t)))
    keys, idx = np.concatenate(keys), np.concatenate(idx)
    uk, inv, cnt = np.unique(keys, return_inverse=True, return_counts=True)
    thr = VOTE_MIN * _sample_density(pts) / VOTE_DENSITY
    hot = cnt >= thr
    _why("vote", "threshold", thr=thr, hot=hot.sum(), vmax=cnt.max())
    if not hot.any():
        return []
    hk = uk[hot]
    hz = hk % dims[2]
    hy = (hk // dims[2]) % dims[1]
    hx = hk // (dims[1] * dims[2])
    centres = lo + (np.c_[hx, hy, hz] + 0.5) * h
    # clusters of hot voxels: one per seat axis
    ht = cKDTree(centres)
    pairs = ht.query_pairs(1.8 * h, output_type="ndarray")
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(centres)
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)) if len(pairs) else \
        coo_matrix((n, n))
    ncl, lab = connected_components(g, directed=False)
    hot_ids = np.nonzero(hot)[0]
    voxel_cluster = np.full(len(uk), -1)
    voxel_cluster[hot_ids] = lab
    vote_cluster = voxel_cluster[inv]
    del keys
    order = np.argsort(vote_cluster, kind="stable")
    vc = vote_cluster[order]
    starts = np.searchsorted(vc, np.arange(ncl))
    ends = np.searchsorted(vc, np.arange(ncl), side="right")
    out = []
    for c in range(ncl):
        voters = np.unique(idx[order[starts[c]:ends[c]]])
        if len(voters) < 40:
            _why("vote", "voters", n=len(voters), x=centres[lab == c][0][0], y=centres[lab == c][0][1],
                 z=centres[lab == c][0][2])
            continue
        w = cnt[hot_ids[lab == c]].astype(float)
        X = centres[lab == c]
        # the axis: a line every voter's normal crosses. Least squares over the voter lines (the point nearest
        # to all of them), then the direction that keeps the most voters' normals at a constant angle
        V, Nv = pts[voters], nrm[voters]
        A = np.eye(3)[None] - Nv[:, :, None] * Nv[:, None, :]
        Am = A.sum(0)
        x0 = np.linalg.lstsq(Am, np.einsum("nij,nj->i", A, V), rcond=None)[0]
        if len(X) >= 3:
            _, _, vt = np.linalg.svd(X - np.average(X, 0, w), full_matrices=False)
            u = vt[0]
        else:
            u = Nv.mean(0)
        # the axis is also the mean of the voters' normals' axial parts: orient it out of the seat
        if (Nv @ u).mean() < 0:
            u = -u
        u2 = Nv.mean(0)
        if np.linalg.norm(u2) > 0.3:
            u = u2 / np.linalg.norm(u2)  # a cone's normals average to its axis (the out-of-seat direction)
        tilt = np.abs(Nv @ u)
        cone = (tilt > CONE_TILT[0]) & (tilt < CONE_TILT[1])
        if cone.mean() < CONE_SHARE:
            _why("vote", "cone", share=cone.mean(), n=len(voters), x=x0[0], y=x0[1], z=x0[2])
            continue
        rel = V - x0
        ax = rel @ u
        rad = np.linalg.norm(rel - np.outer(ax, u), axis=1)
        top = np.percentile(ax[cone], 95)
        rim_r = np.percentile(rad[cone & (ax > top - 0.15)], 90) if np.any(cone & (ax > top - 0.15)) else 0.0
        dw = RIM_TO_STONE * 2 * rim_r
        if not SEAT_D_MM[0] <= dw <= SEAT_D_MM[1]:
            _why("vote", "size", d=dw, x=x0[0], y=x0[1], z=x0[2])
            continue
        rim = x0 + top * u
        girdle = rim + GIRDLE_OVER_RIM * dw * u
        crown = _room(tree, pts, girdle + CROWN_ROOM * dw * u, -u, dw, below=CROWN_ROOM, radius=0.3, start=0.0)
        clear = _stone_clear(tree, girdle, u, dw)
        if crown < 0.8 or clear < STONE_CLEAR:
            _why("vote", "body", d=dw, crown=crown, clear=clear, x=x0[0], y=x0[1], z=x0[2])
            continue
        out.append(Seat("cut", girdle, u, dw, score=float(cone.mean()) + clear,
                        info={"source": "vote", "voters": int(len(voters)), "cone_share": round(float(cone.mean()), 2)}))
    return out


def _sample_density(pts: np.ndarray) -> float:
    """Surface samples per mm² (from the mean spacing of a subsample's nearest neighbours)."""
    sub = pts[:: max(1, len(pts) // 20000)]
    d, _ = cKDTree(pts).query(sub, k=7)
    r = np.median(d[:, -1])
    return 6.0 / (math.pi * r * r)


# ---------------------------------------------------------------------------------------------------------
# Claw heads
# ---------------------------------------------------------------------------------------------------------

def _tips(fd: Field, px: float = PX_MM) -> list[tuple[np.ndarray, float]]:
    """(3D tip point, tip diameter mm) of the claws and tall beads in one field."""
    G = _detrend(fd.H, fd.wrap, TIP_DETREND_MM, px)
    Gz = np.nan_to_num(G, nan=-10.0)
    win = max(3, int(round(0.6 / px)) | 1)
    peak = (Gz == ndimage.maximum_filter(Gz, size=win)) & (Gz > TIP_HEIGHT_MM)
    out = []
    for i, j in zip(*np.nonzero(peak)):
        top = Gz > Gz[i, j] - 0.3
        lab, _ = ndimage.label(top[max(i - 30, 0):i + 31, max(j - 30, 0):j + 31])
        li = lab[min(i, 30), min(j, 30)]
        area = (lab == li).sum() * px * px
        dtip = 2 * math.sqrt(area / math.pi)
        p = fd.P[i, j]
        if dtip <= TIP_MAX_D_MM and np.isfinite(p).all():
            out.append((p.copy(), dtip))
    return out


def _claw_heads(tips: list, tree: cKDTree, pts: np.ndarray, centroid: np.ndarray) -> list[Seat]:
    if len(tips) < 3:
        return []
    T = np.array([t[0] for t in tips])
    D = np.array([t[1] for t in tips])
    # merge duplicates seen in several fields
    keep, used = [], np.zeros(len(T), bool)
    tt = cKDTree(T)
    for i in range(len(T)):
        if used[i]:
            continue
        grp = tt.query_ball_point(T[i], 0.35)
        used[grp] = True
        keep.append(i)
    T, D = T[keep], D[keep]
    if len(T) > 400:
        return []
    tt = cKDTree(T)
    cands = []
    for i in range(len(T)):
        near = [j for j in tt.query_ball_point(T[i], 2 * CLAW_R_MM[1]) if j > i]
        for a in range(len(near)):
            for b in range(a + 1, len(near)):
                j, k = near[a], near[b]
                P3 = T[[i, j, k]]
                c0, nrm, basis = _plane(P3, np.zeros(3) + 1e-9)
                xy = (P3 - c0) @ basis.T
                try:
                    cc, r, _ = _circle_2d(xy)
                except np.linalg.LinAlgError:
                    continue
                if not CLAW_R_MM[0] <= r <= CLAW_R_MM[1]:
                    continue
                centre = c0 + cc @ basis
                rel = T - centre
                h = rel @ nrm
                rad = np.linalg.norm(rel - np.outer(h, nrm), axis=1)
                inl = np.nonzero((np.abs(rad - r) < 0.08 * r + 0.08) & (np.abs(h) < 0.06 * r + 0.12))[0]
                if len(inl) < 3:
                    continue
                cands.append((len(inl), tuple(sorted(inl.tolist())), centre, nrm, r))
    seen, heads = set(), []
    for cnt, inl, centre, nrm, r in sorted(cands, key=lambda c: (-c[0], c[4])):
        if inl in seen:
            continue
        seen.add(inl)
        P = T[list(inl)]
        out = P.mean(0) - centroid
        c, nrm, basis = _plane(P, out if np.linalg.norm(out) > 1e-6 else nrm)
        if len(P) == 3:
            nrm = np.cross(P[1] - P[0], P[2] - P[0])
            nrm /= np.linalg.norm(nrm)
            if nrm @ out < 0:
                nrm = -nrm
        xy = (P - c) @ basis.T
        cc, r, res = _circle_2d(xy)
        ang = np.arctan2(xy[:, 1] - cc[1], xy[:, 0] - cc[0])
        a = np.sort(np.mod(ang, 2 * np.pi))
        gaps = np.diff(np.r_[a, a[0] + 2 * np.pi])
        irregular = float(gaps.std() / gaps.mean())  # claws are evenly spaced (pairs: two gap sizes)
        dd = D[list(inl)]
        mixed = float(dd.std() / dd.mean())  # and alike; a circle through claws and beads is neither
        if _max_gap_deg(ang) > CLAW_MAX_GAP_DEG or res > 0.12 * r + 0.08 or mixed > 0.25 or \
                (irregular > 0.45 and len(P) != 6):
            _why("claw", "circle", gap=_max_gap_deg(ang), res=res, r=r, n=len(P), irr=irregular, mixed=mixed)
            continue
        pd = float(np.median(dd))
        d = CLAW_STONE_RATIO * 2 * r - TIP_INSET * pd
        L, xdir = None, None
        if len(P) >= 5:
            major, minor, mdir = _ellipse_axes(xy)
            if major / max(minor, 1e-9) > CLAW_MAX_ELONG:
                _why("claw", "elong", ratio=major / max(minor, 1e-9), n=len(P))
                continue  # no cut is that long: a circle through unrelated tips
            if major / max(minor, 1e-9) > 1.12:
                d = CLAW_STONE_RATIO * minor - TIP_INSET * pd
                L = CLAW_STONE_RATIO * major - TIP_INSET * pd
                xdir = mdir @ basis
        if not SEAT_D_MM[0] <= d <= SEAT_D_MM[1]:
            _why("claw", "size", d=d, n=len(P))
            continue
        tip_plane = c + cc @ basis
        # the stone rests on its seat inside the claws (engine prong heads hold the girdle level with the tips;
        # designer claws rise over the crown)
        # lowered from the tips until it meets its seat: within the first run of heights where the body is clear,
        # the lowest one at which the pavilion's outer part is still clear too
        girdle, room, tried, snug = None, 0.0, [], None
        for drop in np.linspace(0.0, CLAW_DROP_MAX * d, 13):
            g = tip_plane - drop * nrm
            clear = _stone_clear(tree, g, nrm, d)
            tried.append(round(clear, 2))
            if clear >= STONE_CLEAR:
                if girdle is None:
                    girdle, room = g, clear
                if _stone_clear(tree, g, nrm, d, frac=0.85) >= STONE_CLEAR:
                    snug = g
            elif girdle is not None:
                break
        if snug is not None:
            girdle = snug
        big = d > 3.0
        if girdle is None or (big and (len(P) < 4 or pd < CLAW_TIP_MIN_MM + 0.03 * d)) or \
                (d > CLAW_HEAD_ONLY_MM and not _on_head(girdle, nrm, pts)):
            _why("claw", "body", d=d, n=len(P), x=tip_plane[0], y=tip_plane[1], z=tip_plane[2], best=max(tried),
                 nz=nrm[2], first=tried[0])
            continue
        heads.append(Seat("claw", girdle, nrm, d, L, xdir, score=len(P) + room - 2 * irregular - 2 * mixed,
                          info={"tips": len(P), "tip_d_mm": round(pd, 3), "room": round(room, 2)}))
    return heads


# ---------------------------------------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------------------------------------

def _priority(s: Seat) -> tuple:
    """Claws hold the stone they surround (their cup or gallery is also a pit, measured smaller than the stone);
    height-field seats measure an opening exactly; normal votes fill in where no field sees a seat face on."""
    return (0 if s.kind == "claw" else 1 if s.info.get("source") == "head" else 2 if s.info.get("source") != "vote"
            else 3, -s.d, -s.score)


CLAW_OWN_CUP = 0.2  # × the claw stone: a cut seat this near its centre is its own cup or gallery opening
CLAW_OVERLAP_MM = 0.1  # girdle-to-girdle overlap that no two real stones have


def _no_overlap(seats: list[Seat]) -> list[Seat]:
    """No claw stone whose girdle runs into another seat's at its own height: a circle through the corner beads of a
    pavé cell spans its neighbour cells (the mermaid's scales: 2.4-3.3 mm "stones" over 1 mm cells, rendered sunk
    and off-centre, #194 review). Only smaller seats count (the cells the circle spans): a larger "seat" across a
    claw head is an opening between its parts (rg154: a 3.2 mm one over the 1.8 mm claw-set centre). Its own cup or
    opening (concentric, smaller) is not another seat."""
    cuts = [c for c in seats if c.kind == "cut"]
    out = []
    for s in seats:
        if s.kind == "claw":
            n = s.normal / np.linalg.norm(s.normal)
            hit = False
            for c in cuts:
                q = c.position - s.position
                h = float(q @ n)
                lat = float(np.linalg.norm(q - h * n))
                if c.d < s.d and CLAW_OWN_CUP * s.d < lat < 0.5 * (s.d + c.d) - CLAW_OVERLAP_MM \
                        and abs(h) < 0.3 * s.d + 0.3:
                    hit = True
                    break
            if hit:
                _why("claw", "overlap", d=s.d)
                continue
        out.append(s)
    return out


def _dedupe(seats: list[Seat]) -> list[Seat]:
    """One seat per place: a seat seen in several fields or by both finders, and claw circles through the beads of
    a cut seat. A claw circle that crosses a cut seat at a different angle (> 25°) is a circle through unrelated
    tips (double claws at two heights, beads on a curved surface): the cut seat stands."""
    cuts = [s for s in seats if s.kind == "cut"]
    kept: list[Seat] = []
    for s in sorted(seats, key=_priority):
        if s.kind == "claw" and any(np.linalg.norm(c.position - s.position) < 0.5 * max(c.d, s.d) and c.d > 0.5 * s.d
                                    and abs(c.normal @ s.normal) < math.cos(math.radians(25)) for c in cuts):
            continue
        clash = any(np.linalg.norm(k.position - s.position) < 0.5 * (k.d + s.d) - 0.05 for k in kept)
        if not clash:
            kept.append(s)
    return kept


# The centre of a ring's head (bezel cups, gallery collars, crowns): looking down the head axis, the metal above a
# falling cut level is a ring (the collar or bezel wall) around a round hole the moment the level passes the seat.
# The first round hole of stone size at the head's centre is the seat; the stone rests on its inner edge.
HEAD_PX_MM = 0.08
HEAD_STEP_MM = 0.1
HEAD_DEPTH_MM = 7.0
HEAD_D_MM = (2.5, 14.0)
HEAD_ROUND = 0.8  # hole area / area of its fitted circle (a round seat; an oval one by its ellipse)
CUP_OPENING = 0.75  # a head opening narrower than this × the claw circle's stone is a cup under the claws (the
# claws give the stone); a wider one is a collar or bezel the stone rests in (the opening gives it)
CENTRE_CLAW_MM = 1.5  # claw circles this close to the centre stone are its own claws
HEAD_TILTS = (0, 10, 20)  # degrees off the canonical head direction
HEAD_OFFSET_MM = 4.0  # the seat's centre lies within this of the ring's mid-plane and bore line
HEAD_LIP_MM = 0.3  # the girdle overhangs the opening by this on each side (bezel lip, collar edge)


def _head_seat(pts: np.ndarray, tree: cKDTree) -> Seat | None:
    sub = pts[:: max(1, len(pts) // 120_000)]
    bore = J.find_bore(sub)
    if bore is None or J.classify_bore(sub, bore) == "other":
        return None
    cf = J.canonical_frame(sub, bore)  # rows: x, y = head direction, z = finger axis
    c0 = np.asarray(bore["center"], float)
    axis = cf[2] / np.linalg.norm(cf[2])
    # a sculpted head (a figure beside the seat) tilts the canonical head direction away from the seat's own axis:
    # the seat is looked for along directions around it, in the ring's mid-plane and across it
    best = None
    for tilt in HEAD_TILTS:
        for az in ((0.0,) if tilt == 0 else np.arange(0, 360, 45)):
            t, a = math.radians(tilt), math.radians(az)
            side = math.cos(a) * cf[0] + math.sin(a) * axis
            up = math.cos(t) * cf[1] + math.sin(t) * side
            up /= np.linalg.norm(up)
            e1 = np.cross(axis, up)
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(up, e1)
            found = _head_scan(pts, tree, c0, up, e1, e2)
            if found is not None and (best is None or found[0] > best[0]):
                best = found
    return None if best is None else best[1]


def _head_scan(pts, tree, c0, up, e1, e2):
    """(level score, Seat) of the first round stone-sized hole under the head's top along `up`, or None."""
    h = (pts - c0) @ up
    top = h.max()
    near = h > top - HEAD_DEPTH_MM - 1
    P, H = pts[near], h[near]
    uv = np.stack([(P - c0) @ e1, (P - c0) @ e2], 1)
    lo = uv.min(0) - 1
    ij = np.floor((uv - lo) / HEAD_PX_MM).astype(int)
    shape = tuple(ij.max(0) + 3)
    hmax = np.full(shape, -np.inf)
    np.maximum.at(hmax, (ij[:, 0], ij[:, 1]), H)
    for level in np.arange(top - 0.3, top - HEAD_DEPTH_MM, -HEAD_STEP_MM):
        occ = ndimage.binary_closing(hmax >= level, iterations=2)
        holes = ndimage.binary_fill_holes(occ) & ~occ
        lab, n = ndimage.label(holes)
        best = None
        for k, sl in enumerate(ndimage.find_objects(lab), 1):
            yy, xx = np.nonzero(lab[sl] == k)
            area = len(yy) * HEAD_PX_MM ** 2
            d_in = 2 * math.sqrt(area / math.pi)
            if not HEAD_D_MM[0] <= d_in + 2 * HEAD_LIP_MM <= HEAD_D_MM[1]:
                continue
            xy = (np.stack([yy + sl[0].start, xx + sl[1].start], 1) + 0.5) * HEAD_PX_MM + lo
            off = float(np.linalg.norm(xy.mean(0)))  # the head is centred over the bore, across and along the finger
            if off > HEAD_OFFSET_MM or (best is not None and off >= best[0]):
                continue
            best = (off, xy, area, d_in)
        if best is None:
            continue
        _, xy, area, d_in = best
        q = xy - xy.mean(0)
        w, v = np.linalg.eigh(np.cov(q.T) + 1e-12 * np.eye(2))
        major, minor, mdir = 4 * math.sqrt(w[1]), 4 * math.sqrt(w[0]), v[:, 1]  # a filled ellipse's axes
        fill = area / (math.pi * major * minor / 4)
        if fill < HEAD_ROUND or major / minor > CLAW_MAX_ELONG:
            continue
        centre_uv = xy.mean(0)
        d = minor + 2 * HEAD_LIP_MM
        L = major + 2 * HEAD_LIP_MM if major / minor > 1.1 else None
        # the stone rests on the opening's edge: its pavilion (40.75°) meets the edge HEAD_LIP_MM inside the girdle
        rest = level + HEAD_LIP_MM * math.tan(math.radians(40.75)) + 0.05
        centre = c0 + centre_uv[0] * e1 + centre_uv[1] * e2 + rest * up
        xdir = (mdir[0] * e1 + mdir[1] * e2) if L else None
        clear = _stone_clear(tree, centre, up, d)
        if clear < STONE_CLEAR:
            _why("head", "body", d=d, clear=clear, level=level)
            continue
        seat = Seat("cut", centre, up, d, L, xdir, score=5.0,
                    info={"source": "head", "opening_mm": round(d_in, 3), "round": round(fill, 3),
                          "level_mm": round(float(level - top), 3)})
        return float(level - top) + 2 * fill, seat
    return None


VOTE_POINTS = 1_500_000


def detect_seats(mesh: trimesh.Trimesh, n_points: int | None = None, claws: bool = True,
                 votes: bool = True, fields: bool = True) -> list[Seat]:
    """Every stone seat on a metal mesh (mm), see the module docstring."""
    area = float(mesh.area)
    n = n_points or int(np.clip(area / (PX_MM * PX_MM) * 6, 400_000, 5_000_000))
    pts, nrm = J.sample_surface(mesh, n)
    if mesh.is_volume and mesh.volume < 0:
        nrm = -nrm  # inside-out winding: the votes must run out of the metal
    tree = cKDTree(pts[:: max(1, len(pts) // 1_500_000)])
    _SIGHT.clear()
    seats: list[Seat] = []
    if votes:
        sel = slice(None, None, max(1, len(pts) // VOTE_POINTS))
        seats += _vote_seats(pts[sel], nrm[sel], tree)
    tips = []
    for fd in _fields(pts) if fields else []:
        for sc in SCALES:
            seats += _cut_seats(fd, tree, pts, scale=sc)
        if claws:
            tips += _tips(fd)
    if claws:
        seats += _claw_heads(tips, tree, pts, pts.mean(0))
    head = _head_seat(pts, tree)
    if head is not None:
        # claws of the centre head (double claws, Y claws) make tip circles around and beside it; a claw circle that
        # holds the head's own seat (same place, same axis) gives the stone (the head's opening is the cup inside the
        # claws), any other one near it is dropped
        near = [s for s in seats if s.kind == "claw" and np.linalg.norm(s.position - head.position)
                < 0.5 * (head.d + s.d) + CENTRE_CLAW_MM]
        same = [s for s in near if np.linalg.norm(s.position - head.position) < 0.25 * s.d
                and float(s.normal @ head.normal) > math.cos(math.radians(15))
                and head.info["opening_mm"] < CUP_OPENING * s.d]
        seats = [s for s in seats if all(s is not x for x in near)]
        seats.append(max(same, key=lambda s: s.score) if same else head)
    seats = [s for s in seats if not _in_bore(s, pts) and _in_sight(s, tree) and _cut_like(s)
             and _has_bearing(s, tree) and not _window(s, mesh) and not _falls_through(s, mesh)]
    seats = _not_over_pave(_not_a_cluster(_no_overlap(seats)))
    found = _facing_front(_dedupe(seats), pts)
    if mesh.metadata.get("seats"):      # a piece this engine cut; a file from outside is read as before
        found = [s for s in found if not _nothing_cut(s, mesh)]
    return found


# Figurative pavé pieces (#194, the gold-v1 panther bracelet: 8-10 mm "claw stones" floating over pavé panther
# heads, a 7.7 x 22 mm "seat" facing down out of an oval link's open back):
SEAT_MAX_ELONG = 2.6  # length / width: no cut is longer (marquise 1.75-2.5, rg188 2.3); longer is a slot or opening
OVER_PAVE = 3  # a stone whose girdle disc holds this many smaller seats under it is a head covered in pavé
FRONT_SHARE = 0.6  # a piece without a finger hole faces where this share of its seats face...
BACK_COS = -0.5  # ...and a seat facing more than 120 deg away from that is a back opening


# A cut seat bears its stone: a cone or ledge inside the girdle line, just under it (seat cone, bezel ledge, collar
# lip). A through-opening (an openwork wing's loop, a window) has only its straight wall at the rim: no surface
# within BEARING_R of the axis down to BEARING_DEPTH (#194: H3's butterfly wings read as 4.4 and 5.1 mm "seats").
BEARING_R = (0.2, 0.15)  # the shell from 0.2 x stone out to the girdle radius less 0.15 mm
BEARING_SECTORS = 8
BEARING_DEPTH = 0.6  # mm under the rim (the girdle sits GIRDLE_OVER_RIM × stone over it): a band under an opening is deeper


def _has_bearing(seat: Seat, tree: cKDTree) -> bool:
    if seat.kind != "cut":
        return True  # claws hold their stone from the side
    n = seat.normal / np.linalg.norm(seat.normal)
    d = seat.d
    # (melee: a 0.15 mm margin would leave no shell; a marquise or oval bears out along its length, at its tips)
    r_out = 0.5 * max(d, seat.length or 0.0) - min(BEARING_R[1], 0.1 * d)
    h0, h1 = 0.02 * d, GIRDLE_OVER_RIM * d + BEARING_DEPTH
    near = tree.query_ball_point(seat.position - n * (0.5 * (h0 + h1)), math.hypot(r_out, 0.5 * (h1 - h0)))
    if not near:
        return False
    q = tree.data[near] - seat.position
    h = -(q @ n)
    rv = q + np.outer(h, n)
    r = np.linalg.norm(rv, axis=1)
    ok = (h > h0) & (h < h1) & (r > BEARING_R[0] * d) & (r < r_out)
    if seat.info.get("source") != "vote" or not ok.any():
        return bool(ok.any())
    # a vote (normals converging on an axis) also finds coves: under a halo plate's overhang, where a head meets the
    # band. A seat bears its stone all round: every one of BEARING_SECTORS sectors has its bearing
    a = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    a /= np.linalg.norm(a)
    ang = np.arctan2(rv[ok] @ np.cross(n, a), rv[ok] @ a)
    return len(np.unique(((ang + np.pi) / (2 * np.pi) * BEARING_SECTORS).astype(int) % BEARING_SECTORS)) \
        == BEARING_SECTORS


# A window is open right through and carries no ledge: in two opposite directions there is nothing to sit a stone on,
# from the middle out past the girdle. A seat whose stone is missing still carries it there (a drilled cone, a channel
# groove, a bar): a drilled hole is 0.7 x the stone at the most. One open side alone stays a seat (a broken one).
WINDOW_DIRS = 16  # directions in the girdle plane
WINDOW_STEP_MM = 0.1  # narrower than any lip or claw, so none slips between two rays


def _window(seat: Seat, mesh: trimesh.Trimesh) -> bool:
    if seat.kind != "cut":
        return False  # claws hold their stone from the side, over as wide an opening as they like
    n = seat.normal / np.linalg.norm(seat.normal)
    u = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    d = seat.d
    r_out = 0.5 * max(d, seat.length or 0.0) - min(BEARING_R[1], 0.1 * d)
    radii = np.linspace(0.2 * d, r_out, max(2, math.ceil((r_out - 0.2 * d) / WINDOW_STEP_MM) + 1))
    turns = np.linspace(0, 2 * np.pi, WINDOW_DIRS, endpoint=False)
    out = np.cos(turns)[:, None] * u + np.sin(turns)[:, None] * v
    up = GIRDLE_OVER_RIM * d + 0.5  # the rays start over the rim
    starts = seat.position + up * n + (radii[None, :, None] * out[:, None, :]).reshape(-1, 3)
    hit, _ = rays.first_hit(mesh, starts, np.tile(-n, (len(starts), 1)))
    clear = (hit - up > GIRDLE_OVER_RIM * d + BEARING_DEPTH).reshape(WINDOW_DIRS, -1).all(1)
    return bool((clear & np.roll(clear, WINDOW_DIRS // 2)).any())


# The reading of a window's rim can be longer than the window and off its middle, on a plate that slopes (rg154's three
# kite petals): then a ray of `_window` meets the plate beside it and takes it for a ledge. So also ask what a setter
# asks: would the stone fall through? From the rim down, in every direction, the opening stays as wide as the stone's
# narrow side and does not close in. A seat always closes in under its rim (its hole is 0.7 x the stone at the most),
# and one that holds its stone at the two tips alone closes in along its length. Widths are taken from wall to wall
# through the axis, so a tilted axis does not change them.
FALL_FREE = 0.8  # x the stone's narrow side, and x the opening's own width higher up. Measured on the reading that stands for each
# true seat (pave, channel, bar, bezels and claws of all cuts, rg154, rg173): at most 0.73; every reading of rg154's
# windows: 0.82 to 0.99. Not covered: a seat with a straight hole, read ONLY too small (rg173's bezel has such readings,
# 0.80 to 0.95, beside its right one)


def _falls_through(seat: Seat, mesh: trimesh.Trimesh) -> bool:
    if seat.kind != "cut":
        return False
    n = seat.normal / np.linalg.norm(seat.normal)
    u = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    rim = GIRDLE_OVER_RIM * seat.d
    down = rim + np.arange(RIM_BAND_MM, BEARING_DEPTH + 1e-9, 0.5 * WINDOW_STEP_MM)  # the rim is read this well
    floor, _ = rays.first_hit(mesh, seat.position[None] - rim * n, -n[None])
    if floor[0] < BEARING_DEPTH:
        return False  # a pocket with a floor
    turns = np.linspace(0, 2 * np.pi, WINDOW_DIRS, endpoint=False)
    out = np.cos(turns)[:, None] * u + np.sin(turns)[:, None] * v
    hit, _ = rays.first_hit(mesh, np.repeat(seat.position - down[:, None] * n, WINDOW_DIRS, 0), np.tile(out, (len(down), 1)))
    hit = hit.reshape(len(down), WINDOW_DIRS)
    wide = hit[:, :WINDOW_DIRS // 2] + hit[:, WINDOW_DIRS // 2:]
    if not np.isfinite(wide).any():
        return False  # no wall met at all: read too high over the metal to say (where one is open beside it, nothing holds)
    above = np.maximum.accumulate(np.where(np.isfinite(wide), wide, 0.0), 0)
    return bool((wide >= FALL_FREE * np.maximum(seat.d, above)).all())


def _cut_like(seat: Seat) -> bool:
    return not seat.length or seat.length <= SEAT_MAX_ELONG * seat.d


def _not_a_cluster(seats: list[Seat]) -> list[Seat]:
    """An opening with a smaller seat at its centre and a ring of at least three more round it, all at its level, is
    a cluster's (rg188's 7-stone flower: a 2.2 mm 'seat' over a 1.3 mm centre cup and six 1.0-1.4 mm cups round it):
    the cups are the seats, not the opening. A centre stone over its halo has no seat at its own centre."""
    out = []
    for s in seats:
        if s.kind == "cut" and s.d >= 1.6:
            n = s.normal / np.linalg.norm(s.normal)
            small = [o for o in seats if o is not s and o.kind == "cut" and o.d <= 0.75 * s.d
                     and abs(float((o.position - s.position) @ n)) < max(0.6, 0.15 * s.d)]

            def lat(o):
                q = o.position - s.position
                return float(np.linalg.norm(q - (q @ n) * n))
            # a cluster: a seat at the opening's centre with at least three seats touching it (their girdles
            # within a cluster's pitch), not a centre over a halo several millimetres out
            def touching(c):  # distinct seats round c, at its level, their girdles within a cluster's pitch
                got = []
                for o in small:
                    q = o.position - c.position
                    dist = float(np.linalg.norm(q))
                    if (0.3 * (c.d + o.d) < dist < 0.65 * (c.d + o.d) + 0.2 and abs(float(q @ n)) < 0.3 * c.d
                            and all(np.linalg.norm(o.position - g.position) > 0.5 * o.d for g in got)):
                        got.append(o)
                return len(got)
            if any(lat(c) < 0.25 * s.d and touching(c) >= 3 for c in small):
                continue
        out.append(s)
    return out


def _not_over_pave(seats: list[Seat]) -> list[Seat]:
    out = []
    for s in seats:
        if s.kind != "claw":  # (a cut seat's own cup and light hole hold detections under it)
            out.append(s)
            continue
        n = s.normal / np.linalg.norm(s.normal)
        under = []
        for o in seats:
            if o is s or o.d > 0.5 * s.d:
                continue
            q = o.position - s.position
            h = float(q @ n)  # under the girdle, within the stone's pavilion depth (and a little over it)
            if -PAVILION_D * s.d - 0.5 < h < 0.3 and np.linalg.norm(q - h * n) < 0.45 * s.d \
                    and all(np.linalg.norm(o.position - u.position) > 0.5 * o.d for u in under):
                under.append(o)
        if len(under) >= OVER_PAVE:
            continue
        # nor in a pavé field: a claw circle through the tips of a pavé-covered figure (the panther bracelet's heads
        # and ears). Distinct small seats within a stone of its girdle sideways and 0.3-1.0 stone off it along the
        # axis: on the table side, the "stone" faces into the figure's pavé (bracelet 5-12, any real stone 0);
        # under it, a figure's pavé spreads out to 20 seats where a solitaire's pavé shoulders give 12 (H6)
        above, below = [], []
        for o in seats:
            if o is s or o.kind != "cut" or o.d > 0.45 * s.d:
                continue
            q = o.position - s.position
            h = float(q @ n)
            if 0.3 * s.d < abs(h) < s.d and np.linalg.norm(q - h * n) < s.d:
                side = above if h > 0 else below
                # distinct pits (the finders see one pit several times, a little apart)
                if all(np.linalg.norm(o.position - u.position) > 0.9 * max(o.d, u.d) for u in side):
                    side.append(o)
        lat = [float(np.linalg.norm((o.position - s.position) - ((o.position - s.position) @ n) * n)) for o in below]
        # (a halo under a raised claw centre is a ring: one radius, 0.58-0.60 x stone in the test's halo head)
        field = len(below) >= CLAW_OVER_PAVE and np.ptp(lat) > 0.3 * s.d
        # (bracelet heads: 13-20 distinct pits under most false circles, a few at 8-12 stay)
        if len(above) < CLAW_FACES_PAVE and not field:
            out.append(s)
    return out


CLAW_FACES_PAVE, CLAW_OVER_PAVE = 3, 14  # H6's pavé shoulders: 12 under its head


def _facing_front(seats: list[Seat], pts: np.ndarray) -> list[Seat]:
    if len(seats) < 5 or _bore_of(pts) is not None:
        return seats  # a ring's seats are ruled by its finger hole (_in_bore)
    N = np.array([s.normal / np.linalg.norm(s.normal) for s in seats])
    for axis in np.eye(3):
        for sgn in (1.0, -1.0):
            f = sgn * axis
            if (N @ f > 0.3).mean() >= FRONT_SHARE:
                return [s for s, nn in zip(seats, N) if nn @ f >= BACK_COS]
    return seats


# A stone is set to be seen: the line out of its table (from just over the crown, SIGHT_MM or SIGHT_D × stone long,
# whichever is longer) stays clear of metal. Inside a gallery's hollow, under a halo plate, the cones and dimples the
# vote finds have metal right over them (#194, H1's rebuilt gallery: 4 such "seats" 1.6 mm under the plate).
SIGHT_MM, SIGHT_D = 2.5, 1.5
PAVILION_D = 0.43  # a round brilliant's pavilion depth / diameter
SIGHT_HIT = 1.6  # × the cloud's median sample spacing: a surface the sight line crosses has a sample this near


def _in_sight(seat: Seat, tree: cKDTree) -> bool:
    if "spacing" not in _SIGHT:
        q = tree.data[:: max(1, len(tree.data) // 2000)]
        _SIGHT["spacing"] = float(np.median(tree.query(q, k=2)[0][:, 1]))
    h = SIGHT_HIT * _SIGHT["spacing"]
    n = seat.normal / np.linalg.norm(seat.normal)
    t0 = (CROWN_ROOM + 0.08) * seat.d + h
    t = np.arange(t0, t0 + max(SIGHT_MM, SIGHT_D * seat.d), 0.5 * h)
    return not np.isfinite(tree.query(seat.position + t[:, None] * n, distance_upper_bound=h)[0]).any()


_SIGHT: dict = {}


_LAST_BORE: list = []  # [points, their bore]: every seat of one piece asks for the same
HEAD_CONE_DEG = 35.0


def _on_head(pos, normal, pts) -> bool:
    """On a ring: the stone is on the head (within HEAD_CONE_DEG of the head direction, seen from the bore) and
    faces out of it; any other piece: True."""
    sub = pts[:: max(1, len(pts) // 120_000)]
    bore = J.find_bore(sub)
    if bore is None or J.classify_bore(sub, bore) == "other":
        return True
    cf = J.canonical_frame(sub, bore)
    up = cf[1] / np.linalg.norm(cf[1])
    q = np.asarray(pos) - np.asarray(bore["center"], float)
    ang = math.degrees(math.acos(np.clip(q @ up / max(np.linalg.norm(q), 1e-9), -1, 1)))
    return ang < HEAD_CONE_DEG and float(np.asarray(normal) @ up) > math.cos(math.radians(HEAD_CONE_DEG))


def _bore_of(pts: np.ndarray):
    if not _LAST_BORE or _LAST_BORE[0] is not pts:  # holding pts keeps its identity from being reused
        sub = pts[:: max(1, len(pts) // 120_000)]
        bore = J.find_bore(sub)
        _LAST_BORE[:] = [pts, bore if bore is not None and J.classify_bore(sub, bore) != "other" else None]
    return _LAST_BORE[1]


def _in_bore(seat: Seat, pts: np.ndarray) -> bool:
    """A ring's stones never sit in its finger hole or face into it."""
    bore = _bore_of(pts)
    if bore is None:
        return False
    z = np.asarray(bore["axis"], float)
    z /= np.linalg.norm(z)
    q = seat.position - np.asarray(bore["center"], float)
    radial = q - z * (q @ z)
    r = float(np.linalg.norm(radial))
    if r < bore["radius"] + 0.2:
        return True
    # nor does a stone's body reach into it: the culet (PAVILION_D × stone under the girdle) stays outside
    # (#194: H6's rebuilt shank bottom read a 3.5 mm claw stone facing down, its pavilion in the finger hole)
    qc = q - seat.normal / np.linalg.norm(seat.normal) * PAVILION_D * seat.d
    if float(np.linalg.norm(qc - z * (qc @ z))) < bore["radius"]:
        return True
    out = float(seat.normal @ (radial / max(r, 1e-9)))
    # claws stand on the outside of a ring and face away from the finger; a cut seat may face along the finger
    # axis (pavé on the side of a band, out ≈ 0) but never towards the finger (a gallery's windows read as oval
    # cuts facing down and in, out -0.21 to -0.27 on H1's rebuilt gallery)
    return out < (0.5 if seat.kind == "claw" else -0.15)


def match(stones: list[Stone], seats: list[Seat], tol: float = MATCH_TOL) -> tuple[list[int], list[int]]:
    """(indices of seats covered by a stone, indices of empty seats)."""
    if not stones:
        return [], list(range(len(seats)))
    P = np.array([s.position for s in stones], float)
    W = np.array([min(s.dims) for s in stones], float)
    covered, empty = [], []
    for i, s in enumerate(seats):
        d = np.linalg.norm(P - s.position, axis=1)
        j = int(np.argmin(d))
        if d[j] <= tol * max(W[j], s.d):
            covered.append(i)
            continue
        n = s.normal / np.linalg.norm(s.normal)
        q = P - s.position
        ax = q @ n
        lat = np.linalg.norm(q - np.outer(ax, n), axis=1)
        # a pavé stone set below the pit's rim covers it: on the seat's axis, its girdle deeper along the normal
        # (#348: pavedome's 0.87 seat with its 0.8 stone 0.03 off-axis and 0.42 down read as empty)
        size = np.maximum(W, s.d)
        under = (ax <= 0) & (ax >= -SET_DEPTH * size)  # never a stone across the band, behind the metal
        if (under & (lat <= tol * size)).any():
            covered.append(i)
            continue
        # a pit that a placed stone's girdle overlaps by about half its width is that stone's own seat read
        # off-centre: no stone fits there (#348: 0.61 pits 0.394 and 0.402 off 0.8 stones' axes, 0.61 down)
        if (under & ((W + s.d) / 2 - lat >= OWN_SEAT_OVERLAP * s.d)).any():
            continue
        # a pit whose disc runs into a placed stone's girdle cannot hold a stone: it is the gap between touching
        # stones (H2's leaf: a 0.7 "seat" in a triangle of 1.4 stones, 0.8 from their centres), not an empty seat
        near = np.abs(ax) < s.d  # beside the pit, never a stone across the piece on the same line
        # ... and is clearly smaller than the stones it sits between: a pit as large as its neighbours is an empty
        # seat even when tight pavé girdles overlap its disc (#296: after the main merge, a three-stone hole in a
        # 1.5 mm field counted as one empty seat)
        gap = (lat < (W + s.d) / 2 - GAP_OVERLAP * s.d) & (s.d < GAP_SMALLER * W) & near
        if not gap.any():
            empty.append(i)
    return covered, empty


SET_DEPTH = 0.8  # × the stone: how far below a pit's rim point a set stone's girdle may sit along its normal (#348)
OWN_SEAT_OVERLAP = 0.45  # × the pit: the girdle overlap that makes it the placed stone's own seat (#348)
GAP_OVERLAP = 0.2  # × the pit: the overlap with a placed girdle that makes it a gap
GAP_SMALLER = 0.6  # a gap pit is under this × the neighbouring stone (H2: 0.7 in 1.4 stones = 0.5; a 1.0 seat by a 1.5 field = 0.7 is a seat)


OPENING_OVER = 1.6  # × the largest placed stone


def bead_gap(seat: Seat, stones: list[Stone]) -> bool:
    """True when every placed stone within reach of the seat's tips (its radius plus a stone) is pavé-set, and
    there is at least one: the tips are those stones' beads. Only a gap of pavé scale (at most BEAD_GAP_MAX × those
    stones): a missing centre stone ringed by a pavé halo stays an empty seat."""
    P = np.array([s.position for s in stones], float)
    W = np.array([max(s.dims) for s in stones], float)
    near = np.linalg.norm(P - seat.position, axis=1) <= seat.d / 2 + W + BEAD_REACH
    return (bool(near.any()) and all(stones[j].setting == "pave" for j in np.nonzero(near)[0])
            and seat.d <= BEAD_GAP_MAX * W[near].max())


BEAD_GAP_MAX = 2.0  # × the pavé stones round it: wider is a seat of its own (a centre stone in a pavé halo)
BEAD_REACH = 0.3  # mm past a stone's width: the bead between a stone's girdle and the gap's tips


FILL_REACH_MM = 0.3  # ENGINEERING: a detected seat this close to a fill's skin, or inside it, is that fill's cell


# The seats the build cut are written on its metal (seats.read_seats). Where that record is there it is asked first: it
# does not depend on reading the picture's geometry, so no seat of it can be taken for a bead gap, a neighbour's seat or
# a window. The reading of the mesh stays for seats nobody recorded (designer files, uploads).
BACK_COS_HOLE = -0.9  # a read "seat" faces the opposite way to the stone whose light hole it may be the far end of


def _declared(mesh: trimesh.Trimesh, stones: list[Stone]) -> tuple[list[Seat], list[Stone]]:
    """(recorded seats cut in the metal with no stone, the stones that sit in a recorded seat)."""
    record = mesh.metadata.get("seats") or ()
    if not record:
        return [], []
    from bench import gem_fit  # imports much of the engine; a mesh without a record needs none of it

    bare: list[Seat] = []
    for spec, pose in gem_fit.bare_seats(mesh, stones, record, pictures=True):
        _, _, L, W, _ = spec
        at = gem_fit.seat_middle(spec, pose)
        if all(np.linalg.norm(at - s.position) >= 0.5 * W for s in bare):  # one seat may be recorded more than once
            bare.append(Seat("cut", at, pose[:, 2], W, L if L > W else None, pose[:, 0], info={"source": "record"}))
    middles = [(gem_fit.seat_middle(spec, pose), spec[3]) for spec, pose in record]
    seated = [s for s in stones if any(np.linalg.norm(at - s.position) < 0.5 * w for at, w in middles)]
    return bare, seated


PROBE_AT = (.3, .5, .65, .75, .85, .95, 1.1)   # x the read seat's radius, the last ring outside its mouth
FLAT_MM = 0.02  # surface this close to one plane has no bearing in it
OVERLAP = 0.8   # of the two radii together: nearer to a seated stone than this, no stone would fit


def _nothing_cut(seat: Seat, mesh: trimesh.Trimesh) -> bool:
    """True where round a read seat and in it the surface lies on one plane, a light hole through it or not: a seat
    has a bearing. The reader's own mistake (the far mouths of flush stones' holes, a tube's floor)."""
    n = seat.normal / np.linalg.norm(seat.normal)
    x = np.cross(n, (0.0, 1.0, 0.0) if abs(n[1]) < .9 else (1.0, 0.0, 0.0))
    x /= np.linalg.norm(x)
    turn = np.linspace(0, 2 * np.pi, 12, endpoint=False)[:, None]
    ring = np.cos(turn) * x + np.sin(turn) * np.cross(n, x)
    starts = np.vstack([seat.position + .5 * seat.d * f * ring for f in PROBE_AT]) + .6 * n
    dist = rays.first_hit(mesh, starts, np.tile(-n, (len(starts), 1)))[0]
    met = np.isfinite(dist)
    if not met[-len(turn):].all():
        return False
    hit = starts[met] - dist[met][:, None] * n
    hit = hit - hit.mean(0)
    return bool(np.abs(hit @ np.linalg.svd(hit, full_matrices=False)[2][2]).max() <= FLAT_MM)


def _no_room(seat: Seat, seated: list[Stone]) -> bool:
    """True for a read beside a stone in its recorded seat, so near that no stone would fit (the end of a channel past
    its last stone). A read on the stone's own axis is not beside it."""
    n = seat.normal / np.linalg.norm(seat.normal)
    for s in seated:
        axis = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        q = seat.position - np.asarray(s.position, float)
        wide = min(s.dims)
        if np.linalg.norm(q) < OVERLAP * (seat.d + wide) / 2 and np.linalg.norm(q - (q @ axis) * axis) > wide / 4 \
                and float(n @ axis) > 0:
            return True
    return False


def _far_end(seat: Seat, seated: list[Stone], mesh: trimesh.Trimesh) -> bool:
    """True for the open far end of the light hole under a stone that sits in its recorded seat: seen from behind a
    hollow piece it reads as a seat (a dome paved by bench.pave: 14 of them behind 19 stones). It faces the other way,
    is narrower than the stone, and the stone's axis reaches it through no metal."""
    for s in seated:
        axis = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        q = seat.position - np.asarray(s.position, float)
        deep = -float(q @ axis)
        wide = min(s.dims)
        if float(seat.normal @ axis) / np.linalg.norm(seat.normal) < BACK_COS_HOLE and deep > 0 and seat.d < wide \
                and np.linalg.norm(q + deep * axis) < 0.5 * wide \
                and rays.first_hit(mesh, np.asarray(s.position, float)[None], -axis[None])[0][0] > deep:
            return True
    return False


def in_a_link(mesh: trimesh.Trimesh, seats: list[Seat]) -> list[bool]:
    """Which of these seats are the opening of a loose link: a body of its own, one closed loop, with another body running
    through it and clear of it (a chain's links, a jump ring in its eye). No stone sits there. A cup that the shank runs into
    is not clear of it, and a cup by itself has nothing in it: both stay seats."""
    if not seats:
        return []
    bodies = [b for b in shells.split(mesh) if len(b.faces) >= 8]
    if len(bodies) < 2:
        return [False] * len(seats)
    solids, known = {}, {}

    def solid(k):
        if k not in solids:
            solids[k] = S.trimesh_to_manifold(bodies[k])
        return solids[k]

    def inside(hull, points, reach=0.0):
        return (hull.face_normals @ np.atleast_2d(points).T
                - np.einsum("ij,ij->i", hull.face_normals, hull.triangles[:, 0])[:, None] < reach).all(0)

    def loose_link(k) -> bool:
        b, hull = bodies[k], bodies[k].convex_hull
        for j, other in enumerate(bodies):
            if j == k or not other.is_watertight or (other.bounds[0] > b.bounds[1]).any() \
                    or (other.bounds[1] < b.bounds[0]).any() or not inside(hull, other.vertices).any():
                continue
            try:
                if (solid(k) ^ solid(j)).volume() < LINK_TOUCH_MM3:
                    return True
            except ValueError:                       # a body that is no solid proves nothing: the seat stays a seat
                continue
        return False

    def opening_of(s, k) -> bool:
        """The seat lies in this loop and fills it: a small seat on a linked bangle is not the bangle's opening."""
        b = bodies[k]
        if not b.is_watertight or b.euler_number != 0 or max(s.d, s.length or 0.0) < b.extents.max() / 2 \
                or np.linalg.norm(s.position - b.bounds.mean(0)) > b.extents.max() / 2 \
                or not inside(b.convex_hull, s.position, LINK_NEAR_MM)[0]:
            return False
        if k not in known:
            known[k] = loose_link(k)
        return known[k]

    return [any(opening_of(s, k) for k in range(len(bodies))) for s in seats]


LINK_NEAR_MM = 0.15          # a seat is read at its rim, a little over the link's middle
LINK_TOUCH_MM3 = 1e-4        # links that hang in each other may touch; a soldered joint overlaps by far more


def _unwatched(mesh: trimesh.Trimesh, stones: list[Stone]) -> list[int]:
    """The stones that sit in no recorded seat of a mesh that records others: part of its record was lost (a union of
    parts through a plain trimesh drops it), so a seat of that part left empty would not be asked for."""
    record = mesh.metadata.get("seats") or ()
    if not record:
        return []
    from bench import gem_fit
    seen = {k for spec, pose in record for _, k in gem_fit._near(stones, spec, pose)}
    return [k for k in range(len(stones)) if k not in seen]


def fill(mesh: trimesh.Trimesh, stones: list[Stone] | None = None, material: str = "diamond",
         detect: bool = True, seats: list[Seat] | None = None, invent: bool = True, fills=(),
         photo_stones: int | None = None) -> tuple[list[Stone], dict]:
    """The stones to render: the given placements, or (none given) one detected stone per seat. The report counts
    seats found vs stones placed; `empty_seats` > 0 means a seat would render as a bare pit (not catalogue).
    invent=False (a job's own render, #285): never a stone the job did not seat; a detected seat without a
    placement stays empty and fails the render gate (W2: raw Tripo metal got red stones in its pits). fills: the solids
    laid into the metal after casting (enamel, onyx): a cell that holds one is no seat, however like one it looks.
    photo_stones: how many stones the order's photo shows; a count outside the sign-off's tolerance of it is a fault,
    one inside it is said in the report's `count_line`. `faults` in the report are reasons to refuse that name no seat
    (also: a seat record that covers only part of the piece)."""
    stones = list(stones or [])
    faults = []
    said = None
    if photo_stones is not None:
        from final_check import count_line, count_tolerance  # the sign-off's own tolerance; imports much of the engine
        if abs(len(stones) - photo_stones) > count_tolerance(photo_stones):
            faults.append(f"{len(stones)} stones handed over where the photo shows {photo_stones}")
        said = count_line(len(stones), photo_stones)
    detect_ran = bool(seats) or (seats is None and detect)       # seats given, or searched for
    if seats is None:
        seats = detect_seats(mesh) if detect else []
    if len(fills):
        seats = [s for s in seats if not any(trimesh.proximity.signed_distance(f, [s.position])[0] > -FILL_REACH_MM
                                             for f in fills)]
    source = "placements" if stones else "detected" if invent else "none"
    if not stones and invent:
        stones = [s.stone(material) for s in seats]
    covered, empty = match(stones, seats) if stones else ([], list(range(len(seats))))
    openings = []
    if source == "placements":
        # the design's stones are all known (a rebuilt piece): a "seat" far larger than any of them is an opening
        # of the design (H3's butterfly wing loops read as 3.4-5.7 mm seats round its 1.0 mm stones), not a seat
        biggest = max(max(s.dims) for s in stones)
        openings = [i for i in empty if seats[i].d > OPENING_OVER * biggest]
        # a "claw" ringed only by pavé stones is their beads around a gap (#348: pavedome's slit between two tiles,
        # two edge beads each side): a missing pavé stone leaves its cut seat, which reads as `cut`, not `claw`
        openings += [i for i in empty if i not in openings and seats[i].kind == "claw" and bead_gap(seats[i], stones)]
        empty = [i for i in empty if i not in openings]
        links = in_a_link(mesh, [seats[i] for i in empty])     # a bought chain's
        openings += [i for i, link in zip(empty, links) if link]
        empty = [i for i, link in zip(empty, links) if not link]
    if source == "placements" and (lost := _unwatched(mesh, stones)):
        faults.append(f"the mesh's seat record is only partial: stones {', '.join(map(str, lost))} sit in no recorded "
                      "seat, so an empty seat of that part may go unnoticed")
    bare, seated = _declared(mesh, stones)
    openings = [i for i in openings     # a recorded seat is no opening, whatever the search by shape made of it
                if all(np.linalg.norm(s.position - seats[i].position) >= 0.5 * max(s.d, seats[i].d) for s in bare)]
    empty = [i for i in empty if not _far_end(seats[i], seated, mesh) and not _no_room(seats[i], seated)]
    unread = [s for s in bare if all(np.linalg.norm(s.position - seats[i].position) >= 0.5 * max(s.d, seats[i].d)
                                     for i in empty)]     # asked after: a read let go must not take its record along
    missing = [seats[i] for i in empty] + unread
    rep = {"source": source, "seats_found": len(seats) + len(unread), "stones_placed": len(stones),
           "seats_covered": len(covered), "empty_seats": len(missing), "openings": len(openings),
           "empty": [s.to_json() for s in missing][:50],
           "kinds": {k: sum(s.kind == k for s in seats) for k in ("cut", "claw")},
           "sizes_mm": sorted({round(s.d, 2) for s in seats})[:40], "faults": faults,
           **({"count_line": said} if said else {})}
    if not detect_ran and source == "placements" and not mesh.metadata.get("seats"):
        rep["record_line"] = "the piece records no seat: no seat was checked for its stone"
    return stones, rep
