"""Lightening and feeding of solid sculpted figures (#77): panthers, dragons, animal heads, figurative signets.

Tripo's sculpts are solid. Designers never ship a solid figure (GROUP_figurative §4.5): they scoop an open back
channel from the finger side (panther: 1.5–2.0 deep, rails 1.0–1.6, solid bottom ≈ 110°), keep a solid sizing
segment plus rails (mermaid: ≈ 100°), or hollow under a liner with vents (pavedome). The dragon ships solid
(≈ 22 g in 18k) and its pair note asks production for an open-back scoop with a 1.0–1.2 roof. This module turns
those rules into code on top of `engine/lighten.py` (PR #41) and `engine/castability.py`:

1. **Figure frame** (`figure_frame`): the concealed side. A ring, bypass ring or cuff is found from its bore even
   when the bore is open (bypass gap, cuff opening) or crossed by a thin tail: thin features are opened away and
   gaps closed before the largest enclosed round hole is taken. A ring head with no shank (a Tripo signet head)
   is concealed from below (rings come out head-up, +y); a pendant or earring from its plainest side.
2. **Open-back scoop** (`lighten.open_back_mask`): a U-channel with a straight line of sight to the concealed side,
   under a figure wall of 1.0 (lightest) / 1.2 (recommended) mm in 18k (`FIGURE`, scaled for 21k/22k by
   `engine/karat.py`), rails 1.0 / 1.4 on the side faces, and a solid bottom sizing segment of 100°.
3. **Reverse hollowing with vents**: the cores the scoop cannot reach (heads, haunches and paws that overhang the
   channel) are hollowed under the same wall and opened by 2 vents of Ø 1.2 through the concealed side (designers'
   hollow figures and links; resin drain and investment entry ≥ 0.8, CONVENTIONS §4). Nothing stays sealed.
4. **Castable transitions**: the cavity is shrunk by a ramp near the solid sizing segment so the section tapers
   from the solid bottom into the walls instead of stepping (castability flags ratio ≥ 3 on ≥ 1.5 mm).
5. **Feed paths** (`castability.check_flow`): each candidate is analysed. A version may not add a castability
   FAIL; the recommended version may not have a flow FAIL (porosity masses needing more hot-spot feeders than a
   sprue tree carries). Where the hollowed shell leaves a thick mass fed through a thinner neck, the cavity is
   pulled back around the neck (a feeder bridge of solid metal) and the candidate is re-checked; the ladder ends
   at the unchanged metal, so an unsafe version is never delivered.

    res = figure_versions(mesh, karat="18k", category="ring")
    res["lightest"].saved_frac, res["recommended"].checks["castability"]["checks"]["flow"]

All lengths are in mm.
"""

from __future__ import annotations

import math
import re

import manifold3d as m3d
import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.morphology import convex_hull_image

try:  # engine/ on sys.path (CI runs tests from engine/) or the package layout
    import judge as _judge
    import karat as _karat
    import lighten as L
except ImportError:  # pragma: no cover
    from . import judge as _judge
    from . import karat as _karat
    from . import lighten as L

# --- Rules (designer evidence in the module docstring) ---------------------------------------------------------
# wall: metal left under every visible face (the sculpted skin); rail: behind side faces (ring edges).
# lightest 0.8: the issue's plain-sculpt floor in 18k (0.8–1.0) and the designer panther's thin walls (ray p10 0.73);
# then 1.0, the brief's figure wall. recommended 1.2 (the dragon pair's 1.0–1.2 roof, signet plates 1.25).
FIGURE = {"lightest": {"wall": 0.8, "rail": 1.0}, "lightest_thick": {"wall": 1.0, "rail": 1.0},
          "recommended": {"wall": 1.2, "rail": 1.4}, "recommended_thick": {"wall": 1.5, "rail": 1.6}}
RULES = {
    "sizing_arc_deg": 100.0,    # mermaid ≈ 100°, panther ≈ 110° of solid bottom
    "ramp_mm": 2.0,             # cavity depth ramps up over this arc length from the sizing segment
    "min_depth": 0.6,           # thinner removable metal than this is left (saves nothing, traps investment)
    "vent_d": 1.0,              # vents of reverse-hollowed cores (≥ 0.8 resin floor; investment enters too)
    "vent_edge": 0.6,           # metal left between a vent and any visible surface (the proven open-back wall)
    "vents_per_cavity": 2,
    "thin_feature_mm": 1.2,     # bore finding: features thinner than this (tails, wires) do not close a bore
    "bore_r": {"ring": (4.0, 13.0), "bracelet": (18.0, 45.0)},  # rings from 4: bench meshes sit at nominal size
    "bore_cover": 0.55,         # metal must surround at least this fraction of the bore's circle
    "bore_cover_hull": 0.75,    # ... when closed by the convex hull (a shank-less head's seat is no bore)
    "texture_mm2": 1.0,         # a side-facing patch smaller than this is sculpt texture, not a rail edge
    "bridge_r": 1.5,            # feeder bridge: cavity pulled back this far around a starved neck
    "max_bridge_rounds": 2,
    "flow_points": 1_500_000,
}
# DesignSpec vocabulary (knowledge/expert/design_vocabulary): figure pieces, heads, styles and motifs, plus
# custom motif words of the photo reading ("custom:panther")
FIGURATIVE_IDS = ("ring.figurative", "ring.signet", "head.figurative", "head.signet_table", "style.figurative_animal",
                  "style.figurative_human", "motif.serpent")
