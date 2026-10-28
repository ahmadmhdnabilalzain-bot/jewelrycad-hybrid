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
    table: tuple | None = None   # table centre (or a melted plate's top centre) where the sketch shows it
    exact: bool = False          # read off exact CAD faces (table_stones): wins over any sketch reading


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
    filled: list = field(default_factory=list)  # every value set by a fallback rather than measured (F5: none)

    def to_dict(self) -> dict:
        return _jsonable(asdict(self))

    def builder_params(self) -> dict:
        """Every number the design intent and the builders read off the fit (engine/cad/intent.py: the band's
        bottom W x T, the head's top and envelope, the arms, the head-top outline, the mirror plane, the stones per
        reading group, the sketch's stone scale), flat, keyed by name."""
        p = {"id_mm": self.id_mm, "bottom_w": self.profile.bottom("w"), "bottom_t": self.profile.bottom("t"),
             "head_top": self.head.top_mm, "head_x": self.head.width_x_mm, "head_y": self.head.width_y_mm,
             "head_left_deg": self.head.left_deg, "head_right_deg": self.head.right_deg,
             "arms": max((self.arms_at(a) for a in range(10, 171, 5)), default=0),
             "mirror_x": self.symmetry.get("x"), "plane_deg": self.symmetry.get("plane_deg"),
             "plane_match": self.symmetry.get("plane_match"), "stone_scale": self.stone_scale}
        for k in ("front", "side", "top"):
            p[f"outline_{k}"] = len(self.silhouettes.get(k, {}).get("outline", []))
        if self.head.left_deg or self.head.right_deg:
            p["outline_head_top"] = len(self.silhouettes.get("head_top", {}).get("outline", []))
        for i, s in enumerate(self.stones):
            p[f"stone{i}.size"] = min(s.size_mm) if s.size_mm else None
            p[f"stone{i}.position"] = s.position
            p[f"stone{i}.direction"] = s.direction
            p[f"stone{i}.group"] = s.group
            if s.shape not in ("round", "princess", "asscher", "cabochon"):
                p[f"stone{i}.x_axis"] = s.x_axis
        return p

    def missing_params(self, spec=None) -> list[str]:
        """Builder parameters with no measured value (None, NaN, an empty outline), and reading groups placed short."""
        def bad(v):
            if v is None:
                return True
            if isinstance(v, (tuple, list)):
                return any(bad(x) for x in v)
            return isinstance(v, (int, float, np.floating)) and not math.isfinite(float(v))
        out = [k for k, v in self.builder_params().items() if bad(v) or (k.startswith("outline_") and v < 3)]
        for i, g in enumerate(getattr(spec, "stones", []) or []):
            n = sum(1 for s in self.stones if s.group == i)
            if n < int(g.count):
                out.append(f"group{i}: {n} of {g.count} stones placed")
        return out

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
        lo, hi = float(yb.min()), float(yb.max())  # the true extent: a wrap's thin outer strands are few samples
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
    tb = tb if math.isfinite(tb) else float(np.nanmedian(prof.t))  # an open bottom: the band's own median T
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


def mirror_plane(mesh, reach_deg: float = 25.0) -> dict:
    """The left-right mirror plane of a ring (engine/symmetry.find_plane: it contains the finger axis, scored on the
    head; each search turns <= 10 deg, so it starts from normals 0 and +-reach/2 deg off +X and keeps the best):
    plane_deg = the turn of its normal from +X toward +Z, with the surface score and the motif match."""
    import symmetry
    best = None
    for a in (0.0, -reach_deg / 2, reach_deg / 2):
        n0 = (math.cos(math.radians(a)), 0.0, math.sin(math.radians(a)))
        pl = symmetry.find_plane(mesh, n0, axis=(0.0, 1.0, 0.0))
        if best is None or (round(pl.score, 3), -pl.rms_mm) > (round(best.score, 3), -best.rms_mm):
            best = pl
    n = np.asarray(best.normal, float)
    n = n if n[0] >= 0 else -n
    # the frame's own plane x = 0 scored the same way: a turn is worth it only when it mirrors clearly better
    from scipy.spatial import cKDTree
    surf, sn = symmetry._samples(mesh, 80000)
    head = symmetry.head_points(surf[::4], np.array([0.0, 1.0, 0.0]))
    d0 = symmetry._mirror_dist(head, cKDTree(surf), sn, np.array([1.0, 0.0, 0.0]), 0.0)
    return {"plane_normal": tuple(np.round(n, 5)), "plane_deg": round(math.degrees(math.atan2(n[2], n[0])), 3),
            "plane_score": round(best.score, 3), "plane_match": round(best.match, 3),
            "frame_score": round(float(np.mean(d0 <= best.tol_mm)), 3)}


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


def _shape_of(L, W, hint=None, sketch=False):
    """The cut from a measured outline and the reading's shape. On a sketch (a melted plate or dome rounds its
    outline off: two of W2's ten ovals read 1.04-1.09) the photo's elongated cut stands unless the outline is
    longer the other way; an exact outline decides by itself."""
    a = L / max(W, 1e-9)
    if hint in ("oval", "pear", "marquise", "cushion", "emerald", "radiant", "baguette") and a >= (1.0 if sketch else 1.1):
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
        disk = lambda f: morphology.disk(max(1, int(round(f * w / px))))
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


TABLE_RATIO = 0.57        # seats.GEM["table"]: a modelled brilliant's table over its girdle width
GIRDLE_REL = 0.02         # seats.GEM["girdle"]: girdle band over the width
TABLE_FLAT_DEG = 0.5      # faces of one table agree this well (an exact CAD table is one plane)
TABLE_ROUND_RES = 0.01    # a round table's outline: rms off its fitted circle under 1 % of its radius
CROWN_DEG = (15.0, 55.0)  # the crown facets round a table slope down and out at a brilliant's crown angle


def _fit_circle(q):
    """Least-squares circle through 2D points: centre, radius, rms residual."""
    A = np.c_[2 * q, np.ones(len(q))]
    sol = np.linalg.lstsq(A, (q ** 2).sum(1), rcond=None)[0]
    c = sol[:2]
    r = math.sqrt(max(sol[2] + c @ c, 1e-12))
    return c, r, float(np.sqrt(np.mean((np.linalg.norm(q - c, axis=1) - r) ** 2)))


