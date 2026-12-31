"""Seats on a complex AI mesh: the detected stones rebuilt as settable seats (#67, with #113's detector).

`seat_detect.detect` finds the melted pavé fields and the stone domes on a Tripo mesh and matches them to the
DesignSpec's stone groups. This module builds the seats there, with the engine's own parts only:

- **pavé fields** → `surface_pave.surface_pave` on each field's face set (freeform hex packing at the pitch,
  `seats.round_seat_cutter` seats with through-holes, `seats.bead_pin` beads, skin 0.6–0.9 under the pavé,
  open back), with the chosen stone type's construction rules (`stone_policy.construction_rules`: hole
  ratio, cone angle, cast in place or set after);
- **single round stones** (a centre, round eyes) → `seats.seat_only` at the dome's apex, normal to the
  surface;
- **the main stone** of a pendant, necklace, earring or bracelet → `main_stones` finds it where that kind of piece
  carries it (MAIN_STONE_SIDE); a ring's stands at the top of its head (job.head_apex);
- **fancy and cabochon singles** (marquise/pear eyes, a cabochon nose) → the gem is placed on its dome for
  the 3DM and the spec sheet; the setter cuts a fancy seat (stone_policy: seats are cut for rounds only).

`surface_pave.apply` does the booleans (manifold3d) and drops floating chips. `measure` re-measures the
result: every stone's seat, the skin under the pavé, the beads, the pitch and overlaps, so the delivery
gate (`verify.check_stone_seats`) can fail a field that is not settable.

    det = seat_detect.detect(mesh, spec)
    out = build(mesh, det, spec, stone_type='cz', karat=18)
    out.metal, out.gems, out.rows, out.report
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import cKDTree

import design_spec
import rays
import seat_rules
import seats
import stone_policy as S
import surface_pave as sp

# Acceptance numbers of #67 (measured on the result, not reported by the builder)
CHECK = {
    "skin_range": (0.55, 0.95),     # median skin under the pavé: 0.6–0.9 (CONVENTIONS §3), ±0.05 measuring slack
    "plate_min": 0.40,              # #67 acceptance: plate ≥ 0.40 under every seat (plate_under) …
    "plate_share_min": 0.95,        # … 5 % slack for seats at a field's ragged border
    "bead_min": 0.33,               # a bead under 0.33 is castability's thin-prong fail
    "pitch_slack": (0.05, 0.25),    # pitch p50 within stone + 0.05 … stone + 0.25
    "girdle_gap_min": 0.0,          # girdles never overlap
    "hole_ratio": (0.3, 0.55),      # through-hole / stone (0.3–0.5 measured; 0.4–0.55 #67)
}


@dataclass
class Built:
    metal: trimesh.Trimesh
    settings: list
    gems: list
    rows: list
    report: dict = field(default_factory=dict)


def _rules(stone_type, cut, d, karat, setting, colour=None, cast_in_place=None):
    return S.construction_rules(stone_type, cut, float(d), int(karat), setting, stone_colour=colour,
                                cast_in_place=cast_in_place)


def _outward(mesh):
    """Rough outward direction: away from the piece's centre (keeps a field off the inner face of a skin)."""
    c = mesh.bounding_box.centroid
    return lambda p: (p - c) / (np.linalg.norm(p - c, axis=1, keepdims=True) + 1e-9)


def figurative(spec) -> bool:
    if spec is None:
        return False
    t = getattr(spec.piece, "type", "") or ""
    st = " ".join(getattr(spec, "styles", None) or [])
    return "figurative" in t or "figurative" in st


def edge_margin(d, spec):
    """Stone centre to field border. Rimmed fields (tiles, petals, a cuff's band) keep surface_pave's
    calibrated rim (D/2 + 0.35, pavedome). On a figure the pavé runs to the motif's edge and to the eye
    bezels with only a border bead between girdle and edge: D/2 + half the bead (Ø 0.35–0.45)."""
    if not figurative(spec):
        return None
    lo, hi = sp.SURFACE_RULES["bead_d_range"]
    return d / 2 + min(hi, max(lo, sp.SURFACE_RULES["bead_ratio"] * d)) / 2


PREHOLLOW = {
    "wall_over": 0.4,     # wall under the visible faces = seat depth + skin + this (the cavity under each seat; with
                          # 0 and through-holes only, CB16's holes stopped short of the channel: skin 1.15, 0 through)
    "deep_share": 0.5,    # pre-hollow when this share of the pavé sits over more metal than the open back reaches
    "probe": 160,         # melted stone tops probed for that share
}


def deep_share(mesh, det, reach: float) -> float:
    """Share of the detected melted stone tops (pavé fields) with more than `reach` mm of metal under them along
    the surface normal: a solid sculpted head (CB16's panther: 17–20 mm) that no open back under a seat reaches."""
    pts = np.concatenate([det.fields[i].peaks for g in det.groups if g.get("found") == "pave_fields"
                          for i in g.get("fields", [])] or [np.zeros((0, 3))])
    if not len(pts):
        return 0.0
    pts = pts[np.linspace(0, len(pts) - 1, min(len(pts), PREHOLLOW["probe"])).astype(int)]
    _c, _d, tri = trimesh.proximity.closest_point(mesh, pts)
    n = mesh.face_normals[tri]
    o = pts - 0.05 * n
    locs, ri, _t = mesh.ray.intersects_location(o, -n, multiple_hits=True)
    first = np.full(len(pts), np.inf)
    for (q, i) in zip(locs, ri):
        t = float((q - o[i]) @ -n[i])
        if t > 0.1:
            first[i] = min(first[i], t)
    return float(np.mean(first > reach))


def _faces_on(old: trimesh.Trimesh, new: trimesh.Trimesh, tol: float = 0.01, k: int = 8):
    """For each face of `new`: the old face it lies on (its centre within `tol` of that triangle among the `k`
    nearest old centres, normals within ~25°) and whether one was found."""
    c = new.triangles_center
    dist, j = cKDTree(old.triangles_center).query(c, k=k)
    best = j[:, 0].copy()
    same = dist[:, 0] < tol
    todo = np.flatnonzero(~same)
    if len(todo):
        T, nn, n_new = old.triangles, old.face_normals, new.face_normals[todo]
        best_d = np.full(len(todo), np.inf)
        for col in range(k):
            jj = j[todo, col]
            q = trimesh.triangles.closest_point(T[jj], c[todo])
            d = np.linalg.norm(q - c[todo], axis=1)
            d[np.einsum("ij,ij->i", nn[jj], n_new) < 0.9] = np.inf
            better = d < best_d
            best_d[better], best[todo[better]] = d[better], jj[better]
        same[todo] = best_d < tol
    return best, same


def _remap_fields(det, old: trimesh.Trimesh, new: trimesh.Trimesh):
    """det with each field's face mask moved to `new`: a new face takes the label of the old face it lies on
    (centre within 10 µm of that triangle, normals agreeing). open_back keeps the visible surface but the boolean
    re-triangulates it (CB16: 500 k → 678 k faces), so matching shared centres alone left the field speckled with
    holes and surface_pave found no seed (0 of 141 stones, #67)."""
    import copy
    out = copy.copy(det)
    j, same = _faces_on(old, new)
    out.fields = []
    for f in det.fields:
        g = copy.copy(f)
        g.face_mask = same & f.face_mask[j]
        out.fields.append(g)
    return out


def _pose_back(det):
    """The direction away from the photo's camera (the piece's back), from the detection's pose fit, or None."""
    import judge
    pose = ((getattr(det, "report", None) or {}).get("label") or {}).get("pose")
    return -judge.view_rotation(pose["azim"], pose["elev"], pose.get("roll", 0.0))[2] if pose else None


def prehollow(mesh, det, spec, karat: int, d: float, skin: float):
    """A solid figure (no finger bore) whose pavé sits over more metal than an open back reaches is hollowed from
    its concealed side first, as designers build pavé panther heads (lighten.open_back, GROUP_figurative §4.5:
    open back channel, rails): a wall of seat depth + skin + PREHOLLOW['wall_over'] stays under every visible
    face, so each seat's cavity opens into the channel. Returns (mesh, det, report) or None."""
    import lighten as LG
    if ring_bore(mesh, category_of(spec)) is not None:
        return None
    back = _pose_back(det)
    sd = sp.SURFACE_RULES["seat_depth_ratio_ai"] * d
    wall = sd + skin + PREHOLLOW["wall_over"]
    cat = spec.piece.category if spec is not None else None
    F = LG.prepare(mesh, cat, back=back)
    r = LG.lighten(F, "open_back", karat=f"{karat}k", version="recommended", wall=wall)
    rep = {"wall_mm": round(wall, 3), "saved_frac": round(r.saved_frac, 3), "checks": r.checks}
    if r.checks.get("fallback") or r.saved_frac < 0.02:
        return None
    new = LG.to_trimesh(r.manifold)
    return new, _remap_fields(det, mesh, new), rep


def hidden_exit(mesh, bore, det=None):
    """f(points) -> bool: where a cavity under the pavé may open. A ring (`bore`: ring_bore): on the finger side
    (within the bore radius + 1.5 mm of its axis). Other pieces: the back, the far 45 % of the piece from the photo's
    camera. Never the visible far side of a sculpted figure. None when neither is known."""
    import judge
    if bore is not None:
        z = np.asarray(bore["axis"], float) / np.linalg.norm(bore["axis"])
        c, r = np.asarray(bore["center"], float), float(bore["radius"])

        def ok(p):
            q = np.asarray(p) - c
            return np.linalg.norm(q - np.outer(q @ z, z), axis=1) <= r + 1.5
        return ok
    pose = ((getattr(det, "report", None) or {}).get("label") or {}).get("pose") if det is not None else None
    if pose:
        v = judge.view_rotation(pose["azim"], pose["elev"], pose.get("roll", 0.0))[2]  # towards the camera
        cut = np.percentile(mesh.sample(60000, seed=0) @ v, 45)
        return lambda p: np.asarray(p) @ v <= cut
    return None


DRAIN_R = 0.35


FINGER_HOLE_R = (3.5, 13.0)  # mm, a finger hole's radius: nominal-scale AI rings read 4.5–9


def category_of(spec) -> str | None:
    """The reading's category (design_spec.CATEGORIES), None without a reading."""
    if spec is None:
        return None
    if spec.piece.category not in design_spec.CATEGORIES:
        raise ValueError(f"seats: unknown category {spec.piece.category!r}, one of {design_spec.CATEGORIES}")
    return spec.piece.category


