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
from export import Stone

PX_MM = 0.06  # height-field cell: a 0.8 mm melee seat is 13 cells across (judge PIT_PX_MM is 0.08)
DETREND_MM = 1.0  # judge PIT_DETREND_MM
OPEN_MM = 1.0  # beads and claw tips narrower than this are opened away before the form is taken
# (sigma, open, close) of the form per pass: a fine pass for melee next to tall neighbours (a halo round a raised
# centre head), a coarse one for centre cups and bezels up to 12 mm
SCALES = ((0.4, OPEN_MM, 3.0), (DETREND_MM, OPEN_MM, 0.0))
PIT_DEPTH_MM = 0.15  # a seat is at least this deep below its spill level
PIT_DYNAMIC_MM = 0.1
BASIN_MM = 0.02  # a cell belongs to a seat's basin when it is this far below the spill level
SEAT_D_MM = (0.6, 12.0)  # stone sizes a seat may hold (melee to a large centre)
RIM_COVER_DEG = 250.0  # the rim must close around the seat (a raised centre head may hide part of a halo seat's rim)
RIM_BAND_MM = 0.12  # rim cells lie within this of the opening's spill level
RIM_RESIDUAL = 0.16  # circle-fit RMS / radius
RIM_ELONG = 1.4  # rim ellipse axis ratio above which the seat is fancy (oval) rather than round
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

TIP_HEIGHT_MM = 0.7  # a claw tip stands at least this far above the 2 mm form
TIP_DETREND_MM = 2.0
TIP_MAX_D_MM = 1.6  # a tip's top (G > peak - 0.3) fits in this circle; beads and claws, not ridges
CLAW_R_MM = (0.9, 6.5)  # tip circle radius
CLAW_MAX_GAP_DEG = 150.0
# claw tips → stone: the tips stand prong_height over the seat and lean on the girdle (seats.prong_head); calibrated
# on seats.prong_head heads
CLAW_STONE_RATIO = 1.0  # stone d = 2 R_tips × this − TIP_INSET × prong d
TIP_INSET = 0.55
CLAW_GIRDLE_DROP = 0.162 + 0.12  # × stone + CLAW_GIRDLE_MM: tips over the girdle (crown + overhang)
CLAW_GIRDLE_MM = 0.25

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
    hit = [len(tree.query_ball_point(p, r)) > 0 for p in probe]
    return 1.0 - float(np.mean(hit))


# ---------------------------------------------------------------------------------------------------------
# Cut seats
# ---------------------------------------------------------------------------------------------------------

def _why(fd, reason, **kw):
    if DEBUG is not None:
        DEBUG.append({"field": fd.name, "reason": reason, **{k: round(float(v), 3) for k, v in kw.items()}})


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
        out.append(Seat("cut", girdle, nrm, dw, L, xdir, score=room - res / r,
                        info={"field": fd.name, "rim_residual": round(res / r, 3), "room": round(room, 2)}))
    return out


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
                inl = np.nonzero((np.abs(rad - r) < 0.12 * r + 0.1) & (np.abs(h) < 0.2 * r + 0.15))[0]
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
        if _max_gap_deg(ang) > CLAW_MAX_GAP_DEG or res > 0.12 * r + 0.08:
            continue
        pd = float(np.median(D[list(inl)]))
        d = CLAW_STONE_RATIO * 2 * r - TIP_INSET * pd
        L, xdir = None, None
        if len(P) >= 5:
            major, minor, mdir = _ellipse_axes(xy)
            if major / max(minor, 1e-9) > 1.12:
                d = CLAW_STONE_RATIO * minor - TIP_INSET * pd
                L = CLAW_STONE_RATIO * major - TIP_INSET * pd
                xdir = mdir @ basis
        if not SEAT_D_MM[0] <= d <= SEAT_D_MM[1]:
            continue
        tip_plane = c + cc @ basis
        girdle = tip_plane - (CLAW_GIRDLE_DROP * d + CLAW_GIRDLE_MM) * nrm
        room = _room(tree, pts, girdle + 0.12 * d * nrm, nrm, d, below=0.25, radius=0.3, start=0.0)
        if room < 0.65:
            continue
        heads.append(Seat("claw", girdle, nrm, d, L, xdir, score=len(P) + room,
                          info={"tips": len(P), "tip_d_mm": round(pd, 3), "room": round(room, 2)}))
    return heads


# ---------------------------------------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------------------------------------

def _dedupe(seats: list[Seat]) -> list[Seat]:
    """One seat per place: cut seats seen in several fields, and claw circles through the beads of a cut seat."""
    seats = sorted(seats, key=lambda s: (s.kind != "claw", -s.score))
    kept: list[Seat] = []
    for s in sorted(seats, key=lambda s: -s.d):
        clash = False
        for k in kept:
            dist = np.linalg.norm(k.position - s.position)
            if dist < 0.5 * max(k.d, s.d) or (dist < 0.5 * (k.d + s.d) - 0.05 and abs(k.normal @ s.normal) > 0.7):
                clash = True
                break
        if not clash:
            kept.append(s)
    return kept


def detect_seats(mesh: trimesh.Trimesh, n_points: int | None = None, claws: bool = True) -> list[Seat]:
    """Every stone seat on a metal mesh (mm), see the module docstring."""
    area = float(mesh.area)
    n = n_points or int(np.clip(area / (PX_MM * PX_MM) * 6, 400_000, 6_000_000))
    pts, _ = J.sample_surface(mesh, n)
    tree = cKDTree(pts[:: max(1, len(pts) // 1_500_000)])
    seats: list[Seat] = []
    tips = []
    for fd in _fields(pts):
        for sc in SCALES:
            seats += _cut_seats(fd, tree, pts, scale=sc)
        if claws:
            tips += _tips(fd)
    if claws:
        seats += _claw_heads(tips, tree, pts, pts.mean(0))
    return _dedupe(seats)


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
        (covered if d[j] <= tol * max(W[j], s.d) else empty).append(i)
    return covered, empty


def fill(mesh: trimesh.Trimesh, stones: list[Stone] | None = None, material: str = "diamond",
         detect: bool = True, seats: list[Seat] | None = None) -> tuple[list[Stone], dict]:
    """The stones to render: the given placements, or (none given) one detected stone per seat. The report counts
    seats found vs stones placed; `empty_seats` > 0 means a seat would render as a bare pit (not catalogue)."""
    stones = list(stones or [])
    if seats is None:
        seats = detect_seats(mesh) if detect else []
    source = "placements" if stones else "detected"
    if not stones:
        stones = [s.stone(material) for s in seats]
    covered, empty = match(stones, seats)
    rep = {"source": source, "seats_found": len(seats), "stones_placed": len(stones),
           "seats_covered": len(covered), "empty_seats": len(empty),
           "empty": [seats[i].to_json() for i in empty][:50],
           "kinds": {k: sum(s.kind == k for s in seats) for k in ("cut", "claw")},
           "sizes_mm": sorted({round(s.d, 2) for s in seats})[:40]}
    return stones, rep