def table_stones(mesh, d_range=(0.6, 25.0), plates: bool = True) -> list[StoneFit]:
    """Stones whose table the mesh carries exactly (a CAD reference, the known-answer meshes of engine/synth.py, a
    designer's file with its gems): a flat, filled disc or oval bounded by crown facets that slope down and out.
    The table outline gives the centre, the axis and the width (table / TABLE_RATIO); the crown's measured slope gives
    the crown height, so the girdle centre (StonePlacement.position) is exact. A noisy Tripo sketch has no such
    plane, so this adds nothing there."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    fn = np.asarray(mesh.face_normals)
    adj = np.asarray(mesh.face_adjacency)
    if not len(adj):
        return []
    v = np.asarray(mesh.vertices)
    flat = np.asarray(mesh.face_adjacency_angles) < math.radians(TABLE_FLAT_DEG)
    e = adj[flat]
    n = len(fn)
    G = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    _, lab = connected_components(G, directed=False)
    area = np.asarray(mesh.area_faces)
    reg_area = np.bincount(lab, weights=area)
    a_lo = math.pi * (TABLE_RATIO * d_range[0] / 2) ** 2 * 0.8
    a_hi = math.pi * (TABLE_RATIO * d_range[1] / 2) ** 2 * 1.6
    cand = np.flatnonzero((reg_area >= a_lo) & (reg_area <= a_hi) & (np.bincount(lab) >= 3))
    if not len(cand):
        return []
    # the edges between a region and the rest (its outline) and the face across each
    a, b = adj[~flat, 0], adj[~flat, 1]
    edges = np.asarray(mesh.face_adjacency_edges)[~flat]
    out = []
    lab_a, lab_b = lab[a], lab[b]
    for c in cand:
        on_a, on_b = lab_a == c, lab_b == c
        sel = on_a ^ on_b
        if sel.sum() < 6:
            continue
        outer = np.where(on_a[sel], b[sel], a[sel])
        faces = np.flatnonzero(lab == c)
        nz = (fn[faces] * area[faces, None]).sum(0)
        nz /= np.linalg.norm(nz)
        ev = np.unique(edges[sel])
        # one outline loop: every outline vertex on two outline edges (a disc, not an annulus or a strip)
        deg = np.bincount(edges[sel].ravel(), minlength=len(v))[ev]
        if (deg != 2).any():
            continue
        u = np.cross(nz, [0.0, 1.0, 0.0] if abs(nz[1]) < 0.9 else [1.0, 0.0, 0.0])
        u /= np.linalg.norm(u)
        w = np.cross(nz, u)
        p0 = v[ev].mean(0)
        q = np.c_[(v[ev] - p0) @ u, (v[ev] - p0) @ w]
        g = nx_loops(edges[sel])
        if g != 1:
            continue
        cc, r, res = _fit_circle(q)
        # crown facets: the faces across the outline slope down and away from the centre
        on = fn[outer]
        slope = np.degrees(np.arccos(np.clip(on @ nz, -1, 1)))
        mid = v[edges[sel]].mean(1)
        cen3 = p0 + cc[0] * u + cc[1] * w
        away = np.einsum("ij,ij->i", on - np.outer(on @ nz, nz), mid - cen3) > 0
        crown = (slope > CROWN_DEG[0]) & (slope < CROWN_DEG[1]) & away
        wall = (slope > 60) & (slope < 120)
        if crown.mean() >= 0.7:
            kind = "table"
            crown_deg = float(np.median(slope[crown]))
        elif wall.mean() >= 0.9 and plates:
            kind = "plate"  # a stone melted into a flat plate (W2): a filled outline standing on walls
        else:
            continue
        if res < TABLE_ROUND_RES * r:
            shape, L, W, ax, centre2 = "round", 2 * r, 2 * r, None, cc
        else:  # a fancy table: its extents along the principal axes
            evl, evec = np.linalg.eigh(np.cov(q.T))
            mj = evec[:, 1]
            mn = np.array([-mj[1], mj[0]])
            s1, s2 = q @ mj, q @ mn
            if np.ptp(s1) < np.ptp(s2):  # the covariance's long axis is not always the outline's longest extent
                mj, mn, s1, s2 = mn, -mj, s2, -s1
            L, W = float(np.ptp(s1)), float(np.ptp(s2))
            centre2 = mj * (s1.max() + s1.min()) / 2 + mn * (s2.max() + s2.min()) / 2
            ax = mj[0] * u + mj[1] * w
            shape, flip = _outline_cut(np.c_[s1 - (s1.max() + s1.min()) / 2, s2 - (s2.max() + s2.min()) / 2], L, W)
            ax = ax * flip  # a pear's point along +x_axis
        k = 1 / TABLE_RATIO if kind == "table" else 1.0
        Ls, Ws = L * k, W * k
        if not d_range[0] <= Ws <= d_range[1]:
            continue
        tc = p0 + centre2[0] * u + centre2[1] * w
        crown_h = (Ws - W) / 2 * math.tan(math.radians(crown_deg)) if kind == "table" else 0.0
        gc = tc - nz * (crown_h + GIRDLE_REL * Ws / 2)
        size = (round(Ws, 4),) * 2 if shape == "round" else (round(Ls, 4), round(Ws, 4))
        if kind == "plate" and ax is None:
            ax = u
        out.append(StoneFit(shape, size, tuple(np.round(gc, 4)), tuple(np.round(nz, 5)),
                            None if ax is None else tuple(np.round(ax, 5)), kind if kind == "table" else "plate",
                            1.0 if kind == "table" else 0.95, table=tuple(np.round(tc, 4)), exact=True))
    return out


OUTLINE_CUTS = ("oval", "pear", "marquise", "cushion", "emerald", "radiant", "princess", "heart")


def _outline_cut(q, L, W) -> tuple[str, int]:
    """The cut whose outline (seats.stone_outline, at the measured L x W, centred on its box) lies closest to the
    outline points q (principal axes, length along x): (shape, +1 or -1 = which way a pear points)."""
    import seats
    from shapely.geometry import Point, Polygon
    best = (float("inf"), "oval", 1)
    for cut in OUTLINE_CUTS:
        ring = Polygon(seats.stone_outline(cut, L, W)).exterior
        for flip in (1, -1):
            d = float(np.mean([ring.distance(Point(flip * x, y)) for x, y in q]))
            if d < best[0]:
                best = (d, cut, flip)
            if cut not in ("pear", "heart"):
                break
    return best[1], best[2]


def nx_loops(e) -> int:
    """How many closed loops an edge list (every vertex of degree 2) makes."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ids, inv = np.unique(e, return_inverse=True)
    inv = inv.reshape(-1, 2)
    m = len(ids)
    return int(connected_components(coo_matrix((np.ones(len(inv)), (inv[:, 0], inv[:, 1])), shape=(m, m)),
                                    directed=False)[0])