def ring_bore(mesh, category: str | None):
    """The finger hole of a ring's AI mesh (judge.find_bore), or None. Only a ring has one: the same hole in a pendant,
    an earring or a bracelet is part of the design. Without a category such a hole cannot be told: an error."""
    if category not in (None, "ring"):
        return None
    import judge
    bore = judge.find_bore(mesh.sample(60000, seed=0))
    if bore is None or not FINGER_HOLE_R[0] <= bore["radius"] <= FINGER_HOLE_R[1]:
        return None
    if category is None:
        raise ValueError(f"seats: the form has a hole of radius {bore['radius']:.1f} mm and no reading says whether it "
                         "is a ring's finger hole: pass the design's spec")
    return bore


def _tube_exit(mesh, start, dirn, seam: float = 0.2):
    """Where a ray from `start` (inside the metal) along `dirn` first leaves the metal, crossing hairline seams
    under `seam` mm (where Tripo's parts meet): (t_exit, gap to the next metal or inf), or None."""
    if not mesh.contains(np.asarray(start)[None])[0]:
        return None
    locs, _ri, tri = mesh.ray.intersects_location(np.asarray(start)[None], np.asarray(dirn)[None], multiple_hits=True)
    if len(locs) == 0:
        return None
    t = (locs - start) @ dirn
    enter = mesh.face_normals[tri] @ dirn < 0
    order = np.argsort(t)
    t, enter = t[order], enter[order]
    k = 0
    while k < len(t):
        if not enter[k]:
            nxt = k + 1
            if nxt < len(t) and enter[nxt] and t[nxt] - t[k] <= seam:
                k = nxt + 1
                continue
            return float(t[k]), (float(t[nxt] - t[k]) if nxt < len(t) else np.inf)
        k += 1
    return None


def bore_drains(mesh, st, bore, skin, back_max=sp.SURFACE_RULES["back_max"], avoid=None, avoid_r: float = 2.5) -> int:
    """Blind seats on a solid ring head (the back is far and not hidden along the stone's normal, CB05's
    tiger): a pocket under the skin along the normal, then a drain tube straight towards the finger, the way a
    designer cores a solid head from underneath. Cut only where the tube runs in metal and comes out on the
    finger side (the bore, or under the head facing the band), stopping before any other metal. Adds the
    cutters to `st`; returns the number of stones drained."""
    z = np.asarray(bore["axis"], float) / np.linalg.norm(bore["axis"])
    c, r = np.asarray(bore["center"], float), float(bore["radius"])
    D, p = st.stone_d, st.meta["pitch"]
    n_done = 0
    st.meta.setdefault("drains", [])
    avoid = None if avoid is None or not len(avoid) else cKDTree(np.asarray(avoid, float))
    closed = st.meta.get("closed") or [False] * len(st.meta["seat_frames"])
    for f, bdp, d, shut in zip(st.meta["seat_frames"], st.meta["back_depth"], st.meta["sizes"], closed):
        if shut or (not (np.isfinite(bdp) and bdp > back_max) and np.isfinite(bdp)):
            continue  # kept closed, or already open or through
        nrm, seat = f[:3, 2], f[:3, 3]
        rc = sp.SURFACE_RULES["cell_ratio"] * (d + p - D)
        top = skin + 0.08
        start = seat - nrm * (top + 0.3)
        q = start - c
        rad = q - (q @ z) * z
        dist = float(np.linalg.norm(rad))
        if dist <= r:
            continue
        dirn = -rad / dist
        ex = _tube_exit(mesh, start, dirn)
        if ex is None:
            continue
        t_exit, gap = ex
        # the drain must come out on the finger side: in the bore, or under the head facing the band (within
        # the bore radius + 3 mm of the axis), never through a visible face of the figure
        if np.linalg.norm((start + t_exit * dirn - c) - ((start + t_exit * dirn - c) @ z) * z) > r + 3.0:
            continue
        L = t_exit + min(0.3, gap / 2)
        if avoid is not None and avoid.query(start + np.linspace(0, L, 12)[:, None] * dirn)[0].min() <= avoid_r:
            continue  # a defect was found along this drain on an earlier build
        st.meta["drains"].append((start.tolist(), (start + L * dirn).tolist()))
        st.cutters.append(sp._prism(rc, -top - 0.6, -top, f))
        # a light-hole-sized drain (Ø 0.7): neighbouring tubes keep ≈ pitch − 0.7 of metal between them (Ø 1.2
        # tubes at a 1.7 pitch left a 0.08 web on CB05); the pockets under the skin merge into one cavity
        st.cutters.append(sp._prism(DRAIN_R, 0.0, L, seats.frame_at(start, dirn)))
        n_done += 1
    if n_done:
        rep = st.meta["report"]
        rep["open_back_or_through"] += n_done
        rep["blind_holes"] = max(0, rep["blind_holes"] - n_done)
        rep["drained_to_bore"] = n_done
    return n_done


MAX_FIELDS = 40           # pavé fields seated per group, the largest first
SKIPPED_AREA_MAX = 0.10   # a group whose fields left bare are over this share of its area is not a finished pavé


class Regions:
    """The surface regions of one mesh, kept while a build paves its fields again (fit, closed backs, thin plates):
    the mesh is sampled once and each field's lattice and shells are computed once."""

    def __init__(self, mesh):
        self.mesh, self._samples, self._kept = mesh, None, {}

    def get(self, field: int, face_mask, smooth: float):
        key = (field, smooth)
        if key not in self._kept:
            if self._samples is None:
                self._samples = sp.sample_host(self.mesh, REGION_SPACING)
            self._kept[key] = sp.SurfaceRegion(self.mesh, face_mask, smooth=smooth, samples=self._samples)
        return self._kept[key]


REGION_SPACING = 0.06  # mm between the samples of a pavé region


def _near_stones(mesh, stones) -> np.ndarray:
    """The faces that hold a single stone, its girdle circle and its bezel's wall: a pavé field stops there."""
    near = np.zeros(len(mesh.faces), bool)
    for p, rad in stones:
        near |= np.linalg.norm(mesh.triangles_center - p, axis=1) < rad + seat_rules.bezel_walls(2 * rad)[0]
    return near


def pave_settings(mesh, det, group, stone_type, karat, skin=0.9, d=None, max_fields=MAX_FIELDS, spec=None,
                  exit_ok=None, back=None, only=None, bore=None, closed_near=None, closed_r=2.5,
                  exclude_near=None, regions=None, skipped=None, keep_off=()):
    """surface_pave settings for one pavé group, one per detected field, the largest first (back None: 'open').
    regions: a Regions cache of `mesh`; keep_off: (point, radius) of single stones the field goes round; skipped: a list that gets {field, area_mm2, reason} of every field left out."""
    back = back or "open"
    regions = regions or Regions(mesh)
    d = float(d or group["width_mm"])
    # surface_pave cuts setter-set seats only, so the row, the gems and the casting notes must say the same
    r = _rules(stone_type, "round", d, karat, group.get("setting") or "pave", group.get("colour"), cast_in_place=False)
    kw = r["seats_kwargs"]["pave_field"]
    out = []

    def skip(fi, reason):
        if skipped is not None:
            skipped.append({"field": fi, "area_mm2": round(float(det.fields[fi].area_mm2), 2), "reason": reason})

    for rank, fi in enumerate(sorted(group.get("fields", []), key=lambda i: -det.fields[i].area_mm2)):
        if only is not None and fi not in only:
            continue
        f = det.fields[fi]
        if only is None and rank >= max_fields:
            skip(fi, f"more than {max_fields} fields")
            continue
        if f.area_mm2 < 2 * d * d:
            skip(fi, f"under 2 stones' area for a {d:g} mm stone")
            continue
        try:
            seats.pave_bead(d, karat)  # 22k sets no micro pave: named as skipped, like every unbuildable field
            region = regions.get(fi, f.face_mask & ~_near_stones(mesh, keep_off), max(1.0, 1.1 * d))
        except ValueError as e:
            skip(fi, str(e))
            continue
        st = sp.surface_pave(region, d, karat=karat, skin=skin, back=back, hole_ratio=kw["hole_ratio"],
                             pitch=max(kw.get("pitch") or 0, seats.pave_pitch(d)), margin=edge_margin(d, spec),
                             cone_half_angle_deg=kw["cone_half_angle_deg"], stone_type=stone_type,
                             back_exit_ok=exit_ok, closed_near=closed_near, closed_r=closed_r,
                             exclude_near=exclude_near,
                             pavilion_deg=kw["pavilion_deg"], crown_deg=kw["crown_deg"])
        if st.meta["report"]["stones"]:
            st.meta["field"], st.meta["back"] = fi, back
            st.meta["policy"] = r
            st.meta["closed_near"] = (None if closed_near is None else np.asarray(closed_near, float).reshape(-1, 3),
                                      closed_r)
            st.meta["exclude_near"] = None if exclude_near is None else np.asarray(exclude_near, float).reshape(-1, 3)
            if back == "open" and bore is not None:
                bore_drains(mesh, st, bore, skin, avoid=closed_near)
            out.append(st)
        else:
            skip(fi, "no stone fits inside its border")
    return out, r


SINGLE_FIT = (1.0, 0.9, 0.8)  # a side or accent stone tried at these fractions of its size, snapped to standard
SINGLE_REACH = 2.0            # mm of metal kept round a stone when its seat is judged on its own block
BUMP_SPREAD = 1.25            # a melted stone reads down to 1 / this of its width at half height


TABLE_BAND = 0.25  # of the crown's height, either side of the stone's top: the faces of its table


