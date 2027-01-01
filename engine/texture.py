"""Procedural surface textures and crisp engraved grooves on the rebuilt surface (#141 `texture.surface`,
#143 `engraving.groove`; ledger #52/#54: the Van Cleef & Arpels bar).

Image-to-3D returns a texture as noise: Tripo melts a hammered field, a Buccellati rigato rail or an acanthus
scroll into a soft, lumpy skin about 1 mm deep, and the house finish (#197, `engine/finish.py`) polishes that
skin away. A designer never sculpts this layer: a hammered or florentine finish, a bark skin, diamond-cut facets
and graver lines are applied to the clean form as a displacement or a cut, at fixed, castable gauges. This
module does the same, on the surface that is delivered (the AI's sculpt or #194's rebuilt CAD):

1. **Region.** Where the layer goes: in a ring's canonical frame (pipeline.canonicalise: finger axis Y, bore
   centre at the origin, head +Z) the outer band, its two edge rails, the band flanks, or everything but the bore;
   any face mask. The finger bore is never touched (ring size stays exact), and a `protect` mask (stone seats,
   #194's rebuilt parts) is left exact. The region's weight fades over FADE_MM so the texture stops in a clean,
   crisp border, not a torn edge.
2. **Clean base.** The region's old AI skin is smoothed away first (masked Taubin, each vertex moves at most
   CLEAN_CAP), so the new texture is regenerated, never laid over Tripo's noise.
3. **Chart.** Each vertex gets 2-D coordinates in mm on the surface: around a ring or bangle (s = θ·R, t = along
   the axis), or on any other piece the face plane (s = x, t = y; front +Z, the findings.py frame). Every pattern's pitch is rounded so the band closes seamlessly.
4. **Field.** An exact height field h(s, t) ≤ 0 (mm into the metal): hammered (overlapping spherical dimples on a
   jittered hex lattice, crisp ridges where they meet), florentine (two crossed sets of V graver lines), rigato
   (one set, Buccellati), bark (ridged anisotropic noise: vertical cracks), diamond-cut (pyramidal facets, flat
   planes, crisp ridges), scale (overlapping fish scales, each rim a step), fur (staggered short chasing strokes),
   brushed (fine parallel grooves round the band), and grooves along any polyline (V for a graver cut, flat-bottomed
   for an enamel channel), with a scroll / acanthus generator for bands. Milgrain is a row of beads (union, not a
   cut) along a band's edges or a face's rim. Every modelled cut is at least SURVIVE_MIN deep, so a
   polish leaves it. Satin and sandblast are 1.5–5 µm: below what a printer resolves and removed by any finish; they
   are a FINISH (spec-sheet note + a per-face finish map for the renders), never geometry, exactly as designers
   deliver them (techniques.yaml texture.satin_brushed build: post_cast). A design that asks for "brushed" (metal
   finish or reading) asks for visible lines: those are cut as real grooves.
5. **Castable.** Gauges from techniques.yaml and the building-block ledger: grooves 0.25–0.5 wide (the designers'
   0.25 stroke floor), 0.15–0.5 deep, depth ≤ aspect 1.0 × width, ≥ 0.35 metal between strokes, texture
   0.10–0.30 deep; each vertex's cut is capped so ≥ MIN_WALL of metal stays behind it (finish.wall_thickness), and
   every displacement is along the clean surface's normal: no undercut, no topology change, so a watertight input
   stays watertight.
6. **Refine.** Where the surface is coarser than the pattern needs (a CAD band from #194), its edges are split
   conformingly (`refine`: red-green, no T-junctions) to ≤ pitch / 8 inside the region only.
7. **Verify.** `measure` reads the result back from the mesh: per-vertex depth against the target, the stroke
   widths and the webs between strokes on a raster of the cut (surface_detail.stroke_stats), and the share of the
   region the texture covers.

    out, rep = texture.apply_layers(mesh, [{"kind": "hammered", "region": "outer"}], ring=True)
    out, rep = texture.step_texture(mesh, spec, target_id)        # the job hook: plan from the DesignSpec

All lengths are mm.
"""
from __future__ import annotations

import math
import re
import time

import numpy as np
import trimesh
from scipy import sparse
from scipy.spatial import cKDTree

import finish as Fi
import surface_detail as SD

# --- Rules -----------------------------------------------------------------------------------------------------

_TECH = SD.TECHNIQUES
STROKE_MIN = SD.RULES["stroke_min"]          # 0.25: the designers' narrowest cast stroke (filigree wire floor)
WEB_MIN = SD.RULES["web_min"]                # 0.35: metal between two cuts (engraving.relief_cast)
ASPECT_MAX = SD.RULES["aspect_max"]          # 1.0: a cut no deeper than it is wide
DEPTH_MIN = SD.RULES["depth_min"]            # 0.15: the shallowest engraving that stays legible after polishing
DEPTH_MAX = 0.50                             # engraving.relief_cast cad_default / Rg112 measured
TEXTURE_MIN = SD.RULES["texture_model_min_depth"]  # 0.10: a shallower texture is a finish, not geometry
# a polish takes up to polishing_loss off the surface (techniques.yaml, the casting limits): a cut texture keeps a
# visible remainder under that, so this is the shallowest one that is modelled
SURVIVE_MIN = max(SD._CAST["web_reference_limits"]["polishing_loss"]) + 0.05
MIN_WALL = 0.8        # metal left behind any cut (web_reference_limits wall 0.8); a ring shank keeps 1.0
RAISE_SHARE = 0.30    # a layer whose cut the wall would cap on more than this share of its area is raised instead
WIRE_MIN = 0.6        # a non-ring piece's wire / wall behind a cut: the designers' outline gauge (lattice 0.62)
SHANK_MIN = float(SD._CAST["engine_floors"]["shank_thickness"])
CLEAN_CAP = 0.10      # how far the base clean may move a vertex: after #197's polish only fine noise is left (0.3 bulged N8)
FADE_MM = 0.06        # the texture's border: crisp, one or two mesh edges wide
EDGE_LAND_MM = 0.15   # uncut beside a sharp edge, so its corner stays as drawn (over the 0.12 a resin prints; not confirmed for wax)
EDGE_RAMP_MM = 0.3    # then the cut comes to its full depth over this much (edge_ramp)
BORE_CLEAR = 0.25     # never touch the bore, or anything within this of it
FRONT_MIN = 0.5       # a flat piece's textures must cover this share of its visible front (SURFACE-16)

# hammered: techniques.yaml texture.hammered cad_default dimple_d 1.5–4, depth 0.05–0.15. A modelled dimple is at
# least TEXTURE_MIN deep (shallower is a hand-hammering note).
_HAM = _TECH["texture.hammered"]["cad_default"]
_SCALE = _TECH["texture.scale"]["designer_measured"]
_FLOR = _TECH["texture.florentine"]["dims"]
_MILG = SD.RULES["milgrain"]

# Every modelled texture with its defaults (mm) and where they come from.
TEXTURES = {
    "hammered": {"pitch": 2.5, "depth": max(SURVIVE_MIN, float(max(_HAM["depth"]))),
                 "source": "techniques.yaml texture.hammered: dimple 1.5–4, depth 0.05–0.15"},
    # Buccellati florentine / rigato: graver lines cast in at the stroke floor (0.25), webs ≥ 0.35 → pitch 0.6;
    # the house re-cuts them by hand after casting (post_cast), so the cast lines are the guide, at full gauge.
    "florentine": {"pitch": 0.60, "width": STROKE_MIN, "depth": 0.20, "angle_deg": 45.0,
                   "cross_deg": float(max(_FLOR["cross_angle_deg"])),
                   "source": "techniques.yaml texture.florentine (crossed 45–90°); stroke 0.25 / web 0.35 floors"},
    "rigato": {"pitch": 0.60, "width": STROKE_MIN, "depth": 0.20, "angle_deg": 60.0,
               "source": "Buccellati rigato: one set of parallel graver lines; stroke 0.25 / web 0.35 floors"},
    "bark": {"pitch": 1.6, "width": 0.30, "depth": 0.25, "stretch": 4.0,
             "source": "texture class depth 0.10–0.30 (building_blocks texture.surface); crack ≥ 0.25 wide"},
    "diamond_cut": {"pitch": 1.0, "depth": 0.20, "angle_deg": 45.0,
                    "source": "knurled bright-cut facets; facet ≥ 4 × depth so each plane reads (texture 0.10–0.30)"},
    "scale": {"pitch": float(np.mean(_SCALE["pitch"])), "depth": 0.30,
              "source": "techniques.yaml texture.scale (designer: pitch 2–3, proud 0.37, skin 0.3)"},
    # brushed as a design asks for it: directional lines a polish cannot remove, so cast at the stroke / web floors
    "brushed": {"pitch": STROKE_MIN + WEB_MIN, "width": STROKE_MIN, "depth": 0.20, "angle_deg": 0.0,
                "source": "directional lines of texture.satin_brushed, cut at the castable stroke 0.25 / web 0.35, "
                          "depth in the texture class 0.10–0.30 (the µm scratches of the finish do not survive)"},
    "milgrain": {"bead_d": float(_MILG["bead_d"]),
                 "source": "techniques.yaml milgrain: bead 0.5, pitch 1.0 × bead, overlap 0.05, ridge 0.5 × bead"},
    "fur": {"pitch": 0.60, "width": 0.30, "depth": 0.20, "length": 1.6, "angle_deg": 90.0,
            "source": "chased fur 0.15–0.3 deep (bench CB04 reading); stroke 0.25 / web 0.35 floors"},
}
# 1.5–5 µm finishes: never geometry (a printer resolves ~25 µm; a polish removes them). A finish map + note.
FINISHES = {
    "satin": "satin (fine brushed, 3–5 µm): finish after casting; polished edges",
    "sandblast": "sandblast / glass-bead matte: finish after casting; mask the polished areas",
    "high_polish": "high polish",
    # chasing on a sculpted figure, or a field the reading cannot bound away from the stones: the master chases it by
    # hand after casting (techniques.yaml engraving.hand: post_cast). Run 6 cut / raised them on the AI's sculpt and
    # they read as grain (CB04's lions, CB22's necks, N8's body and jade terminals), so they are notes, not geometry.
    "hand_fur": "fur: chased by hand on the cast figure (0.15–0.3 mm strokes)",
    "hand_scale": "scales: chased by hand on the cast body (pitch 2–3 mm)",
    "hand_hammered": "hammered: by hand on the cast body, the stones and their plates masked",
    "hand_bark": "bark: chased by hand on the cast surface",
    "hand_brushed": "brushed: brushed by hand on the cast figure",
    "hand_milgrain": "milgrain: rolled by hand with the wheel after casting",
}
HAND = {"fur", "scale", "hammered", "bark", "brushed", "milgrain"}   # textures a master chases by hand on a sculpt (see FINISHES hand_*)
GROOVE = {"width": 0.30, "depth": 0.25, "profile": "v",
          "source": "building_blocks engraving.groove: depth 0.15–0.50, width 0.25–0.5, aspect ≤ 1, web ≥ 0.35"}
CHANNEL = {"width": 0.40, "depth": 0.40, "profile": "flat",
           "source": "surface_detail LAYER_DEFAULTS groove (enamel.champleve): 0.4 wide × 0.4 deep"}