CAP_OPEN = 0.2       # prongs and beads narrower than this x the stone are opened away before the stones are sought
CAP_BASE = 1.2       # the head's own shape: a Gaussian this x the stone wide, taken off so the stones stand proud
CAP_PEAK = 0.45      # one stone per peak: peaks closer than this x the stone width are one
CAP_SOLID = 0.8      # a stone region is a filled oval
CAP_UNROLL_MM = 1.5  # the band's outer surface is unrolled at the bore radius + this
CAP_SHIFT_R = 0.5     # the mean shift's window, x the stone's width (0.35 lost W3's halo, 0.5 settles best)
CAP_STABLE_MM = 0.08  # a cap found again within this on CAP_QUORUM grid phases is kept (the readings averaged)
# grid offsets (u, v) in pixels, a Latin square: each axis takes every fifth of a pixel on its own, so a sketch moved
# along one map axis only (along the finger, round it) meets offsets the quorum has tried (the diagonal alone did not)
CAP_PHASES = ((0.0, 0.0), (0.2, 0.6), (0.4, 0.2), (0.6, 0.8), (0.8, 0.4))
CAP_QUORUM = 3
CAP_MAX = 3.0        # a sketch's stones run up to this x the reading's width (W2: 2.5x, its head came out oversized)
CAP_HALF = 0.5       # a cap's proud part: above half its prominence over its valley
CAP_HALF_WIDTH = 0.8  # the proud part's width over the stone's (a melted dome, between a paraboloid's 0.71 and a sphere's 0.87)


def _cap_regions(U, V, H, w, px, phase=(0.0, 0.0)):
    """Stones as the peaks of a height map H over (U, V) at the scale of a stone `w` wide: prongs and beads opened
    away, the piece's own large-scale shape taken off, one marker per peak, regions grown out to the valleys
    between stones (watershed on the height, so touching stones split along however shallow a valley). Returns
    [(sample indices on the region's top sheet, solidity)]."""
    from scipy import ndimage
    from skimage import measure, morphology, segmentation
    # a grid fixed to the frame, not to the data: where the sketch sits on the pixels does not move its stones
    u0, v0 = (math.floor(U.min() / px) - 2 + phase[0]) * px, (math.floor(V.min() / px) - 2 + phase[1]) * px
    iu = ((U - u0) / px).astype(int)
    iv = ((V - v0) / px).astype(int)
    img = np.full((iu.max() + 3, iv.max() + 3), -np.inf)
    np.maximum.at(img, (iu, iv), H)
    valid = np.isfinite(img)
    if valid.sum() < 50:
        return []
    lo = float(np.min(img[valid]))
    filled = ndimage.grey_closing(np.where(valid, img, lo), size=3)
    valid = ndimage.binary_closing(valid, iterations=1) | valid
    disk = lambda f: morphology.disk(max(1, int(round(f * w / px))))
    surf = ndimage.grey_opening(filled, footprint=disk(CAP_OPEN))
    base = ndimage.gaussian_filter(np.where(valid, surf, np.median(surf[valid])), CAP_BASE * w / px)
    h = ndimage.gaussian_filter(surf - base, max(1.0, 0.12 * w / px))
    peaks = valid & (h >= ndimage.maximum_filter(h, footprint=disk(CAP_PEAK))) & (h > 0.02 * w)
    markers, n = ndimage.label(peaks)
    if n == 0:
        return []
    grown = segmentation.watershed(-h, markers, mask=valid)
    top = H >= img[iu, iv] - 0.1 * w
    lab = grown[iu, iv]
    hv = h[iu, iv]
    out = []
    for p in measure.regionprops(grown):
        sel = np.flatnonzero(top & (lab == p.label))
        if len(sel) < 30:
            continue
        # the proud part: above half the bump's prominence over its own valley (a melted stone's skirt is not it)
        lo, hi = np.percentile(hv[sel], 5), hv[sel].max()
        proud = sel[hv[sel] >= lo + CAP_HALF * (hi - lo)]
        out.append((sel, float(p.solidity), float(p.area * px * px), proud if len(proud) >= 15 else sel))
    return out


def cap_stones(pts, nrm, prof: Profile, head: Head, exp: list[dict]) -> list[StoneFit]:
    """The stones a sketch shows as caps (a faceted stone, a soft dome, a flat plate), sought at each reading
    group's size: on the head from above (a top-down height map of the upper half), on the band on the outer
    surface unrolled around the finger. Each region's top-sheet samples give the centre, the table normal and the
    size (L, W); the girdle sits a crown below the cap's top."""
    th, r, y = polar(pts)
    r_ref = prof.r0 + CAP_UNROLL_MM  # fixed, so the unrolled map does not move with a sampled thickness
    runs, raw = [], []
    for w in sorted({round(e["w"], 2) for e in exp}):
        px = float(np.clip(w / 20, 0.03, 0.15))
        up = (pts[:, 2] > 0) & (nrm[:, 2] > 0.2)
        maps = [(np.flatnonzero(up), pts[up, 0], pts[up, 1], pts[up, 2])]
        out_r = np.einsum("ij,ij->i", nrm, np.c_[pts[:, 0], np.zeros(len(pts)), pts[:, 2]]
                          / np.maximum(r, 1e-9)[:, None]) > 0.2
        maps.append((np.flatnonzero(out_r), y[out_r], np.radians(th[out_r]) * r_ref, r[out_r]))
        for idx, U, V, H in maps:
            if len(idx) < 100:
                continue
            # the same map on grids moved by a fifth of a pixel: a stone must be found (within CAP_STABLE_MM) on most
            # of them, and its readings are averaged; a bump that comes and goes with the grid is not reported
            phases = [_caps_on(pts, nrm, idx, U, V, H, w, px, ph) for ph in CAP_PHASES]
            raw += [(np.array(x.table), np.array(x.position), np.array(x.direction)) for ph in phases for x in ph]
            found, taken = [], [set() for _ in phases]
            for p0, ph in enumerate(phases):
                for i0, s0 in enumerate(ph):
                    if i0 in taken[p0]:
                        continue
                    same = [s0]
                    taken[p0].add(i0)
                    for p1 in range(p0 + 1, len(phases)):
                        free = [j for j in range(len(phases[p1])) if j not in taken[p1]]
                        d = [np.linalg.norm(np.subtract(s0.table, phases[p1][j].table)) for j in free]
                        if d and min(d) <= CAP_STABLE_MM:
                            j = free[int(np.argmin(d))]
                            taken[p1].add(j)
                            same.append(phases[p1][j])
                    if len(same) < CAP_QUORUM:
                        _why(f"cap at {np.round(s0.table, 1)}: found on {len(same)} of {len(phases)} grid phases")
                        continue
                    s0.table = tuple(np.round(np.mean([x.table for x in same], axis=0), 4))
                    s0.position = tuple(np.round(np.mean([x.position for x in same], axis=0), 4))
                    found.append(s0)
            runs.append((w, found))
    out = []
    for w, found in runs:
        one = []  # two caps of a scale the consensus brought to one place (both readings of one stone) are one
        for s0 in sorted((_consensus(s0, w, raw) for s0 in found), key=lambda s0: -s0.score):
            if all(np.linalg.norm(np.subtract(s0.table, k.table)) > CAP_POOL * w for k in one):
                one.append(s0)
        for x in _packed(one):
            h = _proud(pts, x)
            if h < CAP_PROUD * min(x.size_mm):  # no stone top on the sketch: the reading's layout places this stone
                _why(f"cap at {np.round(x.table, 1)}: stands {h:.2f} mm proud, under {CAP_PROUD} x its width (melted)")
                continue
            out.append(x)
    return out