def dome_frame(mesh, dome, shape: str, L: float, W: float) -> tuple[np.ndarray, np.ndarray]:
    """(top, long axis) of the stone the AI modelled as a dome: its top on the dome's axis, over the middle of its
    table, and the table's longest direction (towards the point of a pear or heart)."""
    n = dome.normal / np.linalg.norm(dome.normal)
    x = seats.frame_at(dome.point, n)[:3, 0]
    y = np.cross(n, x)
    q = mesh.triangles_center - dome.point
    near = np.flatnonzero((np.abs(q @ n) < W) & (mesh.face_normals @ n > 0.0)
                          & (np.linalg.norm(q - np.outer(q @ n, n), axis=1) < 0.6 * max(L, W)))
    h, uv, area = q[near] @ n, np.c_[q[near] @ x, q[near] @ y], mesh.area_faces[near]
    r = np.linalg.norm(uv, axis=1)
    top = h[r <= max(W / 4, r.min())].max()
    table = np.abs(h - top) < TABLE_BAND * seats.crown_height(W)  # claws and prong tips stand higher or lower
    uv, area = uv[table], area[table]
    mean = (uv * area[:, None]).sum(0) / area.sum()
    val, vec = np.linalg.eigh(((uv - mean) * area[:, None]).T @ (uv - mean))
    axes = vec[:, ::-1].T if L > 1.02 * W and val[1] > 1.1 * val[0] else np.eye(2)
    lo, hi = np.percentile((uv - mean) @ axes.T, [0.5, 99.5], axis=0)
    mid = mean + ((lo + hi) / 2) @ axes
    if shape == "trillion":  # as long as wide: its points are the third angular moment of the top
        z = (uv - mean) @ [1, 1j]
        turn = np.angle((area * z ** 3).sum()) / 3
        axes = np.array([[np.cos(turn), np.sin(turn)], [-np.sin(turn), np.cos(turn)]])
        lo, hi = np.percentile((uv - mean) @ axes.T, [0.5, 99.5], axis=0)
        mid = mean + ((lo + hi) / 2) @ axes
    long = axes[0]
    heavy = (mean - mid) @ long  # which end holds more of the top
    # a pear's and a heart's lies in the round end, away from the point (+x); a wedge's in its wide end, which is +x
    if (shape in ("pear", "heart") and heavy > 0) or (shape == "wedge" and heavy < 0):
        long = -long
    return dome.point + top * n + mid[0] * x + mid[1] * y, long[0] * x + long[1] * y


TABLE_REACH = 0.44  # of the outline: inside it a stone's top (table 0.57, GEM) is nearly flat ...
TABLE_BOW = 0.10    # ... within this x the stone's width, a cabochon's dome included; over an edge it is 0.22 and up
FOOT_REACH = 0.15   # x the width outside the outline, where the metal beside a stone lies lower ...
FOOT_DROP = 0.08    # ... by this x the width (half a crown's height) ...
FOOT_SHARE = 0.6    # ... on this share of the way round: claws and neighbours take the rest
BODY_REACH = 0.85   # of the outline: inside it the stone itself is there, no lower than ...
BODY_DROP = 0.3     # ... this x the width under its top (a crown falls 0.16 to the girdle) ...
BODY_SHARE = 0.85   # ... nearly all the way round: a plate's edge or a wire is flat too, but narrower than the stone


def _around(section, n: int = 48) -> np.ndarray:
    """n points evenly spaced along a section's outline (its own vertices crowd at the corners)."""
    p = max((np.asarray(c) for c in section.to_polygons()), key=len)
    p = np.r_[p, p[:1]]
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    at = np.linspace(0, s[-1], n, endpoint=False)
    return np.c_[np.interp(at, s, p[:, 0]), np.interp(at, s, p[:, 1])]


def stone_likeness(mesh, shape: str, L: float, W: float, frame,
                   holder: float = 0.0) -> tuple[float, float, float]:
    """(how far the top under `frame` bows, mm; the share of the way round on which there is a body as wide as the
    stone, and on which the metal falls away beside it).
    frame: origin its top, z out of the metal, x its long axis. holder: the width of the wall round the stone."""
    near = np.linalg.norm(mesh.triangles_center - frame[:3, 3], axis=1) < max(L, W) + mesh.edges_unique_length.max()
    local = mesh.submesh([np.flatnonzero(near)], append=True)
    local.apply_transform(np.linalg.inv(frame))

    def heights(xy):
        """The form's height at the points, seen from outside; far below where there is none."""
        o = np.c_[xy, np.full(len(xy), W)]
        hit, ray, _ = local.ray.intersects_location(o, np.tile([0.0, 0.0, -1.0], (len(o), 1)), multiple_hits=True)
        z = np.full(len(xy), -W)
        if len(hit):
            np.maximum.at(z, ray, hit[:, 2])
        return z

    rim = _around(seats._stone_section(shape, L, W))
    inner = np.concatenate([rim * TABLE_REACH, rim * TABLE_REACH / 2, [[0.0, 0.0]]])
    z = heights(inner)
    plane = np.linalg.lstsq(np.c_[inner, np.ones(len(inner))], z, rcond=None)[0]
    bow = np.ptp(z - np.c_[inner, np.ones(len(inner))] @ plane)
    foot = _around(seats._stone_section(shape, L, W, FOOT_REACH * W + holder))

    def drop(xy):
        return np.c_[xy, np.ones(len(xy))] @ plane - heights(xy)
    return bow, float((drop(rim * BODY_REACH) < BODY_DROP * W).mean()), float((drop(foot) > FOOT_DROP * W).mean())


def not_a_stone(mesh, shape: str, L: float, W: float, frame) -> str | None:
    """Why the bump under `frame` (see stone_likeness) is no stone of that size, or None. seat_detect names every bump
    of about the right width: a band's sharp edge too, and a seat there is a hole in plain metal."""
    bow, _body, share = stone_likeness(mesh, shape, L, W, frame)
    if bow > TABLE_BOW * W:
        return f"the bump there is an edge or a ridge, not a stone (its top bows {bow:.2f} mm)"
    if share < FOOT_SHARE:
        return f"no stone stands out of the metal there (it falls away on {share:.0%} of the way round)"
    return None


def _thin_mm2(man) -> float:
    """castability's area under the thinnest wall that casts, on one block of metal."""
    import castability as C
    rep, _ = C.analyse(np.asarray(seats.manifold_to_trimesh(man).triangles, np.float64), scale=1.0)
    return float(rep["checks"]["thickness"]["thin_area_mm2"]["below_fail"])


THIN_GROWTH = 0.5  # mm² a seat may add to the thin metal (job.step_seats' guard on the centre)


def fit_single(solid, shape: str, L: float, W: float, frame, r: dict, karat: int, bore=None):
    """The settings that seat one stone in the form `solid` (a manifold): the bare seat when the form's own metal rises
    past the girdle round the stone, else with a rim of the bezel wall. ([], reason) when the seat would cut the piece
    apart, leave thin metal or not hold the stone."""
    from cad.quality import STONE
    kw = r["seats_kwargs"]["seat_only"]
    pav = kw.get("pavilion_deg", seats.GEM["pavilion_deg"])
    size = max(L, W) + 2 * SINGLE_REACH
    block = solid ^ m3d.Manifold.cube((size,) * 3, center=True).translate(tuple(frame[:3, 3]))
    rim = seats.stone_rim(shape, L, W, frame, seat_rules.bezel_walls(W, karat), **kw)
    if bore is not None:  # the rim never enters the finger hole
        axis = np.asarray(bore["axis"], float) / np.linalg.norm(bore["axis"])
        hole = m3d.Manifold.cylinder(200.0, float(bore["radius"]) + 0.1, circular_segments=192, center=True)
        rim.bases = [rim.bases[0] - seats.place(hole, seats.frame_at(np.asarray(bore["center"], float), axis))]
    parts, thin = _bodies(block), None  # the form's own thin metal, measured only when the seat leaves too much
    reason = "no metal under the stone"
    bare = seats.apply_settings(block, [seats.single_seat(shape, L, W, frame, **kw)])
    remains = seats.stone_remains(bare, shape, L, W, frame, pav)
    for bases in ([], [rim]):
        seat = seats.single_seat(shape, L, W, frame, **kw)
        sets = [*bases, seat]
        seat.cutters.append(remains - bases[0].bases[0] if bases else remains)
        cut = seats.apply_settings(block, sets)
        gap = seats.held_gap(cut, shape, L, W, frame, pav)
        if gap > STONE["max_gap_deg"]:
            reason = f"nothing holds the stone over {gap:.0f} deg of its girdle"
            continue
        if _bodies(cut) != parts:
            reason = "the seat cuts the piece apart"
            continue
        after = _thin_mm2(cut)
        if after > THIN_GROWTH and thin is None:
            thin = _thin_mm2(block)
        if after <= (thin or 0.0) + THIN_GROWTH:
            return sets, None
        reason = f"the seat leaves {after - thin:.1f} mm2 of metal too thin to cast"
    return [], reason


def _sized_as(shape: str) -> str:
    """The calibrated table a cut's size comes from. A wedge has none: it is a cushion narrowed towards one end
    (seats.stone_outline), so it takes the cushion's."""
    return "cushion" if shape == "wedge" else shape


def single_settings(mesh, solid, det, group, stone_type, karat, taken=(), bore=None):
    """The seats of a group of single stones, one at each of its domes, all of one size: the largest standard size at
    which the most of them seat. taken: (point, radius) of the stones already seated.
    Returns (settings, rules, (length, width), reasons a stone was not seated)."""
    import recommend
    shape = group.get("shape") or "round"
    setting = group.get("setting") or "bezel"
    read = float(group["width_mm"])
    if shape not in seats.SEATED_SHAPES:
        return [], None, (read, read), [f"no seat is known for a {shape} stone"]
    best = None
    for f in SINGLE_FIT:
        s = recommend.snap_stone(_sized_as(shape), read * f, (group.get("colour") or "colourless") in ("colourless", "white"))
        L, W = float(s["length"]), float(s["width"])
        if W > read + 1e-9 or (best and W >= best[2][1]):
            continue
        r = _rules(stone_type, shape, W, karat, setting, group.get("colour"))
        kw = r["seats_kwargs"]["seat_only"]
        level = seats.table_level(shape, W, kw.get("pavilion_deg", seats.GEM["pavilion_deg"]),
                                  kw.get("crown_deg", seats.GEM["crown_deg"]))
        sets, why, here = [], [], list(taken)
        for k in group.get("domes", []):
            dome = det.domes[k]
            if np.isfinite(dome.width_mm) and W > BUMP_SPREAD * dome.width_mm:
                why.append(f"the form's bump is {dome.width_mm:.1f} mm wide, the stone {W:g}")
                continue
            top, x = dome_frame(mesh, dome, shape, L, W)
            n = dome.normal / np.linalg.norm(dome.normal)
            if any(np.linalg.norm(top - p) < max(L, W) / 2 + rad for p, rad in here):
                why.append("another stone is seated there")
                continue
            reason = not_a_stone(mesh, shape, L, W, seats.frame_at(top, n, x))
            if reason:
                why.append(reason)
                continue
            one, reason = fit_single(solid, shape, L, W, seats.frame_at(top - n * level, n, x), r, karat, bore)
            if reason:
                why.append(reason)
                continue
            one[-1].meta.update(dome=k, policy=r)
            here.append((top, max(L, W) / 2))
            sets.append(one)
        if best is None or len(sets) > len(best[0]):
            best = (sets, r, (L, W), why)
        if not why:
            break
    return best


# --- the main stone of a piece that is no ring --------------------------------------------------------

