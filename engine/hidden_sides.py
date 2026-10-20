"""Hidden sides and off-angle photos (issue #75): complete what the photo never showed, the way a designer would.

Customers send one photo, often from the side or from the top (ledger #50: an occluded side is inferred, never
refused). Tripo's single-image prior already completes ring backs well (hidden recall@1.0 0.91–0.96,
`analysis/multiview/MULTIVIEW_RESULTS.md`); what it cannot know is the *construction* nobody photographed: the
section and taper of a hidden shank, whether a bilateral figure's far half matches its near half. Those come
from designer conventions, deterministically, and every completed part is recorded as **inferred**:

1. **Coverage map** (`coverage`): from the photo-matched pose (`photo_map.fit_pose`) and the DesignSpec
   `view.angle`, the share of each part (ring: head sector and shank, by `shank.find_finger_hole` +
   `shank.detect_head`; otherwise front and back) that is visible, foreshortened (seen at < 20°) or hidden.
2. **Conventions for what no view shows** (`complete`):
   - **Hidden shank → convention shank.** A ring whose shank the photo does not show gets the shank its family
     builds (`shank.make_shank`): signets 'wide' 4.0 × 1.6 at the bottom (CONVENTIONS §2 wide band/signet
     4.0–6.1 × 1.4–1.75), tapering to the face width × 2.4 under the face (GROUP_figurative §4 rule 1: signet
     2.4); figurative and other heads 'classic' (bottom 2.0–3.4 × 1.7–2.1 → top 3.55 × 2.30). The AI head
     sector is kept; the AI shank is replaced; the bore is a true cylinder at the measured ID.
   - **Mirror symmetry for bilateral figures.** When the DesignSpec says `symmetry: mirror`, the head is
     rebuilt from each half and its mirror image (GROUP_figurative §2 step 5: "mirror it if it is bilateral"),
     and the one that fits the photo's outline best replaces the AI head when it fits better than the AI head
     itself (a lost occluded part shows as outline the AI head does not fill).
   - The far side of a coil (continuation of the visible path) and repeated motifs are left to the
     single-image prior: on the coils of the bench it already continues the path (CB02 MATCH).
3. **Second views without a second photo**: `tools/inlays_hidden.py` compares Tripo multiview with single image
   on the off-angle bench photos and keeps the route the judge prefers (`analysis/INLAYS_HIDDEN_SIDES.md`).

    cov = coverage(mesh, pose, spec)
    mesh2, report = complete(mesh, pose, spec)       # report["inferred"]: what was completed, by which rule

All lengths are mm.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np
import trimesh

import judge as J
import seats
import shank as S

FORESHORTENED = math.sin(math.radians(20))  # seen at less than 20° to the surface
SHANK_HIDDEN = 0.15   # the shank counts as hidden when less than this share of its surface is visible (a ring
#                       seen whole shows 0.25–0.45 of it: outer face and one side; a top view of a signet 0.02)
MIRROR_GAIN = 0.004   # a mirrored head must fit the photo outline this much better than the AI head
MIRROR_VOLUME = 0.005 # …or fit as well and give back ≥ 0.5 % of the volume (a lost part, not noise)
HEAD_OVERLAP_DEG = 8  # the convention shank runs this far into the head sector, so the two fuse (≥ CD-044 0.15)

# Shank conventions per family (CONVENTIONS §2; GROUP_figurative §4 rule 1). (bottom W, bottom T, top T)
SHANK_RULES = {
    "signet": {"family": "wide", "bottom": (4.0, 1.6), "top_t": 2.4,
               "src": "CONVENTIONS §2 wide band/signet 4.0–6.1 × 1.4–1.75; GROUP_figurative §4 rule 1 (signet 2.4)"},
    "classic": {"family": "classic", "bottom": (2.4, 1.8), "top_t": 2.3,
                "src": "CONVENTIONS §2 classic shank bottom 2.0–3.4 × 1.7–2.1; shank.FAMILIES classic top 2.30"},
}


def _family(spec: dict) -> str:
    t = (spec.get("piece") or {}).get("type", "")
    return "signet" if t.startswith("ring.signet") else "classic"


def _is_ring(spec: dict) -> bool:
    return (spec.get("piece") or {}).get("category") == "ring"


def _hole(mesh):
    try:
        return S.find_finger_hole(mesh)
    except ValueError:
        return None


def coverage(mesh: trimesh.Trimesh, pose, spec: dict, n: int = 200_000, hole=None) -> dict:
    """Visible / foreshortened / hidden share of each part, from the photo-matched pose. `hole`: a finger hole
    already measured on this ring (the convention shank keeps the axis, centre and ID)."""
    pts, nrm = J.sample_surface(mesh, n, 13)
    ref, _ = J.sample_surface(mesh, 250_000, 5)
    facing = nrm @ pose.view_dir
    vis = (facing > 0.02) & pose.visible(pts, ref=ref)
    fore = vis & (facing < FORESHORTENED)
    parts = {"all": np.ones(len(pts), bool)}
    hole = hole or (_hole(mesh) if _is_ring(spec) else None)
    info = {}
    if hole is not None:
        left, right, tb, head = S.detect_head(mesh, hole)
        hole = S.FingerHole(hole.id_mm, hole.axis, hole.center, head)
        phi, r, z, s = S._polar(pts, hole)
        deg = np.degrees(phi)
        head_zone = (deg <= left) & (deg >= -right)
        parts |= {"head": head_zone, "shank": ~head_zone}
        info = {"id_mm": round(hole.id_mm, 3), "head_deg": (round(left, 1), round(right, 1)),
                "bottom_thickness": round(tb, 3), "view_vs_head_deg": round(math.degrees(math.acos(
                    max(-1.0, min(1.0, float(pose.view_dir @ head))))), 1)}
    else:
        depth = (pts - pts.mean(0)) @ pose.view_dir
        parts |= {"front": depth >= 0, "back": depth < 0}
    out = {}
    for k, m in parts.items():
        tot = max(1, int(m.sum()))
        out[k] = {"visible": round(float((vis & m).sum()) / tot, 3),
                  "foreshortened": round(float((fore & m).sum()) / tot, 3),
                  "hidden": round(float((~vis & m).sum()) / tot, 3)}
    angle = (spec.get("view") or {}).get("angle")
    return {"view_angle": angle, "pose": {"view": pose.view, "iou": pose.iou, "photo_iou": pose.photo_iou},
            "parts": out, "ring": info, "_hole": hole}


def _wedge(hole, half_left: float, half_right: float, reach: float = 60.0) -> m3d.Manifold:
    """Prism over the angular sector [-right, +left] around the finger axis (the head sector)."""
    a0, a1 = -math.radians(half_right), math.radians(half_left)
    t = np.linspace(a0, a1, max(8, int((a1 - a0) / math.radians(3))))
    poly = np.vstack([[0.0, 0.0], np.c_[reach * np.cos(t), reach * np.sin(t)]])
    cs = m3d.CrossSection([poly.tolist()])
    w = m3d.Manifold.extrude(cs, 2 * reach).translate((0, 0, -reach))
    x = hole.head
    z = hole.axis
    y = np.cross(z, x)
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, y, z, hole.center
    return seats.place(w, T)


def convention_shank(hole, head_deg: tuple, family: str, head_width: float) -> tuple[trimesh.Trimesh, dict]:
    """The family's shank at the measured ID, open under the head sector (minus an overlap into it)."""
    rule = SHANK_RULES[family]
    wb, tb = rule["bottom"]
    wt = float(np.clip(head_width, wb, 9.0)) if family == "signet" else None
    open_deg = max(0.0, sum(head_deg) - 2 * HEAD_OVERLAP_DEG)
    kw = dict(width_bottom=wb, thickness_bottom=tb, thickness_top=rule["top_t"], open_top_angle_deg=open_deg)
    if wt is not None:
        kw["width_top"] = wt
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # a signet top wider than the 'wide' family's bottom range is intended
        sh = S.make_shank(hole.id_mm, rule["family"], **kw)
    # make_shank: finger axis +Y, bottom at -Z, head at +Z
    z_w, y_w = hole.head, hole.axis
    x_w = np.cross(y_w, z_w)
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x_w, y_w, z_w, hole.center
    # centre the open sector on the head sector
    rot = math.radians((head_deg[0] - head_deg[1]) / 2)
    R = trimesh.transformations.rotation_matrix(rot, [0, 1, 0])
    sh.apply_transform(T @ R)
    return sh, {"family": rule["family"], "id_mm": round(hole.id_mm, 3), "bottom_w_t": (wb, tb),
                "top_w_t": (round(wt, 3) if wt else S.FAMILIES[rule["family"]]["top"][0], rule["top_t"]),
                "open_top_deg": round(open_deg, 1), "src": rule["src"]}


