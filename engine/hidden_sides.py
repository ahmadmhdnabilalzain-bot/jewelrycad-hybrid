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
SHANK_ARC = 0.35      # the shank counts as hidden when the photo shows less than this share of its arc (5° bins
#                       with any visible face); a ring seen whole shows 0.6–1.0 of it, a signet from the top little
SHANK_ARC_TOP = 0.5   # a top view shows the shank only edge-on at the sides of the head
PHOTO_TOL = 0.05      # a completion may cost at most this much of the photo fit (outline IoU): the convention
#                       shoulders of a hidden shank may show a little at the rim of a top view; a misplaced
#                       shank or bore costs more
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


def _is_open(spec: dict) -> bool:
    """Bypass, coil, split and between-the-finger shanks: no closed convention shank replaces them."""
    sh = spec.get("shank") or {}
    return bool(sh.get("open")) or sh.get("style") in ("shank.bypass", "shank.coil", "shank.split",
                                                       "shank.toi_et_moi", "shank.open")


def _hole(mesh):
    for rng in (S.RING_ID_RANGE, None):  # an AI shank can be oval or too small for the ring range
        try:
            return S.find_finger_hole(mesh, id_range=rng)
        except ValueError:
            continue
    return None


# Head proportions when the photo shows no finger hole at all (GROUP_figurative §4 rules 2 and 3): head width
# across the finger ≈ 1.0 × ID for a signet face, 0.7 × ID for a figure; head height above the ID top 0.25 × ID
# (signet), 0.38–0.41 × ID (figure).
HEAD_RATIOS = {"signet": (1.0, 0.25), "classic": (0.7, 0.40)}
ID_CLAMP = (14.0, 20.0)  # US 3–10.5: a size the order then sets exactly (shank.resize_exact)