# --- Geometry helpers -------------------------------------------------------------------------------------------

def refine(mesh: trimesh.Trimesh, face_mask: np.ndarray, max_edge: float, max_faces: int = 6_000_000):
    """Split the mesh until the edges of the faces in `face_mask` are ≤ `max_edge` (manifold3d refine_to_length:
    every edge cut into equal pieces and each triangle filled to match, so a watertight solid stays one). A mesh whose
    region is already that fine (a Tripo mesh, ~0.04 mm edges) is returned as it is; the length grows when the face
    budget would be exceeded. Returns (mesh, face mask on it, the length used or None)."""
    import manifold3d as m3d
    fm = np.asarray(face_mask, bool)
    if not fm.any():
        return mesh, fm, None
    E = np.sort(np.asarray(mesh.faces)[fm][:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
    L = np.linalg.norm(mesh.vertices[E[:, 0]] - mesh.vertices[E[:, 1]], axis=1)
    if np.percentile(L, 99) <= max_edge * 1.05:
        return mesh, fm, None
    if len(mesh.faces) > LOCAL_REFINE_FACES:   # an AI mesh: well-shaped triangles, refine only the region
        out, fm2 = bisect_local(mesh, fm, max_edge, max_faces)
        return out, fm2, float(max_edge)
    # face estimate: the whole surface (refine_to_length is global) in triangles of about length² / 2
    length = max_edge
    while len(mesh.faces) + 2.0 * float(mesh.area) / length ** 2 > max_faces:
        length *= 1.25
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32))).refine_to_length(float(length))
    o = man.to_mesh()
    out = trimesh.Trimesh(np.asarray(o.vert_properties[:, :3], float), np.asarray(o.tri_verts), process=False)
    _, idx = cKDTree(mesh.triangles_center).query(out.triangles_center, workers=-1)
    return out, fm[idx], float(length)


LOCAL_REFINE_FACES = 100_000   # above this a mesh is the AI's (even, well-shaped triangles): refined locally


def _edges(F: np.ndarray, n: int):
    """The unique edges (E, 2), low vertex first and sorted, and each face's three edge numbers (F, 3). One int64 key
    per edge: np.unique over rows cost about 1 GB more on a 4 M face dome."""
    a = F.ravel()
    b = F[:, [1, 2, 0]].ravel()
    key = np.minimum(a, b) * n + np.maximum(a, b)
    del a, b
    uniq, inv = np.unique(key, return_inverse=True)
    return np.stack(np.divmod(uniq, n), 1), inv.reshape(-1, 3)


def bisect_local(mesh: trimesh.Trimesh, face_mask: np.ndarray, max_edge: float, max_faces: int = 6_000_000,
                 rounds: int = 12):
    """Longest-edge bisection of the faces in `face_mask` until their edges are ≤ `max_edge`, conforming (a face
    with any split edge also splits its longest one, then becomes 2, 3 or 4 faces), so no T-junction appears and a
    watertight mesh stays watertight; only the region and a one-face seam round it change. Returns (mesh, mask)."""
    V = np.asarray(mesh.vertices, float).copy()
    F = np.asarray(mesh.faces, np.int64).copy()
    fm = np.asarray(face_mask, bool).copy()
    for _ in range(rounds):
        uniq, inv = _edges(F, len(V))
        length = np.linalg.norm(V[uniq[:, 0]] - V[uniq[:, 1]], axis=1)
        lf = inv[np.arange(len(F)), np.argmax(length[inv], 1)]
        mark = np.zeros(len(uniq), bool)
        mark[lf[fm]] = length[lf[fm]] > max_edge
        if not mark.any():
            break
        while True:  # closure: a face with any split edge splits its longest edge too
            need = mark[inv].any(1) & ~mark[lf]
            if not need.any():
                break
            mark[lf[need]] = True
        fmark = mark[inv]
        k = fmark.sum(1)
        if len(F) + int((k == 1).sum() + 2 * (k == 2).sum() + 3 * (k == 3).sum()) > max_faces:
            break
        mid = np.full(len(uniq), -1, np.int64)
        mid[mark] = len(V) + np.arange(int(mark.sum()))
        V = np.vstack([V, 0.5 * (V[uniq[mark, 0]] + V[uniq[mark, 1]])])
        M = mid[inv]
        # rotate each face so edge 0 is its longest (always split when the face splits at all)
        r = np.argmax(length[inv], 1)
        idx = (np.arange(3)[None, :] + r[:, None]) % 3
        Fr, Mr, fk = np.take_along_axis(F, idx, 1), np.take_along_axis(M, idx, 1), np.take_along_axis(fmark, idx, 1)
        v0, v1, v2 = Fr.T
        m0, m1, m2 = Mr.T
        out, om = [F[k == 0]], [fm[k == 0]]
        s = k == 1                                    # only the longest: bisect from the opposite vertex
        out += [np.stack([v0[s], m0[s], v2[s]], 1), np.stack([m0[s], v1[s], v2[s]], 1)]
        om += [fm[s]] * 2
        s = (k == 2) & fk[:, 1]                        # longest + edge 1
        out += [np.stack([v0[s], m0[s], v2[s]], 1), np.stack([m0[s], v1[s], m1[s]], 1), np.stack([m0[s], m1[s], v2[s]], 1)]
        om += [fm[s]] * 3
        s = (k == 2) & fk[:, 2]                        # longest + edge 2
        out += [np.stack([m0[s], v1[s], v2[s]], 1), np.stack([v0[s], m0[s], m2[s]], 1), np.stack([m0[s], v2[s], m2[s]], 1)]
        om += [fm[s]] * 3
        s = k == 3
        out += [np.stack([v0[s], m0[s], m2[s]], 1), np.stack([m0[s], v1[s], m1[s]], 1),
                np.stack([m2[s], m1[s], v2[s]], 1), np.stack([m0[s], m1[s], m2[s]], 1)]
        om += [fm[s]] * 4
        F = np.concatenate(out)
        fm = np.concatenate(om)
    return trimesh.Trimesh(V, F, process=False), fm


def _adjacency(F: np.ndarray, n: int) -> sparse.csr_matrix:
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = sparse.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    A.data[:] = 1.0
    return A


def clean_base(mesh: trimesh.Trimesh, weight: np.ndarray, iters: int = 30, cap: float = CLEAN_CAP,
               lam: float = 0.5, mu: float = -0.53):
    """Smooth the AI's old texture away where weight > 0 (Taubin λ|μ, no shrinkage), each vertex moving at most
    `cap`. Returns (mesh, max move)."""
    V0 = np.asarray(mesh.vertices, float)
    w = np.clip(np.asarray(weight, float), 0, 1)
    if not (w > 0).any():
        return mesh, 0.0
    A = _adjacency(np.asarray(mesh.faces), len(V0))
    deg = np.asarray(A.sum(1)).ravel()
    D = sparse.diags(1.0 / np.maximum(deg, 1))
    W = D @ A
    V = V0.copy()
    for _ in range(iters):
        for f in (lam, mu):
            V = V + (f * w)[:, None] * (W @ V - V)
    d = V - V0
    n = np.linalg.norm(d, axis=1)
    V = V0 + d * np.minimum(1.0, cap / np.maximum(n, 1e-12))[:, None]
    return trimesh.Trimesh(V, mesh.faces, process=False), float(np.minimum(n, cap).max(initial=0))


CLEAN_EDGE = 0.10     # a region meshed coarser than this is CAD (#194's rebuild): already clean, never smoothed
CLEAN_KEEP = 0.40     # the clean stays this far inside the region: its border (a rim, a crease) is kept exact
CLEAN_MAX_VOLUME = 0.002  # a clean that moves the volume more than this changed the form, not the noise: refused