def _head_width(mesh, hole, head_deg) -> float:
    """Width of the head along the finger axis (signet face width)."""
    pts, _ = J.sample_surface(mesh, 60_000, 3)
    phi, r, z, _ = S._polar(pts, hole)
    deg = np.degrees(phi)
    m = (deg <= head_deg[0]) & (deg >= -head_deg[1]) & (r > hole.id_mm / 2 + 0.5)
    return float(np.percentile(z[m], 98) - np.percentile(z[m], 2)) if m.sum() > 50 else 6.0


def complete_shank(mesh: trimesh.Trimesh, cov: dict, spec: dict) -> tuple[trimesh.Trimesh, dict] | None:
    hole = cov.get("_hole")
    if hole is None or "shank" not in cov["parts"]:
        return None
    if cov["parts"]["shank"]["visible"] >= SHANK_HIDDEN:
        return None
    head_deg = cov["ring"]["head_deg"]
    family = _family(spec)
    width = _head_width(mesh, hole, head_deg)
    sh, info = convention_shank(hole, head_deg, family, width)
    man = seats.trimesh_to_manifold(mesh)
    head = man ^ _wedge(hole, head_deg[0], head_deg[1])
    bore = m3d.Manifold.cylinder(80.0, hole.id_mm / 2, hole.id_mm / 2, 256).translate((0, 0, -40.0))
    z, x = hole.axis, hole.head
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, np.cross(z, x), z, hole.center
    out = m3d.Manifold.batch_boolean([head, seats.trimesh_to_manifold(sh)], m3d.OpType.Add) - seats.place(bore, T)
    parts = sorted(out.decompose(), key=lambda p: -p.volume())
    out = parts[0] if parts else out
    info |= {"rule": "hidden shank → convention shank", "shank_visible": cov["parts"]["shank"]["visible"],
             "head_width": round(width, 3), "dropped_bodies": max(0, len(parts) - 1)}
    return seats.manifold_to_trimesh(out), info