def _hough_hole(pts, nrm, a, c0):
    """The circle about axis `a` that the inward-facing surfaces lie on (Hough over centres along the normals and
    the plausible radii), or None when it covers < 60° of arc. Returns (centre, radius, arc_deg, votes)."""
    radii = np.arange((ID_CLAMP[0] - 3) / 2, (ID_CLAMP[1] + 3) / 2 + 1e-9, 0.1)
    cell = 0.25
    u = np.cross(a, [1.0, 0, 0] if abs(a[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    side = np.abs(nrm @ a) < 0.3
    if side.sum() < 200:
        return None
    p2 = np.c_[(pts - c0) @ u, (pts - c0) @ v][side]
    n2 = np.c_[nrm @ u, nrm @ v][side]
    n2 /= np.linalg.norm(n2, axis=1, keepdims=True)
    cen = p2[:, None, :] + radii[None, :, None] * n2[:, None, :]
    ij = np.floor(cen / cell).astype(np.int64)
    key = (ij[..., 0] * 100_003 + ij[..., 1]) * 1000 + np.arange(len(radii))[None, :]
    vals, counts = np.unique(key.ravel(), return_counts=True)
    k = int(np.argmax(counts))
    ri = int(vals[k] % 1000)
    r = float(radii[ri])
    cc = cen[key[:, ri] == vals[k], ri].mean(0)
    d = cc - p2
    dn = np.linalg.norm(d, axis=1)
    on = (np.abs(dn - r) < 0.3) & ((n2 * d).sum(1) / (dn + 1e-9) > 0.8)
    if on.sum() < 50:
        return None
    ang = np.degrees(np.arctan2(-d[on, 1], -d[on, 0]))
    arc = 5.0 * len(np.unique(np.floor(ang / 5)))
    if arc < 60:
        return None
    centre = c0 + cc[0] * u + cc[1] * v + a * (0.5 * ((pts - c0) @ a).max() + 0.5 * ((pts - c0) @ a).min())
    return centre, r, arc, int(on.sum())


def estimate_holes(mesh: trimesh.Trimesh, pose, spec: dict) -> list:
    """Candidate finger holes for a ring whose AI mesh has no closed one (a face over an open scoop, a C-shaped
    stub). The head points to the camera for top and front views (else along the mean visible normal); the finger
    axis is one of the two principal directions across it. For each: the circle the concave inner surface the
    AI did make lies on (Hough), or else the family's head proportions (head width ≈ 1.0 × ID for a signet face,
    0.7 × ID for a figure; head height 0.25 / 0.40 × ID above the ID top: GROUP_figurative §4 rules 2–3). The
    photo then decides between them (`complete`): a top view hides the shank only one way round."""
    pts, nrm = J.sample_surface(mesh, 60_000, 29)
    c0 = pts.mean(0)
    ref, _ = J.sample_surface(mesh, 250_000, 5)
    vis = (nrm @ pose.view_dir > 0.05) & pose.visible(pts, ref=ref)
    angle = (spec.get("view") or {}).get("angle")
    h = pose.view_dir if angle in ("top", "front") or vis.sum() < 100 else nrm[vis].mean(0)
    h = h / np.linalg.norm(h)
    q = pts - c0
    qp = q - np.outer(q @ h, h)
    _, _, vt = np.linalg.svd(qp[::4], full_matrices=False)
    e1 = vt[0] - h * (vt[0] @ h)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(h, e1)
    wr, hr = HEAD_RATIOS[_family(spec)]
    out = []
    for a, across in ((e1, e2), (e2, e1)):
        hh = _hough_hole(pts, nrm, a, c0)
        if hh is not None:
            centre, r, arc, _ = hh
            id_mm, how = float(np.clip(2 * r, *ID_CLAMP)), f"circle on the AI's inner arc ({arc:.0f}°)"
        else:
            id_mm = float(np.clip(np.ptp(q @ across) / wr, *ID_CLAMP))
            top = float(((pts - c0) @ h).max())
            centre = c0 + h * (top - id_mm / 2 - hr * id_mm)
            how = "head proportions"
        hole = S.FingerHole(id_mm, a, centre, h)
        hole.how = how
        out.append(hole)
    return out


def estimate_hole(mesh: trimesh.Trimesh, pose, spec: dict) -> S.FingerHole | None:
    """The first candidate of `estimate_holes` (the photo chooses among them in `complete`)."""
    c = estimate_holes(mesh, pose, spec)
    return c[0] if c else None


def coverage(mesh: trimesh.Trimesh, pose, spec: dict, n: int = 200_000, hole=None, estimated: bool = False) -> dict:
    """Visible / foreshortened / hidden share of each part, from the photo-matched pose. `hole`: a finger hole
    already measured on this ring (the convention shank keeps the axis, centre and ID)."""
    pts, nrm = J.sample_surface(mesh, n, 13)
    ref, _ = J.sample_surface(mesh, 250_000, 5)
    facing = nrm @ pose.view_dir
    vis = (facing > 0.02) & pose.visible(pts, ref=ref)
    fore = vis & (facing < FORESHORTENED)
    parts = {"all": np.ones(len(pts), bool)}
    if hole is None and _is_ring(spec):
        hole = _hole(mesh)
        if hole is None and not _is_open(spec):
            hole = estimate_hole(mesh, pose, spec)
            estimated = hole is not None
    info = {}
    if hole is not None:
        left, right, tb, head = S.detect_head(mesh, hole)
        how = getattr(hole, "how", None)
        hole = S.FingerHole(hole.id_mm, hole.axis, hole.center, head)
        if how:
            hole.how = how
        phi, r, z, s = S._polar(pts, hole)
        deg = np.degrees(phi)
        head_zone = (deg <= left) & (deg >= -right)
        parts |= {"head": head_zone, "shank": ~head_zone}
        info = {"id_mm": round(hole.id_mm, 3), "head_deg": (round(left, 1), round(right, 1)),
                "hole": (f"estimated ({getattr(hole, 'how', 'head')}; no finger hole in the AI mesh)" if estimated
                         else "measured"),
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
    if "shank" in parts:  # how much of the shank's arc the photo shows at all (any face of it)
        bins = np.floor((deg + 180) / 5).astype(int)
        sh = parts["shank"]
        seen = [b for b in np.unique(bins[sh]) if (vis & sh & (bins == b)).sum() >= max(10, 0.02 * (sh & (bins == b)).sum())]
        out["shank"]["arc_seen"] = round(len(seen) / max(1, len(np.unique(bins[sh]))), 3)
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


# DesignSpec shank profile → shank.make_shank section (flat is every designer file's default)
SECTION_OF = {"profile.d_shape": "d", "profile.court": "comfort", "profile.knife_edge": "knife", "profile.euro": "euro"}


def convention_shank(hole, head_deg: tuple, family: str, head_width: float,
                     section: str = "flat") -> tuple[trimesh.Trimesh, dict]:
    """The family's shank at the measured ID, open under the head sector (minus an overlap into it), in the
    DesignSpec's section profile."""
    rule = SHANK_RULES[family]
    wb, tb = rule["bottom"]
    wt = float(np.clip(head_width, wb, 9.0)) if family == "signet" else None
    open_deg = max(0.0, sum(head_deg) - 2 * HEAD_OVERLAP_DEG)
    kw = dict(width_bottom=wb, thickness_bottom=tb, thickness_top=rule["top_t"], open_top_angle_deg=open_deg,
              section=section)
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
                "open_top_deg": round(open_deg, 1), "section": section, "src": rule["src"]}


def _head_width(mesh, hole, head_deg) -> float:
    """Width of the head along the finger axis (signet face width)."""
    pts, _ = J.sample_surface(mesh, 60_000, 3)
    phi, r, z, _ = S._polar(pts, hole)
    deg = np.degrees(phi)
    m = (deg <= head_deg[0]) & (deg >= -head_deg[1]) & (r > hole.id_mm / 2 + 0.5)
    return float(np.percentile(z[m], 98) - np.percentile(z[m], 2)) if m.sum() > 50 else 6.0


def complete_face_shank(mesh: trimesh.Trimesh, pose, spec: dict, axis: np.ndarray, across: np.ndarray,
                        h: np.ndarray) -> tuple[trimesh.Trimesh, dict] | None:
    """A signet face whose AI mesh has no finger hole, seen from the top or the front: the face
    slab is kept, the scoop the AI invented under it is trimmed, and the family's closed shank goes under it.
    ID from the head proportions (head width across the finger ≈ 1.0 × ID for a signet, 0.7 × ID for a figure;
    the head stands 0.25 / 0.40 × ID above the ID top: GROUP_figurative §4 rules 2–3), clamped to ID_CLAMP; the
    order then sets it exactly. The ring's top runs up into the slab, so the two always join."""
    fam = _family(spec)
    rule = SHANK_RULES[fam]
    wr, hr = HEAD_RATIOS[fam]
    pts, _ = J.sample_surface(mesh, 60_000, 37)
    c0 = pts.mean(0)
    q = pts - c0
    id_mm = float(np.clip(np.ptp(q @ across) / wr, *ID_CLAMP))
    top = float((q @ h).max())
    head_t = hr * id_mm  # the slab the head stands in above the ID top
    centre = c0 + h * (top - head_t - id_mm / 2)
    centre = centre + axis * (0.5 * ((q @ axis).max() + (q @ axis).min()) - (centre - c0) @ axis)
    centre = centre + across * (0.5 * ((q @ across).max() + (q @ across).min()) - (centre - c0) @ across)
    hole = S.FingerHole(id_mm, axis, centre, h)
    man = seats.trimesh_to_manifold(mesh)
    level = float(h @ (c0 + h * (top - head_t))) - 0.3  # overlap 0.3 into the shank top (≥ CD-044 0.15)
    face = man.trim_by_plane(tuple(h), level)
    width = float(np.ptp(q @ axis))
    section = SECTION_OF.get((spec.get("shank") or {}).get("profile"), "flat")
    sh, info = convention_shank(hole, (0.0, 0.0), fam, width, section)
    z, x = hole.axis, hole.head
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, np.cross(z, x), z, hole.center
    bore = seats.place(m3d.Manifold.cylinder(80.0, id_mm / 2, id_mm / 2, 256).translate((0, 0, -40.0)), T)
    out = (face + seats.trimesh_to_manifold(sh)) - bore
    big = [p for p in out.decompose() if p.volume() >= 0.5]
    if len(big) != 1:
        return None
    info |= {"rule": "face without a shank → convention shank under it", "head_width": round(width, 3),
             "trimmed_below_face_mm3": round(man.volume() - face.volume(), 2),
             "hole": "from the head proportions (no finger hole in the AI mesh)"}
    return seats.manifold_to_trimesh(big[0]), info


def complete_shank(mesh: trimesh.Trimesh, cov: dict, spec: dict) -> tuple[trimesh.Trimesh, dict] | None:
    hole = cov.get("_hole")
    if hole is None or "shank" not in cov["parts"] or _is_open(spec):
        return None  # an open shank (bypass, split) is the design itself: the AI's prior completes it
    limit = SHANK_ARC_TOP if (spec.get("view") or {}).get("angle") == "top" else SHANK_ARC
    if cov["parts"]["shank"]["arc_seen"] >= limit:
        return None
    head_deg = cov["ring"]["head_deg"]
    family = _family(spec)
    width = _head_width(mesh, hole, head_deg)
    section = SECTION_OF.get((spec.get("shank") or {}).get("profile"), "flat")
    sh, info = convention_shank(hole, head_deg, family, width, section)
    man = seats.trimesh_to_manifold(mesh)
    head = man ^ _wedge(hole, head_deg[0], head_deg[1])
    bore = m3d.Manifold.cylinder(80.0, hole.id_mm / 2, hole.id_mm / 2, 256).translate((0, 0, -40.0))
    z, x = hole.axis, hole.head
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, np.cross(z, x), z, hole.center
    out = m3d.Manifold.batch_boolean([head, seats.trimesh_to_manifold(sh)], m3d.OpType.Add) - seats.place(bore, T)
    parts = sorted(out.decompose(), key=lambda p: -p.volume())
    big = [p for p in parts if p.volume() >= 0.5]
    if len(big) != 1:  # the convention shank must join the head as one piece
        return None
    out = big[0]
    if (head.volume() - (head - seats.place(bore, T)).volume()) > 0.02 * head.volume():
        return None  # the bore would cut into the head: the hole does not fit this piece
    info |= {"rule": "hidden shank → convention shank", "shank_visible": cov["parts"]["shank"]["visible"],
             "shank_arc_seen": cov["parts"]["shank"]["arc_seen"], "hole": cov["ring"].get("hole"),
             "head_width": round(width, 3), "dropped_bodies": max(0, len(parts) - 1)}
    return seats.manifold_to_trimesh(out), info


def mirror_plane(mesh, cov, pose) -> tuple[np.ndarray, np.ndarray, float]:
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
    c, n, err = mirror_plane(mesh, cov, pose)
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


FUSE_MIN_MM3 = 2.0     # a part the second route adds must be at least this big (not a skin sliver)…
FUSE_MIN_REACH = 1.0   # …stand this far off the single-image mesh (a lost part, not a slightly different surface)…
FUSE_GAIN = 0.002      # …and fill this much more of the photo's outline (the photo shows it; the single route lost it)


def fuse_views(base: trimesh.Trimesh, other: trimesh.Trimesh, pose, hole=None) -> tuple[trimesh.Trimesh, dict]:
    """Second views without a second photo: `other` is the multiview-route mesh of the same photo, aligned to
    `base` (the single-image mesh, better on everything the photo shows). The parts `other` has and `base` lost
    are added one by one, largest first, when each makes the piece fill more of the photo's outline: an occluded
    leaf the single route dropped comes back; a back the photo never shows stays the single route's."""
    import photo_map
    from scipy.spatial import cKDTree
    bm, om = seats.trimesh_to_manifold(base), seats.trimesh_to_manifold(other)
    extra = sorted((p for p in (om - bm).decompose() if p.volume() >= FUSE_MIN_MM3), key=lambda p: -p.volume())
    bpts, _ = J.sample_surface(base, 150_000, 31)
    tree = cKDTree(bpts)
    cur = bm
    cur_iou = photo_map.mesh_iou(pose, base)
    report = {"rule": "multiview parts the single image lost, kept when they fill the photo outline",
              "candidates": [], "photo_iou_before": round(cur_iou, 4)}
    bore = None
    if hole is not None:
        z, x = hole.axis, hole.head
        T = np.eye(4)
        T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, np.cross(z, x), z, hole.center
        bore = seats.place(m3d.Manifold.cylinder(80.0, hole.id_mm / 2, hole.id_mm / 2, 256).translate((0, 0, -40.0)), T)
    for part in extra[:12]:
        pm = seats.manifold_to_trimesh(part)
        reach = float(tree.query(pm.sample(2000, seed=0) if len(pm.faces) else pm.vertices)[0].max())
        rec = {"volume_mm3": round(part.volume(), 2), "reach_mm": round(reach, 2)}
        if reach < FUSE_MIN_REACH:
            rec["kept"] = False
            report["candidates"].append(rec)
            continue
        cand = cur + part
        if bore is not None:
            cand = cand - bore
        ct = seats.manifold_to_trimesh(cand)
        iou = photo_map.mesh_iou(pose, ct)
        rec["photo_iou"] = round(iou, 4)
        rec["kept"] = bool(iou >= cur_iou + FUSE_GAIN)
        if rec["kept"]:
            cur, cur_iou = cand, iou
        report["candidates"].append(rec)
    report["photo_iou_after"] = round(cur_iou, 4)
    report["kept"] = sum(c["kept"] for c in report["candidates"])
    parts = sorted(cur.decompose(), key=lambda p: -p.volume())
    keep = [p for p in parts if p.volume() >= 0.5] or parts[:1]
    out = m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1 else keep[0]
    return seats.manifold_to_trimesh(out), report


def complete(mesh: trimesh.Trimesh, pose, spec: dict, hole=None) -> tuple[trimesh.Trimesh, dict]:
    """Coverage, then every convention that applies; returns the completed mesh and the report.
    hole: the finger hole when it is already measured (shank.find_finger_hole), else it is measured here."""
    import photo_map
    cov = coverage(mesh, pose, spec, hole=hole)
    report = {"coverage": {k: v for k, v in cov.items() if not k.startswith("_")}, "inferred": []}
    out = mesh
    r = None
    if _is_ring(spec):
        before = photo_map.mesh_iou(pose, out)
        tried = []
        if cov.get("ring", {}).get("hole") == "measured":
            rc = complete_shank(out, cov, spec)
            if rc is not None:
                tried.append((photo_map.mesh_iou(pose, rc[0]), rc, cov))
        elif _family(spec) == "signet" and not _is_open(spec) and (spec.get("view") or {}).get("angle") in ("top", "front"):
            # a signet face with no finger hole, toward the camera: a shank under the face, either way round
            # (a sculpted figure is not a slab to trim: its AI shank, when it made one, is kept)
            for c in estimate_holes(mesh, pose, spec):
                across = np.cross(c.head, c.axis)
                rc = complete_face_shank(out, pose, spec, c.axis, across, c.head)
                if rc is not None:
                    tried.append((photo_map.mesh_iou(pose, rc[0]), rc, cov))
        for after, rc, _ in tried:
            rc[1]["photo_iou"] = (round(before, 4), round(after, 4))
        # a convention completes what the photo does not show; it may not contradict what it shows
        ok = [t for t in tried if t[0] >= before - PHOTO_TOL]
        if ok:
            _, r, cov = max(ok, key=lambda t: t[0])
        if len(tried) > len(ok) or len(tried) > 1:
            report["rejected"] = [t[1][1] for t in tried if r is None or t[1] is not r]
    if r is not None:
        out, info = r
        report["inferred"].append(info)
        cov = coverage(out, pose, spec, hole=cov["_hole"]) if cov.get("_hole") is not None else \
            coverage(out, pose, spec)  # the head sector of the new shank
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
    report["_hole"] = cov.get("_hole")  # for the caller (mirror plane, fusion); not JSON
    return out, report