def clean_region(mesh: trimesh.Trimesh, weight: np.ndarray):
    """The AI's old texture smoothed away inside a region (clean_base), only on an AI-fine mesh, and never within
    CLEAN_KEEP of the region's border. Iterations scale with the mesh so the smoothing reaches ~1 mm (Tripo's
    texture blobs). Returns (mesh, report)."""
    w = np.asarray(weight, float) > 0.5
    F = np.asarray(mesh.faces)
    if not w.any():
        return mesh, {"applied": False}
    E = np.sort(F[(w[F]).all(1)][:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
    edge = float(np.median(np.linalg.norm(mesh.vertices[E[:, 0]] - mesh.vertices[E[:, 1]], axis=1))) if len(E) else 1.0
    if edge > CLEAN_EDGE:
        return mesh, {"applied": False, "why": f"CAD surface (median edge {edge:.3f} mm): already clean"}
    A = _adjacency(F, len(w))
    keep = w.copy()
    for _ in range(int(math.ceil(CLEAN_KEEP / max(edge, 1e-3)))):
        keep &= ~(A @ (~keep).astype(float) > 0)
    iters = int(np.clip((1.0 / edge) ** 2 / 4, 20, 300))
    out, moved = clean_base(mesh, keep.astype(float), iters=iters)
    vol0 = abs(mesh.volume) if mesh.is_watertight else None
    if vol0 and abs(abs(out.volume) / vol0 - 1) > CLEAN_MAX_VOLUME:   # thin wires inflate under Taubin: not clean
        return mesh, {"applied": False, "why": f"the clean moved the volume {abs(out.volume) / vol0 - 1:+.4f}"}
    return out, {"applied": True, "iterations": iters, "vertices": int(keep.sum()), "max_move_mm": round(moved, 3),
                 "volume_change": round(abs(out.volume) / vol0 - 1, 5) if vol0 else None}


BORE_ZONE = 0.50      # the bore and its edge chamfers: anything this close to the bore not clearly facing out


def bore_zone(mesh: trimesh.Trimesh, chart: BandChart, bore_r: float | None = None) -> np.ndarray:
    """Vertices on the bore or its edge chamfers (within BORE_ZONE of the bore radius and not facing clearly
    outwards): the inscribed-circle ring size reads them, so no texture moves them (run 6: CB07's raised rails
    spread onto the chamfers and the ID read −0.007 mm)."""
    V = np.asarray(mesh.vertices, float)
    r, rhat, _ = chart.radial(V)
    nr = np.einsum("ij,ij->i", np.asarray(mesh.vertex_normals, float), rhat)
    if bore_r is None:
        inward = nr < -0.7
        bore_r = float(np.percentile(r[inward], 50)) if inward.sum() > 20 else float(r.min())
    return (r < bore_r + BORE_ZONE) & (nr < 0.35)


def smooth_weight(mesh: trimesh.Trimesh, w: np.ndarray, iters: int = 2) -> np.ndarray:
    """A few neighbour-averaging passes on a per-vertex weight (a soft, one-or-two-edge border)."""
    A = _adjacency(np.asarray(mesh.faces), len(w))
    deg = np.asarray(A.sum(1)).ravel()
    w = np.asarray(w, float)
    for _ in range(iters):
        w = 0.5 * w + 0.5 * (A @ w) / np.maximum(deg, 1)
    return w


# --- Charts: 2-D surface coordinates (mm) -----------------------------------------------------------------------

class BandChart:
    """Around an axis (a ring's finger axis, a bangle's axis): s = θ · R (mm along the circumference at the
    reference radius R), t = the coordinate along the axis. `period` = 2πR: patterns tile it seamlessly."""

    def __init__(self, axis=(0.0, 1.0, 0.0), centre=(0.0, 0.0, 0.0), radius: float = 10.0, up=(0.0, 0.0, 1.0)):
        a = np.asarray(axis, float)
        self.axis = a / np.linalg.norm(a)
        u = np.asarray(up, float) - np.dot(up, self.axis) * self.axis
        if np.linalg.norm(u) < 1e-6:
            u = np.cross(self.axis, [1.0, 0.0, 0.0])
        self.e1 = u / np.linalg.norm(u)                 # θ = 0 at the head (+Z)
        self.e2 = np.cross(self.axis, self.e1)
        self.centre = np.asarray(centre, float)
        self.radius = float(radius)
        self.period = 2 * math.pi * self.radius

    def radial(self, P):
        d = np.asarray(P, float) - self.centre
        x, y = d @ self.e1, d @ self.e2
        r = np.hypot(x, y)
        rhat = (x[:, None] * self.e1 + y[:, None] * self.e2) / np.maximum(r, 1e-9)[:, None]
        return r, rhat, d @ self.axis

    def __call__(self, P):
        d = np.asarray(P, float) - self.centre
        th = np.arctan2(d @ self.e2, d @ self.e1)
        return np.stack([th * self.radius, d @ self.axis], 1)


class FrontChart:
    """The face of a flat piece (pendant, earring, necklace element) seen from +Z (findings.py frame): s = x,
    t = y in mm. No period."""
    period = None
    front = True

    def __call__(self, P):
        return np.asarray(P, float)[:, :2]


def seamless(pitch: float, period: float | None, along: float = 1.0) -> float:
    """The pitch nearest `pitch` that tiles `period × along` a whole number of times (along: |cos| of the pattern
    direction to the s axis; 0 = the pattern never wraps)."""
    if not period or along < 1e-6:
        return float(pitch)
    n = max(1, round(period * along / pitch))
    return float(period * along / n)


# --- Height fields: h(s, t) ≤ 0, mm into the metal -------------------------------------------------------------

def _hash(i, j, seed=0):
    """Deterministic uniform [0, 1) per integer lattice point."""
    x = (np.asarray(i, np.int64) * 73856093) ^ (np.asarray(j, np.int64) * 19349663) ^ (int(seed) * 83492791 + 1)
    x = (x ^ (x >> 13)) * 1274126177
    x = x ^ (x >> 16)
    return (x & 0xFFFFFF).astype(float) / float(0x1000000)


def value_noise(x, y, period: int | None = None, seed: int = 0):
    """Smooth value noise on the integer lattice, periodic in x with `period` cells when given."""
    i0, j0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - i0, y - j0
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)

    def h(i, j):
        return _hash(np.mod(i, period) if period else i, j, seed)
    a, b = h(i0, j0), h(i0 + 1, j0)
    c, d = h(i0, j0 + 1), h(i0 + 1, j0 + 1)
    return (a + (b - a) * sx) * (1 - sy) + (c + (d - c) * sx) * sy


def fbm(x, y, period: int | None = None, octaves: int = 3, seed: int = 0):
    out, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        f = 2 ** o
        out = out + amp * value_noise(x * f, y * f, period * f if period else None, seed + 101 * o)
        tot += amp
        amp *= 0.5
    return out / tot


def _rot(st, angle_deg):
    a = math.radians(angle_deg)
    c, s = math.cos(a), math.sin(a)
    return st[:, 0] * c + st[:, 1] * s, -st[:, 0] * s + st[:, 1] * c


def v_lines(st, pitch, width, depth, angle_deg, period=None):
    """Parallel V grooves (graver lines) at `angle_deg` to the s axis, `pitch` apart."""
    p = seamless(pitch, period, abs(math.sin(math.radians(angle_deg))))
    _, b = _rot(st, angle_deg)
    d = np.abs(np.mod(b, p) - p / 2)
    return -depth * np.clip(1 - d / (width / 2), 0, None), p


def field_hammered(st, pitch, depth, period=None, seed=0):
    """Overlapping spherical dimples on a jittered hex lattice (`pitch` apart), crisp ridges where they meet."""
    p = seamless(pitch, period)
    rows = p * math.sqrt(3) / 2
    lo, hi = st.min(0) - 2 * p, st.max(0) + 2 * p
    js = np.arange(math.floor(lo[1] / rows), math.ceil(hi[1] / rows) + 1)
    if period:
        n = int(round(period / p))
        i_all = np.arange(n)
    else:
        i_all = np.arange(math.floor(lo[0] / p), math.ceil(hi[0] / p) + 1)
    I, Jg = np.meshgrid(i_all, js, indexing="ij")
    I, Jg = I.ravel(), Jg.ravel()
    jit = 0.22 * p
    cs = (I + 0.5 * (Jg % 2)) * p + jit * (2 * _hash(I, Jg, seed) - 1)
    ct = Jg * rows + jit * (2 * _hash(I, Jg, seed + 7) - 1)
    C = np.stack([cs, ct], 1)
    if period:  # wrap copies so the band closes
        C = np.vstack([C, C + [period, 0], C - [period, 0]])
        q = st.copy()
        q[:, 0] = np.mod(q[:, 0] + period / 2, period) - period / 2
    else:
        q = st
    dist, _ = cKDTree(C).query(q, workers=-1)
    r = 0.62 * p                            # dimples overlap: chord 1.24 × pitch, so neighbours meet in a ridge
    R = (r * r + depth * depth) / (2 * depth)
    z = depth - (R - np.sqrt(np.maximum(R * R - dist * dist, 0)))
    return -np.clip(z, 0, depth), p


def field_florentine(st, pitch, width, depth, angle_deg=45.0, cross_deg=90.0, period=None):
    h1, p1 = v_lines(st, pitch, width, depth, angle_deg, period)
    h2, _ = v_lines(st, pitch, width, depth, angle_deg + cross_deg, period)
    return np.minimum(h1, h2), p1


def field_bark(st, pitch, width, depth, stretch=4.0, period=None, seed=0):
    """Bark: cracks running along t (the axis of a band), `pitch` apart on average, wandering (a warp of fbm noise
    `stretch` × longer along the crack), V profile `width` wide; the plates between them are gently domed (0.3 ×
    depth), so the skin reads as bark, never as noise."""
    n = max(1, round(period / pitch)) if period else None
    p = period / n if period else float(pitch)
    x, y = st[:, 0] / p, st[:, 1] / (p * stretch)
    warp = (fbm(x, y, n, 3, seed) - 0.5) * 0.9 * p          # how far a crack wanders off its line, mm
    b = st[:, 0] + warp
    d = np.abs(np.mod(b, p) - p / 2)                          # distance to the crack line (mm, to the warp's slope)
    crack = -depth * np.clip(1 - d / (width / 2), 0, None)
    plate = -0.3 * depth * (1 - np.clip((p / 2 - d) / (p / 2), 0, 1)) ** 2
    return np.minimum(crack, plate), p


def field_diamond_cut(st, pitch, depth, angle_deg=45.0, period=None):
    """Knurled bright-cut: square pyramids (flat facets, crisp ridges and valleys) on a grid at `angle_deg`."""
    p = seamless(pitch, period, abs(math.cos(math.radians(angle_deg))))
    a, b = _rot(st, angle_deg)
    u = np.mod(a / p, 1.0) - 0.5
    v = np.mod(b / p, 1.0) - 0.5
    return -depth * 2 * np.maximum(np.abs(u), np.abs(v)), p


def field_scale(st, pitch, depth, period=None):
    """Fish / serpent scales: rows `pitch / 2` apart along t, each scale a disc of radius 0.6 × pitch that overlaps
    the row below; inside the visible part of a scale h = −depth (ρ/R)², so every rim is a crisp step."""
    p = seamless(pitch, period)
    rp, R = 0.5 * p, 0.6 * p
    s, t = st[:, 0], st[:, 1]
    best = np.full(len(st), np.nan)
    j0 = np.floor(t / rp).astype(np.int64)
    for dj in (2, 1, 0, -1):                           # the higher row lies on top: first hit wins
        j = j0 + dj
        off = 0.5 * p * (j % 2)
        k = np.round((s - off) / p)
        cs = k * p + off
        rho = np.hypot(s - cs, t - j * rp)
        hit = np.isnan(best) & (rho <= R) & (t <= j * rp)
        best[hit] = (rho[hit] / R) ** 2
    best[np.isnan(best)] = 1.0
    return -depth * best, p


def field_fur(st, pitch, width, depth, length=1.6, angle_deg=90.0, period=None, seed=0):
    """Chased fur: staggered short V strokes `length` long along `angle_deg`, `pitch` apart, tapered ends."""
    p = seamless(pitch, period, abs(math.sin(math.radians(angle_deg))))
    a, b = _rot(st, angle_deg)
    line = np.round(b / p).astype(np.int64)
    d = np.abs(b - line * p)
    gap = 0.45 * length
    cell = length + gap
    x = a + cell * _hash(line, 0, seed)
    f = np.mod(x, cell)
    env = np.clip(np.sin(np.pi * np.clip(f / length, 0, 1)) * 1.6, 0, 1) * (f < length)
    return -depth * np.clip(1 - d / (width / 2), 0, None) * env, p


def field_grooves(st, polylines, width, depth, profile="v", period=None, step=None):
    """Grooves along uv polylines: 'v' (graver cut: h = −depth (1 − d / (w/2))) or 'flat' (enamel channel: a flat
    floor with walls drafted at aspect 1)."""
    step = step or width / 6
    pts = []
    for q in polylines:
        q = np.asarray(q, float)
        for a, b in zip(q[:-1], q[1:]):
            n = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
            pts.append(a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None])
        pts.append(q[-1:])
    if not pts:
        return np.zeros(len(st))
    P = np.vstack(pts)
    if period:
        P = np.vstack([P, P + [period, 0], P - [period, 0]])
        q = st.copy()
        q[:, 0] = np.mod(q[:, 0] + period / 2, period) - period / 2
    else:
        q = st
    d, _ = cKDTree(P).query(q, workers=-1, distance_upper_bound=width)
    d = np.where(np.isfinite(d), d, width)
    if profile == "flat":
        wall = min(depth / ASPECT_MAX, width / 2) * 0.5
        return -depth * np.clip((width / 2 - d) / max(wall, 1e-6), 0, 1)
    return -depth * np.clip(1 - d / (width / 2), 0, None)


# --- Scroll / acanthus generator ------------------------------------------------------------------------------

def _spiral(c, r0, sep, up, step, turns=1.15):
    """A C-scroll: a log spiral from radius r0 inwards, one turn every `sep` of radius lost; starting straight
    below (up = 1) or above (up = −1) its centre and turning towards +s."""
    b = -math.log(max(1e-3, 1 - sep / r0)) / (2 * math.pi)
    phi = np.arange(0, turns * 2 * math.pi, step / r0)
    r = r0 * np.exp(-b * phi)
    keep = r >= 0.5 * sep          # the eye keeps a web: the innermost turn stays ≥ half a turn spacing from the centre
    phi, r = phi[keep], r[keep]
    a0 = -math.pi / 2 * up
    ang = a0 + up * phi
    return np.stack([c[0] + r * np.cos(ang), c[1] + r * np.sin(ang)], 1)