def _mirror_plane(mesh, cov, pose) -> tuple[np.ndarray, np.ndarray, float]:
    """The bilateral plane: for a ring, through the finger axis and the head direction; otherwise the canonical
    plane (judge.canonical_frame) with the best mirror match. Returns (point, normal, mean mirror error mm)."""
    pts, _ = J.sample_surface(mesh, 40_000, 17)
    from scipy.spatial import cKDTree
    tree = cKDTree(pts)
    hole = cov.get("_hole")
    if hole is not None:
        cands = [(hole.center, np.cross(hole.axis, hole.head))]
    else:
        cands = [(pts.mean(0), pose.frame[k]) for k in range(3)]
    best = None
    for c, n in cands:
        n = n / np.linalg.norm(n)
        refl = pts - 2 * np.outer((pts - c) @ n, n)
        err = float(np.mean(tree.query(refl)[0]))
        if best is None or err < best[2]:
            best = (c, n, err)
    return best


def _mirrored(man: m3d.Manifold, c, n, keep_pos: bool, hole, head_deg) -> m3d.Manifold:
    normal = n if keep_pos else -n
    off = float(normal @ c)
    half = man.trim_by_plane(tuple(normal), off)  # keeps the side the normal points to
    T = np.eye(4) - 2 * np.outer(np.r_[normal, 0], np.r_[normal, 0])
    T[:3, 3] = 2 * off * normal
    mirrored = half.transform(T[:3, :])
    if hole is not None:  # only the head sector is mirrored; the shank of a bypass ring is not a mirror image
        w = _wedge(hole, *head_deg)
        other = man.trim_by_plane(tuple(-normal), -off)
        out = m3d.Manifold.batch_boolean([half, mirrored ^ w, other - w], m3d.OpType.Add)
    else:
        out = half + mirrored
    parts = sorted(out.decompose(), key=lambda p: -p.volume())
    return m3d.Manifold.batch_boolean([p for p in parts if p.volume() >= 0.5] or parts[:1], m3d.OpType.Add)