def _on_the_face(p, n, centre):
    """The front or the back: the piece hangs along Y with its face in XY (nonring.face_frame), and which of its two
    sides the photo shows is not known there."""
    return np.abs(n[:, 2]) > FACING


def _on_any_side(p, n, centre):
    """A stud or drop carries it on its face, a hoop on the outside of its loop."""
    return np.ones(len(p), bool)


def _outside_the_loop(p, n, centre):
    """The outside of the loop round the arm axis Y (nonring.cast_part), never the wrist side or an edge."""
    out = (p - centre) * [1.0, 0.0, 1.0]
    return (np.einsum("ij,ij->i", n, out) > 0) & (np.abs(n[:, 1]) < FACING)


FACING = 0.7  # cos 45 deg: a stone's axis nearer to a direction than that faces it
MAIN_STONE_SIDE = {"pendant": _on_the_face, "necklace": _on_the_face, "earring": _on_any_side,
                   "bracelet": _outside_the_loop}  # a ring's is at the head's top: job.head_apex
LOCATE_FIT = (1.0, 0.9, 1.1, 0.8, 1.2)  # the form's stone is looked for at these fractions of the read size


@dataclass
class Place:
    """Where a form carries a stone."""
    top: np.ndarray     # the middle of its table
    normal: np.ndarray  # out of the metal
    long: np.ndarray    # the direction of its length


def _table_seeds(mesh, side, centre, L: float, W: float, holder: float) -> np.ndarray:
    """Points of the surface with a nearly flat top of the stone's width round them and lower metal beyond it: a quick
    sieve before stone_likeness, about one point a stone."""
    step = W / 10
    P, fid = trimesh.sample.sample_surface(mesh, int(mesh.area / step ** 2), seed=0)
    N = mesh.face_normals[fid]
    tree, taken = cKDTree(P), np.zeros(len(P), bool)
    foot = W / 2 + holder
    lower = 0.7 * FOOT_SHARE * W / L  # less than the final share: a seed is off the middle, and a long stone passes its ring
    found = []
    for i in np.flatnonzero(side(P, N, centre)):
        if taken[i]:
            continue
        taken[tree.query_ball_point(P[i], W / 6)] = True
        q = tree.query_ball_point(P[i], foot + 0.35 * W)
        d, faces_out = P[q] - P[i], N[q] @ N[i] > 0
        h = d @ N[i]
        flat = np.linalg.norm(d - np.outer(h, N[i]), axis=1)
        table = h[(flat < 0.3 * W) & faces_out]
        if len(table) < 5 or np.ptp(table) > 2 * TABLE_BOW * W:
            continue
        ring = flat > foot + 0.1 * W
        x, y = seats.frame_at(P[i], N[i])[:3, :2].T
        sector = ((np.arctan2(d @ y, d @ x) / (2 * np.pi) + 0.5) * 12).astype(int) % 12

        def highest(where):
            high = np.full(12, -np.inf)
            np.maximum.at(high, sector[where], h[where])
            return high
        if (highest((flat > 0.2 * W) & (flat < 0.4 * W)) < -BODY_DROP * W).sum() > 2:
            continue
        share = float((highest(ring) < -FOOT_DROP * W / 2).mean())
        if share >= lower:
            found.append((-share, np.ptp(table), i))
    kept = []
    for _share, _bow, i in sorted(found):
        if all(np.linalg.norm(P[i] - P[k]) > W / 2 for k in kept):
            kept.append(i)
    return np.column_stack([P[kept], N[kept]]) if kept else np.zeros((0, 6))


def _settle(mesh, point, normal, shape: str, L: float, W: float) -> Place:
    """The place of the stone whose table `point` lies on: moved to the table's middle, its axis the table's own."""
    import seat_detect
    reach = np.linalg.norm(mesh.triangles_center - point, axis=1) < 2 * max(L, W) + mesh.edges_unique_length.max()
    local = mesh.submesh([np.flatnonzero(reach)], append=True).subdivide_to_size(W / 6, max_iter=20)
    for _ in range(3):
        top, long = dome_frame(local, seat_detect.Dome(point, normal, W, 0.0), shape, L, W)
        d = local.triangles_center - top
        on = (np.linalg.norm(d, axis=1) < 0.3 * W) & (local.face_normals @ normal > 0.9)
        if on.any():
            normal = (local.face_normals[on] * local.area_faces[on, None]).sum(0)
            normal /= np.linalg.norm(normal)
        point = top
    return Place(top, normal, long)


SQUARE_CUTS = ("princess", "radiant", "cushion")


def _turned(mesh, place: Place, shape: str, L: float, W: float, holder: float) -> Place:
    """The place turned the way its cut lies there, in steps of 45 deg: the table of a cut as long as it is wide does
    not tell its direction (dome_frame). A square lies along the way its table is narrowest, a heart as its outline
    fits the form best."""
    if L > 1.02 * W or shape not in (*SQUARE_CUTS, "heart"):
        return place
    n, top = place.normal, place.top
    ways = [math.cos(a) * place.long + math.sin(a) * np.cross(n, place.long)
            for a in np.arange(2 if shape in SQUARE_CUTS else 8) * math.pi / 4]
    if shape == "heart":
        def fit(way):
            _bow, body, share = stone_likeness(mesh, shape, L, W, seats.frame_at(top, n, way), holder)
            return body + share
        return Place(top, n, max(ways, key=fit))
    d = mesh.triangles_center - top
    table = d[(np.linalg.norm(d, axis=1) < 0.75 * W) & (np.abs(d @ n) < TABLE_BAND * seats.crown_height(W))
              & (mesh.face_normals @ n > 0.9)]
    if not len(table):  # a bump that _main_stone turns down: it has no table at all
        return place
    return Place(top, n, min(ways, key=lambda way: round(np.percentile(np.abs(table @ way), 99), 2)))


def _rank(at, side) -> float:
    """Among stones of one size the main stone (lowest first): the furthest out on a loop, else nearest the middle of
    the piece's face."""
    return -float(np.hypot(at[0], at[2])) if side is _outside_the_loop else float(np.hypot(at[0], at[1]))


def _main_stone(mesh, side, shape: str, L: float, W: float, holder: float) -> Place | None:
    """The place on one piece where a stone of about this size stands (the nearest size first, then _rank)."""
    centre = mesh.bounding_box.centroid
    for f in LOCATE_FIT:
        found = []
        for seed in _table_seeds(mesh, side, centre, f * L, f * W, holder):
            place = _settle(mesh, seed[:3], seed[3:], shape, f * L, f * W)
            if not side(place.top[None], place.normal[None], centre)[0]:
                continue
            place = _turned(mesh, place, shape, f * L, f * W, holder)
            bow, body, share = stone_likeness(mesh, shape, f * L, f * W,
                                              seats.frame_at(place.top, place.normal, place.long), holder)
            if bow > TABLE_BOW * f * W or body < BODY_SHARE or share < FOOT_SHARE:
                continue
            found.append((bow, place))
        if found:
            main = min((place for _, place in found), key=lambda p: _rank(p.top - centre, side))
            # the same stone met twice, once off its middle: the flatter table
            same = [(bow, place) for bow, place in found if np.linalg.norm(place.top - main.top) < f * W]
            return min(same, key=lambda x: x[0])[1]
    return None


def _pieces(mesh, category: str) -> list:
    """The pair of earrings one by one (earring.make_earring lays them side by side along X), else the piece."""
    middle = mesh.bounds[:, 0].mean()
    lo, hi = mesh.triangles[:, :, 0].min(1), mesh.triangles[:, :, 0].max(1)
    if category != "earring" or ((lo <= middle) & (hi >= middle)).any():
        return [mesh]
    return [mesh.submesh([np.flatnonzero(half)], append=True) for half in (hi < middle, lo > middle)]


def main_stones(mesh, category: str, shape: str, L: float, W: float, setting: str | None = None,
                karat: int = 18) -> tuple[list[Place], str | None]:
    """Where a pendant, necklace, earring or bracelet carries its main stone, one place on each earring of a pair, or
    ([], why it was not found). A ring's is at the top of its head (job.head_apex)."""
    if category not in MAIN_STONE_SIDE:
        raise ValueError(f"main stone: no place known for a {category!r}, only for {tuple(MAIN_STONE_SIDE)}")
    outline = shape if shape in seats.SEATED_SHAPES else "round"  # located all the same; the seat says it is unknown
    holder = seat_rules.bezel_walls(W, karat)[0] if setting == "bezel" else 0.0
    pieces = _pieces(mesh, category)
    places = [_main_stone(p, MAIN_STONE_SIDE[category], outline, L, W, holder) for p in pieces]
    if None in places:
        which = f" on {places.count(None)} of the {len(pieces)} earrings" if len(pieces) > 1 else ""
        return [], f"no {shape} stone of about {L:g} x {W:g} mm stands out of the {category}{which}"
    return places, None


def seat_alike(metal, places, shape: str, size, rules: dict, karat: int):
    """The same seat at further places (the other earring of a pair): (metal, one settings list per stone seated,
    reasons a place was not)."""
    L, W = size
    kw = rules["seats_kwargs"]["seat_only"]
    level = seats.table_level(shape, W, kw.get("pavilion_deg", seats.GEM["pavilion_deg"]),
                              kw.get("crown_deg", seats.GEM["crown_deg"]))
    solid, done, why = seats.trimesh_to_manifold(metal), [], []
    for p in places:
        sets, reason = fit_single(solid, shape, L, W, seats.frame_at(p.top - p.normal * level, p.normal, p.long), rules,
                                  karat)
        if reason:
            why.append(reason)
            continue
        sets[-1].meta["policy"] = rules
        done.append(sets)
        solid = seats.apply_settings(solid, sets)
    return (seats.manifold_to_trimesh(solid) if done else metal), done, why


def with_main_stone(mesh, det, spec, karat: int):
    """det with the single centre stone of a piece that is no ring moved from the largest bump to where main_stones
    finds it. The centre of a ring, or without a reading, stays where the detection saw it."""
    category = category_of(spec)
    centres = [g for g in det.groups if g.get("role") == "centre" and int(g.get("count") or 1) == 1
               and g.get("found") == "domes" and g.get("width_mm")]
    if category in (None, "ring") or not centres:
        return det
    import copy
    import recommend
    import seat_detect
    out = copy.copy(det)
    out.domes, out.groups = list(det.domes), [dict(g) for g in det.groups]
    for g in (g for g in out.groups if any(g["group"] == c["group"] for c in centres)):
        shape, W = g.get("shape") or "round", float(g["width_mm"])
        L = float(recommend.snap_stone(_sized_as(shape), W)["length"]) if shape in seats.SEATED_SHAPES else W
        places, g["not_located"] = main_stones(mesh, category, shape, L, W, g.get("setting"), karat)
        g["domes"] = list(range(len(out.domes), len(out.domes) + len(places)))
        out.domes += [seat_detect.Dome(p.top, p.normal, W, 0.0) for p in places]
    return out