CAP_PROUD = 0.1  # a cap whose top stands less than this x its width over the metal round it is a melted stone


def _proud(P, s) -> float:
    """How far a cap's top stands above the metal round it: its table over the median height (along its normal) of
    the surface points 0.6-1.0 of its width from its centre line. A melted stone (a lump on a petal's flank, a
    cell of a pavé field run together) has no top standing out of its surroundings, so its place is not measured."""
    n = np.asarray(s.direction, float)
    q = P - np.asarray(s.table if s.table is not None else s.position, float)
    h = q @ n
    lat = np.linalg.norm(q - np.outer(h, n), axis=1)
    w = min(s.size_mm)
    ring = (lat >= 0.6 * w) & (lat <= w) & (np.abs(h) <= w)
    return float(-np.median(h[ring])) if ring.sum() >= 10 else float("inf")


CAP_POOL = 0.3  # every reading of a cap (any grid phase, map or scale) within this x its width of it is averaged


def _consensus(s, w, raw, rounds: int = 3):
    """A cap's place from every reading of it, not only those of its own scale and map agreeing with the first:
    the tables (and girdle centres, normals) of all readings within CAP_POOL x the stone's width of it, averaged,
    the pool re-gathered round the new mean. A cap read at two of the reading's sizes (W3's halo at 1.21 and 1.39)
    then has one place, whichever reading scores best; a broad flat top (whose readings spread over a fifth of its
    width) is placed by all of them, so where the grid falls does not move it."""
    if not raw:
        return s
    T, P, N = (np.array([x[i] for x in raw]) for i in range(3))
    c = np.asarray(s.table, float)
    rad = CAP_POOL * min(w, min(s.size_mm))
    for _ in range(rounds):
        near = np.linalg.norm(T - c, axis=1) <= rad
        if not near.any():
            return s
        c = T[near].mean(0)
    n = N[near].mean(0)
    s.table, s.position = tuple(np.round(c, 4)), tuple(np.round(P[near].mean(0), 4))
    s.direction = tuple(np.round(n / (np.linalg.norm(n) or 1.0), 4))
    return s


def _caps_on(pts, nrm, idx, U, V, H, w, px, phase):
    """The stones of one height map (cap_stones) on a grid moved by `phase` (u, v) pixels."""
    found = []
    for sel, solid, area, proud in _cap_regions(U, V, H, w, px, phase):
        g = idx[sel]
        if solid < CAP_SOLID:
            _why(f"cap at {np.round(pts[g].mean(0), 1)}: solidity {solid:.2f}")
            continue
        c, nz, _, ax = _ellipse(pts[g], nrm[g])
        gp = idx[proud]
        _, npr, (L, W), ax = _ellipse(pts[gp], nrm[gp])
        if float((nrm[gp] @ npr > FLAT_DOT).mean()) < 0.6:  # a dome: its proud part is narrower than it
            L, W = L / CAP_HALF_WIDTH, W / CAP_HALF_WIDTH
        radial = np.array([c[0], 0.0, c[2]]) / max(math.hypot(c[0], c[2]), 1e-9)
        if nz @ radial < TABLE_RADIAL or not 0.4 * w <= W <= CAP_MAX * w:
            _why(f"cap at {np.round(c, 1)}: n.radial {nz @ radial:.2f}, W {W:.2f} at scale {w}")
            continue
        c = _mean_shift(pts, c, nz, W)
        top = _surface_top(pts[g], c, nz, W)
        gc = top - nz * (0.5 * (1 - TABLE_RATIO) * math.tan(math.radians(34.5)) + GIRDLE_REL / 2) * W
        flat = float((nrm[g] @ nz > FLAT_DOT).mean())
        found.append(StoneFit("round", (round(L, 3), round(W, 3)), tuple(np.round(gc, 4)),
                              tuple(np.round(nz, 4)), tuple(np.round(ax, 4)), "plate" if flat > 0.6 else "cap",
                              round(solid, 3), table=tuple(np.round(top, 4))))
    return found


def _mean_shift(P, c, n, w, steps: int = 6):
    """A cap's centre settled on the bump itself, whatever the segmentation's border did: the points within
    CAP_SHIFT_R x the stone's width of the centre line and a
    stone's width along it, weighted by their height above the lowest of them, give the next centre; repeated until
    it stops moving."""
    c = np.asarray(c, float)
    for _ in range(steps):
        q = P - c
        h = q @ n
        lat = q - np.outer(h, n)
        sel = (np.linalg.norm(lat, axis=1) <= CAP_SHIFT_R * w) & (np.abs(h) <= w)
        if sel.sum() < 10:
            break
        wt = h[sel] - h[sel].min()
        if wt.sum() <= 0:
            break
        step = (lat[sel] * wt[:, None]).sum(0) / wt.sum()
        c = c + step
        if np.linalg.norm(step) < 0.005:
            break
    return c


def _surface_top(P, c, n, w):
    """The stone's top on the sketch's surface: on the centre line (through c along n), at the median height of the
    surface points P within a tenth of the stone's width of it and of the highest of them; the nearest point when
    too few are."""
    q = P - c
    h = q @ n
    lat = np.linalg.norm(q - np.outer(h, n), axis=1)
    near = lat <= 0.1 * w
    if near.sum() >= 5:  # the top sheet on the centre line (a gallery under it is not): its median height, snapped
        hn = h[near]  # to the sheet's own point nearest it (a wavy plate's median lies off its surface)
        top = hn >= hn.max() - 0.1 * w
        m = np.asarray(c, float) + n * float(np.median(hn[top]))
        Q = P[near][top]
        return np.asarray(Q[int(np.argmin(np.linalg.norm(Q - m, axis=1)))], float)
    i = int(np.argmax(np.where(near, h, -np.inf))) if near.any() else int(np.argmin(lat))
    return np.asarray(P[i], float)


def _packed(stones: list[StoneFit]) -> list[StoneFit]:
    """Sketch caps sized by their neighbours. Stones packed edge to edge (pavé, a halo) are as wide as their pitch
    less the 0.05 mm gap (CONVENTIONS §3), whatever the sketch's melted cells measure: a stone whose nearest neighbour
    is closer than its measured width takes that pitch."""
    if len(stones) < 3:
        return stones
    from scipy.spatial import cKDTree
    P = np.array([s.table or s.position for s in stones])
    d, _ = cKDTree(P).query(P, k=2)
    for s, nn in zip(stones, d[:, 1]):
        L, W = s.size_mm
        if nn >= W:
            continue
        k = (nn - 0.05) / W
        s.size_mm = (round(L * k, 3), round(W * k, 3))
        s.position = tuple(np.round(np.asarray(s.table) - np.asarray(s.direction)
                                    * (0.5 * (1 - TABLE_RATIO) * math.tan(math.radians(34.5)) + GIRDLE_REL / 2)
                                    * W * k, 4))
    return stones