def complete_mirror(mesh: trimesh.Trimesh, cov: dict, pose, spec: dict) -> tuple[trimesh.Trimesh, dict] | None:
    """For a bilateral figure: the head built from either half and its mirror image; the judge's silhouette
    agreement with the photo decides which (if either) replaces the AI head. A symmetric piece's pose is
    ambiguous up to the mirror, so "the visible half" cannot decide alone; agreement with the photo can: the
    half that lost a part (an occluded ear, a leaf) mirrors into a head that no longer fills the outline."""
    if spec.get("symmetry") != "mirror":
        return None
    import photo_map
    c, n, err = _mirror_plane(mesh, cov, pose)
    hole = cov.get("_hole")
    head_deg = cov["ring"]["head_deg"] if hole is not None else None
    man = seats.trimesh_to_manifold(mesh)
    base = photo_map.mesh_iou(pose, mesh)
    cands = []
    for keep_pos in (True, False):
        cand = seats.manifold_to_trimesh(_mirrored(man, c, n, keep_pos, hole, head_deg))
        cands.append({"half": "+" if keep_pos else "-", "mesh": cand, "iou": photo_map.mesh_iou(pose, cand),
                      "gain": cand.volume / mesh.volume - 1})
    info = {"rule": "bilateral figure → mirror the complete half", "plane_error_mm": round(err, 3),
            "photo_iou": {"ai": round(base, 4), **{c_["half"]: round(c_["iou"], 4) for c_ in cands}},
            "volume_gain": {c_["half"]: round(float(c_["gain"]), 4) for c_ in cands}}
    best = max(cands, key=lambda c_: c_["iou"])
    if best["iou"] >= base + MIRROR_GAIN:  # the outline shows a part the AI head lost
        info["kept_half"], info["decided_by"] = best["half"], "photo outline"
        return best["mesh"], info
    # The outline cannot tell (the lost part is behind the head): a half whose mirror image fits the photo as
    # well as the AI head and gives back material is the complete half; the half that lost a part shows itself
    # by a worse fit when mirrored.
    ok = [c_ for c_ in cands if c_["iou"] >= base - MIRROR_GAIN and c_["gain"] >= MIRROR_VOLUME]
    if not ok:
        return None
    best = max(ok, key=lambda c_: c_["gain"])
    info["kept_half"], info["decided_by"] = best["half"], "outline kept, hidden material restored"
    return best["mesh"], info


def complete(mesh: trimesh.Trimesh, pose, spec: dict, hole=None) -> tuple[trimesh.Trimesh, dict]:
    """Coverage, then every convention that applies; returns the completed mesh and the report.
    hole: the finger hole when it is already measured (shank.find_finger_hole), else it is measured here."""
    cov = coverage(mesh, pose, spec, hole=hole)
    report = {"coverage": {k: v for k, v in cov.items() if not k.startswith("_")}, "inferred": []}
    out = mesh
    r = complete_shank(out, cov, spec) if _is_ring(spec) else None
    if r is not None:
        out, info = r
        report["inferred"].append(info)
        cov = coverage(out, pose, spec, hole=cov["_hole"])  # the head sector of the new shank
    r = complete_mirror(out, cov, pose, spec)
    if r is not None:
        out, info = r
        report["inferred"].append(info)
    if out is not mesh:  # booleans can leave zero-volume slivers: keep the real bodies only
        parts = seats.trimesh_to_manifold(out).decompose()
        keep = [p for p in parts if p.volume() >= 0.5] or [max(parts, key=lambda p: p.volume())]
        out = seats.manifold_to_trimesh(m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1
                                        else keep[0])
    report["changed"] = out is not mesh
    return out, report