def scroll_band(length: float, t0: float, t1: float, repeat: float = 7.0, width: float = GROOVE["width"],
                web: float = WEB_MIN, step: float = 0.05, leaves: bool = True):
    """An engraved running scroll for a band between t0 and t1 (mm), `length` mm round (a whole number of repeats,
    seamless): a wave stem, and in every hollow of the wave a C-scroll that leaves the stem tangentially and curls
    towards the band edge, with an acanthus flick off the stem between them. The curls shrink until every metal web
    between two strokes is ≥ `web` (stroke_webs). Returns (polylines, repeat used, {web_min_mm, curl_r_mm, ...})."""
    n = max(1, round(length / repeat))
    P = length / n
    mid, A = 0.5 * (t0 + t1), 0.5 * (t1 - t0) - width / 2
    amp = 0.25 * A
    sep = width + web + 0.02
    r0 = min(0.5 * (A - amp), 0.22 * P)
    curls = r0 >= 1.3 * sep           # a castable curl needs about a turn at `sep`: else a vine (stem + flicks)
    if not curls:
        amp = 0.45 * A
    s = np.arange(0, length, step)
    stem = np.stack([s, mid + amp * np.sin(2 * np.pi * s / P)], 1)
    while True:
        lines, joints = [stem], []
        for k in range(2 * n):
            up = 1 if k % 2 == 0 else -1                 # a crest carries a curl above it, a trough one below
            sk = (k // 2 + (0.25 if up == 1 else 0.75)) * P
            tk = mid + up * amp                          # the stem's crest / trough
            if curls:
                lines.append(_spiral((sk, tk + up * r0), r0, sep, up, step))
                joints.append((sk, tk))
            if leaves:                                   # acanthus flicks into the hollow under the crest, both sides
                for side in (-1, 1):
                    sl = sk + side * 0.10 * P
                    tl = mid + amp * math.sin(2 * math.pi * sl / P)
                    u = np.linspace(0, 1, max(4, int(0.2 * P / step)))
                    lines.append(np.stack([sl - side * 0.05 * P * np.sin(0.5 * np.pi * u),
                                           tl - up * 0.8 * amp * u], 1))
                    joints.append((sl, tl))
        ok = [q[(q[:, 1] >= t0 + width / 2) & (q[:, 1] <= t1 - width / 2)] for q in lines]
        lines = [q for q in ok if len(q) >= 2]
        w = stroke_webs(lines, width, period=length, joints=joints)
        if w >= web - 1e-6:
            break
        if leaves:
            leaves = False                               # a crowded band: drop the flicks before shrinking the curls
        elif curls and r0 > 1.3 * sep:
            r0 *= 0.92
        elif curls:
            curls, amp = False, 0.45 * A                 # curls do not fit: a vine (stem + flicks)
            stem = np.stack([s, mid + amp * np.sin(2 * np.pi * s / P)], 1)
        else:
            break                                        # reported: the caller refuses a scroll whose webs fail
    return lines, P, {"web_min_mm": round(w, 3) if np.isfinite(w) else None, "curl_r_mm": round(r0, 3) if curls else None,
                      "leaves": leaves, "joints": joints}


def stroke_webs(polylines, width: float, period=None, step: float = 0.05, joints=()) -> float:
    """The narrowest metal web (mm) between two engraved strokes `width` wide: the closest approach of two strokes
    (or of one stroke to itself more than 3 widths further along it), minus the width. Near a `joint` (where a curl
    or a leaf leaves the stem on purpose, within 3 widths) strokes meet by design and are not a web."""
    pts, ids, arc, loop = [], [], [], []
    for i, q in enumerate(polylines):
        q = np.asarray(q, float)
        seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
        L = np.r_[0, np.cumsum(seg)]
        k = max(2, int(L[-1] / step) + 1)
        a = np.linspace(0, L[-1], k)
        pts.append(np.stack([np.interp(a, L, q[:, 0]), np.interp(a, L, q[:, 1])], 1))
        ids.append(np.full(k, i))
        arc.append(a)
        gap = q[-1] - q[0]
        if period:
            gap[0] = (gap[0] + period / 2) % period - period / 2
        loop.append(L[-1] if np.linalg.norm(gap) < 2 * step else np.inf)   # a closed stroke (the stem round a band)
    P, I, A = np.vstack(pts), np.concatenate(ids), np.concatenate(arc)
    LOOP = np.asarray(loop)[I]
    J = np.asarray(joints, float).reshape(-1, 2)
    t_lo = min(P[:, 1].min(), J[:, 1].min() if len(J) else np.inf)
    if period:
        P = P.copy()
        P[:, 0] = np.mod(P[:, 0], period)
        tree = cKDTree(np.c_[P[:, 0], P[:, 1] - t_lo], boxsize=[period, 1e9])
    else:
        tree = cKDTree(P)
    pairs = tree.query_pairs(width + 2 * WEB_MIN, output_type="ndarray")
    if not len(pairs):
        return float("inf")
    i, j = pairs[:, 0], pairs[:, 1]
    along = np.abs(A[i] - A[j])
    along = np.minimum(along, LOOP[i] - along)
    keep = (I[i] != I[j]) | (along > 3 * width)
    if len(J):
        if period:
            J[:, 0] = np.mod(J[:, 0], period)
            jt = cKDTree(np.c_[J[:, 0], J[:, 1] - t_lo], boxsize=[period, 1e9])
            dj, _ = jt.query(np.c_[P[:, 0], P[:, 1] - t_lo])
        else:
            dj, _ = cKDTree(J).query(P)
        near = dj < 3 * width
        keep &= ~(near[i] | near[j])
    if not keep.any():
        return float("inf")
    d = P[i[keep]] - P[j[keep]]
    if period:
        d[:, 0] = (d[:, 0] + period / 2) % period - period / 2
    return float(np.linalg.norm(d, axis=1).min() - width)


# --- Regions --------------------------------------------------------------------------------------------------

REGIONS = ("outer", "rails", "flanks", "all", "band_field", "head", "shank", "front")
EDGE_SAMPLES = 200_000     # area samples that find a band's two edges, however coarse its tessellation


def band_samples(mesh: trimesh.Trimesh, chart: BandChart):
    """Area samples of the band's outer skin: (s, t, r) per sample, and the two edges tmin, tmax in 180 bins round
    the band (NaN nowhere: empty bins take their neighbours'). Read from samples, not vertices: a CAD band has
    vertices only on its edges, too few per bin."""
    P, fid = trimesh.sample.sample_surface(mesh, EDGE_SAMPLES, seed=3)
    r, rhat, t = chart.radial(P)
    sel = np.einsum("ij,ij->i", mesh.face_normals[fid], rhat) > 0.65
    if not sel.any():
        raise ValueError("band edges: no outward-facing surface round the chart axis")
    s, t, r = chart(P[sel])[:, 0], t[sel], r[sel]
    b = np.clip(((s / chart.radius + np.pi) / (2 * np.pi) * 180).astype(int), 0, 179)
    tmin, tmax = np.full(180, np.nan), np.full(180, np.nan)
    for k in range(180):
        m = b == k
        if m.sum() > 10:
            tmin[k], tmax[k] = np.percentile(t[m], 0.1), np.percentile(t[m], 99.9)
    ok = np.isfinite(tmin)
    kk = np.arange(180)
    tmin = np.interp(kk, kk[ok], tmin[ok], period=180)
    tmax = np.interp(kk, kk[ok], tmax[ok], period=180)
    return (s, t, r), (tmin, tmax)


def region_weight(mesh: trimesh.Trimesh, region, chart: BandChart | None, ring: bool, rail_width: float = 1.2,
                  bore_r: float | None = None, protect=None):
    """Per-vertex weight in [0, 1] for a region name (or a face mask / per-vertex weight array), never on the bore
    (rings) nor on `protect` (a face mask, or a function of the vertices → bool, kept exact through refinement)."""
    V = np.asarray(mesh.vertices, float)
    N = np.asarray(mesh.vertex_normals, float)
    nv = len(V)
    if isinstance(region, str) and region == "front":
        w = np.clip((N[:, 2] - 0.35) / 0.3, 0, 1)
    elif isinstance(region, np.ndarray) and region.dtype == bool and len(region) == len(mesh.faces):
        w = np.zeros(nv)
        w[np.unique(mesh.faces[region])] = 1.0
    elif isinstance(region, np.ndarray) and len(region) == nv:
        w = np.clip(region.astype(float), 0, 1)
    else:
        if chart is None:
            w = np.ones(nv)
        else:
            r, rhat, t = chart.radial(V)
            nr = np.einsum("ij,ij->i", N, rhat)
            na = N @ chart.axis
            outer = np.clip((nr - 0.35) / 0.3, 0, 1)
            flank = np.clip((np.abs(na) - 0.6) / 0.25, 0, 1)
            if region in ("outer", "band_field"):
                w = outer
            elif region == "head":   # a figurative ring: the figure above the bore, never the polished shank
                up = (V - chart.centre) @ chart.e1
                ref = bore_r if bore_r is not None else float(np.percentile(r, 5))
                w = outer * np.clip((up - 0.6 * ref) / 0.5, 0, 1)
            elif region == "shank":   # a signet's band: everything outer below the head
                up = (V - chart.centre) @ chart.e1
                ref = bore_r if bore_r is not None else float(np.percentile(r, 5))
                w = outer * np.clip((0.6 * ref + 0.5 - up) / 0.5, 0, 1)
            elif region == "flanks":
                w = flank
            elif region == "rails":
                _, (tmin, tmax) = band_samples(mesh, chart)
                th = chart(V)[:, 0] / chart.radius
                b = np.clip(((th + np.pi) / (2 * np.pi) * 180).astype(int), 0, 179)
                edge = np.minimum(t - tmin[b], tmax[b] - t)
                w = outer * np.clip((rail_width - edge) / FADE_MM, 0, 1)
                if region == "band_field":
                    w = outer * np.clip((edge - rail_width) / FADE_MM, 0, 1)
            elif region == "all":
                w = np.ones(nv)
            else:
                raise ValueError(f"unknown region {region!r}: one of {REGIONS}, a face mask or a vertex weight")
    if chart is not None and (ring or getattr(chart, "bangle", False)):   # never the bore / a bangle's inside
        r, rhat, _ = chart.radial(V)
        nr = np.einsum("ij,ij->i", N, rhat)
        if bore_r is None:
            inward = nr < -0.7
            bore_r = float(np.percentile(r[inward], 50)) if inward.sum() > 20 else float(r.min())
        w = w * ~((nr < -0.3) & (r < bore_r + BORE_CLEAR))
    if callable(protect):   # a zone in space (e.g. round the stone seats): exact on any refinement of the mesh
        w = w * ~np.asarray(protect(V), bool)
    elif protect is not None:
        p = np.asarray(protect)
        if p.dtype == bool and len(p) == len(mesh.faces):
            w[np.unique(mesh.faces[p])] = 0.0
        elif len(p) == nv:
            w = w * (1 - np.clip(p.astype(float), 0, 1))
    return w


# --- Zones and milgrain -----------------------------------------------------------------------------------------

def zone_fn(mesh: trimesh.Trimesh, protect):
    """`protect` (None, a function of points, a face mask or a vertex weight on `mesh`) as a function of points."""
    if protect is None or callable(protect):
        return protect
    p = np.asarray(protect)
    if p.dtype == bool and len(p) == len(mesh.faces):
        tree, hit = cKDTree(mesh.triangles_center), p
    else:
        tree, hit = cKDTree(mesh.vertices), p > 0.5
    return lambda P: hit[tree.query(np.asarray(P, float), workers=-1)[1]]


def band_beads(mesh: trimesh.Trimesh, chart: BandChart, bead_d: float) -> list:
    """Milgrain bead centres along both edges of a band's outer face, on the surface (ridge 0.5 × bead proud),
    inset half a bead + 0.05 from the edge, lattice.milgrain's even positions on each closed row."""
    (s, t, r), (tmin, tmax) = band_samples(mesh, chart)
    wrap = np.stack([s, t], 1)
    tree = cKDTree(np.vstack([wrap, wrap + [chart.period, 0], wrap - [chart.period, 0]]))
    rr = np.tile(r, 3)
    th = np.linspace(-np.pi, np.pi, max(180, int(chart.period / 0.2)) + 1)
    bins = np.linspace(-np.pi, np.pi, 180, endpoint=False) + np.pi / 180
    inset = bead_d / 2 + 0.05
    centres = []
    for edge, sign in ((tmin, 1.0), (tmax, -1.0)):
        tt = np.interp(th, bins, edge, period=2 * np.pi) + sign * inset
        _, i = tree.query(np.stack([th * chart.radius, tt], 1), workers=-1)
        path = (chart.centre + rr[i, None] * (np.cos(th)[:, None] * chart.e1 + np.sin(th)[:, None] * chart.e2)
                + tt[:, None] * chart.axis)
        length = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
        n = int(math.ceil(length / (bead_d - _MILG["overlap"])))   # fused: pitch ≤ bead − overlap, closing evenly
        centres += SD.L.milgrain(path, bead_d, length / n)
    return centres


def milgrain_layer(mesh: trimesh.Trimesh, lay: dict, chart, protect=None):
    """Milgrain as geometry: beads unioned onto the piece, along a band's edges (ring, bangle) or round the rim of
    the face of a flat piece (surface_detail.milgrain_beads). Under milgrain_model_min a note, never geometry.
    Returns (mesh, layer report)."""
    import manifold3d as m3d
    d = float(lay.get("bead_d") or TEXTURES["milgrain"]["bead_d"])
    lr = {"kind": "milgrain", "bead_d": d, "source": TEXTURES["milgrain"]["source"]}
    if d < SD.RULES["milgrain_model_min"]:
        return mesh, {**lr, "build": "finish", "note": f"hand milgrain Ø{d:.2f} after casting"}
    if isinstance(chart, BandChart):
        balls = [m3d.Manifold.sphere(d / 2, 16).translate(tuple(c)) for c in band_beads(mesh, chart, d)]
    else:
        balls, _ = SD.milgrain_beads(SD.top_face(mesh, up=(0.0, 0.0, 1.0)), d)
    box = [np.asarray(b.bounding_box()) for b in balls]
    C = np.array([(b[:3] + b[3:]) / 2 for b in box]).reshape(-1, 3)
    if protect is not None and len(C):
        keep = ~np.asarray(protect(C), bool)
        balls, C = [b for b, k in zip(balls, keep) if k], C[keep]
    if not balls:
        raise ValueError(f"milgrain: no bead of Ø{d} fits outside the protected zones")
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f"milgrain: the piece is not a solid ({man.status()})")
    o = m3d.Manifold.batch_boolean([man] + balls, m3d.OpType.Add).to_mesh()
    out = trimesh.Trimesh(np.asarray(o.vert_properties[:, :3], float), np.asarray(o.tri_verts), process=False)
    proud = float(trimesh.proximity.closest_point(mesh, C)[1].max() + d / 2)
    return out, {**lr, "build": "modelled", "mode": "beads", "beads": len(balls), "proud_mm": round(proud, 3)}