def _girdle_overlaps(st) -> int:
    """Stones whose girdle rings (tilted with their seats, at the girdle height above the seat plane) touch:
    surface_pave.girdle_clashes on the built seat frames with no gap allowed."""
    fr = st.meta["seat_frames"]
    if len(fr) < 2:
        return 0
    P = np.array([f[:3, 3] for f in fr])
    N = np.array([f[:3, 2] for f in fr])
    return len(sp.girdle_clashes(P, N, st.meta["sizes"], gap=0.0, seat_depth=0.0,
                                 pavilion_deg=st.meta.get("pavilion_deg", seats.GEM["pavilion_deg"])))


def skin_between(metal, st) -> np.ndarray:
    """Metal under the plate between each stone and its nearest neighbour (NaN for a stone with no neighbour
    within 1.3 pitch): the skin the rule means, measured where two seats meet inside the field. surface_pave's
    skin_under looks half a pitch along the lattice direction, which at the field border lands outside the
    field (a tile seam, CB02)."""
    fr = st.meta["seat_frames"]
    out = np.full(len(fr), np.nan)
    if len(fr) < 2:
        return out
    P = np.array([f[:3, 3] for f in fr])
    N = np.array([f[:3, 2] for f in fr])
    d, j = cKDTree(P).query(P, 2)
    d, j = d[:, 1], j[:, 1]
    ok = d <= 1.3 * st.meta["pitch"]
    n = N + N[j]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    mid = (P + P[j]) / 2
    o = mid + 0.6 * n
    for i, iv in enumerate(sp.metal_intervals(metal, o, -n, reach=5.0)):
        # the plate top: the first metal 0.3–0.9 below the origin (a seat plane ± chord sag), not a bead
        hit = [(a, b) for a, b in iv if 0.3 <= a <= 0.9]
        if ok[i] and hit:
            out[i] = hit[0][1] - hit[0][0]
    return out


def plate_under(metal, st, n_dir: int = 6, reach: float = 4.0) -> np.ndarray:
    """Metal under each seat (#67: plate ≥ 0.40 under every seat): along the seat axis at n_dir points just
    outside the through-hole, from the seat cone down to the first air; the minimum per stone.
    NaN: no metal there, or metal without an end within `reach`."""
    fr = st.meta["seat_frames"]
    hole = st.meta.get("hole_d") or 0.45 * st.stone_d
    sizes = st.meta.get("sizes") or [st.stone_d] * len(fr)
    o, d, own = [], [], []
    for i, (f, D) in enumerate(zip(fr, sizes)):
        r = hole / 2 + 0.12 * D
        for a in np.linspace(0, 2 * math.pi, n_dir, endpoint=False):
            o.append(f[:3, 3] + r * (math.cos(a) * f[:3, 0] + math.sin(a) * f[:3, 1]) + 0.05 * f[:3, 2])
            d.append(-f[:3, 2])
            own.append(i)
    out = np.full(len(fr), np.nan)
    for k, iv in enumerate(sp.metal_intervals(metal, np.array(o), np.array(d), reach=reach)):
        if iv:
            t = iv[0][1] - iv[0][0]
            i = own[k]
            out[i] = t if np.isnan(out[i]) else min(out[i], t)
    return out


def measure(metal, st) -> dict:
    """The #67 acceptance numbers on the built metal for one surface_pave setting."""
    rep = st.meta["report"]
    skin = skin_between(metal, st)
    fin = skin[np.isfinite(skin)]
    lo, hi = CHECK["skin_range"]
    share = float(np.mean((fin >= 0.6) & (fin <= 0.9))) if len(fin) else 0.0
    pu = plate_under(metal, st)
    pu = pu[np.isfinite(pu)]
    plate = float(np.mean(pu >= CHECK["plate_min"])) if len(pu) else 0.0
    med = float(np.median(fin)) if len(fin) else float("nan")  # one stone alone has no metal between seats
    D = rep["stone_d"]
    pitch50 = rep["pitch_nn_p10_p50_p90"][1]
    overl = _girdle_overlaps(st)
    problems = []
    if plate < CHECK["plate_share_min"]:
        problems.append(f"plate ≥ {CHECK['plate_min']} under only {plate:.0%} of the seats")
    if len(fin) and not lo <= med <= hi:
        problems.append(f"median skin {med:.2f} outside {lo}-{hi}")
    if rep["bead_d"] < CHECK["bead_min"]:
        problems.append(f"beads {rep['bead_d']} < {CHECK['bead_min']}")
    if pitch50 is not None and not (D + CHECK["pitch_slack"][0] - 0.02 <= pitch50 <= D + CHECK["pitch_slack"][1]):
        problems.append(f"pitch p50 {pitch50} outside stone + {CHECK['pitch_slack']}")
    if overl:
        problems.append(f"{overl} girdle overlaps")
    hr = rep["hole_ratio"]
    if not CHECK["hole_ratio"][0] <= hr <= CHECK["hole_ratio"][1]:
        problems.append(f"hole ratio {hr}")
    return {"stones": rep["stones"], "stone_d": D, "sizes": rep["sizes"], "pitch_p50": pitch50,
            "beads": rep["beads"], "bead_d": rep["bead_d"], "beads_per_stone": rep["beads_per_stone"],
            "hole_d": rep["hole_d"], "through_or_open": rep["open_back_or_through"], "blind": rep["blind_holes"],
            "skin_p10_p50_p90": np.percentile(fin, [10, 50, 90]).round(3).tolist() if len(fin) else None,
            "skin_share_in_range": round(share, 3), "plate_share_ge_0.40": round(plate, 3),
            "plate_under_seat_p5_p50": np.percentile(pu, [5, 50]).round(3).tolist() if len(pu) else None,
            "skin_median": None if not np.isfinite(med) else round(med, 3), "girdle_overlaps": overl,
            "ok": not problems, "problems": problems}


def budget(mesh: trimesh.Trimesh, max_faces: int = 1_000_000, keep_genus: bool = True) -> tuple[trimesh.Trimesh, dict]:
    """Bring an AI mesh under max_faces before detection and booleans: manifold3d simplify at 5, 10, then
    20 µm (a resin printer's step is 25–50 µm), keeping the genus. CB09's repaired mesh is 2.6 M faces
    (repair's decimation did not reach the budget) and the seats build on it ran past 9 GB. keep_genus=False
    (after a voxel remesh, whose micro tunnels change the genus): the volume within 0.2 % instead."""
    info = {"faces_in": len(mesh.faces)}
    if len(mesh.faces) <= max_faces:
        return mesh, info
    man = seats.trimesh_to_manifold(mesh)
    for eps in (0.005, 0.01, 0.02):
        s = man.simplify(eps)
        same = s.genus() == man.genus() if keep_genus else abs(s.volume() / man.volume() - 1) < 0.002
        if s.num_tri() <= max_faces and same:
            out = seats.manifold_to_trimesh(s)
            return out, info | {"faces_out": len(out.faces), "simplify_mm": eps,
                                "volume_change": round(s.volume() / man.volume() - 1, 5)}
    return mesh, info | {"note": "no simplify kept the genus under the budget"}


def _welds_closed(man) -> bool:
    """castability.prepare's own reading of the mesh (float32 vertices, the precision of the delivered STL):
    one or more closed solids, no open shell, and (almost) no edge pinched by the float32 rounding."""
    import castability as C
    tm = seats.manifold_to_trimesh(man)
    r = C.prepare(np.asarray(tm.triangles, np.float64), scale=1.0)
    return bool(r["ok"]) and not r["open_shells"] and _pinched_share(tm) <= PINCH_MAX


PINCH_MAX = 1e-4  # CB01's delivered STL: 1 edge of 597 k used by 4 faces


