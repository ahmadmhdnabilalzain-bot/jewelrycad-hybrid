"""Track F (issue #293, analysis/FULL_CAD.md): measure the reference like a designer reads a sketch.

The Tripo mesh is a 3D SKETCH (ledger #59): about "30 to 40% of the shape" is right, "the rest is just random
lines". This module never smooths or delivers it; it only reads numbers off it, each with how far it can be
trusted, for the design intent (engine/cad/intent.py, track H) and the builders (tracks B-E):

- `profile`: the band around the finger, per angle θ about the finger axis (θ = 0 the head, ±180 the bottom,
  +90 the +X side): inner and outer radius, section height T, axial width W, axial centre, strands at the bore.
  The same measurement runs on the designer files (tools/design_grammar_learn.py), so the intent compares like
  with like.
- `head`: the head sector (the detect_head rule of engine/shank.py), its height above the finger and footprint.
- `arms`: the shank's separate wires as paths from the bottom up to the head (split, bypass, wrap, rope pairs).
- `silhouettes`: front / side / top outlines (mm polylines) and how many through-holes each view shows.
- `symmetry`: left-right (x = 0) and front-back (y = 0) mirror scores.
- `stones`: stone centres, table normals and sizes, also where Tripo melted a stone into metal: a flat plate
  (W2, release demo-web-inputs: ten pink ovals became flat gold plates), a pit (an empty seat), or a stone the
  photo shows by colour that the mesh lost entirely (back-projected through the photo-matched pose,
  engine/photo_map.py). The DesignSpec's stone groups decide how many are kept; mirror symmetry completes the
  hidden side.

Frame: types.FRAME (bore at the origin, finger axis Y, head +Z, mm). The mesh is expected already canonical and
scaled to the ordered ID (job.step_canonicalise). Deterministic; no network, no Tripo calls.

    f = fit(ref)                 # ref: cad.types.Ref (mesh, photo, spec, id_mm)
    f.to_dict()                  # JSON
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np

BIN_DEG = 5.0
STRAND_GAP_MM = 0.4      # engine/shank.py shank_profile: strands split at > 0.4 mm along the axis
SAMPLE_SPACING_MM = 0.08  # surface sample spacing for the profile and the stones
MAX_SAMPLES = 400_000
FLAT_DOT = 0.985         # normals of two samples of one flat patch (a melted table) agree this well
FLAT_SHARE = 0.92        # share of a sample's coplanar neighbours (within rho) that must agree: flat
NEIGHBOURS_SPACING = 6.0   # samples across a flatness radius (bounds the pair count)
PLANE_TOL = 0.05         # mm off a sample's tangent plane that still counts as its own sheet
LINK_DOT = 0.97          # neighbouring flat samples join one patch when their normals agree this well
PATCH_FILL = (0.55, 1.35)  # patch area / its fitted ellipse: a stone outline is a filled oval
CREASE_CORE = 0.05        # stone cores: crease depth under 5 % of the stone width
CREASE_EDGE = 0.12        # a stone grows out to creases this deep (x stone width)
STEP_UP_MAX = 0.1         # a stone is a bump: at most 10 % of its border may climb 0.05 stone above its core
TABLE_RADIAL = 0.6       # a melted table's normal vs the outward radial direction (cos): cluster stones tilt, flanks fail
SIZE_TOL_LOG = 0.45      # stone size vs the reading: score exp(-(ln ratio / tol)^2)
SCALE_RANGE = (0.5, 2.5)  # consensus scale of the sketch's stones vs the reading's
MIN_STONE_SCORE = 0.15    # a candidate below this after assign is not a stone
SCALE_PRIOR = 0.5         # prior on that scale: exp(-(ln k / 0.5)^2)
MIRROR_TOL_FRAC = 0.02   # mirror score: share of samples whose mirror lands within 2 % of the ID of the surface


# ---------------------------------------------------------------------------------------------------------
# Result types (plain data, JSON via to_dict)
# ---------------------------------------------------------------------------------------------------------

@dataclass
class Profile:
    """Per θ bin (deg, bin centres). NaN where the bin has no metal (an open shank's gap)."""
    theta: list
    r_in: list
    r_out: list
    t: list
    w: list
    y_mid: list
    strands: list
    r0: float  # the bore radius (ID / 2)

    def at(self, key: str, theta_deg: float) -> float:
        """Value of `key` at an angle, linearly interpolated, circular, NaN-aware."""
        th = np.asarray(self.theta, float)
        v = np.asarray(getattr(self, key), float)
        ok = np.isfinite(v)
        if not ok.any():
            return float("nan")
        x = np.r_[th[ok] - 360, th[ok], th[ok] + 360]
        return float(np.interp(((theta_deg + 180) % 360) - 180, x, np.r_[v[ok], v[ok], v[ok]]))

    def bottom(self, key: str, half_deg: float = 30.0) -> float:
        th = np.asarray(self.theta, float)
        v = np.asarray(getattr(self, key), float)[np.abs(th) >= 180 - half_deg]
        return float(np.nanmedian(v)) if np.isfinite(v).any() else float("nan")


@dataclass
class Arm:
    """One wire of the shank, followed from the bottom toward the head on one side (side +1: θ > 0, -1: θ < 0).
    Per sample: θ, axial centre y, axial width w, section height t, mean radius."""
    side: int
    theta: list
    y: list
    w: list
    t: list
    r: list

    @property
    def span_deg(self) -> float:
        return float(np.ptp(self.theta)) if len(self.theta) > 1 else 0.0


@dataclass
class Head:
    left_deg: float      # extent toward +X (θ > 0)
    right_deg: float     # extent toward -X
    top_mm: float        # highest point above the finger (z_max - r0)
    width_x_mm: float    # footprint across the finger (X)
    width_y_mm: float    # footprint along the finger (Y)
    bottom_t_mm: float   # band T at the bottom (the reference for "head-ish")


@dataclass
class StoneFit:
    shape: str
    size_mm: tuple       # (d,) or (L, W)
    position: tuple      # girdle/table centre, FRAME
    direction: tuple     # table normal
    x_axis: tuple | None
    source: str          # plate | pit | photo | mirror | plate+photo ...
    score: float         # 0..1, how sure
    group: int | None = None   # index into spec.stones
    visible: bool | None = None  # on the photo (None: no photo)


@dataclass
class Fit:
    id_mm: float
    profile: Profile
    head: Head
    arms: list
    silhouettes: dict
    symmetry: dict
    stones: list
    photo: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    stone_scale: float = 1.0  # the sketch's stones over the reading's sizes (fit.assign): how far off its scale is

    def to_dict(self) -> dict:
        return _jsonable(asdict(self))

    @classmethod
    def from_dict(cls, d: dict) -> "Fit":
        """A Fit back from to_dict's JSON (a stored <key>.fit.json): what the sketch gave, without the sketch
        (to_dict wrote NaN as null; the profile reads them back as NaN)."""
        nan = lambda xs: [float("nan") if x is None else x for x in xs]  # noqa: E731
        pr = d["profile"]
        prof = Profile(**{k: (nan(v) if isinstance(v, list) else v) for k, v in pr.items()})
        return cls(id_mm=d["id_mm"], profile=prof, head=Head(**d["head"]), arms=[Arm(**a) for a in d["arms"]],
                   silhouettes=d.get("silhouettes") or {}, symmetry=d.get("symmetry") or {},
                   stones=[StoneFit(**{**s, "size_mm": tuple(s["size_mm"]), "position": tuple(s["position"]),
                                       "direction": tuple(s["direction"]),
                                       "x_axis": tuple(s["x_axis"]) if s.get("x_axis") else None})
                           for s in d["stones"]],
                   photo=d.get("photo") or {}, notes=d.get("notes") or [], stone_scale=d.get("stone_scale", 1.0))

    def arms_at(self, theta_deg: float) -> int:
        """How many arms cross this angle (θ > 0 the +X side)."""
        return sum(1 for a in self.arms if min(a.theta) - BIN_DEG / 2 <= theta_deg <= max(a.theta) + BIN_DEG / 2)


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else round(float(o), 4)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    return o


# ---------------------------------------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------------------------------------

def samples(mesh, spacing: float = SAMPLE_SPACING_MM, cap: int = MAX_SAMPLES, seed: int = 0):
    """Area-uniform surface points and face normals, about one per spacing²."""
    n = int(min(cap, max(20_000, mesh.area / spacing ** 2)))
    rng = np.random.default_rng(seed)
    area = mesh.area_faces
    fi = rng.choice(len(area), size=n, p=area / area.sum())
    r1, r2 = rng.random(n), rng.random(n)
    s = np.sqrt(r1)
    w = np.stack([1 - s, s * (1 - r2), s * r2], 1)
    pts = np.einsum("ni,nij->nj", w, mesh.triangles[fi])
    return pts, np.asarray(mesh.face_normals[fi], float), float(mesh.area) / n


def polar(pts):
    """θ (deg, 0 = +Z head, +90 = +X), radius about the finger axis Y, axial y."""
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    return np.degrees(np.arctan2(x, z)), np.hypot(x, z), y


def estimate_id(pts) -> float:
    """Bore diameter when none is given: twice the low percentile of the radius of the bottom half's samples."""
    th, r, _ = polar(pts)
    bot = np.abs(th) > 120
    return 2 * float(np.percentile(r[bot] if bot.sum() > 100 else r, 2))


# ---------------------------------------------------------------------------------------------------------
# The band around the finger
# ---------------------------------------------------------------------------------------------------------

def _intervals(y, gap):
    """Axial runs of material: (lo, hi, index array) split where sorted y jumps by more than gap."""
    o = np.argsort(y)
    ys = y[o]
    cut = np.flatnonzero(np.diff(ys) > gap)
    starts, ends = np.r_[0, cut + 1], np.r_[cut + 1, len(ys)]
    return [(float(ys[a]), float(ys[b - 1]), o[a:b]) for a, b in zip(starts, ends)]


def profile(pts, id_mm: float, bin_deg: float = BIN_DEG) -> Profile:
    th, r, y = polar(pts)
    r0 = id_mm / 2
    nb = int(round(360 / bin_deg))
    k = np.clip(((th + 180) / bin_deg).astype(int), 0, nb - 1)
    out = {key: np.full(nb, np.nan) for key in ("r_in", "r_out", "w", "y_mid")}
    strands = np.zeros(nb, int)
    for b in range(nb):
        sel = k == b
        if sel.sum() < 5:
            continue
        rb, yb = r[sel], y[sel]
        out["r_in"][b], out["r_out"][b] = rb.min(), rb.max()
        lo, hi = np.percentile(yb, [0.5, 99.5])
        out["w"][b], out["y_mid"][b] = hi - lo, 0.5 * (hi + lo)
        strands[b] = len(_intervals(yb[rb < rb.min() + 0.5], STRAND_GAP_MM))
    centers = -180 + bin_deg * (np.arange(nb) + 0.5)
    return Profile(theta=centers.tolist(), r_in=out["r_in"].tolist(), r_out=out["r_out"].tolist(),
                   t=(out["r_out"] - out["r_in"]).tolist(), w=out["w"].tolist(), y_mid=out["y_mid"].tolist(),
                   strands=strands.tolist(), r0=r0)


def head_sector(prof: Profile, pts) -> Head:
    """engine/shank.py detect_head's rule on this profile: the head is where metal (within ±5 deg) rises above
    max(1.5 T, T + 0.8) over the bore, T the bottom section; walked out from θ = 0 until 3 bins miss."""
    from scipy.ndimage import maximum_filter1d
    th = np.asarray(prof.theta)
    bd = float(th[1] - th[0])
    r_out = np.nan_to_num(np.asarray(prof.r_out), nan=-np.inf)
    tb = prof.bottom("t")
    tb = tb if math.isfinite(tb) else 1.0
    thr = prof.r0 + max(1.5 * tb, tb + 0.8)
    win = maximum_filter1d(r_out, size=2 * int(round(5 / bd)) + 1, mode="wrap")
    headish = win > thr
    nb = len(th)
    i0 = int(np.argmin(np.abs(th)))

    def walk(sign):
        last, miss = 0.0, 0
        for j in range(nb // 2):
            i = (i0 + sign * j) % nb
            if headish[i]:
                last, miss = abs(th[i]) + bd / 2, 0
            else:
                miss += 1
                if miss >= 3:
                    break
        return float(min(last, 150.0))
    left, right = walk(+1), walk(-1)
    thp, r, y = polar(pts)
    sel = (thp <= max(left, bd)) & (thp >= -max(right, bd)) & (r > prof.r0 + 0.3)
    hp = pts[sel] if sel.sum() > 10 else pts[np.abs(thp) < 20]
    return Head(left_deg=left, right_deg=right, top_mm=float(pts[:, 2].max() - prof.r0),
                width_x_mm=float(np.ptp(hp[:, 0])), width_y_mm=float(np.ptp(hp[:, 1])), bottom_t_mm=float(tb))


def arms(pts, prof: Profile, head: Head, bin_deg: float = BIN_DEG, min_w: float = 0.25) -> list[Arm]:
    """The shank's wires, tracked bin by bin from the bottom (θ = ±180) up to the head edge on each side. In each
    bin the material splits into axial runs (gap > 0.4 mm); a run joins the arm it overlaps most, else it starts
    a new arm (a split), and an arm with no run ends (a merge or an open end)."""
    th, r, y = polar(pts)
    out = []
    for side, edge in ((+1, head.left_deg), (-1, head.right_deg)):
        stops = np.arange(180 - bin_deg / 2, max(edge, 5.0), -bin_deg)
        active, done = [], []
        for c in stops:
            a = side * c
            sel = np.abs(((th - a + 180) % 360) - 180) <= bin_deg / 2
            runs = []
            if sel.sum() >= 5:
                ys, rs = y[sel], r[sel]
                for lo, hi, idx in _intervals(ys, STRAND_GAP_MM):
                    if hi - lo >= min_w and len(idx) >= 5:
                        runs.append((lo, hi, float(np.ptp(rs[idx])), float(np.mean(rs[idx]))))
            used = set()
            nxt = []
            for arm in active:
                ylo, yhi = arm.y[-1] - arm.w[-1] / 2, arm.y[-1] + arm.w[-1] / 2
                best, bo = None, 0.0
                for j, (lo, hi, _, _) in enumerate(runs):
                    ov = min(hi, yhi) - max(lo, ylo)
                    if j not in used and ov > bo:
                        best, bo = j, ov
                if best is None:
                    done.append(arm)
                    continue
                used.add(best)
                lo, hi, t, rm = runs[best]
                arm.theta.append(float(a)), arm.y.append((lo + hi) / 2), arm.w.append(hi - lo)
                arm.t.append(t), arm.r.append(rm)
                nxt.append(arm)
            for j, (lo, hi, t, rm) in enumerate(runs):
                if j not in used:
                    nxt.append(Arm(side, [float(a)], [(lo + hi) / 2], [hi - lo], [t], [rm]))
            active = nxt
        out += done + active
    return [a for a in out if len(a.theta) >= 3]


# ---------------------------------------------------------------------------------------------------------
# Silhouettes and symmetry
# ---------------------------------------------------------------------------------------------------------

VIEWS = {"front": (0, 2), "side": (1, 2), "top": (0, 1)}  # front: along Y (X right, Z up); side: along X; top: down Z


def silhouette(pts, axes, px: float = 0.1, tol: float = 0.05) -> dict:
    """Outer outline (mm polyline, simplified to tol) and the count of enclosed holes of a projection."""
    from scipy import ndimage
    from shapely.geometry import Polygon
    from skimage import measure
    p = pts[:, axes]
    lo = p.min(0) - 3 * px
    ij = np.floor((p - lo) / px).astype(int)
    img = np.zeros(ij.max(0) + 4, bool)
    img[ij[:, 0], ij[:, 1]] = True
    img = ndimage.binary_closing(img, iterations=2) | img
    filled = ndimage.binary_fill_holes(img)
    holes = ndimage.label(filled & ~img)[0]
    hole_areas = np.bincount(holes.ravel())[1:] * px * px
    cs = measure.find_contours(filled.astype(float), 0.5)
    if not cs:
        return {"outline": [], "holes": 0, "area_mm2": 0.0}
    c = max(cs, key=len) * px + lo
    poly = Polygon(c).simplify(tol)
    xy = np.asarray(poly.exterior.coords) if not poly.is_empty else c
    return {"outline": np.round(xy, 3).tolist(), "holes": int((hole_areas > 0.5).sum()),
            "area_mm2": round(float(filled.sum() * px * px), 3),
            "bbox": np.round(np.r_[p.min(0), p.max(0)], 3).tolist()}


def mirror_score(pts, axis: int, id_mm: float, n: int = 40_000, seed: int = 0) -> float:
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed)
    p = pts[rng.choice(len(pts), size=min(n, len(pts)), replace=False)]
    q = p.copy()
    q[:, axis] *= -1
    d, _ = cKDTree(p).query(q)
    return float((d < MIRROR_TOL_FRAC * id_mm).mean())


# ---------------------------------------------------------------------------------------------------------
# Stones
# ---------------------------------------------------------------------------------------------------------

def expected_stones(spec, id_mm: float) -> list[dict]:
    """Per stone group of the reading: the stone's expected width / length in mm (size_rel x ID for rings,
    size_mm_est otherwise; length from the cut's usual ratio), count, shape."""
    ratio = {"oval": 1.4, "pear": 1.6, "marquise": 2.0, "emerald": 1.4, "cushion": 1.15, "radiant": 1.3,
             "baguette": 2.5}
    out = []
    for i, g in enumerate(getattr(spec, "stones", []) or []):
        w = (g.size_rel * id_mm) if (g.size_rel and g.size_ref == "finger_id") else g.size_mm_est
        if not w:
            continue
        out.append({"group": i, "shape": g.shape, "count": int(g.count), "w": float(w),
                    "l": float(w) * ratio.get(g.shape, 1.0), "role": g.role, "setting": g.setting})
    return out


def _flat_patches(pts, nrm, rho, area_per_pt, region):
    """Connected flat patches among the samples in `region`: a sample is flat when nearly all its coplanar
    neighbours within rho share its normal; flat neighbours with agreeing normals join."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    idx = np.flatnonzero(region)
    want = area_per_pt / (rho / NEIGHBOURS_SPACING) ** 2  # keep about NEIGHBOURS_SPACING samples across rho
    if want < 1.0:  # a large stone's rho over a dense cloud: thin it, or the pair list runs out of memory
        idx = np.random.default_rng(0).choice(idx, size=max(1, int(len(idx) * want)), replace=False)
        area_per_pt /= want
    if len(idx) < 50:
        return []
    P, N = pts[idx], nrm[idx]
    tree = cKDTree(P)
    pairs = tree.query_pairs(rho, output_type="ndarray")
    if len(pairs) == 0:
        return []
    n = len(P)
    i, j = np.r_[pairs[:, 0], pairs[:, 1]], np.r_[pairs[:, 1], pairs[:, 0]]
    # judge each sample by the neighbours on its own sheet (within PLANE_TOL of its tangent plane): a step down to
    # the metal around a plate is not part of the plate, the plate's own rim wall is
    on = np.abs(np.einsum("ij,ij->i", P[j] - P[i], N[i])) < PLANE_TOL
    aligned = on & (np.einsum("ij,ij->i", N[i], N[j]) > FLAT_DOT)
    n_on = np.bincount(i[on], minlength=n)
    flat = (np.bincount(i[aligned], minlength=n) >= FLAT_SHARE * np.maximum(n_on, 1)) & (n_on >= 8)
    near = tree.query_pairs(2.5 * math.sqrt(area_per_pt), output_type="ndarray")
    keep = flat[near[:, 0]] & flat[near[:, 1]] & (np.einsum("ij,ij->i", N[near[:, 0]], N[near[:, 1]]) > LINK_DOT)
    e = near[keep]
    G = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    _, lab = connected_components(G, directed=False)
    out = []
    for c in np.unique(lab[flat]):
        m = np.flatnonzero((lab == c) & flat)
        if len(m) >= 30:
            out.append((P[m], N[m], len(m) * area_per_pt))
    return out


def _ellipse(P, N):
    """Centre, unit normal, (L, W) full axes, length axis of a filled planar patch (2 sigma = semi-axis)."""
    c = P.mean(0)
    nz = N.mean(0)
    nz /= np.linalg.norm(nz)
    u = np.cross(nz, [0.0, 1.0, 0.0] if abs(nz[1]) < 0.9 else [1.0, 0.0, 0.0])
    u /= np.linalg.norm(u)
    v = np.cross(nz, u)
    q = np.c_[(P - c) @ u, (P - c) @ v]
    ev, evec = np.linalg.eigh(np.cov(q.T))
    L, W = 4 * math.sqrt(max(ev[1], 1e-12)), 4 * math.sqrt(max(ev[0], 1e-12))
    ax = evec[0, 1] * u + evec[1, 1] * v
    return c, nz, (L, W), ax / np.linalg.norm(ax)


def _shape_of(L, W, hint=None):
    a = L / max(W, 1e-9)
    if hint in ("oval", "pear", "marquise", "cushion", "emerald", "radiant", "baguette") and a >= 1.1:
        return hint
    if hint in ("round", "princess", "asscher", "cabochon", "heart", "trillion") and a < 1.25:
        return hint
    return "round" if a < 1.15 else "oval" if a < 1.75 else "marquise"


def _size_score(L, W, exp):
    if exp is None:
        return 0.5
    return math.exp(-(math.log(W / exp["w"]) / SIZE_TOL_LOG) ** 2 - 0.5 * (math.log(L / exp["l"]) / SIZE_TOL_LOG) ** 2)


def plate_stones(pts, nrm, area_per_pt, prof: Profile, head: Head, exp: list[dict]) -> list[StoneFit]:
    """Stones Tripo melted into flat metal plates: flat filled ovals above the band, facing out. Scored by shape
    only (fill); `assign` matches their sizes to the reading."""
    th, r, _ = polar(pts)
    outward = np.einsum("ij,ij->i", nrm, pts / np.maximum(np.linalg.norm(pts, axis=1), 1e-9)[:, None]) > 0.2
    tb = head.bottom_t_mm
    region = outward & (r > prof.r0 + 0.5 * tb)
    sizes = [e["w"] for e in exp] or [0.07 * 2 * prof.r0]
    found = []
    for rho_w in sorted({round(max(0.2, 0.22 * w), 3) for w in sizes}):
        for P, N, area in _flat_patches(pts, nrm, rho_w, area_per_pt, region):
            c, n, (L, W), ax = _ellipse(P, N)
            fill = area / (math.pi * L * W / 4)
            radial = np.array([c[0], 0.0, c[2]]) / max(math.hypot(c[0], c[2]), 1e-9)
            if not PATCH_FILL[0] <= fill <= PATCH_FILL[1] or W < 0.2 * min(sizes) or n @ radial < TABLE_RADIAL:
                continue  # a table faces out from the finger; the flat flank of a block or a gallery does not
            found.append(StoneFit("round", (round(L, 3), round(W, 3)), tuple(np.round(c, 4)), tuple(np.round(n, 4)),
                                  tuple(np.round(ax, 4)), "plate", round(min(1.0, 1.2 - abs(1 - fill)), 3)))
    return found


def outer_map(pts, r_ref: float, px: float):
    """The outer surface unrolled around the finger: image over (y, s = θ·r_ref) of the largest radius, NaN where
    there is no metal. Returns (image, y0, s0)."""
    th, r, y = polar(pts)
    s = np.radians(th) * r_ref
    y0, s0 = y.min() - 2 * px, -math.pi * r_ref - 2 * px
    iy = ((y - y0) / px).astype(int)
    js = ((s - s0) / px).astype(int)
    img = np.full((iy.max() + 3, int(2 * math.pi * r_ref / px) + 5), -np.inf)
    np.maximum.at(img, (iy, js), r)
    img[~np.isfinite(img)] = np.nan
    return img, y0, s0


def relief_stones(pts, nrm, prof: Profile, head: Head, exp: list[dict]) -> list[StoneFit]:
    """Stones as a designer reads them off a sketch: the raised ovals of the outer surface, whatever Tripo made of
    them (a faceted stone, a soft dome, a flat plate). On the unrolled outer height map (outer_map):
    1. prongs and beads are opened away (a disk of a quarter stone);
    2. the valleys between stones are the black top-hat of that surface at 0.4 stone (narrow creases);
    3. the stone cores are the crease-free parts, opened by 0.3 stone so wires and shank strips fall away;
    4. each core floods back out to its valley lines (watershed on the crease depth), and its outermost 3D samples
       give the centre, the table normal and the size (L, W), which must be a filled oval of the reading's size."""
    from scipy import ndimage
    from skimage import measure, morphology, segmentation
    r_ref = prof.r0 + head.bottom_t_mm
    out = []
    th_all, r_all, y_all = polar(pts)
    for w in sorted({round(e["w"], 2) for e in exp}):
        px = float(np.clip(w / 25, 0.03, 0.12))
        img, y0, s0 = outer_map(pts, r_ref, px)
        valid = np.isfinite(img)
        filled = ndimage.grey_closing(np.where(valid, img, np.nanmin(img)), size=3)  # sample gaps
        disk = lambda f: morphology.disk(max(1, int(round(f * w / px))))  # noqa: E731
        surf = ndimage.gaussian_filter(ndimage.grey_opening(filled, footprint=disk(0.25)), 1.0)
        crease = ndimage.grey_closing(surf, footprint=disk(0.4)) - surf
        cores = ndimage.binary_opening(valid & (crease < CREASE_CORE * w), structure=disk(0.3))
        markers, n = ndimage.label(cores)
        if n == 0:
            continue
        grown = segmentation.watershed(crease, markers, mask=valid & (crease < CREASE_EDGE * w))
        iy = ((y_all - y0) / px).astype(int)
        js = ((np.radians(th_all) * r_ref - s0) / px).astype(int)
        top = r_all >= img[iy, js] - 0.08 * w  # the outer sheet, not the gallery under it
        lab_at = grown[iy, js]
        for p in measure.regionprops(grown):
            sel = top & (lab_at == p.label)
            reg = grown == p.label
            # a stone is a bump: its border never climbs above its core (a ledge beside a stone climbs the
            # stone's wall on one side)
            core = ndimage.binary_erosion(reg, iterations=max(1, int(0.12 * min(p.bbox[2] - p.bbox[0], p.bbox[3] - p.bbox[1]))))
            bnd = reg & ~ndimage.binary_erosion(reg, iterations=2)
            higher = 0.0
            if core.any() and bnd.any():  # against the region's own tilt: a stone on a dome's slope is still a bump
                rr, cc = np.nonzero(reg)
                A = np.c_[rr, cc, np.ones(len(rr))]
                pl = np.linalg.lstsq(A, surf[rr, cc], rcond=None)[0]
                res = np.zeros_like(surf)
                res[rr, cc] = surf[rr, cc] - A @ pl
                higher = float((res[bnd] > res[core].mean() + 0.05 * w).mean())
            if higher > STEP_UP_MAX:
                _why(f"relief region {p.label}: {higher:.0%} of its border climbs above its core")
                continue
            if p.solidity < 0.8 or sel.sum() < 30:
                _why(f"relief region {p.label}: solidity {p.solidity:.2f}, {sel.sum()} samples")
                continue
            c, nz, (L, W), ax = _ellipse(pts[sel], nrm[sel])
            _why(f"relief region {p.label}: c {np.round(c, 1)} n {np.round(nz, 2)} L {L:.2f} W {W:.2f}")
            if nz @ np.array([c[0], 0.0, c[2]]) / max(math.hypot(c[0], c[2]), 1e-9) < TABLE_RADIAL:
                continue
            flat = float((nrm[sel] @ nz > FLAT_DOT).mean())
            out.append(StoneFit("round", (round(L, 3), round(W, 3)), tuple(np.round(c, 4)), tuple(np.round(nz, 4)),
                                tuple(np.round(ax, 4)), "plate" if flat > 0.8 else "dome", round(float(p.solidity), 3)))
    return out


WHY = []  # debugging trail of rejected candidates (tests and tools read it; cleared by fit())


def _why(msg):
    if len(WHY) < 500:
        WHY.append(msg)


def _dedupe(stones: list[StoneFit]) -> list[StoneFit]:
    """Keep the best of candidates whose centres fall within half the smaller stone's width."""
    keep = []
    for s in sorted(stones, key=lambda s: -s.score):
        if all(np.linalg.norm(np.subtract(s.position, k.position)) > 0.5 * min(min(s.size_mm), min(k.size_mm))
               for k in keep):
            keep.append(s)
    return keep


def assign(cands: list[StoneFit], exp: list[dict]) -> float:
    """Match candidate sizes to the reading's groups. A Tripo sketch is often off in scale (W2: its bore came out
    squashed, so the head and its stones are 1.9x the photo's proportion to the finger), so sizes are compared
    after one consensus scale k (mesh mm per reading mm): the k, among the candidates' own ratios, that best
    explains them, with a prior toward 1. Sets each candidate's group, shape and score (shape quality x size
    match at k); returns k."""
    if not exp or not cands:
        return 1.0

    def fit_at(c, k):
        L, W = (c.size_mm * 2)[:2] if len(c.size_mm) == 1 else c.size_mm
        return max(((c.score * _size_score(L / k, W / k, e), e) for e in exp), key=lambda x: x[0])
    # the scale is the mesh's own (domes, plates): photo blobs are foreshortened and noisy, they only follow it
    voters = [c for c in cands if c.source != "photo"]
    voters = voters if len(voters) >= 3 else cands
    ks = {1.0} | {round(float(np.clip(min(c.size_mm) / e["w"], *SCALE_RANGE)), 3) for c in voters for e in exp}
    k = max(sorted(ks), key=lambda k: math.exp(-(math.log(k) / SCALE_PRIOR) ** 2) * sum(fit_at(c, k)[0] for c in voters))
    for c in cands:
        sc, e = fit_at(c, k)
        L, W = c.size_mm if len(c.size_mm) == 2 else c.size_mm * 2
        c.score, c.group, c.shape = round(float(sc), 3), e["group"], _shape_of(L, W, e["shape"])
    return k


def reconcile(cands: list[StoneFit], exp: list[dict], symmetric: bool, id_mm: float) -> tuple[list, list]:
    """The reading decides how many stones each group has; the mesh and photo say where. Per group, the best
    `count` candidates are kept; when the piece is mirror symmetric (x = 0), a kept stone without a partner gets
    its mirror (the hidden side), up to the count. Returns (stones, notes)."""
    notes, out = [], []
    for e in exp:
        mine = sorted([c for c in cands if c.group == e["group"]], key=lambda c: -c.score)
        kept = mine[: e["count"]]
        if symmetric and len(kept) < e["count"]:
            add = []
            for s in kept:
                m = (-s.position[0], s.position[1], s.position[2])
                if abs(s.position[0]) > 0.3 * min(s.size_mm) and all(
                        np.linalg.norm(np.subtract(m, k.position)) > 0.5 * min(s.size_mm) for k in kept + add):
                    ax = None if s.x_axis is None else (-s.x_axis[0], s.x_axis[1], s.x_axis[2])
                    add.append(StoneFit(s.shape, s.size_mm, m, (-s.direction[0], s.direction[1], s.direction[2]),
                                        ax, "mirror", round(0.8 * s.score, 3), s.group, None))
            kept += add[: e["count"] - len(kept)]
        notes.append(f"group {e['group']} ({e['role']} {e['shape']} x{e['count']}): {len(mine)} candidates, "
                     f"{len(kept)} placed ({sum(s.source == 'mirror' for s in kept)} mirrored)")
        out += kept
    return out, notes


# ---------------------------------------------------------------------------------------------------------
# The photo
# ---------------------------------------------------------------------------------------------------------

METAL_AB = {"yellow": (2.0, 28.0), "rose": (14.0, 18.0), "white": (0.0, 2.0), "platinum": (0.0, 1.0),
            "two_tone": (2.0, 20.0)}


def photo_stone_mask(rgb, mask, metal: str = "yellow", min_sep: float = 9.0):
    """Pixels of the object that are not the metal's colour: Lab a*b* far from the metal's (the median of the
    object's most metal-like half). None when stones and metal cannot be told apart by colour (white on white)."""
    from scipy import ndimage
    from skimage.color import rgb2lab
    lab = rgb2lab(np.clip(rgb[..., :3], 0, 1))
    ab = lab[..., 1:][mask]
    ref = np.asarray(METAL_AB.get(metal, METAL_AB["yellow"]))
    d0 = np.linalg.norm(ab - ref, axis=1)
    metal_ab = np.median(ab[d0 <= np.median(d0)], axis=0)
    d = np.linalg.norm(lab[..., 1:] - metal_ab, axis=2)
    stone = mask & (d > min_sep) & (lab[..., 0] > 15)
    if stone.sum() < 0.01 * mask.sum() or np.median(d[stone]) < min_sep * 1.3:
        return None
    return ndimage.binary_opening(stone, iterations=2)


def photo_stones(mesh, pose, rgb, spec, exp, pts, nrm) -> list[StoneFit]:
    """Stones the photo shows by colour, back-projected onto the visible mesh surface: each blob's visible
    samples give its centre and normal; its pixel ellipse over the pose's px/mm gives the size."""
    from scipy import ndimage
    metal = getattr(getattr(spec, "metal", None), "colour", "yellow")
    sm = photo_stone_mask(rgb, pose.mask, metal)
    if sm is None:
        return []
    lab, n = ndimage.label(sm)
    vis = pose.visible(pts, ref=pts) & (nrm @ pose.view_dir > 0.05)
    uv, _ = pose.project(pts)
    col = np.clip(np.round(uv[:, 0]).astype(int), 0, sm.shape[1] - 1)
    row = np.clip(np.round(uv[:, 1]).astype(int), 0, sm.shape[0] - 1)
    hit = lab[row, col] * vis
    ppm = pose.px_per_mm
    min_px = (0.6 * min((e["w"] for e in exp), default=1.0) * ppm) ** 2 * math.pi / 4 * 0.3
    out = []
    for b in range(1, n + 1):
        sel = hit == b
        npx = int((lab == b).sum())
        if npx < min_px or sel.sum() < 10:
            continue
        rr, cc = np.nonzero(lab == b)
        ev = np.linalg.eigvalsh(np.cov(np.c_[rr, cc].T))
        L, W = 4 * math.sqrt(ev[1]) / ppm, 4 * math.sqrt(ev[0]) / ppm
        c = np.median(pts[sel], axis=0)
        nz = nrm[sel].mean(0)
        nz /= np.linalg.norm(nz) or 1.0
        # the photo foreshortens: the long axis is the honest size, the short one a lower bound (one reading shape)
        shapes = {e["shape"] for e in exp}
        if len(shapes) == 1:
            W = max(W, L / {"oval": 1.4, "pear": 1.6, "marquise": 2.0, "emerald": 1.4}.get(shapes.pop(), 1.0))
        out.append(StoneFit("round", (round(L, 3), round(W, 3)), tuple(np.round(c, 4)), tuple(np.round(nz, 4)),
                            None, "photo", 0.8, None, True))
    return out


def merge(geo: list[StoneFit], pho: list[StoneFit]) -> list[StoneFit]:
    """A photo stone over a mesh plate is one stone: the plate's geometry, both sources, a higher score."""
    out = list(geo)
    for p in pho:
        near = [g for g in geo if np.linalg.norm(np.subtract(g.position, p.position)) < 0.6 * max(g.size_mm)]
        if near:
            g = min(near, key=lambda g: np.linalg.norm(np.subtract(g.position, p.position)))
            g.source, g.score, g.visible = g.source + "+photo", round(min(1.0, g.score + 0.3), 3), True
        else:
            out.append(p)
    return out


def fit_photo(mesh, photo: str, mask=None):
    """The photo-matched pose (engine/photo_map.py) on the object mask of engine/preprocess.py (a product photo's
    fabric or table is not the piece), the photo's own alpha when it has one."""
    import judge as J
    import photo_map as PM
    rgb, alpha = J.load_rgb(str(photo))
    if mask is None and alpha is None:
        try:
            import preprocess
            mask = preprocess.preprocess(str(photo)).mask
        except Exception:  # no segmentation model offline: photo_map's own mask
            mask = None
    return PM.fit_pose(mesh, rgb, alpha, mask=mask), rgb


# ---------------------------------------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------------------------------------

def fit(ref, use_photo: bool = True, seed: int = 0) -> Fit:
    """Measure `ref.mesh` (FRAME, scaled to ref.id_mm) and, when given, `ref.photo`."""
    mesh = ref.mesh
    pts, nrm, app = samples(mesh, seed=seed)
    id_mm = float(ref.id_mm) if ref.id_mm else estimate_id(pts)
    notes = [] if ref.id_mm else [f"no ordered ID: bore estimated {id_mm:.2f} mm from the mesh"]
    prof = profile(pts, id_mm)
    head = head_sector(prof, pts)
    sil = {k: silhouette(pts, list(ax)) for k, ax in VIEWS.items()}
    th, r, _ = polar(pts)
    above = (r > prof.r0 + 1.2 * head.bottom_t_mm) & (th <= max(head.left_deg, 10)) & (th >= -max(head.right_deg, 10))
    if above.sum() > 200:  # the head alone from above (a motif's outline), without the band under it
        sil["head_top"] = silhouette(pts[above], [0, 1])
    sym = {"x": round(mirror_score(pts, 0, id_mm), 3), "y": round(mirror_score(pts, 1, id_mm), 3)}
    exp = expected_stones(ref.spec, id_mm) if ref.spec is not None else []
    WHY.clear()
    geo = _dedupe(plate_stones(pts, nrm, app, prof, head, exp) + relief_stones(pts, nrm, prof, head, exp))
    photo = {}
    pho = []
    if use_photo and ref.photo:
        try:
            pose, rgb = fit_photo(mesh, ref.photo, (ref.extra or {}).get("photo_mask"))
            photo = {"view": pose.view, "iou": pose.iou, "photo_iou": pose.photo_iou,
                     "px_per_mm": round(pose.px_per_mm, 3)}
            pho = photo_stones(mesh, pose, rgb, ref.spec, exp, pts, nrm)
            vis = pose.visible(np.array([g.position for g in geo]), ref=pts) if geo else []
            for g, v in zip(geo, vis):
                g.visible = bool(v)
            photo["stone_blobs"] = len(pho)
        except Exception as e:  # a photo that cannot be posed leaves the mesh reading alone
            notes.append(f"photo not used: {type(e).__name__}: {e}")
    cands = merge(geo, pho)
    k = assign(cands, exp)
    cands = _dedupe([c for c in cands if c.score >= MIN_STONE_SCORE])
    if exp:
        notes.append(f"stone scale vs the reading: x{k:.2f} (the sketch's stones over the photo's proportion to the finger)")
    sym_spec = getattr(ref.spec, "symmetry", "mirror") if ref.spec is not None else "mirror"
    stones, sn = reconcile(cands, exp, sym_spec == "mirror" or sym["x"] > 0.8, id_mm)
    notes += sn
    return Fit(id_mm=id_mm, profile=prof, head=head, arms=arms(pts, prof, head), silhouettes=sil, symmetry=sym,
               stones=stones, photo=photo, notes=notes, stone_scale=round(k, 3))