# --- Layers ----------------------------------------------------------------------------------------------------

def layer_field(kind: str, st: np.ndarray, period, lay: dict):
    """The height field of one layer on chart coordinates, and the pitch actually used."""
    d = dict(TEXTURES.get(kind, {}), **lay)
    if kind == "hammered":
        return field_hammered(st, d["pitch"], d["depth"], period, d.get("seed", 0))
    if kind == "florentine":
        return field_florentine(st, d["pitch"], d["width"], d["depth"], d["angle_deg"], d["cross_deg"], period)
    if kind in ("rigato", "brushed"):
        return v_lines(st, d["pitch"], d["width"], d["depth"], d["angle_deg"], period)
    if kind == "bark":
        return field_bark(st, d["pitch"], d["width"], d["depth"], d["stretch"], period, d.get("seed", 0))
    if kind == "diamond_cut":
        return field_diamond_cut(st, d["pitch"], d["depth"], d["angle_deg"], period)
    if kind == "scale":
        return field_scale(st, d["pitch"], d["depth"], period)
    if kind == "fur":
        return field_fur(st, d["pitch"], d["width"], d["depth"], d["length"], d["angle_deg"], period, d.get("seed", 0))
    if kind in ("groove", "channel", "scroll"):
        base = CHANNEL if kind == "channel" else GROOVE
        d = dict(base, **lay)
        return field_grooves(st, d["polylines"], d["width"], d["depth"], d["profile"], period), d["width"]
    raise ValueError(f"unknown texture {kind!r}")


def check_layer(kind: str, lay: dict) -> dict:
    """Castability of a layer's gauges against the rules; raises on a gauge no factory can cast. Returns the
    clamped layer."""
    d = {**TEXTURES.get(kind, {}), **(CHANNEL if kind == "channel" else GROOVE if kind in ("groove", "scroll")
                                      else {}), **lay}
    if "width" in d:
        d["width"] = max(float(d["width"]), STROKE_MIN)
        if kind in ("groove", "scroll", "channel"):
            d["depth"] = float(np.clip(d["depth"], DEPTH_MIN, min(DEPTH_MAX, ASPECT_MAX * d["width"])))
        else:
            d["depth"] = float(np.clip(d["depth"], SURVIVE_MIN, ASPECT_MAX * d["width"]))
        if "pitch" in d and d["pitch"] - d["width"] < WEB_MIN - 1e-9:
            d["pitch"] = d["width"] + WEB_MIN
    elif "depth" in d:
        d["depth"] = float(max(d["depth"], SURVIVE_MIN))
    return d


