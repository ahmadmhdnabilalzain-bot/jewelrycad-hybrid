"""Seats on a complex AI mesh: the detected stones rebuilt as settable seats (#67, with #113's detector).

`seat_detect.detect` finds the melted pavé fields and the stone domes on a Tripo mesh and matches them to the
DesignSpec's stone groups. This module builds the seats there, with the engine's own parts only:

- **pavé fields** → `surface_pave.surface_pave` on each field's face set (freeform hex packing at the pitch,
  `seats.round_seat_cutter` seats with through-holes, `seats.bead_pin` beads, skin 0.6–0.9 under the pavé,
  open back), with the chosen stone type's construction rules (`stone_policy.construction_rules`: hole
  ratio, cone angle, cast in place or set after);
- **single round stones** (a centre, round eyes) → `seats.seat_only` at the dome's apex, normal to the
  surface;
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

import numpy as np
import trimesh
from scipy.spatial import cKDTree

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


def _rules(stone_type, cut, d, karat, setting):
    return S.construction_rules(stone_type, cut, float(d), int(karat), setting)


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
    if ring_bore(mesh) is not None:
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


def hidden_exit(mesh, det=None):
    """f(points) -> bool: where a cavity under the pavé may open. A ring: on the finger side (within the bore
    radius + 1.5 mm of its axis). Other pieces: the back, the far 45 % of the piece from the photo's camera.
    Never the visible far side of a sculpted figure. None when neither is known."""
    import judge
    pts = mesh.sample(60000)
    bore = judge.find_bore(pts)
    if bore is not None and 3.5 <= bore["radius"] <= 13.0:  # nominal-scale AI rings read 4.5–9
        z = np.asarray(bore["axis"], float) / np.linalg.norm(bore["axis"])
        c, r = np.asarray(bore["center"], float), float(bore["radius"])

        def ok(p):
            q = np.asarray(p) - c
            return np.linalg.norm(q - np.outer(q @ z, z), axis=1) <= r + 1.5
        return ok
    pose = ((getattr(det, "report", None) or {}).get("label") or {}).get("pose") if det is not None else None
    if pose:
        v = judge.view_rotation(pose["azim"], pose["elev"], pose.get("roll", 0.0))[2]  # towards the camera
        depth = pts @ v
        cut = np.percentile(depth, 45)
        return lambda p: np.asarray(p) @ v <= cut
    return None


DRAIN_R = 0.35


def ring_bore(mesh):
    """The finger hole of a ring-like AI mesh (judge.find_bore), or None."""
    import judge
    bore = judge.find_bore(mesh.sample(60000))
    return bore if bore is not None and 3.5 <= bore["radius"] <= 13.0 else None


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


def pave_settings(mesh, det, group, stone_type, karat, skin=0.9, d=None, max_fields=12, spec=None,
                  exit_ok=None, back=None, only=None, bore=None, closed_near=None, closed_r=2.5,
                  exclude_near=None):
    """surface_pave settings for one pavé group, one per detected field (back None: 'open')."""
    back = back or "open"
    d = float(d or group["width_mm"])
    r = _rules(stone_type, "round", d, karat, group.get("setting") or "pave")
    kw = r["seats_kwargs"]["pave_field"]
    out = []
    for fi in group.get("fields", [])[:max_fields]:
        if only is not None and fi not in only:
            continue
        f = det.fields[fi]
        if f.area_mm2 < 2 * d * d:
            continue
        try:
            region = sp.SurfaceRegion(mesh, f.face_mask, spacing=0.06, smooth=max(1.0, 1.1 * d))
        except ValueError:
            continue
        st = sp.surface_pave(region, d, skin=skin, back=back, hole_ratio=kw["hole_ratio"],
                             pitch=max(kw.get("pitch") or 0, seats.pave_pitch(d)), margin=edge_margin(d, spec),
                             cone_half_angle_deg=kw["cone_half_angle_deg"], stone_type=stone_type,
                             back_exit_ok=exit_ok, closed_near=closed_near, closed_r=closed_r,
                             exclude_near=exclude_near,
                             pavilion_deg=kw["pavilion_deg"], crown_deg=kw["crown_deg"])
        if st.meta["report"]["stones"]:
            st.meta["field"] = fi
            st.meta["closed_near"] = (None if closed_near is None else np.asarray(closed_near, float).reshape(-1, 3),
                                      closed_r)
            st.meta["exclude_near"] = None if exclude_near is None else np.asarray(exclude_near, float).reshape(-1, 3)
            if back == "open" and bore is not None:
                bore_drains(mesh, st, bore, skin, avoid=closed_near)
            out.append(st)
    return out, r


def single_settings(mesh, det, group, stone_type, karat):
    """seat_only at each matched dome for a round single; placed gems for fancy shapes."""
    out, gems = [], []
    shape = group.get("shape") or "round"
    for k in group.get("domes", []):
        dm = det.domes[k]
        d = float(seats.snap_stone(min(group["width_mm"], dm.width_mm)))
        r = _rules(stone_type, "round" if shape == "round" else shape, d, karat, group.get("setting") or "bezel")
        n = dm.normal / np.linalg.norm(dm.normal)
        crown = S.crown_height(stone_type, d) if shape == "round" else 0.3 * d
        frame = seats.frame_at(dm.point - n * crown, n)
        if shape == "round":
            st = seats.seat_only(d, frame, seats.girdle_height(d), **r["seats_kwargs"]["seat_only"])
            st.meta["dome"] = k
            out.append((st, r))
        else:
            gems.append((shape, d, frame, r))
    return out, gems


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


def plate_under(metal, st, n_dir: int = 6) -> np.ndarray:
    """Metal under each seat (#67: plate ≥ 0.40 under every seat): along the seat axis at n_dir points just
    outside the through-hole, from the seat cone down to the first air; the minimum per stone."""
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
    for k, iv in enumerate(sp.metal_intervals(metal, np.array(o), np.array(d), reach=4.0)):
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
    med = float(np.median(fin)) if len(fin) else float("nan")
    D = rep["stone_d"]
    pitch50 = rep["pitch_nn_p10_p50_p90"][1]
    overl = _girdle_overlaps(st)
    problems = []
    if plate < CHECK["plate_share_min"]:
        problems.append(f"plate ≥ {CHECK['plate_min']} under only {plate:.0%} of the seats")
    if not lo <= med <= hi:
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
    return None if abs(new - d) < 1e-6 else new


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


def _wrist_faces(tm, frame, man):
    """lighten.classify_faces, plus every face the wrist sees: facing the axis, with no metal between it and
    the axis. CB21's cuff head sits outside the bore radius (inner face at R 28.0 against the bore's 25.5),
    and its Tripo inner face is bumpy, so the bore tolerance of 0.3 conceals only 5 % of the head."""
    import lighten as LG
    concealed, side = LG.classify_faces(tm, frame, man)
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
        # any metal on the segment to the axis hides the face from the wrist (the band's far side lies beyond
        # it); manifold's segment cast, as classify_faces does (trimesh's ray test on 880 k faces took 14 GB)
        blocked = np.array([bool(man.ray_cast(p, p + rr * d)) for p, d, rr in zip(o, inward[cand], r[cand])])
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
                       before=None, exit_ok=None, bore=None, rounds: int = 2, chips: int = 0):
    """The seats must not add a casting defect. While a castability sub-check FAILs on the seated piece but not
    on the AI form (up to `rounds` times): every pavé field with a stone or a drain within `near` mm of a fail
    location is rebuilt with the back kept closed for those stones only (no cavity or drain there; the skin
    stays). A flow FAIL has no location of its own and closes nothing (`_scoop_guard` answers it). Returns (the
    castability report of the input or None if nothing changed, the metal, its chips, whether the last seated
    metal measured still failed flow while the input did not)."""
    import castability as C
    kind = "ring" if spec is not None and spec.piece.category == "ring" else None
    if before is None:
        before, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind=kind, scale=1.0)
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
                                    closed_r=cr, exclude_near=st.meta.get("exclude_near"))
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
        metal, chips = sp.apply(mesh, settings)
        flow_new = True  # rebuilt after the last measurement: measured again by the scoop guard
    return (before if changed else None), metal, chips, flow_new


def build(mesh: trimesh.Trimesh, det, spec=None, stone_type: str = "cz", karat: int = 18,
          skin: float = 0.8, photo_mm: dict | None = None, guard: bool = True, cast_before=None) -> Built:
    """skin 0.8: the middle of the designers' 0.6 (pavedome) – 0.9 (mermaid) range, so the measured skin stays
    inside it where a curved skin sags."""
    import export
    t0 = time.time()
    settings, rows, gem_specs = [], [], []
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
    exit_ok = hidden_exit(mesh, det)
    bore = ring_bore(mesh)
    for g in det.groups:
        role, shape = g.get("role"), g.get("shape") or "round"
        if g.get("found") == "pave_fields" and g.get("width_mm"):
            sts, r = pave_settings(mesh, det, g, stone_type, karat, skin, spec=spec, exit_ok=exit_ok, bore=bore)
            fit = fit_count(g, sum(s.meta["report"]["stones"] for s in sts), photo_mm.get(g["group"]))
            if fit is not None:
                sts2, r2 = pave_settings(mesh, det, g, stone_type, karat, skin, d=fit, spec=spec, exit_ok=exit_ok,
                                         bore=bore)
                n1, n2 = (sum(s.meta["report"]["stones"] for s in x) for x in (sts, sts2))
                tgt = float(g["count"])
                tried = {"first_mm": g["width_mm"], "first_count": n1, "refit_mm": fit, "refit_count": n2}
                if abs(n2 - tgt) < abs(n1 - tgt):
                    sts, r = sts2, r2
                    g["width_mm"] = fit
                g["count_fit"] = tried
                del sts2
                import gc
                gc.collect()
            settings += sts
            rows.append({"group": g["group"], "role": role, "shape": "round", "count_read": g.get("count"),
                         "count": int(sum(s.meta["report"]["stones"] for s in sts)), "size_mm": [g["width_mm"]] * 2,
                         "count_fit": g.get("count_fit"),
                         "setting": r["setting"], "cast_in_place": r["cast_in_place"],
                         "seat": f"cut at {len(sts)} detected pavé fields (surface_pave)" if sts else "no field large enough",
                         "_settings": sts})
        elif g.get("found") == "domes" and g.get("width_mm"):
            sts, gl = single_settings(mesh, det, g, stone_type, karat)
            settings += [s for s, _ in sts]
            gem_specs += gl
            r = sts[0][1] if sts else (gl[0][3] if gl else _rules(stone_type, shape if shape != "mixed" else "round",
                                                                     g["width_mm"], karat, g.get("setting") or "bezel"))
            d = float(sts[0][0].stone_d) if sts else float(seats.snap_stone(g["width_mm"]))
            rows.append({"group": g["group"], "role": role, "shape": shape, "count_read": g.get("count"),
                         "count": len(sts) + len(gl), "size_mm": [d, d], "setting": r["setting"],
                         "cast_in_place": r["cast_in_place"],
                         "seat": "cut at the detected domes (seat_only)" if sts else
                         "placed only (fancy shape: setter cuts the seat)", "_settings": [s for s, _ in sts]})
        else:
            rows.append({"group": g["group"], "role": role, "shape": shape, "count_read": g.get("count"), "count": 0,
                         "size_mm": [None, None], "setting": g.get("setting"), "cast_in_place": None,
                         "seat": "not located on the mesh"})
    metal, chips = sp.apply(mesh, settings) if settings else (mesh, 0)
    n_in, closed_back = _bodies(mesh), []
    if settings and _bodies(metal) > n_in:  # a cut severed a thin neck (CB02's tiles): close that field's back
        for i, st in enumerate(settings):
            if st.kind != "surface_pave" or _bodies(sp.apply(mesh, [st])[0]) <= n_in:
                continue
            g = next(x for x in det.groups if st.meta.get("field") in (x.get("fields") or []))
            new, _r = pave_settings(mesh, det, g, stone_type, karat, skin, d=st.stone_d, spec=spec, back="keep",
                                    only=[st.meta["field"]])
            if new:
                new[0].meta["back"] = "keep"
                for row in rows:
                    row["_settings"] = [new[0] if x is st else x for x in row.get("_settings", [])]
                settings[i] = new[0]
                closed_back.append(st.meta["field"])
        metal, chips = sp.apply(mesh, settings)
    cast, flow_new = None, False
    if guard and settings:
        _release()
        cast, metal, chips, flow_new = _castability_guard(mesh, metal, settings, det, rows, stone_type, karat, skin, spec,
                                                closed_back, before=cast_before, exit_ok=exit_ok, bore=bore,
                                                chips=chips)
    replated = False
    for _round in range(2 if settings else 0):
        # a seat whose plate reads under 0.40: first its back stays closed; if it is still thin (the AI form
        # itself is thin there: a lobe's edge, a snout) the stone is not set there, as a designer would not
        changed = False
        for i, st in enumerate(settings):
            if st.kind != "surface_pave":
                continue
            pu = plate_under(metal, st)
            shut = st.meta.get("closed") or [False] * len(pu)
            thin_open = [f[:3, 3] for f, t, c in zip(st.meta["seat_frames"], pu, shut)
                         if np.isfinite(t) and t < CHECK["plate_min"] and not c]
            thin_shut = [f[:3, 3] for f, t, c in zip(st.meta["seat_frames"], pu, shut)
                         if np.isfinite(t) and t < CHECK["plate_min"] and c]
            if not thin_open and not thin_shut:
                continue
            prev_pts, prev_r = st.meta.get("closed_near") or (None, 2.5)
            n_prev = 0 if prev_pts is None else len(prev_pts)
            pts = np.array(([] if prev_pts is None else list(prev_pts)) + thin_open).reshape(-1, 3)
            rr = np.concatenate([np.broadcast_to(np.asarray(prev_r, float), (n_prev,)), np.full(len(thin_open), 0.3)])
            ex_prev = st.meta.get("exclude_near")
            ex = np.array(([] if ex_prev is None else list(ex_prev)) + thin_shut).reshape(-1, 3)
            g = next(x for x in det.groups if st.meta.get("field") in (x.get("fields") or []))
            new, _r = pave_settings(mesh, det, g, stone_type, karat, skin, d=st.stone_d, spec=spec, exit_ok=exit_ok,
                                    bore=bore, only=[st.meta["field"]], closed_near=pts if len(pts) else None,
                                    closed_r=rr if len(pts) else 2.5, exclude_near=ex if len(ex) else None)
            if new:
                for row in rows:
                    row["_settings"] = [new[0] if x is st else x for x in row.get("_settings", [])]
                settings[i] = new[0]
                changed = True
        if not changed:
            break
        metal, chips = sp.apply(mesh, settings)
        replated = True
    if guard and replated:
        # the thin-plate rebuilds change cavities the guard never measured (CB21: two 0.10 wire webs, #67)
        _release()
        cast2, metal, chips, flow_new = _castability_guard(mesh, metal, settings, det, rows, stone_type, karat, skin,
                                                           spec, closed_back, before=cast or cast_before,
                                                           exit_ok=exit_ok, bore=bore, chips=chips)
        cast = cast or cast2
    scoop = None  # last: every rebuild above starts again from the AI form
    if flow_new and any(st.kind == "surface_pave" for st in settings):
        import castability as C
        kind = "ring" if spec is not None and spec.piece.category == "ring" else None
        b0 = cast or cast_before
        if b0 is None:
            b0, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind=kind, scale=1.0)
        metal, scoop = _scoop_guard(metal, b0, kind, skin, karat, spec.piece.category if spec is not None else None,
                                    _pose_back(det))
        _release()
    # measured on the boolean result: the finish's simplify leaves long triangles on flat areas, and
    # metal_intervals' face gathering grows with the longest edge (CB16 ran out of memory); 1–5 µm changes nothing
    measured_on = metal
    metal, fin = finish(metal)
    gems = []
    for st in settings:
        for d, f, _kind in st.stones:
            gems.append(export.Stone("round", (float(d),),
                                     tuple(f[:3, 3] + f[:3, 2] * seats.girdle_height(d)),
                                     tuple(f[:3, 2]), st.kind, tuple(f[:3, 0]), material=stone_type))
    for shape, d, f, r in gem_specs:
        L = d * (2.0 if shape in ("marquise",) else 1.5 if shape in ("pear", "oval") else 1.0)
        gems.append(export.Stone(shape if shape != "cabochon" else "round", (L, d) if L != d else (d,),
                                 tuple(f[:3, 3]), tuple(f[:3, 2]), r["setting"], tuple(f[:3, 0]),
                                 **r.get("export_stone", {})))
    for row in rows:
        sts = row.pop("_settings", [])
        if row["role"] and sts and sts[0].kind == "surface_pave":
            ms = [measure(measured_on, s) for s in sts]
            row["count"] = int(sum(m["stones"] for m in ms))  # after the guards and the thin-seat drops
            row["measured"] = {"fields": ms, "ok": all(m["ok"] for m in ms),
                               "problems": [p for m in ms for p in m["problems"]]}
    bodies = len([p for p in seats.trimesh_to_manifold(metal).decompose() if p.volume() > 1e-3])
    rep = {"stones": rows, "gems_placed": len(gems), "chips_dropped": chips, "bodies": bodies, "finish": fin,
           "bodies_in": n_in, "closed_back_fields": closed_back, "prehollow": hollow,
           "core_scoop": scoop, "watertight": bool(metal.is_watertight), "seconds": round(time.time() - t0, 1)}
    return Built(metal, settings, gems, rows, rep)