FIGURATIVE_WORDS = ("figur", "animal", "panther", "tiger", "lion", "leopard", "jaguar", "dragon", "snake", "serpent",
                    "mermaid", "skull", "bird", "eagle", "owl", "hedgehog", "frog", "horse", "bull", "ram", "wolf",
                    "fox", "bear", "elephant", "sculpt", "bust", "cameo", "signet")


def floors(karat, version: str = "lightest") -> dict:
    """Figure wall and rail for this karat (18k/14k designer value; soft 21k/22k scaled by engine/karat.py)."""
    k = int(str(karat).lower().rstrip("k"))
    return {n: _karat.scale_part("structural_wall", mm, k) for n, mm in FIGURE[version].items()}


def is_figurative(spec=None, piece_type: str | None = None) -> bool:
    """The design is a sculpted figure or a solid signet (DesignSpec piece type, head style, styles, motifs)."""
    ids = [piece_type or ""]
    if spec is not None:
        s = spec.to_dict() if hasattr(spec, "to_dict") else dict(spec)
        ids += [str((s.get("piece") or {}).get("type", "")), str((s.get("head") or {}).get("style", ""))]
        ids += [str(x) for x in (s.get("styles") or [])] + [str(x) for x in (s.get("motifs") or [])]
    text = " ".join(ids).lower()
    if any(i in text for i in FIGURATIVE_IDS):
        return True
    words = re.findall(r"[a-z]+", text)  # whole words: 'ram' is no frame, 'bear' no bearing
    return any(t in (w, w + "s") or (w in ("figur", "sculpt") and t.startswith(w)) for t in words
               for w in FIGURATIVE_WORDS)


# --- Frame -----------------------------------------------------------------------------------------------------

def _dilate(img: np.ndarray, r_px: float) -> np.ndarray:
    """Exact disk dilation by a distance transform (fast for any radius)."""
    return ndimage.distance_transform_edt(~img) <= r_px if r_px > 0 else img


def _erode(img: np.ndarray, r_px: float) -> np.ndarray:
    return ndimage.distance_transform_edt(img) > r_px if r_px > 0 else img