def apply_layers(mesh: trimesh.Trimesh, layers: list[dict], *, ring: bool = True, chart=None, protect=None,
                 bore_r: float | None = None, min_wall: float | None = None, clean: bool = True,
                 max_faces: int = 6_000_000, wall=None):
    """Apply texture / groove layers to a closed mesh. Each layer: {"kind": hammered | florentine | rigato | bark |
    diamond_cut | scale | brushed | fur | groove | channel | scroll | milgrain | satin | sandblast, "region": name or
    mask, gauges...}. Returns (mesh, report); the report carries the per-layer gauges, the cap from the wall, notes
    for the spec sheet, `finish_map` (per face: 0 polish, else 1 + index into report["finishes"]) and, on a flat
    piece, `front_share`: the share of the visible front the textures cover. Milgrain beads are unioned last, so a
    mesh with beads no longer carries the per-vertex texture_h / texture_n."""
    t0 = time.time()
    V = np.asarray(mesh.vertices, float)
    if chart is None:
        if ring:
            r = np.hypot(V[:, 0], V[:, 2])
            chart = BandChart(radius=float(np.percentile(r, 90)))
        else:
            chart = FrontChart()
    front = isinstance(chart, FrontChart)

    def on_chart(region):   # a flat piece has a face, no outer band
        flat = front and isinstance(region, str) and region in ("outer", "head", "band_field", "rails", "shank")
        return "front" if flat else region
    rep = {"layers": [], "notes": [], "finishes": []}
    finish_layers = [ly for ly in layers if ly["kind"] in FINISHES]
    bead_layers = [ly for ly in layers if ly["kind"] == "milgrain"]
    geo_layers = [dict(ly, region=on_chart(ly.get("region", "outer"))) for ly in layers
                  if ly["kind"] not in FINISHES and ly["kind"] != "milgrain"]
    out = mesh
    face_finish = np.zeros(len(mesh.faces), np.int8)
    for ly in finish_layers:   # a finish: a note + where it goes (renders), never geometry
        w = region_weight(mesh, on_chart(ly.get("region", "outer")), chart if isinstance(chart, BandChart) else None, ring,
                          ly.get("rail_width", 1.2), bore_r, protect)
        rep["finishes"].append(ly["kind"])
        face_finish[w[mesh.faces].mean(1) > 0.5] = len(rep["finishes"])
        rep["notes"].append(FINISHES[ly["kind"]])
        rep["layers"].append({"kind": ly["kind"], "build": "finish", "region": str(ly.get("region", "outer")),
                              "faces": int((w[mesh.faces].mean(1) > 0.5).sum())})
    if not geo_layers:
        for ly in bead_layers:
            out, lr = milgrain_layer(out, ly, chart, zone_fn(mesh, protect))
            rep["layers"].append(lr)
            if "note" in lr:
                rep["notes"].append(lr["note"])
        rep["finish_map"] = face_finish
        return out, rep
    band = isinstance(chart, BandChart)
    # 1. the regions, the clean base, refinement
    ws = [region_weight(out, ly.get("region", "outer"), chart if band else None, ring, ly.get("rail_width", 1.2),
                        bore_r, protect) for ly in geo_layers]
    wall_all = np.maximum.reduce(ws)
    # which faces to refine: a narrow region (rails, a field) has no vertex inside a coarse CAD face, so take the whole
    # outer skin it lies on
    if band and any(isinstance(ly["region"], str) and ly["region"] in ("rails", "band_field", "head", "shank")
                    for ly in geo_layers):
        refine_w = np.maximum(wall_all, region_weight(out, "outer", chart, ring, bore_r=bore_r, protect=protect))
    else:
        refine_w = wall_all
    if clean:
        out, crep = clean_region(out, wall_all)
        rep["clean"] = crep
    gauges = [check_layer(ly["kind"], {k: v for k, v in ly.items() if k not in ("kind", "region")})
              for ly in geo_layers]
    feat = min(min(g.get("width", g.get("pitch", 1.0)), g.get("pitch", 9.0) / 4) for g in gauges)
    max_edge = float(np.clip(feat / 5, 0.025, 0.08))
    fm = (refine_w[out.faces] > 0).any(1)
    n0 = len(out.faces)
    out, fm, used = refine(out, fm, max_edge, max_faces=max_faces)
    rep["refine"] = {"max_edge_mm": round(max_edge, 3), "length_used_mm": used, "faces": [n0, len(out.faces)]}
    # region weights on the refined mesh (cheap to recompute; the mid-points inherit the analytic regions)
    ws = [region_weight(out, (ly.get("region", "outer") if not isinstance(ly.get("region"), np.ndarray)
                              else _lift_mask(mesh, out, ly["region"])), chart if band else None, ring,
                        ly.get("rail_width", 1.2), bore_r, protect if protect is None or callable(protect)
                        else _lift_mask(mesh, out, protect)) for ly in geo_layers]
    ws = [smooth_weight(out, w, 1) for w in ws]
    if band and (ring or getattr(chart, "bangle", False)):   # after the smoothing: the bore edge is never moved
        zone = bore_zone(out, chart, bore_r)
        ws = [w * ~zone for w in ws]
    # 2. the fields
    V = np.asarray(out.vertices, float)
    N = np.asarray(out.vertex_normals, float)
    st = chart(V)
    period = chart.period if band else None
    h = np.zeros(len(V))
    fields = []
    for ly, g, w in zip(geo_layers, gauges, ws):
        hk, pitch = layer_field(ly["kind"], st, period, g)
        hk = hk * w
        fields.append((hk, g, w))
        h = np.minimum(h, hk)
        lr = {"kind": ly["kind"], "region": ly.get("region", "outer") if isinstance(ly.get("region", "outer"), str)
              else "mask", "build": "modelled",
              "gauges": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in g.items()
                         if k in ("pitch", "width", "depth", "angle_deg", "cross_deg", "length", "stretch", "profile")},
              "pitch_used_mm": round(float(pitch), 4), "vertices": int((w > 0.5).sum()),
              "source": TEXTURES.get(ly["kind"], CHANNEL if ly["kind"] == "channel" else GROOVE).get("source")}
        if ly["kind"] == "brushed":
            rep["notes"].append(f"brushed: lines cast {g['depth']:.2f} mm deep; polish lightly, never across them")
        if ly["kind"] in ("florentine", "rigato", "fur", "groove", "scroll"):
            lr["finish_after_casting"] = "re-cut by hand (graver) after casting; the cast lines are the guide"
            rep["notes"].append(f"{ly['kind']}: cast at {g['depth']:.2f} mm, re-cut by hand after casting")
        rep["layers"].append(lr)
    # 3. the metal behind every cut: ≥ min_wall (a ring's shank ≥ 1.0)
    # the metal left behind a cut: a ring's shank (the lower half, z < 0 in the canonical frame) keeps the 1.0 band
    # floor; the head, shoulders and every other piece the 0.8 wall
    if min_wall is not None:
        floor = np.full(len(V), float(min_wall))
    elif ring and band:
        floor = np.where((V - chart.centre) @ chart.e1 < 0, SHANK_MIN, MIN_WALL)
    else:
        floor = np.full(len(V), MIN_WALL if ring else WIRE_MIN)
    cut = h < -1e-6
    if wall is None:
        wall = wall_at(out, np.nonzero(cut)[0])
        # a probe that found no opposite skin near a rim or a corner is unknown, not thick: it takes the nearest
        # measured wall within 1 mm (only metal with no measured wall anywhere near counts as thick)
        unk = cut & ~np.isfinite(wall)
        known = cut & np.isfinite(wall)
        if unk.any() and known.any():
            d, j = cKDTree(V[known]).query(V[unk], distance_upper_bound=1.0, workers=-1)
            ok = np.isfinite(d)
            fill = np.full(int(unk.sum()), np.inf)
            fill[ok] = wall[known][j[ok]]
            wall[unk] = fill
    allow = np.maximum(np.where(np.isfinite(wall), wall, np.inf) - floor, 0)
    # a texture whose cut the wall would mostly cap (Tripo's thin rails, wires, snake bodies) is RAISED instead: the
    # same pattern, its lands proud by the gauge depth and its lines at the old surface, so the piece reads textured
    # and no wall gets thinner. Engraving (grooves, channels, scrolls) is always cut.
    raised = np.zeros(len(V))
    keep_cut = np.zeros(len(V))
    for (hk, g, w), lr, ly in zip(fields, rep["layers"][len(finish_layers):], geo_layers):
        ck = hk < -1e-6
        share = float((ck & (-hk > allow + 1e-9)).sum() / max(1, ck.sum()))
        lr["capped_share_if_cut"] = round(share, 3)
        if share > RAISE_SHARE and ly["kind"] not in ("groove", "channel", "scroll"):
            raised = np.maximum(raised, (hk + g["depth"]) * w)
            lr["mode"] = "raised"
        else:
            keep_cut = np.minimum(keep_cut, hk)
            lr["mode"] = "cut"
    h = keep_cut
    cut = h < -1e-6
    capped = cut & (-h > allow + 1e-9)
    h = np.maximum(h, -allow) + raised
    rep["wall"] = {"floor_mm": sorted({float(x) for x in np.unique(floor[cut])}) if cut.any() else [],
                   "capped_vertices": int(capped.sum()),
                   "capped_share": round(float(capped.sum() / max(1, cut.sum())), 4)}
    if band:
        h = h * edge_ramp(out)
    out = trimesh.Trimesh(V + h[:, None] * N, out.faces, process=False)
    out.metadata["texture_h"] = h          # the cut (mm, ≤ 0) per vertex, along texture_n: V − h·n is the base
    out.metadata["texture_n"] = N
    if front:
        rep["front_share"] = round(front_share(trimesh.Trimesh(V, out.faces, process=False),
                                               np.maximum.reduce(ws), zone_fn(mesh, protect)), 3)
    rep["depth_mm"] = {"p50": round(float(np.median(-h[cut])), 3) if cut.any() else 0.0,
                       "max": round(float(max(0.0, -h.min())), 3)}
    if (raised > 0).any():
        rep["raised_mm"] = {"max": round(float(raised.max()), 3), "vertices": int((raised > 1e-6).sum())}
    for ly in bead_layers:
        out, lr = milgrain_layer(out, ly, chart, zone_fn(mesh, protect))
        rep["layers"].append(lr)
        if "note" in lr:
            rep["notes"].append(lr["note"])
    rep["watertight"] = bool(out.is_watertight)
    rep["seconds"] = round(time.time() - t0, 1)
    rep["finish_map"] = None  # finishes are on the input faces; geometry layers do not change their labels' meaning
    if finish_layers:
        rep["finish_map_input"] = face_finish
    return out, rep


def edge_ramp(mesh: trimesh.Trimesh) -> np.ndarray:
    """What a cut is multiplied by on a band: 0 within EDGE_LAND_MM of a sharp edge, 1 from EDGE_RAMP_MM further in.
    The mean normal of an edge vertex leans 45°, so a cut along it dragged the edge past its neighbours and left a
    folded lip of 0.08 mm on the flank, which no resin prints (not confirmed for wax); a cut right up to the edge also sharpens its corner."""
    V = np.asarray(mesh.vertices, float)
    sharp = np.unique(mesh.face_adjacency_edges[mesh.face_adjacency_angles > np.radians(40)])
    if not len(sharp):
        return np.ones(len(V))
    d, _ = cKDTree(V[sharp]).query(V, distance_upper_bound=EDGE_LAND_MM + EDGE_RAMP_MM, workers=-1)
    return np.clip((d - EDGE_LAND_MM) / EDGE_RAMP_MM, 0, 1)


def front_share(mesh: trimesh.Trimesh, weight, protect=None, cell: float = 0.15) -> float:
    """The share of the visible front (the topmost skin seen along −Z, on a `cell` mm grid, protected zones left out)
    that a texture's region covers."""
    P, fid = trimesh.sample.sample_surface(mesh, 200_000, seed=4)
    order = np.argsort(-P[:, 2])
    _, first = np.unique(np.floor(P[order, :2] / cell).astype(np.int64), axis=0, return_index=True)
    top = order[first]
    if protect is not None:
        top = top[~np.asarray(protect(P[top]), bool)]
    if not len(top):
        return 0.0
    return float((np.asarray(weight)[mesh.faces[fid[top]]].mean(1) > 0.5).mean())


def wall_at(mesh: trimesh.Trimesh, idx, spacing: float = 0.03, lam: float = 2.0, seed: int = 5) -> np.ndarray:
    """finish.wall_thickness at the vertices `idx` only (inf elsewhere and where no opposite skin is near): the
    distance along the inward normal to the nearest opposite-facing skin."""
    t = np.full(len(mesh.vertices), np.inf)
    idx = np.asarray(idx, np.int64)
    if not len(idx):
        return t
    P, PN, _ = Fi.FM.samples(mesh, spacing, seed)
    V, VN = np.asarray(mesh.vertices)[idx], np.asarray(mesh.vertex_normals)[idx]
    tree = cKDTree(np.hstack([P, lam * PN]), balanced_tree=False, compact_nodes=False)   # as finish.wall_thickness
    for c in range(0, len(idx), 50000):
        v, n = V[c:c + 50000], VN[c:c + 50000]
        _, nb = tree.query(np.hstack([v, -lam * n]), k=8, workers=-1)
        q = P[nb]
        depth = np.einsum("nkj,nj->nk", v[:, None, :] - q, n)
        lateral = np.linalg.norm((v[:, None, :] - q) - depth[..., None] * n[:, None, :], axis=-1)
        opp = (np.einsum("nkj,nj->nk", PN[nb], n) < -0.5) & (depth > 0) & (lateral < np.maximum(0.5 * depth, 0.1))
        t[idx[c:c + 50000]] = np.where(opp, depth, np.inf).min(1)
    return t


def _lift_mask(src: trimesh.Trimesh, dst: trimesh.Trimesh, mask):
    """A face mask or vertex weight on `src` carried to `dst` (refined: every new face lies inside an old one) by the
    nearest face centroid or vertex."""
    mask = np.asarray(mask)
    if len(src.faces) == len(dst.faces) and len(src.vertices) == len(dst.vertices):
        return mask
    if mask.dtype == bool and len(mask) == len(src.faces):
        _, idx = cKDTree(src.triangles_center).query(dst.triangles_center, workers=-1)
    else:
        _, idx = cKDTree(src.vertices).query(dst.vertices, workers=-1)
    return mask[idx]


# --- Verification ----------------------------------------------------------------------------------------------

def base_of(textured: trimesh.Trimesh) -> trimesh.Trimesh:
    """The clean surface a textured mesh (apply_layers' output) was cut from: V − h·n, same vertex order."""
    h, n = textured.metadata["texture_h"], textured.metadata["texture_n"]
    return trimesh.Trimesh(np.asarray(textured.vertices) - h[:, None] * n, textured.faces, process=False)