def _pinched_share(tm: trimesh.Trimesh) -> float:
    """Share of edges used by more than two faces once the vertices are rounded to float32 and merged, as the
    delivered STL is read: castability.prepare's exact-duplicate retry passes a mesh whose float32 copy pinches
    (CB16 pre-hollowed: 10 k such edges, 1 655 bodies and 3 800 mm² of open surface in the STL)."""
    v = np.asarray(tm.vertices, np.float32)
    _u, inv = np.unique(v, axis=0, return_inverse=True)
    f = inv.reshape(-1)[np.asarray(tm.faces)]
    e = np.sort(f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    _e, c = np.unique(e, axis=0, return_counts=True)
    return float(np.mean(c > 2)) if len(c) else 0.0


# sliver merge tolerances, finest first: 1 µm is the engine's sliver convention (lighten simplify_mm, parts.SLIVER_MM).
# 5 µm on a dense marching-cubes skin dropped H1's seated metal 1.18 M → 0.37 M faces and its detail edge p95
# 0.077 → 0.129 mm, past the printer bar (#280, ledger #57: a deliverable keeps its detail); 1 µm kept 0.75 M
FINISH_EPS = (0.001, 0.005, 0.01)


def finish(metal: trimesh.Trimesh, eps=FINISH_EPS) -> tuple[trimesh.Trimesh, dict]:
    """Make the seated mesh a solid that survives the float32 STL. Cutters grazing an AI surface leave micron
    slivers and distinct vertices closer than float32 resolution; welded, they pinch into edges shared by
    4–18 faces and castability finds no closed solid (CB03, CB05).
    1. manifold3d simplify at 1, 5, then 10 µm (far below a resin printer's 25–50 µm step), dropping
       zero-volume shells; kept as soon as castability.prepare reads a closed solid;
    2. otherwise repair.repair (its manifold / voxel remesh path, the engine's repair for AI meshes), then
       the face budget."""
    man = seats.trimesh_to_manifold(metal)
    v0 = man.volume()
    for e in eps:
        s = _drop_slivers(man.simplify(e))
        if _welds_closed(s):
            return seats.manifold_to_trimesh(s), {"simplify_mm": e, "volume_change_mm3": round(s.volume() - v0, 4)}
    import repair
    fixed, info = repair.repair(seats.manifold_to_trimesh(_drop_slivers(man.simplify(eps[0]))), floor=False)
    fixed, bud = budget(fixed, 800_000, keep_genus=False)
    m2 = seats.trimesh_to_manifold(fixed)
    return fixed, {"simplify_mm": eps[0], "repair": info.get("path"), "budget": bud,
                   "volume_change_mm3": round(m2.volume() - v0, 4), "welds_closed": _welds_closed(m2)}


def _bodies(mesh, min_mm3: float = 0.5) -> int:
    man = seats.trimesh_to_manifold(mesh) if isinstance(mesh, trimesh.Trimesh) else mesh
    return sum(p.volume() >= min_mm3 for p in man.decompose())


def _drop_slivers(man, min_mm3: float = 0.5):
    """Zero-volume shells and chips (< min_mm3) left by cutters grazing the AI surface; surface_pave.apply's
    own chip rule."""
    import manifold3d as m3d
    parts = man.decompose()
    keep = [p for p in parts if p.volume() >= min_mm3] or [max(parts, key=lambda p: p.volume())]
    if len(keep) == len(parts):
        return man
    return m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1 else keep[0]


COUNT_TOL = 0.15  # #67: stone count within ±15 % of the designer reading
FIT_WINDOW = (0.75, 1.35)  # the count fit's size range around the photo size (CB01 0.9 → 1.1 at 1.0)


def fit_count(group, placed: int, photo_mm: float | None = None):
    """The size a designer would step to when the field holds a count far from the one the photo shows: the
    hex density scales with 1/pitch², so D' = D·√(placed / read). Snapped to the melee table, 0.8–2.0, and
    kept within recommend's 0.5–2× of the photo size. None when the count is already within COUNT_TOL."""
    tgt = group.get("count")
    if not tgt or not placed or abs(placed - tgt) <= COUNT_TOL * tgt:
        return None
    d = float(group["width_mm"])
    want = (d + 0.05) * math.sqrt(placed / tgt) - 0.05
    lo, hi = 0.8, 2.0
    if photo_mm:  # a graduation, not a different stone: within 0.75–1.35× the photo's size
        lo, hi = max(lo, FIT_WINDOW[0] * photo_mm), min(hi, FIT_WINDOW[1] * photo_mm)
    new = float(seats.snap_stone(min(hi, max(lo, want))))
    # a size outside the table (or a window it cannot meet) must not come back against the count: a 3 mm field with
    # too many stones was cut down to 2.0
    return None if abs(new - d) < 1e-6 or lo > hi or (new - d) * (want - d) <= 0 else new


def _hot_spots(flow) -> np.ndarray:
    """The hot-spot feeder points of a flow report (one per mass the earlier feeders reach only through a neck)."""
    pts = [s["point"] for s in (flow or {}).get("suggested_sprues") or [] if s.get("reason") == "hot spot"]
    return np.asarray(pts, float).reshape(-1, 3)


def _fail_points(rep, before=None, new_mm: float = 1.5) -> list:
    """Locations of castability FAIL findings (thin webs and walls, fusing gaps). A flow FAIL (too many hot-spot
    feeders) has no locations of its own: its points are the hot spots the seats created, those farther than
    `new_mm` from every hot spot of the unseated form `before` (CB21: 7 -> 29 feeders, #67)."""
    pts = []
    for name, ck in (rep.get("checks") or {}).items():
        if ck.get("verdict") != "fail":
            continue
        if name == "flow":
            hot, old = _hot_spots(ck), _hot_spots(((before or {}).get("checks") or {}).get("flow"))
            if len(hot) and len(old):
                hot = hot[cKDTree(old).query(hot)[0] > new_mm]
            pts += list(hot)
        for loc in ck.get("locations") or []:
            if loc.get("level") == "fail" and loc.get("centre") is not None:
                pts.append(np.asarray(loc["centre"], float))
        for fp in ck.get("fusing_pairs") or []:
            if fp.get("level") == "fail" and fp.get("location") is not None:
                pts.append(np.asarray(fp["location"], float))
    return pts



def hot_spot_owners(flow, before=None, fields=None, new_mm: float = 1.5, seat_mm: float = 3.0,
                    lobe_mm: float = 3.0, far_mm: float = 10.0) -> dict:
    """Attribute the hot-spot feeders of a seated piece's flow report (CB21: 33 against 21.85, #67).
    Each hot spot is the form's own when it lies within `new_mm` of a hot spot of the unseated form's flow
    report `before` (as `_fail_points`), else the pavé field ({field: seat centres}) with the nearest seat
    within `seat_mm`, else "off-field". A hot spot farther than `far_mm` from every seat is the form's too: the
    seats cannot have made it, and the form's masses move with the cell grid (CB21's cuff ends: 2.0–7.4 mm from
    the unseated form's hot spots, 26–46 mm from any seat). Within each owner, hot spots closer than `lobe_mm` (single linkage) are
    one lobe: a lobe of many hot spots is one mass the plate splits, a lobe of one is a lone mass.
    Returns {"n", "owners": {owner: {"count", "lobes", "lobe_sizes", "thickness_mm", "seat_mm", "points"}}}."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    sprues = [s for s in (flow or {}).get("suggested_sprues") or [] if s.get("reason") == "hot spot"]
    hot = np.asarray([s["point"] for s in sprues], float).reshape(-1, 3)
    thick = np.asarray([s.get("thickness_mm", 0.0) for s in sprues], float)
    old = _hot_spots(before)
    owner = np.array(["off-field"] * len(hot), dtype=object)
    d_seat = np.full(len(hot), np.inf)
    for f, cs in (fields or {}).items():
        cs = np.asarray(cs, float).reshape(-1, 3)
        if len(cs) and len(hot):
            d = cKDTree(cs).query(hot)[0]
            near = (d <= seat_mm) & (d < d_seat)
            owner[near], d_seat[near] = f"field {f}", d[near]
            d_seat = np.minimum(d_seat, d)
    if len(old) and len(hot):
        owner[cKDTree(old).query(hot)[0] <= new_mm] = "form"
    if fields:
        owner[d_seat > far_mm] = "form"
    out = {}
    for o in sorted(set(owner), key=str):
        idx = np.flatnonzero(owner == o)
        P = hot[idx]
        pairs = cKDTree(P).query_pairs(lobe_mm, output_type="ndarray") if len(P) > 1 else np.zeros((0, 2), int)
        n_l, lab = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])),
                                                   shape=(len(P), len(P))), directed=False)
        out[o] = {"count": int(len(idx)), "lobes": int(n_l),
                  "lobe_sizes": sorted((int(c) for c in np.bincount(lab)), reverse=True),
                  "thickness_mm": [round(float(t), 2) for t in thick[idx]],
                  "seat_mm": [None if not np.isfinite(d) else round(float(d), 2) for d in d_seat[idx]],
                  "points": np.round(P, 2).tolist()}
    return {"n": int(len(hot)), "owners": out}

SCOOP = {
    "near": 6.0,       # the cavity starts within this of a hot spot the seats added (CB21: 4 → 30, 6 → 27 feeders)
    "wall_over": 0.4,  # wall under every visible face of the seated metal (the seat pits too) = skin + this
    "min_drop": 1,     # kept only when the feeder count drops by at least this
}


def _wrist_faces(tm, frame):
    """lighten.classify_faces, plus every face the wrist sees: facing the axis, with no metal between it and
    the axis. CB21's cuff head sits outside the bore radius (inner face at R 28.0 against the bore's 25.5),
    and its Tripo inner face is bumpy, so the bore tolerance of 0.3 conceals only 5 % of the head."""
    import lighten as LG
    concealed, side = LG.classify_faces(tm, frame)
    if frame.kind != "ring":
        return concealed, side
    c, n = tm.triangles_center, tm.face_normals
    q = c - frame.center
    rad = q - np.outer(q @ frame.axis, frame.axis)
    r = np.linalg.norm(rad, axis=1)
    inward = -rad / np.maximum(r, 1e-9)[:, None]
    cand = np.flatnonzero(~concealed & (np.einsum("ij,ij->i", n, inward) > 0.5) & (r < frame.radius + 6.0))
    if len(cand):
        o = c[cand] + 0.02 * inward[cand]
        # any metal on the segment to the axis hides the face from the wrist; the band's far side lies beyond it
        blocked = rays.first_hit(tm, o, inward[cand])[0] < r[cand]
        concealed[cand[~blocked]] = True
    return concealed, side & ~concealed


def core_scoop(metal, points, skin: float, karat: int, category=None, back=None):
    """A local open back under the masses the seats cut off (#67, CB21): from the concealed side (a bangle's
    wrist face, `_wrist_faces`; else `back`), only within SCOOP['near'] of `points`, leaving skin +
    SCOOP['wall_over'] (at least the karat's recommended wall) under every visible face of the seated metal,
    the seat pits included, so every seat keeps its plate. Returns (trimesh, report) or None."""
    import lighten as LG
    frame = LG.detect_frame(metal, None)  # a bore at any radius (a bangle's wrist), else the pose back
    if frame.kind != "ring":
        frame = LG.detect_frame(metal, category, back)
    F = LG.prepare(metal, frame=frame, classify=_wrist_faces)
    P = np.asarray(points, float).reshape(-1, 3)
    if not len(P):
        return None
    g = LG._grid_points(F.origin, F.pitch, F.inside.shape)
    region = (cKDTree(P).query(g, distance_upper_bound=SCOOP["near"])[0] <= SCOOP["near"]).reshape(F.inside.shape)
    wall = skin + SCOOP["wall_over"]
    # the lightest version's 0.5 mm minimum depth: CB21's head core is 4.6 thick, so the channel between two 1.25
    # walls is ~2 mm wide and the recommended 1.0 opening kept 2.5 of its 20 mm³ line of sight (#67)
    fl = LG.RECOMMENDED[f"{karat}k"]
    r = LG.lighten(F, "open_back", karat=f"{karat}k", version="lightest", wall=max(wall, fl["wall"]),
                   rail=fl["rail"], region=region)
    rep = {"frame": F.frame.kind, "wall_mm": round(max(wall, r.params["wall"]), 3), "points": len(P),
           "removed_mm3": round(r.volume_in_mm3 - r.volume_mm3, 2), "checks": r.checks}
    if r.checks.get("fallback") or r.volume_in_mm3 - r.volume_mm3 < 1.0:
        return None
    return LG.to_trimesh(r.manifold), rep


def _verdict(rep, check: str):
    return (((rep or {}).get("checks") or {}).get(check) or {}).get("verdict")


def _feeders(rep) -> int:
    return int(((rep.get("checks") or {}).get("flow") or {}).get("extremes", {}).get("hot_feeders", 0))


def _scoop_guard(metal, before, kind, skin, karat, category, back):
    """When the seated piece fails flow but the AI form does not, scoop the cores under the hot spots the seats
    added (`core_scoop`) and keep it only if the castability adds no FAIL and the feeder count drops."""
    import castability as C
    after, _ = C.analyse(np.asarray(finish(metal)[0].triangles, np.float64), kind=kind, scale=1.0)
    fl, fl0 = (after.get("checks") or {}).get("flow", {}), (before.get("checks") or {}).get("flow", {})
    rep = {"feeders_before": _feeders(after)}
    if fl.get("verdict") != "fail" or fl0.get("verdict") == "fail":
        return metal, None
    pts = _fail_points({"checks": {"flow": fl}}, before)
    out = core_scoop(metal, pts, skin, karat, category, back)
    _release()
    if out is None:
        return metal, {**rep, "applied": False, "reason": "no concealed line of sight to the cores"}
    new, srep = out
    res, _ = C.analyse(np.asarray(finish(new)[0].triangles, np.float64), kind=kind, scale=1.0)
    rep.update(srep, feeders_after=_feeders(res), verdict_after=res.get("verdict"))
    worse = [k for k, c in (res.get("checks") or {}).items()
             if c.get("verdict") == "fail" and (after.get("checks") or {}).get(k, {}).get("verdict") != "fail"]
    ok = not worse and rep["feeders_after"] <= rep["feeders_before"] - SCOOP["min_drop"]
    rep.update(applied=bool(ok), new_fails=worse)
    return (new if ok else metal), rep


def keep_out(settings):
    """The space the built seats need empty (castfix's keep-out): every cutter of every setting (stone and
    clearance shell, seat cone, through-hole, the open back or pocket under the pavé, drains) and the post
    cutters (cast-in-place stone bodies). None when nothing was cut."""
    import manifold3d as m3d
    parts = [c for st in settings for c in list(st.cutters) + list(st.post_cutters)]
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if parts else None


def _release():
    """Return freed memory to the OS between whole-piece rebuilds: the boolean and decimate passes leave glibc
    arenas several GB large, and CB09's guard round (a 557 k-face lotus, ~500 seats) ran out of 15 GB."""
    import ctypes
    import gc
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:  # not glibc
        pass


def _castability_guard(mesh, metal, settings, det, rows, stone_type, karat, skin, spec, closed_back, near=2.5,
                       before=None, exit_ok=None, bore=None, rounds: int = 2, chips: int = 0, solid=None,
                       regions=None, keep_off=()):
    """The seats must not add a casting defect. While a castability sub-check FAILs on the seated piece but not
    on the AI form (up to `rounds` times): every pavé field with a stone or a drain within `near` mm of a fail
    location is rebuilt with the back kept closed for those stones only (no cavity or drain there; the skin
    stays). A flow FAIL has no location of its own and closes nothing (`_scoop_guard` answers it). Returns (the
    castability report of the input or None if nothing changed, the metal, its chips, whether the last seated
    metal measured still failed flow while the input did not). solid: the form the seats are cut into (`mesh` or
    its working copy)."""
    import castability as C
    solid = mesh if solid is None else solid
    kind = "ring" if spec is not None and spec.piece.category == "ring" else None
    if before is None:
        before, _ = C.analyse(np.asarray(solid.triangles, np.float64), kind=kind, scale=1.0)
    changed, pts_all, flow_new = False, [], False
    for _ in range(rounds):
        after, _ = C.analyse(np.asarray(finish(metal)[0].triangles, np.float64), kind=kind, scale=1.0)
        _release()
        flow_new = (_verdict(after, "flow") == "fail") and _verdict(before, "flow") != "fail"
        new_fail = [k for k, c in (after.get("checks") or {}).items()
                    if c.get("verdict") == "fail" and (before.get("checks") or {}).get(k, {}).get("verdict") != "fail"]
        # a flow FAIL closes nothing: its points are hot spots, and closing the backs there barely moves the count
        # (CB21 33 → 32 and 30 → 34, CB16 40 → 41) but pushes the melee skin out of range (1.72, 1.69, 1.35
        # against 0.55–0.95); the cause is the head's core (COMPLEX_SEATS.md §7), which the scoop guard handles
        pts = _fail_points({"checks": {k: after["checks"][k] for k in new_fail if k != "flow"}}, before)
        if not new_fail or not pts:
            break
        pts_all += pts
        P = np.array(pts_all)
        hit = False
        for i, st in enumerate(settings):
            if st.kind != "surface_pave":
                continue
            fr = np.array([f[:3, 3] for f in st.meta["seat_frames"]])
            segs = [np.linspace(np.asarray(a), np.asarray(b), 12) for a, b in st.meta.get("drains", [])]
            probe = np.concatenate([fr] + segs) if segs else fr
            if cKDTree(probe).query(P)[0].min() > near:
                continue
            g = next(x for x in det.groups if st.meta.get("field") in (x.get("fields") or []))
            # keep what this field already closed or left out (an earlier round, the thin-plate rounds)
            prev_pts, prev_r = st.meta.get("closed_near") or (None, 2.5)
            n_prev = 0 if prev_pts is None else len(prev_pts)
            cn = np.concatenate([np.asarray(prev_pts, float).reshape(-1, 3) if n_prev else np.zeros((0, 3)), P])
            cr = np.concatenate([np.broadcast_to(np.asarray(prev_r, float), (n_prev,)), np.full(len(P), 2.5)])
            new, _r = pave_settings(mesh, det, g, stone_type, karat, skin, d=st.stone_d, spec=spec,
                                    exit_ok=exit_ok, bore=bore, only=[st.meta["field"]], closed_near=cn,
                                    closed_r=cr, exclude_near=st.meta.get("exclude_near"),
                                    back=st.meta.get("back"), regions=regions, keep_off=keep_off)
            if new:
                for row in rows:
                    row["_settings"] = [new[0] if x is st else x for x in row.get("_settings", [])]
                settings[i] = new[0]
                closed_back.append(st.meta["field"])
                hit = changed = True
        if not hit:
            break
        metal = None
        _release()
        metal, chips = sp.apply(solid, settings)
        flow_new = True  # rebuilt after the last measurement: measured again by the scoop guard
    return (before if changed else None), metal, chips, flow_new


WORK_FACES = 600_000  # a denser form is thinned once before the seats are cut
WORK_EPS = 0.003      # mm: how far that may move a surface; a resin printer's step is 25-50 µm


def working_solid(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """The form the seats are cut into: `mesh`, or, when it is dense, its copy within WORK_EPS (every boolean, body
    count and castability run after it costs a fraction). The regions and domes keep the original faces."""
    if len(mesh.faces) <= WORK_FACES:
        return mesh
    man = seats.trimesh_to_manifold(mesh)
    thin = man.simplify(WORK_EPS)
    if thin.genus() != man.genus() or len(thin.decompose()) != len(man.decompose()):
        return mesh
    return seats.manifold_to_trimesh(thin)


def _gem(slot, setting, stone_type: str):
    """The 3DM gem of one seated stone, its girdle in the seat, with the policy's density and casting mode."""
    import export
    W, f, _kind = slot
    policy = setting.meta["policy"]
    at = f[:3, 3] + f[:3, 2] * seats.girdle_level(slot.shape, W, slot.pavilion_deg)
    size = (float(W),) if slot.shape == "round" else (float(slot.length), float(W))
    return export.Stone(slot.shape, size, tuple(at), tuple(f[:3, 2]),
                        setting.kind if setting.kind == "surface_pave" else policy["setting"], tuple(f[:3, 0]),
                        **policy["export_stone"])


def _bare_fields(skipped, settings) -> list[str]:
    """The problem of a pavé group whose fields left without stones are over SKIPPED_AREA_MAX of its area, or []."""
    bare = sum(f["area_mm2"] for f in skipped)
    share = bare / max(bare + sum(st.meta["report"]["region_area_mm2"] for st in settings), 1e-9)
    if share <= SKIPPED_AREA_MAX:
        return []
    why = "; ".join(dict.fromkeys(f["reason"] for f in skipped))
    return [f"{len(skipped)} pavé fields ({bare:.1f} mm², {share:.0%} of the group) left without stones: {why}"]


def _single_row(group, seated, r, size, why) -> dict:
    asked = max(int(group.get("count") or 1), len(group.get("domes") or []))  # a pair carries the reading's stone twice
    n = len(seated)
    why = [*why, group["not_located"]] if group.get("not_located") else why
    missing = asked - n - len(why)
    if missing > 0:
        why = [*why, f"{missing} not located on the form"]
    text = f"cut at {n} of {asked} detected domes" if n else "not cut"
    return {"group": group["group"], "role": group.get("role"), "shape": group.get("shape") or "round",
            "colour": group.get("colour"), "count_read": group.get("count"), "count": n, "seats_cut": n,
            "size_mm": list(size), "setting": r["setting"] if r else group.get("setting"),
            "cast_in_place": r["cast_in_place"] if r else None, "rims": sum(len(s) == 2 for s in seated),
            "seat": text + (": " + "; ".join(dict.fromkeys(why)) if why else ""), "not_cut": why}


def build(mesh: trimesh.Trimesh, det, spec=None, stone_type: str = "cz", karat: int = 18,
          skin: float = 0.8, photo_mm: dict | None = None, guard: bool = True, cast_before=None,
          taken=()) -> Built:
    """skin 0.8: the middle of the designers' 0.6 (pavedome) – 0.9 (mermaid) range, so the measured skin stays
    inside it where a curved skin sags. taken: (point, radius) of the stones `mesh` already carries.
    Every row says how many seats were cut (`seats_cut`) and why the others were not."""
    t0 = time.time()
    settings, rows = [], []
    det = with_main_stone(mesh, det, spec, karat)
    photo_mm = photo_mm or {}
    hollow = None
    pave_d = [g["width_mm"] for g in det.groups if g.get("found") == "pave_fields" and g.get("width_mm")]
    if pave_d:
        reach = sp.SURFACE_RULES["back_max"] + sp.SURFACE_RULES["seat_depth_ratio_ai"] * max(pave_d) + skin
        share = deep_share(mesh, det, reach)
        if share >= PREHOLLOW["deep_share"]:
            ph = prehollow(mesh, det, spec, karat, max(pave_d), skin)
            hollow = {"deep_share": round(share, 3), **(ph[2] if ph else {"applied": False})}
            if ph:
                mesh, det = ph[0], ph[1]
                hollow["applied"] = True
    bore = ring_bore(mesh, category_of(spec))
    exit_ok = hidden_exit(mesh, bore, det)
    solid, regions = working_solid(mesh), Regions(mesh)
    man, taken = seats.trimesh_to_manifold(solid), list(taken)
    singles = {}  # first: the pavé is laid round them
    for g in det.groups:
        if g.get("found") == "domes" and g.get("width_mm"):
            singles[g["group"]] = got = single_settings(mesh, man, det, g, stone_type, karat, taken, bore)
            taken += [(s[-1].meta["seat_frame"][:3, 3], max(got[2]) / 2) for s in got[0]]
    for g in det.groups:
        role, shape = g.get("role"), g.get("shape") or "round"
        if g.get("found") == "pave_fields" and g.get("width_mm"):
            skipped = []
            pave = dict(spec=spec, exit_ok=exit_ok, bore=bore, regions=regions, keep_off=taken)
            sts, r = pave_settings(mesh, det, g, stone_type, karat, skin, skipped=skipped, **pave)
            fit = fit_count(g, sum(s.meta["report"]["stones"] for s in sts), photo_mm.get(g["group"]))
            if fit is not None:
                skipped2 = []
                sts2, r2 = pave_settings(mesh, det, g, stone_type, karat, skin, d=fit, skipped=skipped2, **pave)
                n1, n2 = (sum(s.meta["report"]["stones"] for s in x) for x in (sts, sts2))
                tgt = float(g["count"])
                tried = {"first_mm": g["width_mm"], "first_count": n1, "refit_mm": fit, "refit_count": n2}
                if abs(n2 - tgt) < abs(n1 - tgt):
                    sts, r, skipped = sts2, r2, skipped2
                    g["width_mm"] = fit
                g["count_fit"] = tried
                del sts2
                import gc
                gc.collect()
            settings += sts
            rows.append({"group": g["group"], "role": role, "shape": "round", "colour": g.get("colour"),
                         "count_read": g.get("count"), "skipped_fields": skipped,
                         "count": int(sum(s.meta["report"]["stones"] for s in sts)), "size_mm": [g["width_mm"]] * 2,
                         "count_fit": g.get("count_fit"),
                         "setting": r["setting"], "cast_in_place": r["cast_in_place"],
                         "seat": f"cut at {len(sts)} detected pavé fields (surface_pave), stones set after casting" if sts else "not cut: no field large enough",
                         "_settings": sts})
        elif g.get("found") == "domes" and g.get("width_mm"):
            seated, r, size, why = singles[g["group"]]
            settings += [s for one in seated for s in one]
            rows.append(_single_row(g, seated, r, size, why))
        else:
            rows.append({"group": g["group"], "role": role, "shape": shape, "colour": g.get("colour"),
                         "count_read": g.get("count"), "count": 0, "seats_cut": 0, "size_mm": [None, None],
                         "setting": g.get("setting"), "cast_in_place": None, "seat": "not cut: not located on the form"})
    metal, chips = sp.apply(solid, settings) if settings else (solid, 0)
    n_in, closed_back = _bodies(solid), []
    if settings and _bodies(metal) > n_in:  # a cut severed a thin neck (CB02's tiles): close that field's back
        for i, st in enumerate(settings):
            if st.kind != "surface_pave" or _bodies(sp.apply(solid, [st])[0]) <= n_in:
                continue
            g = next(x for x in det.groups if st.meta.get("field") in (x.get("fields") or []))
            new, _r = pave_settings(mesh, det, g, stone_type, karat, skin, d=st.stone_d, back="keep",
                                    only=[st.meta["field"]], **{**pave, "exit_ok": None, "bore": None})
            if new:
                for row in rows:
                    row["_settings"] = [new[0] if x is st else x for x in row.get("_settings", [])]
                settings[i] = new[0]
                closed_back.append(st.meta["field"])
        metal, chips = sp.apply(solid, settings)
    cast, flow_new = None, False
    # what the guard finds it mends in the pavé fields; single stones were judged one by one (fit_single)
    guard = guard and any(st.kind == "surface_pave" for st in settings)
    if guard:
        _release()
        cast, metal, chips, flow_new = _castability_guard(mesh, metal, settings, det, rows, stone_type, karat, skin, spec,
                                                closed_back, before=cast_before, exit_ok=exit_ok, bore=bore,
                                                chips=chips, solid=solid, regions=regions, keep_off=taken)
    replated = False
    for _round in range(5 if settings else 0):  # until nothing changes; a stone still faulty after it fails the row
        # a seat whose plate reads under 0.40: first its back stays closed; if it is still thin (the AI form
        # itself is thin there: a lobe's edge, a snout) the stone is not set there, as a designer would not
        changed = False
        for i, st in enumerate(settings):
            if st.kind != "surface_pave":
                continue
            from bench import pave as gate  # only for pave: cad and bench are not loaded for other jobs
            from cad import quality
            pu = plate_under(metal, st)
            shut = st.meta.get("closed") or [False] * len(pu)
            thin_open = [f[:3, 3] for f, t, c in zip(st.meta["seat_frames"], pu, shut)
                         if np.isfinite(t) and t < CHECK["plate_min"] and not c]
            thin_shut = [f[:3, 3] for f, t, c in zip(st.meta["seat_frames"], pu, shut)
                         if np.isfinite(t) and t < CHECK["plate_min"] and c]
            # a stone the gate would refuse on the cut metal (open on one side, sunk, under three beads) is not set
            # read on the finished mesh, which is what ships
            man, stones = seats.trimesh_to_manifold(finish(metal)[0]), [_gem(slot, st, stone_type) for slot in st.stones]
            loose = [(f[:3, 3], float(slot[0])) for f, slot, r, n in
                     zip(st.meta["seat_frames"], st.stones, quality.stone_checks(man, stones)["rows"],
                         gate.held_beads(man, stones)) if r["problems"] or n < gate.BEADS]
            if not thin_open and not thin_shut and not loose:
                continue
            prev_pts, prev_r = st.meta.get("closed_near") or (None, 2.5)
            n_prev = 0 if prev_pts is None else len(prev_pts)
            pts = np.array(([] if prev_pts is None else list(prev_pts)) + thin_open).reshape(-1, 3)
            rr = np.concatenate([np.broadcast_to(np.asarray(prev_r, float), (n_prev,)), np.full(len(thin_open), 0.3)])
            ex_prev = st.meta.get("exclude_near")
            ex = np.array(([] if ex_prev is None else list(ex_prev)) + thin_shut
                          + [at for at, _d in loose]).reshape(-1, 3)
            g = next(x for x in det.groups if st.meta.get("field") in (x.get("fields") or []))
            new, _r = pave_settings(mesh, det, g, stone_type, karat, skin, d=st.stone_d, only=[st.meta["field"]],
                                    closed_near=pts if len(pts) else None, closed_r=rr if len(pts) else 2.5,
                                    exclude_near=ex if len(ex) else None, back=st.meta["back"], **pave)
            if new:
                new[0].meta["loose_at"] = st.meta.get("loose_at", []) + [
                    {"at": np.round(at, 2).tolist(), "size_mm": d} for at, d in loose]
                for row in rows:
                    row["_settings"] = [new[0] if x is st else x for x in row.get("_settings", [])]
                settings[i] = new[0]
                changed = True
        if not changed:
            break
        metal, chips = sp.apply(solid, settings)
        replated = True
    if guard and replated:
        # the thin-plate rebuilds change cavities the guard never measured (CB21: two 0.10 wire webs, #67)
        _release()
        cast2, metal, chips, flow_new = _castability_guard(mesh, metal, settings, det, rows, stone_type, karat, skin,
                                                           spec, closed_back, before=cast or cast_before,
                                                           exit_ok=exit_ok, bore=bore, chips=chips, solid=solid,
                                                           regions=regions, keep_off=taken)
        cast = cast or cast2
    scoop = None  # last: every rebuild above starts again from the AI form
    if flow_new and any(st.kind == "surface_pave" for st in settings):
        import castability as C
        kind = "ring" if spec is not None and spec.piece.category == "ring" else None
        b0 = cast or cast_before
        if b0 is None:
            b0, _ = C.analyse(np.asarray(solid.triangles, np.float64), kind=kind, scale=1.0)
        metal, scoop = _scoop_guard(metal, b0, kind, skin, karat, spec.piece.category if spec is not None else None,
                                    _pose_back(det))
        _release()
    # measured on the boolean result: the finish's simplify leaves long triangles on flat areas, and
    # metal_intervals' face gathering grows with the longest edge (CB16 ran out of memory); 1–5 µm changes nothing
    measured_on = metal
    metal, fin = finish(metal)
    gems = [_gem(slot, st, stone_type) for st in settings for slot in st.stones]
    for row in rows:
        sts = row.pop("_settings", [])
        if row["role"] and sts and sts[0].kind == "surface_pave":
            ms = [measure(measured_on, s) for s in sts]
            row["count"] = int(sum(m["stones"] for m in ms))  # after the guards and the thin-seat drops
            problems = [p for m in ms for p in m["problems"]] + _bare_fields(row["skipped_fields"], sts)
            from bench import pave  # the agent's sign-off: three beads, the gap, one body (one gate for both paths)
            stones = [_gem(slot, st, stone_type) for st in sts for slot in st.stones]
            # the holding gate reads the finished mesh, which is what ships; the reading before it only warns early
            problems += pave.check(seats.trimesh_to_manifold(metal), stones)
            row["measured"] = {"fields": ms, "ok": not problems, "problems": problems,
                               "before_finish": pave.check(seats.trimesh_to_manifold(measured_on), stones)}
        if row["role"] and sts and sts[0].kind == "surface_pave":
            row["left_out_unheld"] = [one for s in sts
                                      for one in s.meta["report"]["left_out_at"] + s.meta.get("loose_at", [])]
            if row["left_out_unheld"]:
                row["seat"] += (f"; {len(row['left_out_unheld'])} left out, no room for three beads and the gap: "
                                + ", ".join(f"{o['size_mm']:g} mm at {o['at']}" for o in row["left_out_unheld"][:5])
                                + (", ..." if len(row["left_out_unheld"]) > 5 else ""))
        row["seats_cut"] = row["count"]
    bodies = len([p for p in seats.trimesh_to_manifold(metal).decompose() if p.volume() > 1e-3])
    rep = {"stones": rows, "gems_placed": len(gems), "chips_dropped": chips, "bodies": bodies, "finish": fin,
           "bodies_in": n_in, "closed_back_fields": closed_back, "prehollow": hollow,
           "core_scoop": scoop, "watertight": bool(metal.is_watertight), "seconds": round(time.time() - t0, 1),
           "finger_hole_mm": round(2 * float(bore["radius"]), 2) if bore is not None else None}
    return Built(metal, settings, gems, rows, rep)