APEX_PLANE_MM = 0.12     # samples within this of the table plane belong to it
APEX_PLANE_DEG = 14.0    # and their normals within this of its normal
APEX_PHASES = (0.0, 1 / 3, 2 / 3)  # grid phases the apex is read on (averaged)
APEX_SEED_MM = 0.5       # one plane seed per cell of this size
APEX_REFIT = 2           # plane refits to each seed's patch
APEX_SEEDS = 300         # and at most this many (highest first)
APEX_CROWN_BAND = 0.2    # crown shares within half this of APEX_CROWN blend the two readings
APEX_CROWN = 0.45        # share of the ring just outside a table that slopes down and out like a crown: a real table


def apex_stone(pts, nrm, prof: Profile, head: Head, e: dict, phase: float = 0.0) -> StoneFit | None:
    """A ring's centre stone, read off the top of the head the way a designer reads a sketch: the largest flat
    patch facing up near the head's top (planes fitted to the up-facing samples, highest first). With crown facets
    sloping down and out around it, it is the table and the stone is table / TABLE_RATIO wide, its girdle a crown
    below; with none (Tripo melted the stone into a flat plate, H6) the plate is the stone's own outline."""
    from scipy import ndimage
    from scipy.spatial import cKDTree
    th, r, _ = polar(pts)
    sector = (th <= head.left_deg + 5) & (th >= -head.right_deg - 5) & (r > prof.r0 + 0.5 * head.bottom_t_mm)
    up = sector & (nrm[:, 2] > 0.8)
    if up.sum() < 200:
        return None
    U, UN = pts[up], nrm[up]
    y_axis = prof.bottom("y_mid")
    y_axis = y_axis if math.isfinite(y_axis) else 0.0
    tree = cKDTree(U[:, :2])
    order = np.argsort(-U[:, 2])
    best, tried = None, np.zeros(len(U), bool)
    px = float(np.clip(e["w"] / 40, 0.05, 0.15))
    lo = (np.floor(U[:, :2].min(0) / px) - 1 + phase) * px
    ij = ((U[:, :2] - lo) / px).astype(int)
    # seeds: the highest third, one per APEX_SEED_MM cell (the patch a seed finds is the same for its neighbours)
    top = order[: max(1, len(order) // 3)]
    _, first = np.unique(np.floor(U[top, :2] / APEX_SEED_MM).astype(np.int64), axis=0, return_index=True)
    seeds = top[np.sort(first)][:APEX_SEEDS]
    for i in seeds:
        if tried[i]:
            continue
        nb = tree.query_ball_point(U[i, :2], 0.6)
        if len(nb) < 10:
            continue
        n = UN[nb].mean(0)
        n /= np.linalg.norm(n)
        d0 = float(U[nb].mean(0) @ n)
        k, sel = 0, None
        for it in range(1 + APEX_REFIT):
            if it:  # refit the plane to the patch so far: a seed's own neighbourhood tilts with the sketch's crumple
                c0 = U[sel].mean(0)
                n = np.linalg.svd(U[sel] - c0, full_matrices=False)[2][2]
                n = n if n[2] > 0 else -n
                d0 = float(c0 @ n)
            on = (np.abs(U @ n - d0) < APEX_PLANE_MM) & (UN @ n > math.cos(math.radians(APEX_PLANE_DEG)))
            tried |= on
            # the connected patch (on a top-down grid) that holds the seed
            img = np.zeros(ij.max(0) + 2, bool)
            img[ij[on, 0], ij[on, 1]] = True
            img = ndimage.binary_closing(img, iterations=2) | img
            lab, _ = ndimage.label(img)
            k = lab[ij[i, 0], ij[i, 1]]
            if k == 0:
                break
            sel = on & (lab[ij[:, 0], ij[:, 1]] == k)
            if sel.sum() < 30:
                break
        if k == 0:
            continue
        area = float((lab == k).sum() * px * px)
        if sel.sum() < 30:
            continue
        # a table is a filled outline round the head's axis: area x fill x closeness to the axis (x = 0, y = the
        # band's axial centre), not the biggest plane (a tilted halo plate is bigger)
        P = U[sel]
        cxy = P[:, :2].mean(0)
        ev = np.linalg.eigvalsh(np.cov(P[:, :2].T))
        fill = area / max(math.pi * 4 * math.sqrt(max(ev[0], 1e-9) * max(ev[1], 1e-9)), 1e-9)
        off = math.hypot(cxy[0], cxy[1] - y_axis)
        sc = area * min(fill, 1.0) * math.exp(-(off / (0.35 * e["w"])) ** 2)
        if best is None or sc > best[3]:
            best = (area, sel, n, sc, on)
        if tried.mean() > 0.6:
            break
    if best is None or best[0] < (0.25 * e["w"]) ** 2:
        return None
    area, sel, n, _, on = best
    # re-centred on the plane's own points (a flat-kernel mean shift): which seed's patch won moves its border, not
    # the middle of the flat it lies in
    r_eq = math.sqrt(area / math.pi)
    c = U[sel].mean(0)
    Q = U[on]
    for _ in range(10):
        lat = (Q - c) - np.outer((Q - c) @ n, n)
        m = np.linalg.norm(lat, axis=1) <= r_eq
        if m.sum() < 30:
            break
        step = lat[m].mean(0)
        c = c + step
        if np.linalg.norm(step) < 0.005:
            break
    lat = (Q - c) - np.outer((Q - c) @ n, n)
    near = np.linalg.norm(lat, axis=1) <= r_eq
    sel = np.flatnonzero(on)[near] if near.sum() >= 30 else np.flatnonzero(sel)
    P = U[sel]
    c, nz, (L, W), ax = _ellipse(P, np.tile(n, (len(P), 1)))
    # the outline's real extent along its axes (an ellipse fit of a square or a cushion understates it)
    v = np.cross(nz, ax)
    q = np.c_[(P - c) @ ax, (P - c) @ v]
    Lx, Wx = float(np.ptp(q[:, 0])), float(np.ptp(q[:, 1]))
    c = c + ax * (q[:, 0].max() + q[:, 0].min()) / 2 + v * (q[:, 1].max() + q[:, 1].min()) / 2
    # a crown round it: samples 0-0.25 of the patch's width outside its outline, sloping down and out
    rad = np.linalg.norm(np.cross(pts - c, nz), axis=1)
    reach = 0.5 * math.sqrt(Lx * Wx)
    ring = sector & (rad > reach) & (rad < reach * 1.5) & (np.abs((pts - c) @ nz) < 0.4 * Wx)
    outward = np.einsum("ij,ij->i", nrm[ring] - np.outer(nrm[ring] @ nz, nz), pts[ring] - c) > 0
    slope = np.degrees(np.arccos(np.clip(nrm[ring] @ nz, -1, 1)))
    crown = float(((slope > 18) & (slope < 50) & outward).mean()) if ring.any() else 0.0
    # table or melted plate, blended across the band where the crown reading is unsure: a hard switch there would move
    # the girdle a whole crown for a few percent of crown share (W3: 0.45-0.49 between two readings)
    t = float(np.clip((crown - APEX_CROWN) / APEX_CROWN_BAND + 0.5, 0.0, 1.0))
    table = t >= 0.5
    k = 1 + t * (1 / TABLE_RATIO - 1)
    Ls, Ws = Lx * k, Wx * k
    shape = _shape_of(Ls, Ws, e["shape"])
    crown_h = (Ws - Wx) / 2 * math.tan(math.radians(34.5))
    c = _surface_top(P, c, nz, Wx)  # the table's own surface point on the outline's centre line
    gc = c - nz * (crown_h + GIRDLE_REL * Ws / 2)
    size = (round(Ws, 3),) * 2 if shape in ("round",) else (round(Ls, 3), round(Ws, 3))
    _why(f"apex: patch {Lx:.2f} x {Wx:.2f} at {np.round(c, 2)}, crown share {crown:.2f} -> {'table' if table else 'plate'}")
    return StoneFit(shape, size, tuple(np.round(gc, 4)), tuple(np.round(nz, 4)), tuple(np.round(ax, 4)),
                    "table" if table else "plate", 0.9, table=tuple(np.round(c, 4)))


WHY = []  # debugging trail of rejected candidates (tests and tools read it; cleared by fit())


def _why(msg):
    if len(WHY) < 500:
        WHY.append(msg)


INSIDE_BIG = 2.0  # a candidate under 1/this the width of a kept stone cannot lie inside that stone's body


def _inside(s: StoneFit, k: StoneFit, wk: float | None = None) -> bool:
    """Small `s` read within big `k` (`wk` wide, else as measured): its centre inside k's girdle circle less a
    quarter of s (k's table, crown facets and bezel lip make caps and plates a melee's size: H1's bezel table, H6's
    princess table)."""
    ws, wk = min(s.size_mm), max(min(k.size_mm), wk or 0.0)
    if wk < INSIDE_BIG * ws:
        return False
    q = np.subtract(s.position, k.position)
    n = np.asarray(k.direction, float)
    lat = float(np.linalg.norm(q - (q @ n) * n))
    return lat < 0.5 * wk - 0.25 * ws and abs(float(q @ n)) < 0.5 * wk


def _dedupe(stones: list[StoneFit], centre_w: dict | None = None) -> list[StoneFit]:
    """Keep the best of candidates whose centres fall within half the smaller stone's width, and no small one inside
    a bigger kept one (`_inside`) when `centre_w` is given (group: the reading's width), on candidates already scored
    (a whole head read as one cap is gone by then). It sizes the apex read for that test: the sketch's apex read can
    be its table or a facet alone (H1's 8.1 mm bezel stone read 2.6 mm wide)."""
    keep = []
    for s in sorted(stones, key=lambda s: (_priority(s), -s.score)):  # a measured table wins
        if all(np.linalg.norm(np.subtract(s.position, k.position)) > 0.5 * min(min(s.size_mm), min(k.size_mm))
               for k in keep):
            keep.append(s)
    if centre_w is None:
        return keep
    # whichever came first (an exact-looking plate ranks before the apex read): a small one inside a big one goes.
    # Only a stone the piece certainly has holds others (an exact faceted table, the apex read, which alone is sized
    # by the reading): a cap can be a whole pavé patch read as one bump (synth F046: 8.0 x 3.7 over five exact
    # tables). An exact faceted table and the apex read are never dropped.
    sure = lambda k: (k.exact and k.source == "table") or k.source.startswith("apex")  # noqa: E731
    return [s for s in keep if sure(s) or not any(
        k is not s and sure(k) and _inside(s, k, centre_w.get(k.group) if k.source.startswith("apex") else None)
        for k in keep)]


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
    tables = [c for c in cands if c.exact and c.source == "table"]
    voters = tables or voters  # exact tables are the stones themselves: they alone set the scale
    ks = {1.0} | {round(float(np.clip(min(c.size_mm) / e["w"], *SCALE_RANGE)), 3) for c in voters for e in exp}
    k = max(sorted(ks), key=lambda k: math.exp(-(math.log(k) / SCALE_PRIOR) ** 2) * sum(fit_at(c, k)[0] for c in voters))
    for c in cands:
        sc, e = fit_at(c, k)
        L, W = c.size_mm if len(c.size_mm) == 2 else c.size_mm * 2
        c.score, c.group = round(float(sc), 3), e["group"]
        if not c.exact:
            c.shape = _shape_of(L, W, e["shape"], sketch=True)
    # groups fill by count: a group holding more stones than its count passes the worst fitting ones on to their next
    # best group with room (a cluster's petals as large as its centre; W1's two accent groups of one size). Exact
    # tables first; then the sketch's candidates, which only move to a group that fits them at least half as well
    _overflow([c for c in cands if c.exact and c.source == "table"], exp, k, 0.0)
    _overflow(cands, exp, k, 0.5)
    _split_twins(cands, exp)
    return k


def _split_twins(cands: list[StoneFit], exp: list[dict]):
    """Reading groups of one cut and size (W1: 90 and 30 accents) cannot be told apart by size: their candidates are
    split by place (k-means on position), the largest cluster to the largest group."""
    from scipy.cluster.vq import kmeans2
    done = set()
    for e in exp:
        twins = [x for x in exp if x["shape"] == e["shape"] and abs(x["w"] / e["w"] - 1) < 0.1]
        key = tuple(sorted(x["group"] for x in twins))
        if len(twins) < 2 or key in done:
            continue
        done.add(key)
        mine = [c for c in cands if c.group in key and not c.exact]
        if len(mine) < 2 * len(twins):
            continue
        P = np.array([c.position for c in mine], float)
        _, lab = kmeans2(P, len(twins), seed=0, minit="++")
        for i in range(len(twins)):  # each twin keeps at least two (a layout needs two to lay out the rest)
            while (lab == i).sum() < 2:
                big = int(np.argmax(np.bincount(lab, minlength=len(twins))))
                cand = np.flatnonzero(lab == big)
                own = P[lab == i].mean(0) if (lab == i).any() else P[cand].mean(0)
                lab[cand[int(np.argmin(np.linalg.norm(P[cand] - own, axis=1)))]] = i
        clusters = sorted(range(len(twins)), key=lambda i: -(lab == i).sum())
        for g, i in zip(sorted(twins, key=lambda x: -x["count"]), clusters):
            for c, li in zip(mine, lab):
                if li == i:
                    c.group = g["group"]


def _overflow(cands: list[StoneFit], exp: list[dict], k: float, keep: float):
    """Move each group's candidates beyond its count (the lowest placed first) to the best fitting group with room,
    when that group fits them at least `keep` times as well as their own."""
    exact = cands
    for _ in range(len(exp)):
        moved = False
        for e in exp:
            # equal sizes (a cluster's petals as large as its centre): a centre is the stone on the head's axis
            mine = sorted([c for c in exact if c.group == e["group"]],
                          key=lambda c: (_priority(c), -round(c.score, 3),
                                         math.hypot(c.position[0], c.position[1]) if e["role"] == "centre" else 0.0))
            for c in mine[e["count"]:]:
                room = [x for x in exp if x["group"] != e["group"]
                        and sum(1 for o in exact if o.group == x["group"]) < x["count"]]
                if room:
                    L, W = np.resize(c.size_mm, 2)
                    best = max(room, key=lambda x: _size_score(L / k, W / k, x))
                    now = _size_score(L / k, W / k, e)
                    if _size_score(L / k, W / k, best) < keep * now:
                        continue
                    c.group = best["group"]
                    if c.exact:
                        c.score = round(float(_size_score(L / k, W / k, best)), 3)
                    moved = True
        if not moved:
            break


def reconcile(cands: list[StoneFit], exp: list[dict], symmetric: bool, id_mm: float) -> tuple[list, list]:
    """The reading decides how many stones each group has; the mesh and photo say where. Per group, the best
    `count` candidates are kept; when the piece is mirror symmetric (x = 0), a kept stone without a partner gets
    its mirror (the hidden side), up to the count. Returns (stones, notes)."""
    notes, out = [], []
    for e in exp:
        mine = sorted([c for c in cands if c.group == e["group"]], key=lambda c: (_priority(c), -c.score))
        kept = mine[: e["count"]]
        if symmetric and len(kept) < e["count"]:
            add = []
            for s in kept:
                m = (-s.position[0], s.position[1], s.position[2])
                if abs(s.position[0]) > 0.3 * min(s.size_mm) and all(
                        np.linalg.norm(np.subtract(m, k.position)) > 0.5 * min(s.size_mm) for k in kept + add):
                    ax = None if s.x_axis is None else (-s.x_axis[0], s.x_axis[1], s.x_axis[2])
                    tb = None if s.table is None else (-s.table[0], s.table[1], s.table[2])
                    add.append(StoneFit(s.shape, s.size_mm, m, (-s.direction[0], s.direction[1], s.direction[2]),
                                        ax, "mirror", round(0.8 * s.score, 3), s.group, None, table=tb))
            kept += add[: e["count"] - len(kept)]
        if 1 <= len(kept) < e["count"]:
            centre = next((c for c in out if c.group is not None and c.group != e["group"]
                           and next((x["count"] for x in exp if x["group"] == c.group), 0) == 1), None)
            kept = _complete(kept, e, centre)
        notes.append(f"group {e['group']} ({e['role']} {e['shape']} x{e['count']}): {len(mine)} candidates, "
                     f"{len(kept)} placed ({sum(s.source == 'mirror' for s in kept)} mirrored, "
                     f"{sum(s.source == 'layout' for s in kept)} laid out along the found ones)")
        out += kept
    return out, notes


def _complete(kept: list[StoneFit], e: dict, centre: StoneFit | None) -> list[StoneFit]:
    """A group the sketch shows only in part (melee melted into a texture) is completed the way a designer lays it
    out: a halo on the circle its found stones make round the centre stone, evenly spaced; any other group evenly
    along the path through its found stones (ordered round the finger). Found stones keep their place where one
    falls within half a pitch of a laid-out place; the rest are `layout`, sized as the found ones' median."""
    n = int(e["count"])
    if len(kept) == 1 and not (e["role"] == "halo" and centre is not None):
        # one stone found: a row along the band through it (round the finger axis at its radius and axial place),
        # packed at its width + 0.05 mm (CONVENTIONS §3), centred on it
        k0 = kept[0]
        p0 = np.asarray(k0.position, float)
        r0, th0 = math.hypot(p0[0], p0[2]), math.atan2(p0[0], p0[2])
        step = (min(np.resize(k0.size_mm, 2)) + 0.05) / max(r0, 1e-9)
        out = [k0]
        for i in range(1, n):
            a = th0 + step * ((i + 1) // 2) * (1 if i % 2 else -1)
            q = np.array([r0 * math.sin(a), p0[1], r0 * math.cos(a)])
            out.append(StoneFit(k0.shape, k0.size_mm, tuple(np.round(q, 4)),
                                tuple(np.round([math.sin(a), 0.0, math.cos(a)], 4)), k0.x_axis, "layout",
                                round(0.5 * k0.score, 3), e["group"], None))
        return out
    P = np.array([k.position for k in kept], float)
    Dn = np.array([k.direction for k in kept], float)
    size = tuple(float(v) for v in np.median(np.array([np.resize(k.size_mm, 2) for k in kept]), axis=0))
    if e["role"] == "halo" and centre is not None:
        ax = np.asarray(centre.direction, float)
        c0 = np.asarray(centre.position, float)
        u = np.cross(ax, [0.0, 1.0, 0.0] if abs(ax[1]) < 0.9 else [1.0, 0.0, 0.0])
        u /= np.linalg.norm(u)
        v = np.cross(ax, u)
        q = P - c0
        ang = np.arctan2(q @ v, q @ u)
        rad = float(np.median(np.hypot(q @ u, q @ v)))
        hgt = float(np.median(q @ ax))
        step = 2 * math.pi / n
        phase = float(np.angle(np.mean(np.exp(1j * n * ang)))) / n
        A = phase + step * np.arange(n)
        places = c0 + ax * hgt + rad * (np.outer(np.cos(A), u) + np.outer(np.sin(A), v))
        dirs = np.tile(ax, (n, 1))
        pitch = rad * step
    else:
        th = np.degrees(np.arctan2(P[:, 0], P[:, 2]))
        o = np.lexsort((P[:, 1], th))
        P, Dn = P[o], Dn[o]
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
        sc = np.r_[0.0, np.cumsum(seg)]
        if sc[-1] <= 0:
            return kept
        t = np.linspace(0.0, sc[-1], n)
        places = np.stack([np.interp(t, sc, P[:, i]) for i in range(3)], 1)
        dirs = np.stack([np.interp(t, sc, Dn[:, i]) for i in range(3)], 1)
        dirs /= np.maximum(np.linalg.norm(dirs, axis=1), 1e-9)[:, None]
        pitch = sc[-1] / max(n - 1, 1)
    out, used = [], set()
    for p, d in zip(places, dirs):
        dist = np.linalg.norm(np.array([k.position for k in kept]) - p, axis=1)
        j = int(np.argmin(dist))
        if dist[j] < 0.5 * pitch and j not in used:
            used.add(j)
            out.append(kept[j])
        else:
            out.append(StoneFit(kept[0].shape, size, tuple(np.round(p, 4)), tuple(np.round(d, 4)), kept[0].x_axis,
                                "layout", round(0.5 * float(np.median([k.score for k in kept])), 3), e["group"], None))
    return out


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

FRAME_TURN_MIN_DEG = 0.25  # a mirror plane turned less than this about the finger axis is left as it is
FRAME_TURN_GAIN = 0.1     # and only when it mirrors at least this share of the head's surface better than x = 0,
FRAME_TURN_CLEAN = 0.98   # or the turned plane mirrors (nearly) all of it and x = 0 does not (a small round head)
FRAME_TURN_MATCH = 0.8     # symmetry.THRESHOLD: the plane is trusted to re-frame the sketch only above this match


def _turn_y(mesh, deg):
    """The mesh turned `deg` about the finger axis (Y), so a mirror plane at plane_deg lands on x = 0."""
    a = math.radians(deg)
    T = np.eye(4)
    T[0, 0], T[0, 2], T[2, 0], T[2, 2] = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    m = mesh.copy()
    m.apply_transform(T)
    return m


def _priority(s: StoneFit) -> int:
    """Which candidate wins a place: an exact table, an exact melted plate, the head's apex stone, then the rest."""
    return 0 if s.exact and s.source == "table" else 1 if s.exact else 2 if s.source.startswith("apex") else 3


def fit(ref, use_photo: bool = True, seed: int = 0) -> Fit:
    """Measure `ref.mesh` (FRAME, scaled to ref.id_mm) and, when given, `ref.photo`.

    A piece the reading calls mirror-symmetric is measured in its own mirror frame: the sketch is turned about the
    finger axis until its mirror plane is x = 0 (the job's canonical frame puts the head on +Z by the head's own
    direction, which a lopsided sketch can miss: H1 by 7.3 deg), and the turn is reported (symmetry.frame_turn_deg).
    A single stone of such a piece (a centre) sits on that plane."""
    mesh = ref.mesh
    sym_spec = getattr(ref.spec, "symmetry", "mirror") if ref.spec is not None else None
    plane = mirror_plane(mesh)
    tables = table_stones(mesh)
    turn = 0.0
    # exact CAD (stones read off their tables) is in its frame by construction: only a sketch is re-framed
    if (not tables and sym_spec == "mirror" and plane["plane_match"] >= FRAME_TURN_MATCH and abs(plane["plane_deg"]) >= FRAME_TURN_MIN_DEG
            and (plane["plane_score"] - plane["frame_score"] >= FRAME_TURN_GAIN
                 or (plane["plane_score"] >= FRAME_TURN_CLEAN and plane["plane_score"] > plane["frame_score"] + 0.02))):
        turn = float(plane["plane_deg"])
        mesh = _turn_y(mesh, turn)
    pts, nrm, app = samples(mesh, seed=seed)
    id_mm = float(ref.id_mm) if ref.id_mm else estimate_id(pts)
    notes = [] if ref.id_mm else [f"no ordered ID: bore estimated {id_mm:.2f} mm from the mesh"]
    if turn:
        notes.append(f"mirror frame: the sketch turned {turn:+.2f} deg about the finger axis so its mirror plane is x = 0")
    prof = profile(pts, id_mm)
    head = head_sector(prof, pts)
    sil = {k: silhouette(pts, list(ax)) for k, ax in VIEWS.items()}
    th, r, _ = polar(pts)
    above = (r > prof.r0 + 1.2 * head.bottom_t_mm) & (th <= max(head.left_deg, 10)) & (th >= -max(head.right_deg, 10))
    if above.sum() > 200:  # the head alone from above (a motif's outline), without the band under it
        sil["head_top"] = silhouette(pts[above], [0, 1])
    # front-back about the band's own axial centre (the frame leaves the finger axis' origin free)
    y_axis = prof.bottom("y_mid")
    y_axis = y_axis if math.isfinite(y_axis) else 0.0
    sym = {"x": round(mirror_score(pts, 0, id_mm), 3),
           "y": round(mirror_score(pts - np.array([0.0, y_axis, 0.0]), 1, id_mm), 3)}
    sym.update(plane)
    sym["frame_turn_deg"] = round(turn, 3)
    exp = expected_stones(ref.spec, id_mm) if ref.spec is not None else []
    WHY.clear()
    # the stones are read off the mesh's own vertices (not random samples): the answer depends on the sketch alone
    V, VN = np.asarray(mesh.vertices, float), np.asarray(mesh.vertex_normals, float)
    apex = []
    centres = [e for e in exp if e["count"] == 1 and e["role"] == "centre"]
    if centres and not any(t.source == "table" and min(t.size_mm) >= 0.7 * centres[0]["w"] for t in tables):
        C, CN = np.asarray(mesh.triangles_center), np.asarray(mesh.face_normals)
        reads = [x for x in (apex_stone(C, CN, prof, head, centres[0], ph) for ph in APEX_PHASES) if x is not None]
        a = None
        if reads:  # read on grids a third of a pixel apart, the readings that agree with their median averaged
            med = np.median([x.position for x in reads], axis=0)
            agree = [x for x in reads if np.linalg.norm(np.subtract(x.position, med)) <= 2 * CAP_STABLE_MM] or reads
            a = min(agree, key=lambda x: np.linalg.norm(np.subtract(x.position, med)))
            a.position = tuple(np.round(np.mean([x.position for x in agree], axis=0), 4))
            a.table = tuple(np.round(np.mean([x.table for x in agree], axis=0), 4))
        if a is not None:
            a.source, a.group = "apex-" + a.source, centres[0]["group"]
            apex.append(a)
    # plate_stones (random samples) is left out: exact plates come from table_stones, a sketch's plates from the caps
    geo = _dedupe(tables + apex + cap_stones(V, VN, prof, head, exp))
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
    for a in apex:  # the apex stone is the centre group's by construction (assign may size-match it elsewhere)
        a.group, a.score = centres[0]["group"], max(a.score, 0.9)
    cands = _dedupe([c for c in cands if c.score >= MIN_STONE_SCORE], {e["group"]: e["w"] for e in centres})
    if exp:
        notes.append(f"stone scale vs the reading: x{k:.2f} (the sketch's stones over the photo's proportion to the finger)")
    mirror = sym_spec == "mirror" or (sym_spec is None and sym["x"] > 0.8)
    stones, sn = reconcile(cands, exp, mirror, id_mm)
    if mirror:
        for s in stones:
            if not s.exact and next((e["count"] for e in exp if e["group"] == s.group), 0) == 1:
                d = np.array(s.direction, float)
                d[0] = 0.0
                yc = prof.bottom("y_mid") if sym["y"] >= FRAME_TURN_MATCH else s.position[1]
                s.position = (0.0, round(float(yc), 4) if math.isfinite(yc) else s.position[1], s.position[2])
                s.direction = tuple(np.round(d / (np.linalg.norm(d) or 1.0), 5))
    notes += sn
    filled = [] if exp or not getattr(ref.spec, "stones", None) else ["stone sizes: the reading gave no stone size"]
    return Fit(id_mm=id_mm, profile=prof, head=head, arms=arms(pts, prof, head), silhouettes=sil, symmetry=sym,
               stones=stones, photo=photo, notes=notes, stone_scale=round(k, 3), filled=filled)