def measure(before: trimesh.Trimesh, after: trimesh.Trimesh, chart, weight=None, pitch: float = 0.02,
            stroke_floor: float = STROKE_MIN, web_floor: float = WEB_MIN, window=None) -> dict:
    """Read a texture back from the meshes: per-vertex depth along the clean surface's normal (`after` must share
    `before`'s vertex order, as apply_layers' output does with its own pre-displacement mesh), and, on a raster of
    the chart (a `window` (s0, s1, t0, t1) mm, default the whole region), the cut's stroke widths and the webs
    between strokes (surface_detail.stroke_stats)."""
    V0, V1 = np.asarray(before.vertices, float), np.asarray(after.vertices, float)
    N0 = np.asarray(before.vertex_normals, float)
    h = np.einsum("ij,ij->i", V1 - V0, N0)
    sel = np.ones(len(h), bool) if weight is None else np.asarray(weight) > 0.5
    cut = sel & (h < -0.01)
    out = {"vertices": int(sel.sum()), "cut_share": round(float(cut.sum() / max(1, sel.sum())), 3)}
    if not sel.any():
        return out
    if (h[sel] > 0.01).any():   # a raised texture: its lines are read below its lands
        out["raised_mm"] = round(float(h[sel].max()), 3)
        h = np.where(sel, h - h[sel].max(), h)
        cut = sel & (h < -0.01)
    if cut.any():
        out["depth_mm"] = {"p50": round(float(np.median(-h[cut])), 3), "p95": round(float(np.percentile(-h[cut], 95)), 3),
                           "max": round(float(-h.min()), 3)}
    st = chart(V0[sel])
    hh = h[sel]
    if window is None:
        lo, hi = st.min(0), st.max(0)
        c = (lo + hi) / 2
        half = np.minimum((hi - lo) / 2, 4.0)  # at most an 8 × 8 mm window: the raster stays small
        window = (c[0] - half[0], c[0] + half[0], c[1] - half[1], c[1] + half[1])
    s0, s1, t0, t1 = window
    inw = (st[:, 0] >= s0) & (st[:, 0] <= s1) & (st[:, 1] >= t0) & (st[:, 1] <= t1)
    if inw.sum() > 50:
        gs, gt = np.arange(s0, s1, pitch), np.arange(t0, t1, pitch)
        G = np.stack(np.meshgrid(gs, gt, indexing="xy"), -1).reshape(-1, 2)
        d, idx = cKDTree(st[inw]).query(G, workers=-1)
        val = hh[inw][idx]
        ok = d < 0.06
        thr = 0.5 * float(np.median(-hh[inw][hh[inw] < -0.01])) if (hh[inw] < -0.01).any() else 0.05
        mask = ((val < -max(thr, 0.02)) & ok).reshape(len(gt), len(gs))
        inside = ok.reshape(len(gt), len(gs))
        if mask.any():
            out["raster"] = SD.stroke_stats(mask, pitch, stroke_floor, web_floor, inside=inside)
            out["raster"]["window_mm"] = [round(float(x), 2) for x in window]
    return out


def bad_edges(mesh: trimesh.Trimesh) -> int:
    """Edges not shared by exactly two faces (open or non-manifold)."""
    _, c = np.unique(np.sort(np.asarray(mesh.edges), axis=1), axis=0, return_counts=True)
    return int((c != 2).sum())


def keeps_solid(before: trimesh.Trimesh, after: trimesh.Trimesh) -> bool:
    """The textured mesh is a valid solid that opened no edge. The job's input can carry a float32 pinch (an edge
    on 4 faces) left by a seat or gallery boolean (CB07's gate mesh): manifold3d accepts it, so it must not veto
    the layer the way trimesh's is_watertight would."""
    return solid_ok(after) and (after.is_watertight or bad_edges(after) <= bad_edges(before))


def solid_ok(mesh: trimesh.Trimesh) -> bool:
    """A closed, valid solid by manifold3d (CONVENTIONS §7)."""
    import manifold3d as m3d
    try:
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                    tri_verts=np.asarray(mesh.faces, np.uint32)))
        return man.status() == m3d.Error.NoError and man.volume() > 0
    except Exception:
        return False


# --- The plan from a DesignSpec, and the job hook --------------------------------------------------------------

_KEYWORDS = (  # (the words for it in the reading's notes / techniques / finish, layer)
    (r"hammered|hammering", {"kind": "hammered", "region": "outer"}),
    (r"florentine", {"kind": "florentine", "region": "outer"}),
    (r"rigato|telato", {"kind": "rigato", "region": "rails"}),
    (r"bark", {"kind": "bark", "region": "outer"}),
    (r"diamond[- ]cut|knurl(?:ed|ing)?", {"kind": "diamond_cut", "region": "outer"}),
    (r"fur(?:ry)?", {"kind": "fur", "region": "outer"}),
    (r"(?<!satin )(?<!satin/)(?<!satin-)brushed", {"kind": "brushed", "region": "outer"}),   # "satin brushed" = satin
    (r"mill?grain(?:ed)?", {"kind": "milgrain", "region": "rails"}),
)
_NEGATIONS = {"not", "no", "without", "free", "never"}


def says(text: str, words: str) -> bool:
    """Whether `text` asks for `words` (a regex): whole words only, and not denied within the same clause by one of
    _NEGATIONS up to 3 words before it or a following "free" ("not hammered", "bark-free")."""
    for clause in re.split(r"[,.;:()\n]", text):
        for m in re.finditer(rf"\b(?:{words})\b", clause):
            if not (_NEGATIONS & set(clause[:m.start()].split()[-3:]) or re.match(r"[\s-]*free\b", clause[m.end():])):
                return True
    return False


_TEXTURED_WIRE = {"kind": "rigato", "region": "all", "angle_deg": 90.0}   # Buccellati's textured wire: graver lines


def _spec_get(spec, *path, default=None):
    cur = spec
    for k in path:
        if cur is None:
            return default
        cur = cur.get(k) if isinstance(cur, dict) else getattr(cur, k, None)
    return default if cur is None else cur


def surfaced(layers: list[dict]) -> bool:
    """Whether the plan already textures a surface (a milgrain edge leaves the field free for engraving)."""
    return any(ly["kind"] != "milgrain" for ly in layers)


def plan_from_spec(spec, ring: bool = True) -> list[dict]:
    """Texture and groove layers from a DesignSpec (or its dict): the techniques, the metal finish and the reading's
    notes. Signet tables, photo-traced motifs and lettering are surface_detail's (planar face + photo); here: the
    band textures, rails, finishes and running scrolls."""
    tech = [str(t) for t in (_spec_get(spec, "techniques") or [])]
    fin = [str(f) for f in (_spec_get(spec, "metal", "finish") or [])]
    motifs = [str(m) for m in (_spec_get(spec, "motifs") or [])]
    text = " , ".join([str(_spec_get(spec, "notes") or ""), *tech, *fin, *motifs]).lower().replace("_", " ")
    ptype = str(_spec_get(spec, "piece", "type") or "")
    signet = "signet" in ptype or _spec_get(spec, "head", "style") == "head.signet"
    layers = []
    for words, lay in _KEYWORDS:
        if says(text, words):
            layers.append(dict(lay))
    figure = ring and ("figurative" in ptype or any(t.startswith(("relief.figurative", "sculpted")) for t in tech))
    if "texture.hammered" in tech and not any(x["kind"] == "hammered" for x in layers):
        layers.append({"kind": "hammered", "region": "outer"})
    if "texture.florentine" in tech and not any(x["kind"] == "florentine" for x in layers):
        layers.append({"kind": "florentine", "region": "outer"})
    if not ring and "textured" in text and any(t.startswith(("engraving.", "twisted_wire")) for t in tech) \
            and not surfaced(layers):
        layers.append(dict(_TEXTURED_WIRE))
    pave = any(t.startswith("pave") for t in tech)
    if "texture.scale" in tech and not pave and not signet:
        layers.append({"kind": "scale", "region": "outer"})   # a pavé serpent's scales are tiles (construction)
    wide = _spec_get(spec, "shank", "width_class") in ("wide", "very_wide")
    engraved = any(t.startswith("engraving.") for t in tech)
    scrolly = says(text.replace(".", " "), r"scroll(?:s|ed|ing|work)?|acanthus")
    if ring and engraved and scrolly and wide and not signet and not any(x["kind"] == "rigato" for x in layers):
        layers.append({"kind": "scroll", "region": "band_field"})
    if ring and engraved and wide and not signet and not scrolly and not surfaced(layers):
        layers.append({"kind": "rigato", "region": "rails"})
    for f in fin:
        if f in ("satin", "sandblast"):
            layers.append({"kind": f, "region": "outer"})
    if figure:   # a figure's texture (fur, scales, hammering) is on the figure; its shank stays polished
        for ly in layers:
            if ly["region"] == "outer":
                ly["region"] = "head"
    stones = any(t.startswith(("pave", "bezel", "head.")) for t in tech) or any(
        w in text for w in ("jade", "stone", "diamond", "plaque"))
    for ly in layers:   # chased by hand: on a sculpted figure, or a guessed region on a piece that carries stones
        if ly["kind"] in HAND and (figure or "figurative" in text or any(t.startswith("relief.figurative") for t in tech)
                                   or (not ring and stones and ly["region"] in ("outer", "all"))):
            ly["kind"] = "hand_" + ly["kind"]
    return layers


def signet_layers(spec, face) -> tuple[list[dict], bool]:
    """surface_detail layers for a signet table from the reading: an enamel channel round the table
    (enamel.champleve: 0.4 × 0.4, inset 0.3) and, for a scroll / acanthus engraving, a running scroll cut into the
    table (stroke 0.30, depth 0.25, webs ≥ 0.35). Returns (layers, flatten): the table is rebuilt exact only when
    its engraving is regenerated here; never here: a sunk panel or the AI's own motif would be filled (CB14: +2.8 g)."""
    import manifold3d as m3d
    tech = [str(t) for t in (_spec_get(spec, "techniques") or [])]
    motifs = [str(m) for m in (_spec_get(spec, "motifs") or [])]
    text = (str(_spec_get(spec, "notes") or "") + " " + " ".join(motifs)).lower()
    layers, flatten = [], False
    if "enamel.champleve" in tech or "enamel" in text:
        layers.append({"kind": "groove", "inset": 0.3, "width": CHANNEL["width"], "depth": CHANNEL["depth"],
                       "technique": "enamel.champleve"})
    if any(t.startswith("engraving.") for t in tech) and ("scroll" in text or "acanthus" in text) \
            and "lettering" not in text:
        lo, hi = face.lo + 1.0, face.hi - 1.0
        if (hi - lo).min() > 2.0:
            lines, _, info = scroll_band(float(hi[0] - lo[0]), float(lo[1]), float(hi[1]), repeat=7.0)
            foot = SD.cross_section(face.footprint).offset(-0.6, m3d.JoinType.Round)
            rings = []
            for q in lines:
                q = q[:: max(1, int(round(0.1 / 0.05)))] + [lo[0], 0.0]
                if len(q) >= 2:
                    rings.append(SD._stroke_poly(q, GROOVE["width"]))
            cs = m3d.CrossSection([np.asarray(r) for r in rings], m3d.FillRule.NonZero) ^ foot
            rings = [np.asarray(p) for p in cs.to_polygons()]
            web = info["web_min_mm"]
            if rings and (web is None or web >= WEB_MIN - 1e-6):
                layers.append({"kind": "motif", "rings": rings, "depth": GROOVE["depth"],
                               "technique": "engraving.relief_cast", "scroll": {k: v for k, v in info.items()
                                                                                if k != "joints"}})
    return layers, flatten