def find_open_bore(pts: np.ndarray, category: str | None = None) -> dict | None:
    """The finger (or wrist) bore of a ring, bypass ring or cuff, closed or open.

    Per world axis: occupancy image of the projection → open away features thinner than `thin_feature_mm` (a tail
    crossing the bore) → close gaps of growing width (a bypass or cuff opening; last, the convex hull for a V-shaped
    opening) until a round enclosed hole of the category's radius appears with metal around ≥ `bore_cover` of its circle. Returns {axis, center, radius,
    gap_mm, cover} (3D centre) or None."""
    ranges = [RULES["bore_r"][category]] if category in RULES["bore_r"] else list(RULES["bore_r"].values())
    best = None
    _, _, vt = np.linalg.svd(pts - pts.mean(0), full_matrices=False)
    jb = _judge.find_bore(pts)
    cands = [*np.eye(3), *vt] + ([jb["axis"] / np.linalg.norm(jb["axis"])] if jb is not None else [])
    for ax in cands:  # world axes (Tripo poses are upright), the PCA axes and judge.find_bore's (tilted pieces)
        e1 = np.cross(ax, [1.0, 0, 0] if abs(ax[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        q = np.column_stack([pts @ e1, pts @ e2])
        span = float(np.ptp(q, 0).max())
        res = max(0.05, span / 500)
        pad = int(math.ceil(0.35 * span / res)) + 4
        lo = q.min(0) - pad * res
        shape = (int(np.ptp(q[:, 1]) / res) + 2 * pad + 2, int(np.ptp(q[:, 0]) / res) + 2 * pad + 2)
        img = np.zeros(shape, bool)
        ij = ((q - lo) / res).astype(int)
        img[ij[:, 1], ij[:, 0]] = True
        img = _erode(_dilate(img, 2.5), 2.5)  # close the sampling gaps between surface points
        r_thin = RULES["thin_feature_mm"] / 2 / res
        solid = _dilate(_erode(img, r_thin), r_thin)
        for gap in (0.0, 0.08, 0.16, 0.25, 0.35, 0.5):
            g = gap * span
            if gap == 0.5:  # a V-shaped opening never closes by a disk: take the convex hull as the closure
                closed = solid | ~convex_hull_image(solid)
            else:
                closed = _erode(_dilate(solid, g / 2 / res), g / 2 / res) if g > 0 else solid
            lab, n = ndimage.label(~closed)
            if n < 2:
                continue
            border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
            edt = ndimage.distance_transform_edt(~closed) * res
            found = None
            for k in range(1, n + 1):
                if k in border:
                    continue
                m = lab == k
                r = float(edt[m].max())
                if not any(a <= r <= b for a, b in ranges):
                    continue
                iy, ix = np.unravel_index(np.argmax(np.where(m, edt, 0)), m.shape)
                c2 = lo + np.array([ix, iy]) * res
                # metal around the bore (in the unclosed image): rays from the centre that meet metal between the
                # inscribed radius and 1.6× it (oval bores and cuffs touch the inscribed circle at two sides only)
                th = np.linspace(0, 2 * np.pi, 360, endpoint=False)
                dirs = np.column_stack([np.cos(th), np.sin(th)])
                hit = np.zeros(len(th), bool)
                for dr in np.arange(0.0, 0.6 * r + 3.0, res):
                    pr = ((c2 + dirs * (r + dr) - lo) / res).astype(int)
                    okq = (pr[:, 0] >= 0) & (pr[:, 1] >= 0) & (pr[:, 0] < shape[1]) & (pr[:, 1] < shape[0])
                    hit[okq] |= img[pr[okq, 1], pr[okq, 0]]
                cover = float(hit.mean())
                need = RULES["bore_cover"] if gap < 0.5 else RULES["bore_cover_hull"]
                if cover >= need and (found is None or r > found[1]):
                    found = (c2, r, cover)
            if found:
                c2, r, cover = found
                c3 = c2[0] * e1 + c2[1] * e2 + float(np.median(pts @ ax)) * ax
                score = r * cover * (1 - gap)  # the true axis sees the largest inscribed circle
                if best is None or score > best["score"]:
                    best = {"axis": np.asarray(ax, float), "center": c3, "radius": r, "gap_mm": round(g, 2),
                            "cover": round(cover, 3), "score": score}
                break
    return best


def figure_frame(mesh: trimesh.Trimesh, category: str | None = None, back=None) -> L.Frame:
    """Concealed side of a figure. Ring / bracelet with a bore (closed or open) → radially inward, head = the
    farthest metal; otherwise a flat frame whose back is `back`,
    else the plainest side (`plainest_side`: a shank-less signet head's finger seat, a pendant's back)."""
    pts, nrm = _judge.sample_surface(mesh, 80000, 0)
    if back is None and category in (None, "ring", "bracelet", "bangle", "cuff"):
        cat = "bracelet" if category in ("bracelet", "bangle", "cuff") else ("ring" if category == "ring" else None)
        bore = find_open_bore(pts, cat)
        if bore is not None:
            axis, c = bore["axis"], bore["center"]
            q = pts - c
            rad = q - np.outer(q @ axis, axis)
            r = np.linalg.norm(rad, axis=1)
            u = rad / np.maximum(r, 1e-9)[:, None]
            # head = the direction where metal stands farthest from the bore (mass-weighted by radius excess)
            w = np.maximum(r - bore["radius"] - 1.0, 0) ** 2
            up = (u * w[:, None]).sum(0)
            up -= (up @ axis) * axis
            if np.linalg.norm(up) < 1e-9:
                up = np.cross(axis, [1.0, 0, 0] if abs(axis[0]) < 0.9 else [0, 1.0, 0])
            up /= np.linalg.norm(up)
            # centre the frame on the bore along the axis (the ring's mid-plane)
            c = c + axis * float(np.median(q @ axis))
            return L.Frame("ring", c, axis, up, float(bore["radius"]))
    if back is None:
        back = plainest_side(mesh, hanging=category not in ("ring", "bracelet", "bangle", "cuff"))
    return L.Frame("flat", np.asarray(mesh.vertices).mean(0), np.asarray(back, float) / np.linalg.norm(back))


def plainest_side(mesh: trimesh.Trimesh, hanging: bool = True) -> np.ndarray:
    """The concealed side of a figure without a bore: of the ±PCA directions, the side whose facing surface has the
    least sculpted detail (dihedral angle × edge length over the side's own edges, per mm² of the side). The front carries the
    face, pavé and relief; the back of a pendant is plain, and the underside of a shank-less signet head is the
    smooth finger seat. hanging: skip the longest axis (a pendant's or earring's top and bottom are seen)."""
    pts, _ = _judge.sample_surface(mesh, 40000, 0)
    _, _, vt = np.linalg.svd(pts - pts.mean(0), full_matrices=False)
    n, a = mesh.face_normals, mesh.area_faces
    adj, ang = mesh.face_adjacency, mesh.face_adjacency_angles
    e = mesh.vertices[mesh.face_adjacency_edges]
    elen = np.linalg.norm(e[:, 0] - e[:, 1], axis=1)
    best, score = None, None
    for d in [s_ * v for v in (vt[1:] if hanging else vt) for s_ in (1, -1)]:
        sel = n @ d > 0.5
        if a[sel].sum() <= 0:
            continue
        inner = sel[adj[:, 0]] & sel[adj[:, 1]]  # edges inside this side (its rim is shared with the others)
        sc = float((ang[inner] * elen[inner]).sum() / a[sel].sum())  # integrated bending per mm²
        if score is None or sc < score:
            best, score = d, sc
    return best


# --- Field ------------------------------------------------------------------------------------------------------

def _concealed_by_sight(f: L.Field, max_mm: float = 25.0) -> np.ndarray:
    """Faces that face the concealed side AND see it: marching from the face toward the axis (ring) or the back
    (flat) never enters metal. A Tripo bore is bumpy, so lighten.py's ±0.3 mm bore band leaves most of a figure's
    inner surface 'visible' and nothing can be scooped; what decides is whether the face can be seen from the
    finger (or body) side."""
    tm, fr = f.mesh, f.frame
    n, c = tm.face_normals, tm.triangles_center
    if fr.kind == "ring":
        q = c - fr.center
        rad = q - np.outer(q @ fr.axis, fr.axis)
        r = np.linalg.norm(rad, axis=1)
        d = -rad / np.maximum(r, 1e-9)[:, None]
        steps = np.maximum(np.ceil((r - 0.5 * fr.radius) / f.pitch), 0).astype(int)
    else:
        d = np.broadcast_to(fr.axis, c.shape)
        r = None
        steps = np.full(len(c), int(max_mm / f.pitch))
    cand = np.einsum("ij,ij->i", n, d) > 0.2
    idx = np.flatnonzero(cand)
    seen = np.zeros(len(c), bool)
    shape = np.array(f.inside.shape)
    for ch in np.array_split(idx, max(1, len(idx) // 20000)):
        blocked = np.zeros(len(ch), bool)
        kmax = int(steps[ch].max()) if len(ch) else 0
        for k in range(2, kmax + 1):
            live = ~blocked & (steps[ch] >= k)
            if not live.any():
                break
            p = c[ch[live]] + (k * f.pitch) * d[ch[live]]
            ijk = np.rint((p - f.origin) / f.pitch).astype(int)
            ok = np.all((ijk >= 0) & (ijk < shape), 1)
            hit = np.zeros(len(p), bool)
            hit[ok] = f.inside[ijk[ok, 0], ijk[ok, 1], ijk[ok, 2]]
            b = np.flatnonzero(live)
            blocked[b[hit]] = True
        seen[ch] = ~blocked
    return seen, cand


def _absorb_texture(f: L.Field, con: np.ndarray, side: np.ndarray, reach: float = 0.4, passes: int = 2
                    ) -> np.ndarray:
    """A sculpted inner surface is bumpy: the far slopes of its bumps tilt away from the finger and the bumps shade
    their neighbours, so single faces inside the concealed side read as visible and each would protect a full
    wall around itself (a cuff's channel breaks into specks). Faces within `reach` of the concealed surface join
    it unless they are side faces (rails keep their floor; a side patch under `texture_mm2` is a bump, not an edge)
    or face straight out (n·d < -0.5)."""
    tm, fr = f.mesh, f.frame
    c, n = tm.triangles_center, tm.face_normals
    if fr.kind == "ring":
        q = c - fr.center
        rad = q - np.outer(q @ fr.axis, fr.axis)
        d = -rad / np.maximum(np.linalg.norm(rad, axis=1), 1e-9)[:, None]
    else:
        d = np.broadcast_to(fr.axis, c.shape)
    # side texture: small patches of axial-facing faces (bumps) are no rail edge; the edges are long strips
    side_tex = np.zeros(len(n), bool)
    adj = tm.face_adjacency
    both = side[adj[:, 0]] & side[adj[:, 1]]
    comps = trimesh.graph.connected_components(adj[both], nodes=np.flatnonzero(side), min_len=1)
    area = tm.area_faces
    for comp in comps:
        if area[comp].sum() < RULES["texture_mm2"]:
            side_tex[comp] = True
    ok = (~side | side_tex) & (np.einsum("ij,ij->i", n, d) > -0.5)
    con = con.copy()
    for _ in range(passes):
        if not con.any():
            break
        cand = np.flatnonzero(ok & ~con)
        if not len(cand):
            break
        dist, _ = cKDTree(c[con]).query(c[cand], k=1, distance_upper_bound=reach)
        new = cand[np.isfinite(dist)]
        if not len(new):
            break
        con[new] = True
    return con


def figure_field(mesh, category: str | None = None, back=None, frame: L.Frame | None = None) -> L.Field:
    """lighten.prepare with the figure frame and line-of-sight concealed faces (distances recomputed)."""
    man = L.as_manifold(mesh)
    frame = frame or figure_frame(L.to_trimesh(man), category, back)
    f = L.prepare(man, category, frame=frame)
    con, facing = _concealed_by_sight(f)
    n = f.mesh.face_normals
    side = (np.abs(n @ f.frame.axis) > L.RULES["side_dot"]) if f.frame.kind == "ring" else \
        (np.abs(n @ f.frame.axis) < 1 - L.RULES["side_dot"])
    con = _absorb_texture(f, con, side)
    side &= ~con
    tri, sp = f.mesh.triangles, f.pitch * 0.5
    p_top = L._surface_points(tri[~con & ~side], sp)
    p_side = L._surface_points(tri[side], sp)
    f.d_top = L._edt_to(p_top, f.origin, f.pitch, f.inside.shape)
    f.d_side = L._edt_to(p_side, f.origin, f.pitch, f.inside.shape)
    f.d_con = L._edt_to(L._surface_points(tri[con], sp), f.origin, f.pitch, f.inside.shape)
    f.concealed = con
    # underside: faces turned to the finger / body that metal hides from it (the belly of a head over the shank,
    # behind the ears). Not seen in wear or in the photo: vents may open there, nothing else may cut them.
    f.under = facing & ~con
    f.d_strict = L._edt_to(L._surface_points(tri[~con & ~f.under], sp), f.origin, f.pitch, f.inside.shape)
    vis = np.concatenate([p_top, p_side])
    f.visible_pts = vis[:: max(1, len(vis) // 200000)]
    return f


# --- Cavity ----------------------------------------------------------------------------------------------------

def _sizing_allowed(f: L.Field, arc_deg: float, ramp_mm: float) -> tuple[np.ndarray, np.ndarray]:
    """(allowed, ramp_depth): voxels outside the solid bottom sizing arc, and per voxel the extra wall (mm) that
    tapers the cavity from the sizing segment over `ramp_mm` of arc (castable thick-to-thin transition)."""
    shape = f.inside.shape
    if f.frame.kind != "ring":
        return np.ones(shape, bool), np.zeros(shape, np.float32)
    g = L._grid_points(f.origin, f.pitch, shape)
    q = g - f.frame.center
    x = np.cross(f.frame.up, f.frame.axis)
    ang = np.abs(np.degrees(np.arctan2(q @ x, q @ -f.frame.up))).reshape(shape)  # 0 = bottom
    half = arc_deg / 2
    allowed = ang > half
    arc_mm = np.radians(ang - half) * (f.frame.radius + 1.0)
    if ramp_mm <= 0:
        return allowed, np.zeros(shape, np.float32)
    extra = np.clip(1 - arc_mm / ramp_mm, 0, 1).astype(np.float32)  # up to +1.0 mm of wall at the segment
    return allowed, extra


def _exit_hidden(f: L.Field, origin: np.ndarray, d: np.ndarray) -> float | None:
    """Distance at which a ray from a core point leaves the metal, if it leaves through a concealed or underside
    face (lighten._exit_through_concealed allows concealed faces only)."""
    span = float(np.ptp(f.mesh.bounds, axis=0).max())
    hits = f.man.ray_cast(origin, origin + span * d)
    if not hits:
        return None
    h = hits[0]
    return h.distance * span if (f.concealed[h.face_id] or f.under[h.face_id]) else None


def _vent_dirs(f: L.Field, p: np.ndarray, tree, centres: np.ndarray, k: int = 6) -> list:
    """Drill directions to try from a core point: toward the finger / body (lighten's drill direction), then
    straight to the nearest concealed or underside faces (a head's belly, behind the ears)."""
    out = [L._drill_dir(f, p)]
    if tree is not None:
        _, j = tree.query(p, k=min(k, len(centres)))
        for q in centres[np.atleast_1d(j)]:
            v = q - p
            if np.linalg.norm(v) > 1e-6:
                out.append(v / np.linalg.norm(v))
    return out


def _vents(f: L.Field, core: np.ndarray, d: float, per_cavity: int) -> tuple[list, np.ndarray]:
    """Vent holes Ø d from each sealed core out through the concealed side or the underside. Unlike lighten._drill
    (which checks room at the start only), the whole drill path through the wall leaves `vent_edge` of metal to
    every visible face that is not underside, so a vent never breaks or thins the visible skin below a proven
    wall; vents of one core sit far apart (drain and investment entry).
    Returns the holes and the core voxels whose component got `per_cavity` vents (the rest are not cut)."""
    holes, opened = [], np.zeros_like(core)
    need = d / 2 + RULES["vent_edge"]
    hid = f.concealed | f.under
    hidden_c = f.mesh.triangles_center[hid]
    hidden_tree = cKDTree(hidden_c) if len(hidden_c) else None
    shape = np.array(core.shape)
    lab, _ = ndimage.label(core)
    for c, sl in enumerate(ndimage.find_objects(lab), 1):
        sub = lab[sl] == c
        idx = np.argwhere(sub) + np.array([q.start for q in sl])
        pts = f.origin + idx * f.pitch
        order = np.argsort(f.d_con[tuple(idx.T)])  # nearest the concealed side first
        cand = pts[order[: max(400, len(order) // 3)]]
        chosen = []
        tried = 0
        for i in np.random.default_rng(c).permutation(len(cand)):
            if len(chosen) >= per_cavity or tried > 60:
                break
            p = cand[i]
            if chosen and min(np.linalg.norm(p - q) for q in chosen) < max(3 * d, 2.0):
                continue
            tried += 1
            found = None
            for dirn in _vent_dirs(f, p, hidden_tree, hidden_c):
                t = _exit_hidden(f, p, dirn)
                if t is None:
                    continue
                s_ = np.arange(0.0, t + 0.5 * f.pitch, 0.5 * f.pitch)
                ijk = np.clip(np.rint((p + np.outer(s_, dirn) - f.origin) / f.pitch).astype(int), 0, shape - 1)
                if not np.any(~core[tuple(ijk.T)] & f.inside[tuple(ijk.T)] & (f.d_strict[tuple(ijk.T)] < need)):
                    found = (dirn, t)
                    break
            if found is None:
                continue
            dirn, t = found
            chosen.append(p)
            cyl = m3d.Manifold.cylinder(t + 0.3 + f.pitch, d / 2, d / 2, 24).translate([0, 0, -f.pitch])
            holes.append(cyl.transform(L._align_z(dirn, p)))
        if len(chosen) >= per_cavity:
            opened[sl] |= sub
        else:
            del holes[len(holes) - len(chosen):]
    return holes, opened


def sculpt_mask(f: L.Field, wall: float, rail: float, *, vent: bool = True, keep: np.ndarray | None = None,
                arc_deg: float | None = None) -> tuple[np.ndarray, list, dict]:
    """Open-back scoop + vented reverse hollowing. Returns (cavity mask, vent holes, params).
    arc_deg: the solid sizing segment (default `RULES`; 0 for cuffs and bangles, which are not sized by cutting)."""
    arc_deg = RULES["sizing_arc_deg"] if arc_deg is None else arc_deg
    allowed0 = f.allowed
    allowed, extra = _sizing_allowed(f, arc_deg, RULES["ramp_mm"] if arc_deg else 0.0)
    # the ramp: near the sizing segment the wall under the top faces grows by up to 1 mm
    ramp_ok = f.d_top > wall + extra + f.pitch
    f.allowed = allowed & ramp_ok & (keep if keep is not None else True)
    try:
        scoop = L.open_back_mask(f, wall, rail, RULES["min_depth"])
        holes, core = [], np.zeros_like(scoop)
        if vent:
            core = L.hollow_mask(f, wall, RULES["min_depth"], liner=wall)
            # cores the scoop reaches are opened by it (an undercut behind the channel mouth: investment flows in
            # through the open back); the sealed rest need vents
            core &= ~scoop
            near = ndimage.binary_dilation(scoop, iterations=1)
            lab, n = ndimage.label(core)
            joined = np.isin(lab, np.unique(lab[near & core])) & core if n else np.zeros_like(core)
            sealed = core & ~joined
            if sealed.any():
                holes, sealed = _vents(f, sealed, RULES["vent_d"], RULES["vents_per_cavity"])
            core = joined | sealed
    finally:
        f.allowed = allowed0
    params = {"wall": wall, "rail": rail, "sizing_arc_deg": arc_deg,
              "ramp_mm": RULES["ramp_mm"], "vent_d": RULES["vent_d"] if holes else None, "vents": len(holes),
              "scoop_mm3": round(float(scoop.sum()) * f.pitch ** 3, 1),
              "hollow_mm3": round(float(core.sum()) * f.pitch ** 3, 1)}
    return scoop | core, holes, params


def build(f: L.Field, mask: np.ndarray, holes: list, karat: str, version: str, wall: float, rail: float,
          params: dict) -> L.LightenResult:
    """Cavity mask → manifold → metal − cavity, with lighten.py's geometric checks (else the unchanged metal)."""
    body = L._to_manifold(mask, f)
    cavity = body
    if holes:
        cavity = body + (m3d.Manifold.batch_boolean(holes, m3d.OpType.Add) if len(holes) > 1 else holes[0])
    out = f.man - cavity if not cavity.is_empty() else f.man
    if not cavity.is_empty():
        out = out.simplify(L.RULES["simplify_mm"])
    out, specks = L._drop_specks(out, L.n_solids(f.man))
    params = {**params, "specks_dropped_mm3": round(specks, 4), "pitch": round(f.pitch, 3)}
    vin = f.man.volume()
    ch = L._checks(f, body, out, wall, rail)  # skin over the scoop and hollows; vent paths are checked in _vents
    ch["specks_ok"] = specks <= 0.005 * vin
    ch["passed"] = ch["passed"] and ch["specks_ok"]
    if not ch["passed"]:
        ch["fallback"] = "unchanged (a check failed)"
        out = f.man
    return L.LightenResult("sculpt", karat, version, out, vin, out.volume(), params, ch)


def removable_bound(f: L.Field, category: str | None = None, karat: str = "18k") -> float:
    """Upper bound (% of the metal) any safe lightening can remove: metal deeper than the lightest wall under every
    visible face and the rail behind side faces, outside the solid sizing segment, reachable or not. Below 25 % no
    designer method can reach the #77 bar without thinning the visible skin."""
    fl = floors(karat, "lightest")
    arc = 0.0 if category in ("bracelet", "bangle", "cuff") else RULES["sizing_arc_deg"]
    allowed, _ = _sizing_allowed(f, arc, 0.0)
    deep = f.inside & allowed & (f.d_top > fl["wall"] + f.pitch) & (f.d_side > fl["rail"] + f.pitch)
    return round(100.0 * float(deep.sum()) / max(1, int(f.inside.sum())), 1)


# --- Feed paths ------------------------------------------------------------------------------------------------

def flow_report(man: m3d.Manifold, kind: str, karat: str) -> dict:
    """engine/castability.py on a version, with the flow details kept (porosity masses, feeders, transitions)."""
    try:
        import castability as C  # noqa: PLC0415
    except ImportError:  # pragma: no cover
        from . import castability as C
    tm = L.to_trimesh(man)
    k = int(str(karat).rstrip("k"))
    rep, _ = C.analyse(np.asarray(tm.triangles, np.float64), kind=kind, karat=k, max_points=RULES["flow_points"],
                       solid=man)
    ch = rep.get("checks") or {}
    fl = ch.get("flow") or {}
    return {"source": "engine/castability.py", "verdict": rep["verdict"], "passed": rep["verdict"] != "fail",
            "checks": {n: c.get("verdict") for n, c in ch.items()},
            "karat_warnings": [w["code"] for w in rep.get("karat_warnings") or []],
            "flow": {"verdict": fl.get("verdict"), "n_porosity_risk": fl.get("n_porosity_risk"),
                     "n_severe": fl.get("n_severe"), "hot_feeders": fl.get("hot_spot_sprues_max_per_part"),
                     "hot_feeder_limit": fl.get("hot_feeder_limit"),
                     "abrupt_transitions": (fl.get("transitions") or {}).get("abrupt_count"),
                     "masses": [m for m in fl.get("isolated_masses") or [] if m.get("porosity_risk")]},
            "thickness": {k_: (ch.get("thickness") or {}).get(k_) for k_ in ("verdict",)},
            # castability's own rule: a sealed cavity of 0.01 mm3 or more (smaller ones are mesh noise, a print warn)
            "sealed_cavities": sum(1 for cv in (ch.get("print") or {}).get("sealed_cavities") or []
                                   if cv.get("volume_mm3", 0) >= 0.01),
            "seconds": rep.get("seconds")}


def _bridge_keep(f: L.Field, masses: list, r: float) -> np.ndarray:
    """Voxels where the cavity may stay: everything except balls of radius r around the starved masses' feed
    necks (the metal between a mass and the rest stays solid: a feeder bridge)."""
    keep = np.ones(f.inside.shape, bool)
    for m in masses:
        c = np.asarray(m["centre"], float)
        rr = r + 0.5 * float(m.get("mass_thickness_mm", 0))
        lo = np.maximum(((c - rr - f.origin) / f.pitch).astype(int), 0)
        hi = np.minimum(((c + rr - f.origin) / f.pitch).astype(int) + 2, keep.shape)
        if np.any(hi <= lo):
            continue
        ii = [np.arange(lo[a], hi[a]) for a in range(3)]
        g = np.stack(np.meshgrid(*ii, indexing="ij"), -1)
        d = np.linalg.norm(f.origin + g * f.pitch - c, axis=-1)
        sub = keep[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
        sub &= d > rr
    return keep


def _worse(vin: dict, v: dict, version: str) -> str | None:
    """Why a candidate may not be delivered (None = acceptable)."""
    if L.castability_regression(vin, v):
        return "castability regression"
    if v["checks"].get("flow") == "fail" and (version == "recommended" or vin["checks"].get("flow") != "fail"):
        return "flow FAIL (porosity masses beyond the feeder limit)"
    if (v["flow"]["n_porosity_risk"] or 0) > max(vin["flow"]["n_porosity_risk"] or 0, 0) and version == "recommended":
        return "more porosity-risk masses than the solid"
    if (v.get("sealed_cavities") or 0) > 0:
        return "sealed cavity"
    return None


def _try(f, karat, version, vin, wall, rail, vent, log, arc_deg=None, keep=None, rnd=0):
    """Build one candidate and check its feed paths. Returns (result or None, starved masses for bridging)."""
    mask, holes, params = sculpt_mask(f, wall, rail, vent=vent, keep=keep, arc_deg=arc_deg)
    r = build(f, mask, holes, karat, version, wall, rail, {**params, "bridge_rounds": rnd})
    if r.manifold is f.man:  # nothing to remove at this wall, or a geometric check failed
        log.append({"wall": wall, "vent": vent, "round": rnd, "rejected": r.checks.get("fallback") or "no cavity"})
        return None, []
    v = flow_report(r.manifold, f.cast_kind, karat)
    v["verdict_in"] = vin["verdict"]
    why = _worse(vin, v, version)
    log.append({"wall": wall, "rail": rail, "vent": vent, "round": rnd, "saved_pct": round(100 * r.saved_frac, 1),
                "verdict": v["verdict"], "flow": v["flow"]["verdict"], "porosity": v["flow"]["n_porosity_risk"],
                "feeders": v["flow"]["hot_feeders"], "rejected": why})
    r.checks["castability"] = v
    return (r, []) if why is None else (None, v["flow"]["masses"])


def _ladder(f, karat, version, vin, steps, log, arc_deg=None):
    """Every wall setting as cut first (thinnest first, the first that passes wins); only if none passes, feeder
    bridges around the starved masses of each setting in turn (a bridge costs saving, so plain walls go first)."""
    pending = []
    for fl, vent in steps:
        r, masses = _try(f, karat, version, vin, fl["wall"], fl["rail"], vent, log, arc_deg)
        if r is not None:
            return r
        if masses:
            pending.append((fl, vent, masses))
    for fl, vent, masses in pending:
        keep = None
        for rnd in range(1, RULES["max_bridge_rounds"] + 1):
            k2 = _bridge_keep(f, masses, RULES["bridge_r"] * rnd)
            keep = k2 if keep is None else keep & k2
            r, masses = _try(f, karat, version, vin, fl["wall"], fl["rail"], vent, log, arc_deg, keep, rnd)
            if r is not None:
                return r
            if not masses:
                break
    return None


def figure_versions(mesh, karat: str = "18k", category: str | None = None, field_: L.Field | None = None,
                    back=None, input_report: dict | None = None) -> dict[str, L.LightenResult]:
    """Recommended and lightest versions of a sculpted figure for one karat.

    Ladder per version (`_ladder`: thinnest wall first, the first candidate that passes wins):
    - lightest: walls 0.8, then 1.0 / rails 1.0 (karat-scaled) with vented reverse hollowing, then without vents
      (else the recommended version); it may not add a castability FAIL, a flow FAIL or a sealed cavity.
    - recommended: walls 1.2 / rails 1.4, then 1.5 / 1.6; it may not have a flow FAIL nor more porosity-risk
      masses than the solid figure.
    Only when no wall passes as cut do feeder bridges (`_bridge_keep`) go around the starved masses. Nothing safe
    → the metal as built (recommended); the lightest is never heavier than the recommended."""
    karat = L.karat_key(karat)
    f = field_ or figure_field(mesh, category, back)
    vin = input_report or flow_report(f.man, f.cast_kind, karat)
    vin["verdict_in"] = vin["verdict"]
    f.verdict_in = vin
    out = {}
    arc = 0.0 if category in ("bracelet", "bangle", "cuff") else None
    lad = {"recommended": [(floors(karat, "recommended"), True), (floors(karat, "recommended_thick"), True)],
           "lightest": [(floors(karat, "lightest"), True), (floors(karat, "lightest_thick"), True),
                        (floors(karat, "lightest_thick"), False)]}
    for version in ("recommended", "lightest"):
        log = []
        best = _ladder(f, karat, version, vin, lad[version], log, arc)
        rec = out.get("recommended")
        if version == "lightest" and rec is not None and rec.strategy != "none" and (
                best is None or best.volume_mm3 > rec.volume_mm3):
            # bridging or a thicker wall can leave the lightest candidate heavier than the recommended one
            best = L.LightenResult(rec.strategy, karat, "lightest", rec.manifold, rec.volume_in_mm3, rec.volume_mm3,
                                   rec.params, {**rec.checks, "note": "no lighter safe option than recommended"})
        if best is None:
            best = L._unchanged(f, karat, version, "no safe scoop: metal as built")
            best.checks["castability"] = vin
        best.checks["ladder"] = log
        best.checks["frame"] = {"kind": f.frame.kind, "bore_radius": round(f.frame.radius, 2),
                                "axis": np.round(f.frame.axis, 3).tolist()}
        out[version] = best
    return out
