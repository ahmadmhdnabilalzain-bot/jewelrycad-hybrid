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
    "skin_range": (0.55, 0.95),     # skin under the pavé 0.6–0.9 (CONVENTIONS §3), ±0.05 measuring slack
    "skin_share_min": 0.80,         # share of stones whose measured skin is inside the range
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


def pave_settings(mesh, det, group, stone_type, karat, skin=0.9, d=None, max_fields=12, spec=None,
                  exit_ok=None, back="open", only=None):
    """surface_pave settings for one pavé group, one per detected field."""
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
                             back_exit_ok=exit_ok,
                             pavilion_deg=kw["pavilion_deg"], crown_deg=kw["crown_deg"])
        if st.meta["report"]["stones"]:
            st.meta["field"] = fi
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


def measure(metal, st) -> dict:
    """The #67 acceptance numbers on the built metal for one surface_pave setting."""
    rep = st.meta["report"]
    skin = sp.skin_under(metal, st)
    fin = skin[np.isfinite(skin)]
    lo, hi = CHECK["skin_range"]
    share = float(np.mean((fin >= lo) & (fin <= hi))) if len(fin) else 0.0
    D = rep["stone_d"]
    pitch50 = rep["pitch_nn_p10_p50_p90"][1]
    overl = _girdle_overlaps(st)
    problems = []
    if share < CHECK["skin_share_min"]:
        problems.append(f"skin {lo}-{hi} under only {share:.0%} of the stones")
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
            "skin_share_in_range": round(share, 3), "girdle_overlaps": overl,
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
    one or more closed solids and no open shell."""
    import castability as C
    r = C.prepare(np.asarray(seats.manifold_to_trimesh(man).triangles, np.float64), scale=1.0)
    return bool(r["ok"]) and not r["open_shells"]


def finish(metal: trimesh.Trimesh, eps=(0.005, 0.01)) -> tuple[trimesh.Trimesh, dict]:
    """Make the seated mesh a solid that survives the float32 STL. Cutters grazing an AI surface leave micron
    slivers and distinct vertices closer than float32 resolution; welded, they pinch into edges shared by
    4–18 faces and castability finds no closed solid (CB03, CB05).
    1. manifold3d simplify at 5, then 10 µm (far below a resin printer's 25–50 µm step), dropping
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
    if photo_mm:
        lo, hi = max(lo, 0.5 * photo_mm), min(hi, 2.0 * photo_mm)
    new = float(seats.snap_stone(min(hi, max(lo, want))))
    return None if abs(new - d) < 1e-6 else new


def build(mesh: trimesh.Trimesh, det, spec=None, stone_type: str = "cz", karat: int = 18,
          skin: float = 0.8, photo_mm: dict | None = None) -> Built:
    """skin 0.8: the middle of the designers' 0.6 (pavedome) – 0.9 (mermaid) range, so the measured skin stays
    inside it where a curved skin sags."""
    import export
    t0 = time.time()
    settings, rows, gem_specs = [], [], []
    photo_mm = photo_mm or {}
    exit_ok = hidden_exit(mesh, det)
    for g in det.groups:
        role, shape = g.get("role"), g.get("shape") or "round"
        if g.get("found") == "pave_fields" and g.get("width_mm"):
            sts, r = pave_settings(mesh, det, g, stone_type, karat, skin, spec=spec, exit_ok=exit_ok)
            fit = fit_count(g, sum(s.meta["report"]["stones"] for s in sts), photo_mm.get(g["group"]))
            if fit is not None:
                sts2, r2 = pave_settings(mesh, det, g, stone_type, karat, skin, d=fit, spec=spec, exit_ok=exit_ok)
                n1, n2 = (sum(s.meta["report"]["stones"] for s in x) for x in (sts, sts2))
                tgt = float(g["count"])
                tried = {"first_mm": g["width_mm"], "first_count": n1, "refit_mm": fit, "refit_count": n2}
                if abs(n2 - tgt) < abs(n1 - tgt):
                    sts, r = sts2, r2
                    g["width_mm"] = fit
                g["count_fit"] = tried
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
                for row in rows:
                    row["_settings"] = [new[0] if x is st else x for x in row.get("_settings", [])]
                settings[i] = new[0]
                closed_back.append(st.meta["field"])
        metal, chips = sp.apply(mesh, settings)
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
            ms = [measure(metal, s) for s in sts]
            row["measured"] = {"fields": ms, "ok": all(m["ok"] for m in ms),
                               "problems": [p for m in ms for p in m["problems"]]}
    bodies = len([p for p in seats.trimesh_to_manifold(metal).decompose() if p.volume() > 1e-3])
    rep = {"stones": rows, "gems_placed": len(gems), "chips_dropped": chips, "bodies": bodies, "finish": fin,
           "bodies_in": n_in, "closed_back_fields": closed_back,
           "watertight": bool(metal.is_watertight), "seconds": round(time.time() - t0, 1)}
    return Built(metal, settings, gems, rows, rep)