def _clear_of(face, layers: list[dict], protect) -> list[dict]:
    """The table layers with their strokes cut away wherever `protect` covers the face (a stone beside or on the
    table is never engraved into); a layer with nothing left is dropped."""
    import manifold3d as m3d
    step = 0.1
    u, v = np.meshgrid(np.arange(face.lo[0], face.hi[0] + step, step), np.arange(face.lo[1], face.hi[1] + step, step))
    uv = np.stack([u.ravel(), v.ravel()], 1)
    hit = np.asarray(protect(face.to3d(uv[:, 0], uv[:, 1], 0.0)), bool).reshape(u.shape)
    if not hit.any():
        return layers
    cells = []
    for row, (hu, hv) in enumerate(zip(u, v)):   # one rectangle per run of protected cells in a row
        edges = np.flatnonzero(np.diff(np.r_[0, hit[row].astype(int), 0]))
        for i, j in zip(edges[::2], edges[1::2]):
            x0, x1, y = hu[i] - step, hu[j - 1] + step, hv[i]
            cells.append(np.array([[x0, y - step], [x1, y - step], [x1, y + step], [x0, y + step]]))
    blocked = m3d.CrossSection(cells, m3d.FillRule.NonZero)
    out = []
    for lay in layers:
        rings = lay["rings"] if "rings" in lay else SD.border_groove(face, lay["inset"], lay["width"])
        left = (m3d.CrossSection([np.asarray(r) for r in rings], m3d.FillRule.NonZero) - blocked).to_polygons()
        if left:
            out.append(dict(lay, rings=[np.asarray(p) for p in left]))
    return out


def apply_signet(mesh: trimesh.Trimesh, spec, up=(0.0, 0.0, 1.0), protect=None):
    """A signet's table (canonical ring frame: head +Z): surface_detail.top_face, then the layers of
    signet_layers through surface_detail.build_detail / apply (stepped V cuts, ≥ 0.9 metal under every cut), no
    stroke inside `protect`."""
    face = SD.top_face(mesh, up=up)
    layers, flatten = signet_layers(spec, face)
    if protect is not None:
        layers = _clear_of(face, layers, protect)
    if not layers:
        return mesh, {"layers": [], "note": "signet: the engraving is photo-traced (surface_detail), not planned here"}
    st, rep = SD.build_detail(mesh, face, layers, flatten_face=flatten)
    out = SD.apply(mesh, [st])
    rep = {"layers": [{k: v for k, v in ly.items() if k != "rings"} for ly in rep["layers"]],
           "notes": rep.get("notes", []), "plate_p5_mm": rep.get("plate_p5_mm"), "face": face.to_json(),
           "flattened": flatten, "watertight": bool(out.is_watertight),
           **({"verdict": rep["verdict"]} if "verdict" in rep else {})}      # a refused layer: not a pass (SF-04)
    for ly, src in zip(rep["layers"], layers):
        if "scroll" in src:
            ly["scroll"] = src["scroll"]
    return out, rep


_RANK = {"pass": 0, "warn": 1, "fail": 2}


def castability_of(mesh: trimesh.Trimesh, ring: bool) -> tuple[str, list]:
    """engine/castability.py's verdict and failing checks (the same call finish.py guards with)."""
    import castability as C
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind="ring" if ring else None, scale=1.0,
                       solid=C.solid_of(mesh))   # a valid engine solid skips repair-lite (CB18: 4.2 M faces, #376)
    failing = [k for k, v in (rep.get("checks") or {}).items() if isinstance(v, dict) and v.get("verdict") == "fail"]
    return str(rep.get("verdict")), failing


def step_texture(mesh: trimesh.Trimesh, spec, target_id: float | None = None, protect=None, layers=None,
                 check_castability: bool = True, baseline: dict | None = None):
    """The job hook; see _step_texture. With check_castability (the default), the result is kept only when
    castability.analyse is no worse than on the input: a band texture that makes it worse is retried once at half
    depth, then the input is kept (verdict warn, the reason in the report). The input is analysed only when the
    result is not a clean pass (a clean pass cannot be worse), and only if `baseline` does not already hold it:
    a dict {"verdict", "failing"} the caller keeps with the input mesh. Returns (mesh, report)."""
    out, rep = _step_texture(mesh, spec, target_id, protect, layers)
    if out is mesh or not check_castability:
        return out, rep
    ring = str(_spec_get(spec, "piece", "category") or "ring") == "ring"
    base = baseline if baseline is not None else {}
    t0, runs = time.time(), 0

    def judge(m):
        nonlocal runs
        v, f = castability_of(m, ring)
        runs += 1
        if v == "pass" and not f:
            return True, v, f
        if "verdict" not in base:
            base["verdict"], base["failing"] = castability_of(mesh, ring)
            runs += 1
        return _RANK.get(v, 2) <= _RANK.get(base["verdict"], 2) and set(f) <= set(base["failing"]), v, f

    def record(r, v, f, **more):
        r["castability"] = {"before": base.get("verdict", "not needed: the result passes"), "after": v,
                            "failing_after": f, "runs": runs, "seconds": round(time.time() - t0, 1), **more}

    ok, v1, f1 = judge(out)
    record(rep, v1, f1)
    if ok:
        return out, rep
    if any(ly.get("build") == "modelled" and "gauges" in ly for ly in rep.get("layers", [])):
        out2, rep2 = _step_texture(mesh, spec, target_id, protect, layers, depth_scale=0.5)
        if out2 is not mesh:
            ok, v2, f2 = judge(out2)
            if ok:
                record(rep2, v2, f2, retry="half depth")
                return out2, rep2
    return mesh, {**rep, "verdict": "warn",
                  "kept": f"input (castability {base['verdict']} → {v1}, failing {f1}: the texture made the casting "
                          "worse)"}


def _signet(mesh: trimesh.Trimesh, spec, target_id, protect, depth_scale: float):
    """A signet: its table (apply_signet), then the design's textures and finishes on the shank below it."""
    zones = zone_fn(mesh, protect)
    try:
        out, rep = apply_signet(mesh, spec, protect=zones)
    except Exception as e:  # a table surface_detail cannot fit: keep the table, say why, still texture the shank
        out, rep = mesh, {"verdict": "warn", "table": f"not engraved (signet: {type(e).__name__}: {e})", "layers": []}
    if out is not mesh and not solid_ok(out):
        out, rep = mesh, {"verdict": "warn", "table": "not engraved (the engraved signet is not a valid solid)",
                          "layers": []}
    verdict = rep.pop("verdict", "pass")
    shank = [dict(ly, region="shank") if ly["region"] in ("outer", "head") else ly
             for ly in plan_from_spec(spec, True) if ly["kind"] != "scroll"]
    if not shank:
        return out, {"verdict": verdict, **rep}
    out2, rep2 = _step_texture(out, spec, target_id, zones, shank, depth_scale)
    both = {**rep2, **{k: v for k, v in rep.items() if k not in ("layers", "notes")},
            "layers": rep["layers"] + rep2["layers"], "notes": rep.get("notes", []) + rep2.get("notes", []),
            "verdict": max(verdict, rep2["verdict"], key=_RANK.get)}
    return out2, both


def _step_texture(mesh: trimesh.Trimesh, spec, target_id: float | None = None, protect=None, layers=None,
                  depth_scale: float = 1.0):
    """The job hook (after the seats / regions, before lighten and castability):

        mesh = steps.run('texture', T.step_texture, mesh, spec, target_id, required=False, module_name='texture') or mesh

    Plans the layers from the DesignSpec (or takes `layers`), applies them in the ring's canonical frame (finger axis
    Y, bore centre at the origin), round a bracelet, or on the front face of any other piece, and keeps the input
    unless the result is a closed, valid solid. A flat piece whose textures cover under FRONT_MIN of its visible
    front fails. Returns (mesh, report)."""
    category = str(_spec_get(spec, "piece", "category") or "ring")
    ring = category == "ring"
    ptype = str(_spec_get(spec, "piece", "type") or "")
    if layers is None and ring and ("signet" in ptype or _spec_get(spec, "head", "style") == "head.signet"):
        return _signet(mesh, spec, target_id, protect, depth_scale)
    layers = [dict(ly) for ly in (layers if layers is not None else plan_from_spec(spec, ring))]
    if not layers:
        return mesh, {"verdict": "pass", "layers": [], "note": "no texture or band engraving in the design"}
    if depth_scale != 1.0:
        for ly in layers:
            if ly["kind"] not in FINISHES and ly["kind"] != "milgrain":
                gauges = check_layer(ly["kind"], {k: v for k, v in ly.items() if k not in ("kind", "region")})
                ly["depth"] = depth_scale * gauges.get("depth", 0.2)
    V = np.asarray(mesh.vertices, float)
    bore = None
    if ring:
        r = np.hypot(V[:, 0], V[:, 2])
        chart = BandChart(radius=float(np.percentile(r, 90)))
        bore = target_id / 2 if target_id else None
    elif category == "bracelet":
        chart = bangle_chart(mesh)
    else:
        chart = FrontChart()
    for ly in layers:
        if ly["kind"] == "scroll" and "polylines" not in ly and isinstance(chart, BandChart):
            t = chart(V)[:, 1]
            w = region_weight(mesh, "outer", chart, ring, bore_r=bore)
            tt = t[w > 0.5]
            t0, t1 = (np.percentile(tt, 1), np.percentile(tt, 99)) if len(tt) else (t.min(), t.max())
            rail = ly.get("rail_width", 1.2)
            ly["polylines"], _, ly["scroll"] = scroll_band(chart.period, t0 + rail, t1 - rail)
    out, rep = apply_layers(mesh, layers, ring=ring, chart=chart, protect=protect, bore_r=bore)
    rep.pop("finish_map", None)
    rep.pop("finish_map_input", None)
    if hand := sorted({ly["kind"].removeprefix("hand_") for ly in layers if ly["kind"].startswith("hand_")}):
        rep["why"] = f"texture in the photo, not built: {', '.join(hand)} is left to be chased by hand"
    done = "warn" if hand else "pass"
    if out is mesh:   # finishes and hand-chasing only: notes for the spec sheet, the geometry untouched
        return mesh, {"verdict": done, **rep}
    if not keeps_solid(mesh, out):
        return mesh, {"verdict": "warn", "kept": "input (the textured mesh is not a valid solid)", **rep}
    share = rep.get("front_share")
    if share is not None and share < FRONT_MIN:
        return out, {**rep, "verdict": "fail", "why": f"texture covers {share:.0%} of the visible front "
                                                      f"(under {FRONT_MIN:.0%})"}
    return out, {"verdict": done, **rep}


def bangle_chart(mesh: trimesh.Trimesh) -> BandChart:
    """A bangle or cuff: of the three principal axes, the one round which the most surface faces inwards (the
    wrist opening's lining), centred on the opening. Its inside is protected like a ring's bore."""
    V = np.asarray(mesh.vertices, float)
    N = np.asarray(mesh.vertex_normals, float)
    c = V.mean(0)
    _, _, vt = np.linalg.svd(V - c, full_matrices=False)
    best = None
    for k in range(3):
        axis, e1, e2 = vt[k], vt[(k + 1) % 3], vt[(k + 2) % 3]
        d = V - c
        x, y = d @ e1, d @ e2
        cx, cy = 0.5 * (x.min() + x.max()), 0.5 * (y.min() + y.max())
        rx, ry = x - cx, y - cy
        rr = np.hypot(rx, ry)
        rhat = (rx[:, None] * e1 + ry[:, None] * e2) / np.maximum(rr, 1e-9)[:, None]
        inward = float(np.mean(np.einsum("ij,ij->i", N, rhat) < -0.6))
        if best is None or inward > best[0]:
            best = (inward, axis, e1, c + cx * e1 + cy * e2, float(np.percentile(rr, 90)))
    _, axis, e1, centre, radius = best
    ch = BandChart(axis=axis, centre=centre, radius=radius, up=e1)
    ch.bangle = True
    return ch
