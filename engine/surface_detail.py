"""Fine surface detail below 0.5 mm: lettering, intaglio engraving, raised sigils, milgrain, chasing
textures and bright-cut facets (issue #76).

Image-to-3D keeps the form at about 1 mm and melts everything finer (PHASE0_RESULTS, the complex bench:
CB13's SECRET DOORS lettering came back illegible, CB08's monogram soft, CB11's bright-cut facets lost).
Designers never sculpt this layer: it is drawn in 2D and engraved or embossed onto the form
(GROUP_figurative §2 layer E: "sigil = 2D extrude 0.45", Rg112's 0.45–0.5 cut-out engraving). This module
rebuilds it the same way:

1. **Face.** The surface that carries the detail (a signet table, a panel, a patch of a sculpted face) is
   found on the mesh and given a plane frame (u, v, w) with a smooth height h(u, v): a robust quadric fit
   that bridges the AI's soft relief, so the AI version can be flattened and replaced.
2. **Photo → face.** The mesh is registered to the preprocessed photo (judge.silhouette_match, then a
   continuous refinement of the pose) and the face is rectified: every face cell looks up its photo pixel
   through that pose, with occlusion. The AI's own soft relief on the face then pins the residual shift.
3. **Motif.** Dark (intaglio) or bright (relief) strokes are segmented from the rectified face, cleaned
   and vectorised. Lettering is never traced: the text the understanding step read is re-set in an
   engraving font on the layout fitted to the photo strokes (arc or line), so it stays legible and the
   customer can edit it (Phase 3c variations).
4. **Castable.** Strokes are kept ≥ 0.30 wide (text stroke), metal webs between cuts ≥ 0.35, depth
   ≤ aspect 1.0 × width, ≥ 0.9 metal left under a cut (Rg112 / Stark rule D C12), all from
   `knowledge/expert/design_vocabulary/techniques.yaml`.
5. **Cut or emboss.** Polygons become stepped V-profile prisms (manifold3d CrossSection offsets), warped
   onto the face along its normal (no undercuts: the cut walls follow the draw direction), and are applied
   with seats.apply_settings. Milgrain uses lattice.milgrain; texture layers (rigato, scale chasing,
   hammered, bright-cut, fur) are generated stroke fields through the same cutter. Techniques whose build
   class in techniques.yaml is post_cast or texture below 0.1 mm become spec-sheet notes, never geometry.
6. **Verify.** A heightmap of the result measures stroke width, depth and webs, and reads the lettering
   back glyph by glyph (template match against the font's alphabet).

    face = fit_face(mesh)                                   # the signet table
    pose = register(mesh_points, photo_mask)
    tex, ok = rectify(gray, pose, face, mesh)
    st, rep = build_detail(mesh, face, layers)             # a seats.Setting
    out = apply(mesh, [st])                                 # seats.apply_settings + cleanup

All dimensions are mm. Mesh coordinates are whatever frame the caller works in (the bench uses
judge.canonical_frame: rings z = finger axis, +y = head).
"""

from __future__ import annotations

import copy
import math
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.optimize import minimize
from scipy.spatial import cKDTree

import judge as J
import lattice as L
import seats
import surface_pave as sp
import text_shape
from seats import Setting

ROOT = Path(__file__).resolve().parents[1]
_TECH = yaml.safe_load((ROOT / "knowledge/expert/design_vocabulary/techniques.yaml").read_text())
TECHNIQUES, _CAST = _TECH["techniques"], _TECH["castability"]
_WEB = _CAST["web_reference_limits"]

# --- Rules ----------------------------------------------------------------------------------------

RULES = {
    # engraving.relief_cast: cast engraving on signet tables. Rg112 measured 0.45–0.5 deep
    # (D_classic notes); cad_default depth 0.5, min width 0.4, metal webs 0.35–0.40, depth/width ≤ 1.
    "intaglio_depth": float(TECHNIQUES["engraving.relief_cast"]["designer_measured"]["rg112_recess_depth"]),
    "intaglio_min_width": float(TECHNIQUES["engraving.relief_cast"]["cad_default"]["min_width"]),
    "web_min": float(TECHNIQUES["engraving.relief_cast"]["dims"]["web_min_width_depth"][0]),
    "aspect_max": float(TECHNIQUES["engraving.relief_cast"]["dims"]["aspect_max"]),
    # relief.sigil: emblem extruded 0.45 proud (GROUP_figurative §4); repoussé look: min feature 0.4.
    "relief_height": float(TECHNIQUES["relief.sigil"]["designer_measured"]["height"]),
    "relief_min_width": float(TECHNIQUES["relief.repousse_style"]["cad_default"]["min_feature_width"]),
    # the narrowest stroke: the designers' own floor (filigree wire 0.25, founder rule #23: designer
    # floors win over the web references), which is also the issue's 0.25. Thickened to, never dropped.
    "stroke_min": float(_CAST["engine_floors"]["filigree_lattice_wire"]),
    "stroke_reference": float(_WEB["raised_detail"]["cooksongold_text_stroke"]),  # 0.30, warning tier only
    # a metal web between two cuts is no taller than it is wide (relief aspect ≤ 1.0): webs narrower than
    # web_min get a shallower cut, never under the shallowest engraving that stays legible (0.15).
    "depth_min": 0.15,
    # the cap of a second word on one face, as a fraction of the best-supported word's (fit_words): the same size
    # or a little smaller. Stark (designer file): FELL 0.84 × WINTER; CB13 and the bench signets: equal caps.
    "secondary_cap": (0.8, 1.0),
    # fit_text(metric="cleaned"): a fitted cap under this × the kept letters' measured height means the word was
    # squeezed onto the few letters a faint photo kept (Stark's FELL, run 18); it falls back to Dice
    "clean_cap_min": 0.6,
    # engraving.hand: 0.1–0.3 (CAD default only); modelled as a cast-in guide cut, chased after casting.
    "hand_depth": float(max(TECHNIQUES["engraving.hand"]["cad_default"]["texture_depth"])),
    "polish_loss": float(max(_WEB["polishing_loss"])),
    # D_classic C12 (Stark, Rg112): engraving/relief 0.3–0.5, leaving ≥ 0.9 metal under it.
    "metal_under_min": 0.9,
    # milgrain: cad_default bead 0.5, pitch 1.0 × bead, overlap 0.05; under 0.4 → hand milgrain note.
    "milgrain": dict(TECHNIQUES["milgrain"]["cad_default"]),
    "milgrain_model_min": 0.4,
    # texture class (guilloché, hammered): depths under this are a finish note, not geometry.
    "texture_model_min_depth": 0.10,
    # terrace step of the V profile: the cut walls are stepped every 0.12 mm (polishing rounds them).
    "terrace_step": 0.12,
    # a raised bar is soft when its wall runs wider than the narrowest castable stroke (90 % → 10 % of its
    # height): crisp_relief rebuilds only those; a bar whose wall is already a step keeps the AI's sculpt.
    "soft_wall_min": float(_CAST["engine_floors"]["filigree_lattice_wire"]),
}

DEFAULT_FONT = {"family": "DejaVu Serif", "weight": "bold"}  # matplotlib's bundled engraving-like caps


def technique_build(key: str) -> str:
    """techniques.yaml build class: modelled | texture | post_cast (unknown → modelled)."""
    return str(TECHNIQUES.get(key, {}).get("build", "modelled"))


# --- The face -------------------------------------------------------------------------------------

@dataclass
class Face:
    """A plane frame over the detail surface with a smooth height h(u, v) along n.

    3D = c + u e1 + v e2 + (h(u, v) + w) n. e1 × e2 = n, so (u, v) seen from outside reads unmirrored."""
    c: np.ndarray
    n: np.ndarray
    e1: np.ndarray
    e2: np.ndarray
    coef: np.ndarray  # quadric coefficients of h: 1, u, v, u², uv, v²
    footprint: list  # outer ring (k, 2) and hole rings, uv
    lo: np.ndarray
    hi: np.ndarray
    residual_mm: float = 0.0  # robust spread of the mesh about h (the AI's soft relief)
    face_mask: np.ndarray | None = None

    def h(self, u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        a = self.coef
        return a[0] + a[1] * u + a[2] * v + a[3] * u * u + a[4] * u * v + a[5] * v * v

    def to3d(self, u, v, w=0.0):
        u, v, w = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(w, float))
        hh = self.h(u, v) + w
        return (self.c + u[..., None] * self.e1 + v[..., None] * self.e2 + hh[..., None] * self.n)

    def uvw(self, P):
        q = np.asarray(P, float) - self.c
        u, v = q @ self.e1, q @ self.e2
        return u, v, q @ self.n - self.h(u, v)

    def footprint_mask(self, grid) -> np.ndarray:
        return _raster(self.footprint, grid)

    def refit(self, grid: "Grid", hm: np.ndarray, mask: np.ndarray, envelope: str = "upper",
              thr: float = 0.05) -> tuple["Face", np.ndarray]:
        """The reference surface h refitted to the heightmap cells in `mask` (a quadric added to h):
        'upper' = the surface the cuts go into (an engraved table: cells under it are cuts), 'lower' = the
        field a relief stands on, 'median' = robust middle. Returns (new face, heightmap over the new h)."""
        U, V = grid.centres()
        ok = mask & np.isfinite(hm)
        u, v, w = U[ok], V[ok], hm[ok]
        A = np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], 1)
        coef, s = _robust_quadric(u, v, w)
        if envelope in ("upper", "lower"):
            sgn = 1.0 if envelope == "upper" else -1.0
            for _ in range(4):
                keep = sgn * (w - A @ coef) > -thr
                if keep.sum() < 50:
                    break
                coef = np.linalg.lstsq(A[keep], w[keep], rcond=None)[0]
        f = Face(self.c, self.n, self.e1, self.e2, self.coef + coef, self.footprint, self.lo, self.hi,
                 float(s), self.face_mask)
        dh = coef[0] + coef[1] * U + coef[2] * V + coef[3] * U * U + coef[4] * U * V + coef[5] * V * V
        return f, hm - dh

    def to_json(self) -> dict:
        return {"c": self.c.round(4).tolist(), "n": self.n.round(4).tolist(), "e1": self.e1.round(4).tolist(),
                "coef": self.coef.round(5).tolist(), "lo": self.lo.round(3).tolist(), "hi": self.hi.round(3).tolist(),
                "residual_mm": round(self.residual_mm, 3)}


def _robust_quadric(u, v, w, iters: int = 8):
    A = np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], 1)
    wt = np.ones_like(u)
    coef = np.zeros(6)
    s = 1.0
    for _ in range(iters):
        sw = np.sqrt(wt)
        coef = np.linalg.lstsq(A * sw[:, None], w * sw, rcond=None)[0]
        r = w - A @ coef
        s = max(0.02, 1.4826 * np.median(np.abs(r - np.median(r))))
        x = np.clip(r / (3.0 * s), -1, 1)
        wt = (1 - x * x) ** 2  # Tukey: the soft relief and the cut-outs drop out
    return coef, s


def face_from_points(P, N=None, normal=None, pitch: float = 0.05, inset: float = 0.15,
                     face_mask=None) -> Face:
    """Face frame from surface samples of the detail region (P (n, 3), optional normals N)."""
    P = np.asarray(P, float)
    c = P.mean(0)
    if normal is None:
        n = np.asarray(N, float).mean(0) if N is not None else np.linalg.svd(P - c, full_matrices=False)[2][2]
    else:
        n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    e1 = np.cross([0.0, 0.0, 1.0] if abs(n[2]) < 0.9 else [1.0, 0, 0], n)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    q = P - c
    u, v, w = q @ e1, q @ e2, q @ n
    coef, s = _robust_quadric(u, v, w)
    lo, hi = np.array([u.min(), v.min()]) - 0.2, np.array([u.max(), v.max()]) + 0.2
    grid = Grid(lo, hi, pitch)
    occ = np.zeros(grid.shape, bool)
    ii, jj = grid.index(u, v)
    occ[ii, jj] = True
    occ = ndi.binary_closing(occ, structure=_disk(max(1, round(0.25 / pitch))), border_value=0)
    occ = ndi.binary_fill_holes(occ)
    lab, k = ndi.label(occ)
    if k > 1:
        occ = lab == (np.argmax(ndi.sum(occ, lab, range(1, k + 1))) + 1)
    if inset > 0:
        occ = ndi.distance_transform_edt(occ) * pitch > inset
    rings = mask_to_rings(occ, grid, simplify=0.02)
    if not rings:
        raise ValueError("face region has no footprint")
    return Face(c, n, e1, e2, coef, rings, lo, hi, float(s), face_mask)


def table_mask(mesh: trimesh.Trimesh, up=(0.0, 1.0, 0.0), max_turn_deg: float = 40.0,
               crease_deg: float = 30.0, radius: float | None = None, seed_point=None) -> np.ndarray:
    """Face mask of the detail surface: grown (surface_pave.grow_region) from the top-most point along
    `up` (a ring's head direction in the canonical frame), across smooth edges, within max_turn_deg of
    `up`. A signet table or panel is bounded by its rim crease."""
    up = np.asarray(up, float) / np.linalg.norm(up)
    c = mesh.triangles_center
    facing = mesh.face_normals @ up > math.cos(math.radians(max_turn_deg))
    if seed_point is None:
        cand = np.nonzero(facing)[0]
        seed_point = c[cand[np.argmax(c[cand] @ up)]]
    r = radius or float(mesh.extents.max())
    mask = sp.grow_region(mesh, seed_point, r, crease_deg=crease_deg, max_turn_deg=max_turn_deg)
    return mask & facing


def top_face(mesh: trimesh.Trimesh, up=(0.0, 1.0, 0.0), band: float = 2.0, max_turn_deg: float = 35.0,
             smooth: float = 0.8, pitch: float = 0.1, n: int = 400_000, passes: int = 2, **kw) -> Face:
    """top_face_once, repeated with `up` replaced by the face's own normal (a head a little off the
    canonical +y would otherwise leave part of a wide table outside the height band)."""
    face = None
    for _ in range(passes):
        face = top_face_once(mesh, up, band, max_turn_deg, smooth, pitch, n, **kw)
        up = face.n
    return face


def top_face_once(mesh: trimesh.Trimesh, up=(0.0, 1.0, 0.0), band: float = 2.0, max_turn_deg: float = 35.0,
                  smooth: float = 0.8, pitch: float = 0.1, n: int = 400_000, **kw) -> Face:
    """The detail face seen from `up` (a ring's head direction): the outermost surface as seen along −up
    (a z-buffer from above), within `band` mm of the top, whose normal — averaged over `smooth` mm, so a
    relief or a melted engraving does not break it up — is within max_turn_deg of `up`; the largest
    connected patch of it. Unlike crease-bounded growth (table_mask) it holds on a sculpted, wavy face
    (CB08) and on a recessed table framed by a groove (CB13)."""
    up = np.asarray(up, float) / np.linalg.norm(up)
    P, fid = trimesh.sample.sample_surface(mesh, n, seed=3)
    N = mesh.face_normals[fid]
    hgt = P @ up
    top = hgt >= np.percentile(hgt, 99.8) - band
    P, N, hgt = P[top], N[top], hgt[top]
    tree = cKDTree(P)
    sub = np.arange(0, len(P), max(1, len(P) // 60000))
    Ns = np.zeros_like(N)
    for i, nb in zip(sub, tree.query_ball_point(P[sub], smooth)):
        Ns[i] = N[nb].mean(0)
    # spread the smoothed normals of the subsample to every point (nearest subsample point)
    _, near = cKDTree(P[sub]).query(P)
    Ns = Ns[sub][near]
    Ns /= np.maximum(np.linalg.norm(Ns, axis=1, keepdims=True), 1e-9)
    e1 = np.cross([0.0, 0.0, 1.0] if abs(up[2]) < 0.9 else [1.0, 0, 0], up)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(up, e1)
    u, v = P @ e1, P @ e2
    g = Grid([u.min() - pitch, v.min() - pitch], [u.max() + pitch, v.max() + pitch], pitch)
    i, j = g.index(u, v)
    zb = np.full(g.shape, -np.inf)
    np.maximum.at(zb, (i, j), hgt)
    seen = hgt >= zb[i, j] - 0.2
    ok = seen & (Ns @ up > math.cos(math.radians(max_turn_deg)))
    occ = np.zeros(g.shape, bool)
    occ[i[ok], j[ok]] = True
    occ = ndi.binary_closing(occ, structure=_disk(2))
    lab, k = ndi.label(occ)
    if not k:
        raise ValueError("no face facing up")
    big = np.argmax(ndi.sum(occ, lab, range(1, k + 1))) + 1
    keep = ok & (lab[i, j] == big)
    return face_from_points(P[keep], N[keep], normal=Ns[keep].mean(0), **kw)


def find_face(mesh: trimesh.Trimesh, pts: np.ndarray, photo_mask: np.ndarray, ups=None, **kw):
    """The detail face the photo shows, when its direction is not known: top_face along each candidate
    direction (the 6 axes and 4 diagonals of the head hemisphere), scored by footprint area × how squarely
    it faces the camera of a first, silhouette-only pose (|n · view|: the silhouette cannot tell front from
    back). Then the photo pose is refined with the winning face facing the camera.
    Returns (face, pose, candidates)."""
    pose0 = register(pts, photo_mask)
    view = pose0.R[2]
    if ups is None:
        r = 1 / math.sqrt(2)
        ups = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1),
               (r, r, 0), (-r, r, 0), (0, r, r), (0, r, -r)]
    cands = []
    for up in ups:
        try:
            f = top_face(mesh, up, passes=1, **kw)
        except ValueError:
            continue
        area = cross_section(f.footprint).area()
        cands.append((area * abs(float(f.n @ view)), area, f, up))
    if not cands:
        raise ValueError("no detail face found")
    best = max(cands, key=lambda c: c[0])
    face = top_face(mesh, best[2].n, **kw)
    pose = register(pts, photo_mask, facing=face.n)
    table = [{"up": [round(float(x), 3) for x in c[3]], "area_mm2": round(c[1], 2),
              "facing": round(abs(float(c[2].n @ view)), 3), "score": round(c[0], 2)} for c in cands]
    return face, pose, table


def fit_face(mesh: trimesh.Trimesh, mask=None, up=(0.0, 1.0, 0.0), spacing: float = 0.05, **kw) -> Face:
    """Face frame of a mesh region (face mask; default: table_mask)."""
    mask = table_mask(mesh, up) if mask is None else np.asarray(mask, bool)
    sub = mesh.submesh([np.nonzero(mask)[0]], append=True)
    n = int(min(600_000, max(20_000, sub.area / spacing ** 2)))
    P, fid = trimesh.sample.sample_surface(sub, n, seed=0)
    N = sub.face_normals[fid]
    w = sub.area_faces[fid]
    normal = (N * w[:, None]).sum(0)
    return face_from_points(P, N, normal=normal, face_mask=mask, **kw)


# --- Grids, masks and polygons --------------------------------------------------------------------

@dataclass
class Grid:
    """A raster over uv: cell (i, j) centre = lo + (j + 0.5, i + 0.5) × pitch (row i along v)."""
    lo: np.ndarray
    hi: np.ndarray
    pitch: float

    def __post_init__(self):
        self.lo = np.asarray(self.lo, float)
        self.hi = np.asarray(self.hi, float)
        self.shape = (int(math.ceil((self.hi[1] - self.lo[1]) / self.pitch)),
                      int(math.ceil((self.hi[0] - self.lo[0]) / self.pitch)))

    def centres(self):
        jj, ii = np.meshgrid(np.arange(self.shape[1]), np.arange(self.shape[0]))
        return self.lo[0] + (jj + 0.5) * self.pitch, self.lo[1] + (ii + 0.5) * self.pitch

    def index(self, u, v):
        j = np.clip(((np.asarray(u) - self.lo[0]) / self.pitch).astype(int), 0, self.shape[1] - 1)
        i = np.clip(((np.asarray(v) - self.lo[1]) / self.pitch).astype(int), 0, self.shape[0] - 1)
        return i, j

    def to_px(self, uv):
        uv = np.asarray(uv, float)
        return (uv - self.lo) / self.pitch  # (x = column, y = row) in pixel units


def _disk(r: int) -> np.ndarray:
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + 0.5


def _raster(rings, grid: Grid, fill=True) -> np.ndarray:
    """Even-odd raster of uv rings."""
    im = Image.new("1", (grid.shape[1], grid.shape[0]), 0)
    acc = np.zeros(grid.shape, bool)
    for r in rings:
        im.paste(0, (0, 0, im.width, im.height))
        xy = [tuple(p) for p in grid.to_px(r)]
        if len(xy) >= 3:
            ImageDraw.Draw(im).polygon(xy, fill=1)
            acc ^= np.asarray(im, bool)
    return acc


def mask_to_rings(mask: np.ndarray, grid: Grid, simplify: float = 0.01) -> list:
    """Vectorise a raster mask: contour rings in uv (even-odd: outer boundaries and holes)."""
    from skimage.measure import find_contours
    m = np.pad(mask.astype(float), 1)
    rings = []
    for c in find_contours(m, 0.5):
        if len(c) < 4:
            continue
        uv = np.stack([grid.lo[0] + (c[:, 1] - 1 + 0.5) * grid.pitch,
                       grid.lo[1] + (c[:, 0] - 1 + 0.5) * grid.pitch], 1)
        cs = m3d.CrossSection([uv], m3d.FillRule.NonZero)
        if cs.area() < (2 * grid.pitch) ** 2 and abs(_ring_area(uv)) < (2 * grid.pitch) ** 2:
            continue
        rings.append(_simplify_ring(uv, simplify))
    return rings


def _ring_area(r):
    x, y = r[:, 0], r[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _simplify_ring(r, eps):
    cs = m3d.CrossSection([np.asarray(r, float)], m3d.FillRule.EvenOdd).simplify(eps)
    polys = cs.to_polygons()
    return np.asarray(max(polys, key=len)) if polys else np.asarray(r, float)


def cross_section(rings) -> m3d.CrossSection:
    rings = [np.asarray(r, float) for r in rings if len(r) >= 3]
    return m3d.CrossSection(rings, m3d.FillRule.EvenOdd) if rings else m3d.CrossSection()


# --- Photo registration and rectification ---------------------------------------------------------

@dataclass
class Pose:
    """Orthographic photo pose of mesh points: p = R·P; column = s·p_x + tx; row = −s·p_y + ty;
    depth p_z (larger = nearer the camera, as judge.render_points)."""
    R: np.ndarray
    s: float
    t: np.ndarray
    params: tuple = ()
    iou: float = 0.0

    def project(self, P):
        p = np.asarray(P, float) @ self.R.T
        return np.stack([self.s * p[:, 0] + self.t[0], -self.s * p[:, 1] + self.t[1]], 1), p[:, 2]

    def to_json(self) -> dict:
        return {"azim_elev_roll": [round(float(x), 2) for x in self.params[:3]], "px_per_mm": round(self.s, 3),
                "t": [round(float(x), 2) for x in self.t], "iou": round(self.iou, 4)}


def _sil_mask(pts, R, s, t, shape):
    uv = np.stack([s * (pts @ R[0]) + t[0], -s * (pts @ R[1]) + t[1]], 1)
    j, i = np.round(uv[:, 0]).astype(int), np.round(uv[:, 1]).astype(int)
    ok = (i >= 0) & (i < shape[0]) & (j >= 0) & (j < shape[1])
    m = np.zeros(shape, bool)
    m[i[ok], j[ok]] = True
    return ndi.binary_closing(m, iterations=2, border_value=0)


def register(pts: np.ndarray, photo_mask: np.ndarray, work: int = 256, bank=None, n_starts: int = 6,
             facing=None, min_facing: float = 0.17) -> Pose:
    """Pose of the mesh points `pts` in the photo: the best views of judge.silhouette_bank (the photo also
    matched turned by 90° steps, since the bank's rolls only span ±40°), then Nelder–Mead on (azim, elev, roll, scale,
    shift) maximising the silhouette IoU at `work` px; the best refined start wins.

    facing: a direction (the detail face's normal) the camera must see (cos ≥ min_facing). An orthographic
    silhouette cannot tell the view from its opposite on a mirror-symmetric piece (a ring seen from above the
    head or from below the shank); the photo shows the detail, so the face must face the camera."""
    fn = None if facing is None else np.asarray(facing, float) / np.linalg.norm(facing)
    pts = np.asarray(pts, float)
    sub = pts[:: max(1, len(pts) // 40000)]
    descs, params = bank if bank is not None else J.silhouette_bank(sub)
    # the bank's rolls span ±40°: the photo mask is also matched turned by 90° steps
    cand = []
    for q in range(4):
        t_desc = J._mask_desc(np.rot90(photo_mask, q), descs.shape[1])
        iou_q = (descs & t_desc).sum((1, 2)) / np.maximum((descs | t_desc).sum((1, 2)), 1)
        cand += [(iou_q[i], i, q) for i in np.argsort(-iou_q)[: 2 * n_starts]]
    H, W = photo_mask.shape
    k = work / max(H, W)
    small = np.asarray(Image.fromarray(photo_mask.astype(np.uint8) * 255).resize(
        (max(1, round(W * k)), max(1, round(H * k))), Image.BILINEAR)) > 127
    ys, xs = np.nonzero(small)
    pb_lo, pb_hi = np.array([xs.min(), ys.min()]), np.array([xs.max(), ys.max()])

    p_area, p_c = small.sum(), np.array([xs.mean(), ys.mean()])

    def init(az, el, rl):
        """Scale from the silhouette areas, shift from the centroids (robust to a protruding part)."""
        R = J.view_rotation(az, el, rl)
        lo, hi = (sub @ R.T)[:, :2].min(0), (sub @ R.T)[:, :2].max(0)
        s = max(pb_hi - pb_lo) / max(hi - lo)
        t = np.array([(pb_lo + pb_hi)[0] / 2 - s * (lo[0] + hi[0]) / 2, (pb_lo + pb_hi)[1] / 2 + s * (lo[1] + hi[1]) / 2])
        for _ in range(2):
            m = _sil_mask(sub, R, s, t, small.shape)
            if not m.any():
                break
            yy, xx = np.nonzero(m)
            s2 = s * math.sqrt(p_area / len(yy))
            c_m = np.array([xx.mean(), yy.mean()])
            t = p_c - (c_m - t) * (s2 / s)  # the model centroid (c_m − t) / s lands on the photo's
            s = s2
        return s, t

    def iou_of(R, s, t):
        m = _sil_mask(sub, R, s, t, small.shape)
        iou = (m & small).sum() / max(1, (m | small).sum())
        if fn is not None and R[2] @ fn < min_facing:  # camera on the far side of the face
            iou -= 1.0
        return iou

    starts = []
    for _, i, q in cand:
        az, el, rl = params[i]
        for drl in {90 * q, -90 * q}:
            s, t = init(az, el, rl + drl)
            starts.append((iou_of(J.view_rotation(az, el, rl + drl), s, t), (az, el, rl + drl), s, t))
    starts.sort(key=lambda x: -x[0])
    best = None
    for _, (az0, el0, rl0), s0, t0 in starts[:n_starts]:
        def unpack(x, az0=az0, el0=el0, rl0=rl0, s0=s0, t0=t0):
            az, el, rl = az0 + x[0], el0 + x[1], rl0 + x[2]
            return J.view_rotation(az, el, rl), s0 * math.exp(x[3]), t0 + x[4:6] * work / 64, (az, el, rl)

        def cost(x, unpack=unpack):
            R, s, t, _ = unpack(x)
            return -iou_of(R, s, t)

        x0 = np.zeros(6)
        r = minimize(cost, x0, method="Nelder-Mead",
                     options={"xatol": 0.05, "fatol": 1e-4, "maxiter": 500,
                              "initial_simplex": x0 + np.vstack([np.zeros(6), np.diag([6, 6, 6, 0.05, 1, 1])])})
        if best is None or r.fun < best[0]:
            best = (r.fun, unpack(r.x))
    R, s, t, prm = best[1]
    return Pose(R, s / k, t / k, prm, float(-best[0]))


def heightmap(mesh: trimesh.Trimesh, face: Face, grid: Grid, near: float = 3.0, face_mask=None,
              seed: int = 0) -> np.ndarray:
    """Height of the outermost mesh surface over h(u, v), per grid cell (NaN where no surface within
    `near` of the face). Dense surface samples binned by (u, v), maximum w per cell."""
    if face_mask is not None:
        sub = mesh.submesh([np.nonzero(face_mask)[0]], append=True)
    else:
        u, v, w = face.uvw(mesh.triangles_center)
        sel = (u > grid.lo[0] - 1) & (u < grid.hi[0] + 1) & (v > grid.lo[1] - 1) & (v < grid.hi[1] + 1) & (np.abs(w) < near)
        sub = mesh.submesh([np.nonzero(sel)[0]], append=True)
    n = int(min(8_000_000, max(50_000, 6 * sub.area / grid.pitch ** 2)))
    P, _ = trimesh.sample.sample_surface(sub, n, seed=seed)
    u, v, w = face.uvw(P)
    ok = (np.abs(w) < near) & (u >= grid.lo[0]) & (u < grid.hi[0]) & (v >= grid.lo[1]) & (v < grid.hi[1])
    i, j = grid.index(u[ok], v[ok])
    out = np.full(grid.shape, -np.inf)
    np.maximum.at(out, (i, j), w[ok])
    out[~np.isfinite(out)] = np.nan
    # a cell that only caught samples of a lower surface (the back of the plate) is a sampling gap, not a
    # pit: no real feature is one cell (0.025) wide, so a cell 0.3 under its 3 × 3 median takes the median
    med = ndi.median_filter(_fill_nan(out), 3)
    gap = np.isfinite(out) & (out < med - 0.3)
    out[gap] = med[gap]
    return out


def _fill_nan(a):
    bad = ~np.isfinite(a)
    if not bad.any() or bad.all():
        return np.nan_to_num(a)
    idx = ndi.distance_transform_edt(bad, return_distances=False, return_indices=True)
    return a[tuple(idx)]


def rectify(gray: np.ndarray, pose: Pose, face: Face, grid: Grid, hmap: np.ndarray, mesh_pts=None,
            occl_tol: float = 0.25):
    """Photo luminance on the face grid: each cell's surface point (h + heightmap) is projected through
    the pose and sampled (bilinear). Cells hidden by other metal (z-buffer of `mesh_pts`) or off the
    photo are invalid. Returns (texture, valid mask, photo px per mm)."""
    U, V = grid.centres()
    Hh = _fill_nan(hmap)
    X = face.to3d(U, V, Hh).reshape(-1, 3)
    uv, z = pose.project(X)
    Hp, Wp = gray.shape
    ok = (uv[:, 0] >= 0) & (uv[:, 0] < Wp - 1) & (uv[:, 1] >= 0) & (uv[:, 1] < Hp - 1)
    if mesh_pts is not None:
        mp, mz = pose.project(mesh_pts)
        zb = np.full(gray.shape, -np.inf)
        jj, ii = np.round(mp[:, 0]).astype(int), np.round(mp[:, 1]).astype(int)
        ok2 = (ii >= 0) & (ii < Hp) & (jj >= 0) & (jj < Wp)
        np.maximum.at(zb, (ii[ok2], jj[ok2]), mz[ok2])
        zb = ndi.maximum_filter(zb, size=3)
        ci, cj = np.clip(np.round(uv[:, 1]).astype(int), 0, Hp - 1), np.clip(np.round(uv[:, 0]).astype(int), 0, Wp - 1)
        ok &= z >= zb[ci, cj] - occl_tol
    tex = ndi.map_coordinates(gray, [uv[:, 1], uv[:, 0]], order=1, mode="nearest")
    valid = (ok & np.isfinite(hmap).reshape(-1)).reshape(grid.shape) & face.footprint_mask(grid)
    # the photo resolution on the face: px per mm along the face (foreshortening included)
    jac = np.linalg.norm(np.diff(uv.reshape(*grid.shape, 2), axis=1), axis=-1) / grid.pitch
    ppm = float(np.median(jac[valid[:, 1:]])) if valid[:, 1:].any() else 0.0
    return tex.reshape(grid.shape), valid, ppm


def relief_strokes(hm: np.ndarray, valid: np.ndarray, pitch: float, mode: str = "intaglio", sigma_mm: float = 1.0,
                   thr_mm: float = 0.06, min_area: float = 0.05, edge: float = 0.25,
                   absolute: bool = False) -> np.ndarray:
    """Where the motif is, from the AI mesh's own soft relief: image-to-3D melts a 0.5 cut into a ≈ 0.1–0.3
    soft depression of the same layout (CB13's emblem and letters, a melted Rg112). Cells deeper (intaglio)
    or prouder (relief) than `thr_mm` against the local face (a blur that leaves the motif out)."""
    h = _fill_nan(hm)
    use = valid.copy()
    sig = sigma_mm / pitch
    d = np.zeros_like(h)
    for _ in range(3):
        den = ndi.gaussian_filter(use.astype(float), sig) + 1e-6
        mu = ndi.gaussian_filter(np.where(use, h, 0.0), sig) / den
        d = np.where(valid, h - mu, 0.0)
        use = valid & (np.abs(d) < thr_mm)
    if absolute:  # h is already the surface the cuts go into (Face.refit 'upper') or the relief's field
        d = np.where(valid, h, 0.0)
    m = (d < -thr_mm) if mode == "intaglio" else (d > thr_mm)
    m &= ndi.distance_transform_edt(valid) * pitch > edge
    m = ndi.binary_opening(m, structure=_disk(1))
    lab, k = ndi.label(m)
    if k:
        area = ndi.sum(m, lab, range(1, k + 1)) * pitch ** 2
        m = np.isin(lab, np.nonzero(area >= min_area)[0] + 1)
    return m


def highpass(img: np.ndarray, valid: np.ndarray, sigma_px: float, iters: int = 3) -> np.ndarray:
    """Contrast against the local metal: (I − background) / robust spread. The background is a blur over
    the valid cells that leaves the strokes out (re-estimated `iters` times), so a filled emblem several mm
    across stays dark inside instead of keeping only its edges."""
    v = valid.astype(float)
    use = valid.copy()
    d = np.zeros_like(img)
    for _ in range(iters):
        den = ndi.gaussian_filter(use.astype(float), sigma_px) + 1e-6
        mu = ndi.gaussian_filter(np.where(use, img, 0.0), sigma_px) / den
        d = np.where(valid, img - mu, 0.0)
        s = 1.4826 * np.median(np.abs(d[use])) + 1e-6
        use = valid & (np.abs(d) < 2.5 * s)
    s = 1.4826 * np.median(np.abs(d[use])) + 1e-6
    del v
    return np.where(valid, d / s, 0.0)


def align_shift(tex_hp: np.ndarray, relief_hp: np.ndarray, valid: np.ndarray, max_shift_px: int, sign: int = 1):
    """Residual registration on the face: the shift (rows, cols) of the photo texture that best matches
    the AI mesh's own soft relief (FFT cross-correlation inside the valid cells). Returns (shift, z-score)."""
    a = np.where(valid, tex_hp, 0.0)
    b = np.where(valid, relief_hp, 0.0)
    F = np.fft.rfft2(b) * np.conj(np.fft.rfft2(a))
    cc = np.fft.irfft2(F, s=a.shape) * sign
    cc = np.fft.fftshift(cc)
    ci, cj = a.shape[0] // 2, a.shape[1] // 2
    win = cc[ci - max_shift_px:ci + max_shift_px + 1, cj - max_shift_px:cj + max_shift_px + 1]
    k = np.unravel_index(np.argmax(win), win.shape)
    z = (win[k] - np.median(win)) / (win.std() + 1e-9)
    return (int(k[0] - max_shift_px), int(k[1] - max_shift_px)), float(z)


def strokes(tex_hp: np.ndarray, valid: np.ndarray, polarity: str = "dark", thr: float = 0.9,
            pitch: float = 0.025, min_area: float = 0.03, edge: float = 0.2) -> np.ndarray:
    """Stroke mask from the high-passed face texture: dark strokes (engraving, enamel, oxidised recesses)
    or bright ones (polished raised relief). Specks under `min_area` mm² and the rim band (`edge`) go."""
    m = (tex_hp < -thr) if polarity == "dark" else (tex_hp > thr)
    inner = ndi.distance_transform_edt(valid) * pitch > edge
    m &= inner
    m = ndi.binary_opening(m, structure=_disk(1))
    lab, k = ndi.label(m)
    if k:
        area = ndi.sum(m, lab, range(1, k + 1)) * pitch ** 2
        m = np.isin(lab, np.nonzero(area >= min_area)[0] + 1)
    return m


def castable_mask(mask: np.ndarray, pitch: float, stroke_min: float = RULES["stroke_min"],
                  web_min: float = RULES["web_min"]) -> np.ndarray:
    """Make a stroke mask castable: strokes thinner than `stroke_min` are thickened about their centre
    line (never dropped); metal webs between strokes thinner than `web_min` are cut through (merged)."""
    from skimage.morphology import skeletonize
    r = max(1, int(round(stroke_min / 2 / pitch)))
    skel = skeletonize(mask)
    m = mask | ndi.binary_dilation(skel, structure=_disk(r))
    rw = max(1, int(round(web_min / 2 / pitch)))
    closed = ndi.binary_closing(m, structure=_disk(rw), border_value=0)
    return closed


def stroke_stats(mask: np.ndarray, pitch: float, stroke_floor: float = 0.25, web_floor: float = RULES["web_min"],
                 inside: np.ndarray | None = None) -> dict:
    """Stroke widths (2 × inscribed radius on the centre line, away from the stroke ends), the share of
    stroke area narrower than `stroke_floor` (what an opening with that disc removes) and the metal webs
    between strokes narrower than `web_floor` (what a closing with that disc adds inside the face)."""
    from skimage.morphology import skeletonize
    if not mask.any():
        return {"area_mm2": 0.0}
    dt = ndi.distance_transform_edt(mask) * pitch
    sk = skeletonize(mask)
    ends = sk & (ndi.convolve(sk.astype(int), np.ones((3, 3), int), mode="constant") == 2)
    far = ndi.distance_transform_edt(~ends) * pitch > dt.max() if ends.any() else np.ones_like(sk)
    sel = sk & (ndi.distance_transform_edt(~ends) * pitch > 2 * dt) if ends.any() else sk
    w = 2 * dt[sel if sel.any() else sk] + pitch
    del far
    # a disc of (2r + 1) cells ≈ the floor, to the grid's resolution (one cell)
    r = max(1, int(round((stroke_floor / pitch - 1) / 2)))
    thin = mask & ~ndi.binary_opening(mask, structure=_disk(r))
    rw = max(1, int(round((web_floor / pitch - 1) / 2)))
    web = ndi.binary_closing(mask, structure=_disk(rw), border_value=0) & ~mask
    if inside is not None:
        web &= inside
    return {"area_mm2": round(float(mask.sum() * pitch ** 2), 3), "components": int(ndi.label(mask)[1]),
            "stroke_width_mm": {"p5": round(float(np.percentile(w, 5)), 3), "p50": round(float(np.median(w)), 3)},
            f"thin_fraction_below_{stroke_floor}": round(float(thin.sum() / mask.sum()), 4),
            f"web_area_below_{web_floor}_mm2": round(float(web.sum() * pitch ** 2), 3)}


# --- Lettering ------------------------------------------------------------------------------------

def _font(font=None):
    from matplotlib.font_manager import FontProperties
    f = dict(DEFAULT_FONT, **(font or {}))
    return FontProperties(family=f["family"], weight=f["weight"])


def _need_glyph(ch: str, fp) -> None:
    """Raises when the font would draw its empty box for `ch`."""
    from matplotlib.font_manager import findfont, get_font
    path = findfont(fp)
    if not get_font(path).get_char_index(ord(ch)):
        raise text_shape.LetteringError(f"lettering, glyph: the font {Path(path).name} has no {ch!r} (U+{ord(ch):04X})")


_GLYPH_CACHE: dict = {}


def glyph(ch: str, font=None):
    """Glyph outline rings at cap height 1 (baseline y = 0, left bearing x = 0) and its advance. `ch` is one part of
    text_shape.units: a character, or a joined piece of Arabic (shaped by HarfBuzz in its own font)."""
    from matplotlib.textpath import TextPath
    key = (ch, tuple(sorted((font or {}).items())))
    if key in _GLYPH_CACHE:
        return _GLYPH_CACHE[key]
    fp = _font(font)
    cap = TextPath((0, 0), "H", size=1.0, prop=fp).get_extents().height
    if ch == " ":
        out = ([], 0.38)
    elif text_shape.is_arabic(ch):
        cs = text_shape.shape(ch).outline
        x0, _, x1, _ = cs.bounds()
        out = ([np.asarray(p) - [x0, 0] for p in cs.to_polygons()], float(x1 - x0))
    else:
        _need_glyph(ch, fp)
        tp = TextPath((0, 0), ch, size=1.0 / cap, prop=fp)
        rings = [np.asarray(p, float) for p in tp.to_polygons() if len(p) >= 3]
        ext = tp.get_extents()
        x0 = ext.x0
        rings = [r - [x0, 0] for r in rings]
        out = (rings, float(ext.width))
    _GLYPH_CACHE[key] = out
    return out


def _glyph_grid(rings, adv: float, margin: float, res: int) -> Grid:
    """The raster a glyph's centre line is found on: -0.4 to 1.4 cap heights, more for deep tails and high accents."""
    y = np.concatenate([r[:, 1] for r in rings])
    down = max(0, math.ceil((-0.4 - (y.min() - margin)) * res)) / res
    up = max(0, math.ceil((y.max() + margin - 1.4) * res)) / res
    return Grid([-margin, -0.4 - down], [adv + margin, 1.4 + up], 1.0 / res)


def _prune(sk: np.ndarray, length: int) -> np.ndarray:
    """Remove skeleton spurs shorter than `length` px that end at a junction (serif nubs, noise)."""
    sk = sk.copy()
    K = np.ones((3, 3), int)
    for _ in range(3):
        nb = ndi.convolve(sk.astype(int), K, mode="constant") - sk
        ends = np.argwhere(sk & (nb == 1))
        removed = False
        for e in ends:
            path, cur, prev = [tuple(e)], tuple(e), None
            while len(path) <= length:
                i, j = cur
                nbrs = [(i + di, j + dj) for di in (-1, 0, 1) for dj in (-1, 0, 1)
                        if (di or dj) and 0 <= i + di < sk.shape[0] and 0 <= j + dj < sk.shape[1] and sk[i + di, j + dj]]
                nxt = [p for p in nbrs if p != prev and p not in path]
                if len(nbrs) >= 3 or len(nxt) != 1:
                    break
                prev, cur = cur, nxt[0]
                path.append(cur)
            i, j = cur
            deg = sk[max(0, i - 1):i + 2, max(0, j - 1):j + 2].sum() - 1
            if len(path) <= length and deg >= 3:
                for p in path[:-1]:
                    sk[p] = False
                removed = True
        if not removed:
            break
    return sk


def glyph_monoline(ch: str, font=None, width: float = 0.26, res: int = 160):
    """Single-stroke version of a glyph at cap height 1: the outline's centre line (skeleton, spurs
    pruned) swept to a uniform stroke `width` (fraction of cap height), as CNC engraving fonts are.
    Uniform strokes are what survive casting: an outline font's hairlines would be 0.05–0.1 mm. Arabic keeps its
    outline (thick and thin are part of the letter forms, a dot has no centre line) with every stroke at least `width`."""
    from skimage.morphology import skeletonize
    key = ("mono", ch, tuple(sorted((font or {}).items())), round(width, 4), res)
    if key in _GLYPH_CACHE:
        return _GLYPH_CACHE[key]
    rings, adv = glyph(ch, font)
    if not rings:
        out = ([], adv)
    else:
        g = _glyph_grid(rings, adv, width, res)
        full = _raster(rings, g)
        sk = _prune(skeletonize(full), int(0.12 * res))
        m = ndi.distance_transform_edt(~sk) <= width / 2 * res
        if text_shape.is_arabic(ch):
            m |= full
        out = (mask_to_rings(m, g, simplify=0.004), adv)
    _GLYPH_CACHE[key] = out
    return out


def glyph_centreline(ch: str, font=None, res: int = 160, spacing: float = 0.02) -> np.ndarray:
    """The outline's centre line at cap height 1 (skeleton, serif spurs pruned), as points about `spacing`
    apart: what a stroke of any width shares with the font, so a fit on it does not care how thick the photo's
    strokes came back (fit_text metric="centreline")."""
    from skimage.morphology import skeletonize
    key = ("centre", ch, tuple(sorted((font or {}).items())), res, spacing)
    if key in _GLYPH_CACHE:
        return _GLYPH_CACHE[key]
    rings, adv = glyph(ch, font)
    out = np.zeros((0, 2))
    if rings:
        g = _glyph_grid(rings, adv, 0.1, res)
        sk = _prune(skeletonize(_raster(rings, g)), int(0.12 * res))
        i, j = np.nonzero(sk)
        P = g.lo + (np.stack([j, i], 1) + 0.5) * g.pitch
        _, keep = np.unique(np.round(P / spacing).astype(int), axis=0, return_index=True)
        out = P[np.sort(keep)]
    _GLYPH_CACHE[key] = out
    return out


def _rings_closer(ra, rb, gap: float) -> bool:
    """True when two glyphs' outlines come closer than `gap` (mm)."""
    ca, cb = cross_section(ra), cross_section(rb)
    return (ca.offset(gap / 2, m3d.JoinType.Round) ^ cb.offset(gap / 2, m3d.JoinType.Round)).area() > 1e-6


@dataclass
class TextLayout:
    """Text set on an arc around (cx, cy) (baseline radius r, centred at angle theta, glyph tops
    outward = 'outer' or inward = 'inner'), or on a line (cx, cy = centre, theta = direction).
    stroke: uniform stroke width in mm (monoline engraving lettering); None draws the font outline.
    The text is set from its text_shape.units: Latin letter by letter, Arabic in joined pieces from right to left."""
    text: str
    kind: str  # "arc" | "line"
    cx: float
    cy: float
    r: float
    theta: float
    height: float
    side: str = "outer"
    tracking: float = 0.12
    font: dict = field(default_factory=dict)
    score: float = 0.0
    stroke: float | None = None
    offsets: list | None = None  # per-unit shift along the path (mm): hand-spaced lettering
    space_max: float | None = None  # cap on how much space() may lengthen the word in total (mm)
    spaced: float = 0.0  # how much space() has lengthened it so far, over all its calls

    @property
    def units(self) -> list[str]:
        """The parts the line is set from, in the order they stand on the piece (left to right)."""
        return [u for u, _ in text_shape.units(self.text)]

    def _glyph(self, ch):
        if self.stroke:
            return glyph_monoline(ch, self.font, self.stroke / self.height)
        return glyph(ch, self.font)

    def glyph_frames(self):
        """Per glyph: (char, origin uv of its baseline centre, x axis, y axis (up), advance)."""
        # the same spacing for the outline (fit) and the monoline (build) version, so the letters stay where
        # the photo has them; the monoline's thinner strokes widen the gaps (measured after the build)
        trk = self.tracking * self.height
        units = self.units
        adv = [glyph(ch, self.font)[1] * self.height + trk for ch in units]
        total = sum(adv) - trk
        out, s = [], -total / 2
        offs = self.offsets or [0.0] * len(units)
        for ch, a, off in zip(units, adv, offs):
            mid = s + (a - trk) / 2 + off
            s += a
            if self.kind == "line":
                d = np.array([math.cos(self.theta), math.sin(self.theta)])
                nrm = np.array([-d[1], d[0]])
                o = np.array([self.cx, self.cy]) + mid * d - 0.5 * self.height * nrm
                out.append((ch, o, d, nrm, a))
            else:
                # arc: walking along the text turns clockwise for glyphs standing outward (top arc),
                # anticlockwise for glyphs hanging inward (bottom arc)
                sgn = -1.0 if self.side == "outer" else 1.0
                ang = self.theta + sgn * mid / self.r
                rad = np.array([math.cos(ang), math.sin(ang)])
                tan = sgn * np.array([-rad[1], rad[0]])
                up = rad if self.side == "outer" else -rad
                o = np.array([self.cx, self.cy]) + self.r * rad
                out.append((ch, o, tan, up, a))
        return out

    def _place(self, r, w, o, x, y):
        """Glyph-local points (cap height 1, left bearing 0, advance w) into uv through the glyph's frame."""
        p = r * self.height
        p = p - [w * self.height / 2, 0]
        if self.kind == "arc":
            sgn = -1.0 if self.side == "outer" else 1.0
            ang0 = math.atan2(o[1] - self.cy, o[0] - self.cx)
            rr = self.r + (p[:, 1] if self.side == "outer" else -p[:, 1])
            ang = ang0 + sgn * p[:, 0] / self.r
            return np.stack([self.cx + rr * np.cos(ang), self.cy + rr * np.sin(ang)], 1)
        return o + p[:, :1] * x + p[:, 1:2] * y

    def glyph_rings(self):
        """Rings in uv per glyph (each glyph mapped through its frame; arcs bend it per point)."""
        out = []
        for ch, o, x, y, _ in self.glyph_frames():
            rs, w = self._glyph(ch)
            out.append([self._place(r, w, o, x, y) for r in rs])
        return out

    def centreline(self) -> np.ndarray:
        """The font outline's centre-line points in uv (glyph_centreline through each glyph's frame)."""
        pts = [self._place(c, glyph(ch, self.font)[1], o, x, y)
               for ch, o, x, y, _ in self.glyph_frames() for c in [glyph_centreline(ch, self.font)] if len(c)]
        return np.concatenate(pts) if pts else np.zeros((0, 2))

    def rings(self, grow: float = 0.0):
        """All glyph rings in uv."""
        out = [r for g in self.glyph_rings() for r in g]
        if grow:
            cs = cross_section(out).offset(grow, m3d.JoinType.Round)
            return [np.asarray(p) for p in cs.to_polygons()]
        return out

    def space(self, gap: float, step: float = 0.02, max_shift: float | None = None) -> float:
        """Move glyphs apart along the path until every neighbouring pair is ≥ `gap` apart (a metal web
        between two cuts no narrower than they are deep). Letters on an arc crowd at their feet. Returns
        the largest shift (mm); the text stays centred. With `max_shift` (or the layout's `space_max`) the
        word is lengthened by at most that much in total, so a crowded arc word stays in its sector;
        min_gap() then tells how wide the webs really are. Without either, each pass is capped at 0.6."""
        units = self.units
        self.offsets = list(self.offsets or [0.0] * len(units))
        idx = [k for k, ch in enumerate(units) if ch != " "]
        total = max_shift if max_shift is not None else self.space_max
        for _ in range(int(0.6 / step) if total is None else 100_000):
            gr = self.glyph_rings()
            crowded = [b for a, b in zip(idx[:-1], idx[1:]) if _rings_closer(gr[a], gr[b], gap)]
            if not crowded or (total is not None and self.spaced + step * len(crowded) > total + 1e-9):
                break
            for b in crowded:
                for k in range(b, len(units)):
                    self.offsets[k] += step
            self.spaced += step * len(crowded)
        mean = float(np.mean(self.offsets))
        self.offsets = [o - mean for o in self.offsets]
        return float(np.ptp(self.offsets)) if self.offsets else 0.0

    def min_gap(self, upto: float, tol: float = 0.01) -> float:
        """The narrowest web between neighbouring glyphs (mm), searched up to `upto`."""
        gr = self.glyph_rings()
        idx = [k for k, ch in enumerate(self.units) if ch != " "]
        pairs = list(zip(idx[:-1], idx[1:]))

        def closer(g):
            return any(_rings_closer(gr[a], gr[b], g) for a, b in pairs)

        if not closer(upto):
            return upto
        lo, hi = 0.0, upto
        while hi - lo > tol:
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if closer(mid) else (mid, hi)
        return lo

    def to_json(self) -> dict:
        return {"text": self.text, "kind": self.kind, "cx": round(self.cx, 3), "cy": round(self.cy, 3),
                "r": round(self.r, 3), "theta_deg": round(math.degrees(self.theta), 2), "height": round(self.height, 3),
                "side": self.side, "tracking": round(self.tracking, 3), "font": dict(DEFAULT_FONT, **self.font),
                "stroke": self.stroke, "score": round(self.score, 3),
                "offsets": None if not self.offsets else [round(float(o), 3) for o in self.offsets]}


X_HEIGHT = 0.73  # DejaVu Serif's x-height over its cap height: small letters stack the same three strokes in less


def letter_stroke(height: float, text: str = "") -> float:
    """Monoline stroke for a cap height: 0.2 × the letters' height (a bold engraving face) within 0.25 (the floor) and
    0.4. A text with small letters or Arabic counts by its small letters' height, or their eyes would close."""
    small = any(c.islower() or text_shape.is_arabic(c) for c in text)
    return float(min(0.4, max(RULES["stroke_min"], 0.2 * height * (X_HEIGHT if small else 1.0))))


def letter_web(height: float, stroke: float) -> float:
    """The narrowest metal inside a letter: E, S and B stack three strokes and two gaps in one cap height."""
    return (height - 3 * stroke) / 2


def _dice(a, b):
    return 2 * (a & b).sum() / max(1, a.sum() + b.sum())


class CentrelineScore:
    """A stroke-width-free fit score: the truncated two-way chamfer between the layout's centre line
    (TextLayout.centreline) and the skeleton of the photo strokes, as 1 − mean distance / tau (1 = on top).
    Dice on the stroke mask follows the strokes' AREA, so the cap follows how thick they came back: fat or soft
    strokes fit up to 0.2 mm too big at cap 1.10 (engine/test_fit_score.py). A skeleton stays where it is under a
    dilation or a blur. w_cover weighs the photo skeleton the layout leaves uncovered against layout over no
    stroke (a hairline the melt lost): 0.85 over 5 stroke conditions × 3 seeds (FINE_DETAIL.md §8). A word that
    came back as specks (the faint synthetic FELL) has no size to recover; fit_words' anchor band covers that."""

    def __init__(self, target: np.ndarray, grid: Grid, tau: float = 0.25, w_cover: float = 0.85, prune_mm: float = 0.1):
        from skimage.morphology import skeletonize
        sk = _prune(skeletonize(target), max(2, round(prune_mm / grid.pitch)))
        U, V = grid.centres()
        self.T = np.stack([U[sk], V[sk]], 1)
        self.dt = ndi.distance_transform_edt(~sk) * grid.pitch
        self.grid, self.tau, self.w_cover = grid, float(tau), float(w_cover)

    def widened(self, f: float) -> CentrelineScore:
        out = copy.copy(self)
        out.tau = f * self.tau
        return out

    def __call__(self, lay: TextLayout) -> float:
        L = lay.centreline()
        if not len(L) or not len(self.T):
            return 0.0
        g, tau = self.grid, self.tau
        px = g.to_px(L)
        inside = (px[:, 0] >= 0) & (px[:, 1] >= 0) & (px[:, 0] < g.shape[1]) & (px[:, 1] < g.shape[0])
        i, j = g.index(L[:, 0], L[:, 1])
        d_lt = np.where(inside, np.minimum(self.dt[i, j], tau), tau)
        d_tl = np.minimum(cKDTree(L).query(self.T, distance_upper_bound=tau)[0], tau)
        w = self.w_cover
        return float(1.0 - ((1 - w) * d_lt.mean() + w * d_tl.mean()) / tau)


def _centre_line(mask: np.ndarray):
    """(distance to the background in cells, the strokes' centre line away from the stroke ends): where the
    inscribed radius is the stroke's half-width (stroke_stats' rule). A 3 × 3 local maximum of the distance would
    also take a soft stroke's ragged edge and bias a median stroke low (a blurred border line then passes as a
    letter, test_letter_mask)."""
    from skimage.morphology import skeletonize
    dt = ndi.distance_transform_edt(mask)
    sk = skeletonize(mask)
    ends = sk & (ndi.convolve(sk.astype(int), np.ones((3, 3), int), mode="constant") == 2)
    sel = sk & (ndi.distance_transform_edt(~ends) > 2 * dt) if ends.any() else sk
    return dt, sel


def split_thin(target: np.ndarray, thin: float = 0.5):
    """Label `target`'s strokes with hairlines cut off: an opening by a disc of radius `thin` × the median stroke
    half-width (on the strokes' medial ridge) keeps every stroke wider than that disc; each stroke pixel the opening
    removed goes back to the nearest kept component when it lies within the disc's reach of it (letter corners,
    serif tips), and is dropped otherwise (a hairline frame, a scratch). Two letters joined by a neck thinner than
    the disc come apart. Returns (labels, n) like ndimage.label; plain labels when the strokes are too thin (under
    2 px) to resolve a hairline."""
    st = np.ones((3, 3), bool)
    dt, ridge = _centre_line(target)
    r = thin * float(np.median(dt[ridge])) if ridge.any() else 0.0
    if r < 1.0:
        return ndi.label(target, structure=st)
    k = int(math.ceil(r))
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    opened = ndi.binary_opening(target, yy ** 2 + xx ** 2 <= r * r)
    seeds, n = ndi.label(opened, structure=st)
    if n == 0:
        return ndi.label(target, structure=st)
    d, (iy, ix) = ndi.distance_transform_edt(~opened, return_indices=True)
    lab = np.where(target & (d <= r + 1.0), seeds[iy, ix], 0)
    return lab, n


def word_length(text: str, font=None, tracking: float = 0.12) -> float:
    """The word's length in caps as TextLayout sets it (advances plus tracking between letters)."""
    units = [u for u, _ in text_shape.units(text)]
    return float(sum(glyph(u, font)[1] for u in units) + tracking * max(0, len(units) - 1))


def letter_mask(target: np.ndarray, grid: Grid, kind: str = "line", centre=None, direction_deg: float | None = None,
                ratio: float = 1.45, mid_tol: float = 0.35, min_mm2: float = 0.02, dash: float = 2.0,
                gap: float = 0.9, margin: float = 0.15,
                sparse_len: float = 2.0, sparse_fill: float = 0.3, thin: float = 0.5,
                part_in: float = 0.5, length: float | None = None, fill: float = 0.8, over: float = 1.15,
                long_gap: float = 2.0, info: dict | None = None) -> np.ndarray:
    """The word's own strokes in a reader's band. On a real face the band also holds motif strokes (CB13's crowns,
    Stark's shield border), and a score that rewards covering the photo's strokes grows the word onto them
    (FINE_DETAIL.md §8). Inscriptions are capitals, so nearly every letter (or run of touching letters) is one
    connected component as tall as the cap and centred on the same line: across the reading direction for a line,
    radially about `centre` for an arc. Components under `min_mm2` (specks) or less than `dash` × their stroke
    width tall (a border line seen along its length, a dot) or more than `sparse_len` × their height long and
    under `sparse_fill` full (a frame round the word) are left out; of the rest, the letters are the
    largest set (by area) whose heights lie within `ratio` of one cap and whose mid-heights lie within
    `mid_tol` × cap of one line, and of those the heaviest run along the reading direction with no gap wider
    than `gap` × cap. A border fragment, a spike or an emblem fails one of the three. Every component wholly
    inside that run's band (grown by `margin` × cap) and chained to it by gaps ≤ `gap` × cap is then kept too:
    letters the stroke threshold broke into pieces. A component reaching out of the band with at least `part_in` of
    its strokes inside it gives back its in-band part, less the reading positions where its strokes leave the band:
    a letter fused with a frame bar across the word's end (Stark's shield) comes back without the bar. Before labelling, hairlines thinner than `thin` × the
    median stroke are cut off (split_thin): a frame's side line joined to the letters would otherwise make the whole
    band one component. `length` (the word's length in caps at the font's spacing, word_length; None leaves it out):
    a word whose letters the photo shows faintly breaks into runs with gaps wider than `gap` × cap (CB13's SECRET:
    its last two letters sit 1.2 cap past the rest, so the run held 4 of its 6 letters and the fit squeezed the
    word onto them at 0.83). While the run is shorter than `fill` × the word's length, the nearer neighbouring run
    with a gap ≤ `long_gap` × cap joins it, unless that makes it longer than `over` × the word's length (a border
    segment off the end of a full word stays out).
    Scale-free: no fit comes first, so clutter that drags a fit cannot drag the cleaning.
    Returns `target` when nothing qualifies. `info` (a dict) receives "cap_mm", the kept letters' median height."""
    lab, n = split_thin(target, thin) if thin else ndi.label(target, structure=np.ones((3, 3), bool))
    raw, target = target, lab > 0
    if n < 2:
        return raw
    U, V = grid.centres()
    idx = np.arange(1, n + 1)
    area = ndi.sum(target, lab, idx) * grid.pitch ** 2
    dt, ridge = _centre_line(target)
    dt = dt * grid.pitch
    # the stroke on the centre line: a melted letter is a fat blob whose WIDEST stroke is half the cap (Stark run
    # 17), so the widest stroke would call it a dash; the median along its centre line is its typical stroke
    sw = 2 * np.asarray(ndi.median(dt, np.where(ridge, lab, 0), idx), float)
    sw = np.where(np.isfinite(sw), sw, 2 * np.asarray(ndi.maximum(dt, lab, idx)))
    keep = target
    for _ in range(2):  # the second pass takes the reading direction from the kept strokes
        if kind == "arc":
            cx, cy = centre if centre is not None else (U[keep].mean(), V[keep].mean())
            h = np.hypot(U - cx, V - cy)
        else:
            if direction_deg is not None:
                d = np.radians(direction_deg)
                ax = np.array([math.cos(d), math.sin(d)])
            else:
                P = np.stack([U[keep], V[keep]], 1)
                ax = np.linalg.eigh(np.cov((P - P.mean(0)).T))[1][:, 1]
            h = -U * ax[1] + V * ax[0]  # across the reading direction
        hi, lo = ndi.maximum(h, lab, idx), ndi.minimum(h, lab, idx)
        hts, mid = hi - lo + grid.pitch, (hi + lo) / 2
        width = area / np.maximum(hts, grid.pitch)  # a mean width along the height: ≥ the stroke for a letter
        ok = (area >= min_mm2) & (hts >= dash * np.minimum(sw, width))
        if kind == "arc":
            th = np.arctan2(V - cy, U - cx)
            th0 = math.atan2(np.sin(th[keep]).mean(), np.cos(th[keep]).mean())
            s_ = np.angle(np.exp(1j * (th - th0))) * float(np.median(h[keep]))  # arc length about the word's middle
        else:
            s_ = U * ax[0] + V * ax[1]
        a0, a1 = ndi.minimum(s_, lab, idx), ndi.maximum(s_, lab, idx)
        # a frame round the word ('[' of a shield: two bars and a side) can have a letter's height and line, but it
        # is long and nearly empty; touching letters fill their box (Stark run 15, out/stark_letters.png)
        sparse = (a1 - a0 > sparse_len * hts) & (area < sparse_fill * (a1 - a0 + grid.pitch) * hts)
        ok &= ~sparse
        cand = np.flatnonzero(ok)
        if len(cand) < 2:
            if info is not None and len(cand):  # one letter-like piece: its height is still the word's cap
                info["cap_mm"] = float(hts[cand[0]])
            return raw
        best, sel = -1.0, None
        for i in cand:
            m = ok & (np.abs(np.log(hts / hts[i])) <= math.log(ratio)) & (np.abs(mid - mid[i]) <= mid_tol * hts[i])
            if area[m].sum() > best:
                best, sel = float(area[m].sum()), m
        # one word is one run along the reading direction: split the set where the gap between neighbours exceeds
        # gap × cap (a border segment off the word's end has a letter's height and line) and keep the heaviest run
        cap = float(np.median(hts[sel]))
        order = np.flatnonzero(sel)[np.argsort(a0[sel])]
        runs, cur, end = [], [order[0]], a1[order[0]]
        for i in order[1:]:
            if a0[i] - end > gap * cap:
                runs.append(cur)
                cur = []
            cur.append(i)
            end = max(end, a1[i])
        runs.append(cur)
        k0 = k1 = max(range(len(runs)), key=lambda j: area[runs[j]].sum())
        if length:
            span = lambda j0, j1: max(a1[i] for r in runs[j0:j1 + 1] for i in r) - min(a0[i] for i in runs[j0])
            while span(k0, k1) < fill * length * cap:
                gaps = []
                if k0 > 0:
                    gaps.append((min(a0[i] for i in runs[k0]) - max(a1[i] for i in runs[k0 - 1]), k0 - 1, k1))
                if k1 < len(runs) - 1:
                    gaps.append((min(a0[i] for i in runs[k1 + 1]) - max(a1[i] for i in runs[k1]), k0, k1 + 1))
                gaps = [x for x in gaps if x[0] <= long_gap * cap and span(x[1], x[2]) <= over * length * cap]
                if not gaps:
                    break
                _, k0, k1 = min(gaps)
        run = np.array([i for r in runs[k0:k1 + 1] for i in r])
        # the word's band (cap line to baseline, grown by `margin` × cap) takes back every component wholly inside
        # it that the run reaches with gaps ≤ `gap` × cap: a letter the threshold broke into pieces, a serif
        m = margin * cap
        b0, b1 = np.median(lo[run]) - m, np.median(hi[run]) + m
        band = (lo >= b0) & (hi <= b1) & ~sparse
        inb = target & (h >= b0) & (h <= b1)
        part = ~band & ~sparse & (ndi.sum(inb, lab, idx) >= part_in * ndi.sum(target, lab, idx))
        inside = np.zeros(n, bool)
        inside[run] = True
        s0, s1 = a0[run].min(), a1[run].max()
        while True:
            add = band & ~inside & (a0 <= s1 + gap * cap) & (a1 >= s0 - gap * cap)
            if not add.any():
                break
            inside |= add
            s0, s1 = min(s0, a0[add].min()), max(s1, a1[add].max())
        part &= ~inside & (a0 <= s1 + gap * cap) & (a1 >= s0 - gap * cap)
        new = np.isin(lab, idx[inside])
        for i in idx[part]:  # its in-band part, less the reading positions where its ink leaves the band (a bar)
            c = lab == i
            out = np.round(s_[c & ~inb] / grid.pitch)
            new |= c & inb & ~np.isin(np.round(s_ / grid.pitch), np.concatenate([out - 1, out, out + 1]))
        if not new.any():
            return raw
        keep = new
        if info is not None:
            info["cap_mm"] = float(cap)
    return keep


def fit_text(text: str, target: np.ndarray, grid: Grid, kind: str = "arc", centre=None, font=None,
             sides=("outer", "inner"), heights=None, exclude=None, stroke=None, n_refine: int = 2,
             direction_deg: float | None = None, height: float | None = None,
             metric: str = "dice", score_kw: dict | None = None) -> TextLayout:
    """Lay `text` so its raster best matches the photo stroke mask `target` (Dice). Arc: centre, baseline
    radius, mid angle, cap height, side and tracking; line: centre, direction and cap height.
    stroke: monoline stroke width in mm (default letter_stroke of the cap height).
    direction_deg: line layouts only, the reading direction in uv (0 = along +u, −90 = along −v), when the
    reading recorded it; otherwise both directions of the strokes' main axis are tried.
    height: pin the cap height (mm) instead of fitting it: the shared cap of the words on one face (fit_words).
    metric: "dice" (outline raster against the stroke mask) or "centreline" (CentrelineScore: the font's centre
    line against the strokes' skeleton, blind to stroke width; the coarse search uses a wider tau) or "cleaned"
    (letter_mask keeps the letter-sized strokes, the centre line sizes the word on those; score_kw["clean"]
    holds letter_mask's arguments).
    A coarse search on a blurred target, then Nelder–Mead on the exact target from the best `n_refine`
    starts of EACH orientation (side / direction): text and its upside-down, reversed twin can score alike
    on the blurred target (S, O, D are near-symmetric); the refined score decides. The fit compares the
    font's OUTLINE with the photo (photo letters are outline letters; serifs and stems tell the orientation);
    the returned layout carries the monoline stroke the engraving is built with."""
    font = font or {}

    def stroke_for(h):
        return stroke or letter_stroke(h, text)

    U, V = grid.centres()
    tgt = target & (~exclude if exclude is not None else True)
    if not tgt.any():
        raise ValueError("no strokes to fit the text to")
    if metric == "cleaned":  # letter_mask drops the strokes that are not letters, the centre line sizes the word
        ck = {"length": word_length(text, font), **(score_kw or {}).get("clean", {})}
        info = {}
        clean = letter_mask(tgt, grid, kind, centre, direction_deg, info=info, **ck)
        lay = fit_text(text, clean, grid, kind, centre, font, sides, heights, None, stroke, n_refine, direction_deg,
                       height, metric="centreline", score_kw={k: v for k, v in (score_kw or {}).items() if k != "clean"})
        lay.kept_frac, lay.clean_fallback = float(clean.sum() / tgt.sum()), False
        if height is None and lay.height < RULES["clean_cap_min"] * info.get("cap_mm", 0.0):
            # a faint word (Stark's FELL, run 18): too few letters came back to size it on, and the word was
            # squeezed onto them (0.35 against letters ≈ 0.75 tall). The Dice fit of the whole band is the better guess.
            kept = lay.kept_frac
            lay = fit_text(text, target, grid, kind, centre, font, sides, heights, exclude, stroke, n_refine,
                           direction_deg, height, metric="dice")
            lay.kept_frac, lay.clean_fallback = kept, True
        return lay
    if centre is None:
        centre = (float(U[tgt].mean()), float(V[tgt].mean()))
    if height is not None:
        heights = [float(height)]
    if metric == "centreline":
        fine = CentrelineScore(tgt, grid, **(score_kw or {}))
        blur = fine.widened(2.5)  # the same skeleton, tolerant for the coarse search

        def score(lay, t=blur):
            return (fine if t is tgt else t)(lay)
    elif metric == "dice":
        blur = ndi.gaussian_filter(tgt.astype(float), 2.0) > 0.15  # tolerant target for the coarse search

        def score(lay, t=blur):
            return _dice(_raster(lay.rings(), grid), t)
    else:
        raise ValueError("metric must be 'dice', 'centreline' or 'cleaned'")

    coarse = {}  # orientation → [(score, layout)]
    cx, cy = centre
    if kind == "arc":
        rr = np.hypot(U - cx, V - cy)
        rad = rr[tgt]
        lo_r, hi_r = np.percentile(rad, 10), np.percentile(rad, 90)
        hs = heights or np.linspace(0.6, 0.95, 4) * max(0.3, hi_r - lo_r)
        for h in hs:
            for side in sides:
                r0 = lo_r if side == "outer" else hi_r
                for th in np.radians(np.arange(0, 360, 6)):
                    lay = TextLayout(text, "arc", cx, cy, float(r0), float(th), float(h), side, 0.12, font)
                    coarse.setdefault(side, []).append((score(lay), lay))
        names = ("cx", "cy", "r", "theta", "height", "tracking")
        steps = [0.2, 0.2, 0.2, math.radians(4), 0.1, 0.05]
    else:
        pts = np.stack([U[tgt], V[tgt]], 1)
        evals, evecs = np.linalg.eigh(np.cov((pts - pts.mean(0)).T))
        d = evecs[:, 1]
        h0 = 4 * math.sqrt(max(evals[0], 1e-6))
        ths = (math.atan2(d[1], d[0]), math.atan2(-d[1], -d[0]))
        if direction_deg is not None:  # the reader saw which way the text runs (uv, +v up)
            ths = (math.radians(direction_deg),)
        for k, th0 in enumerate(ths):
            for h in (heights or [h0 * f for f in (0.7, 0.85, 1.0)]):
                lay = TextLayout(text, "line", cx, cy, 0.0, th0, float(h), "outer", 0.12, font)
                coarse.setdefault(k, []).append((score(lay), lay))
        names = ("cx", "cy", "theta", "height", "tracking")
        steps = [0.2, 0.2, math.radians(3), 0.1, 0.05]
    if height is not None:  # pinned: the simplex leaves the cap height out
        steps = [st for k, st in zip(names, steps) if k != "height"]
        names = tuple(k for k in names if k != "height")
    steps = np.array(steps)

    def make(x, x0):
        kw = {k: float(v) for k, v in zip(names, x)}
        h = float(height) if height is not None else max(0.3, kw["height"])
        return TextLayout(text, kind, kw.get("cx", x0.cx), kw.get("cy", x0.cy), kw.get("r", x0.r), kw["theta"],
                          h, x0.side, min(0.6, max(-0.1, kw["tracking"])), font)

    best = None
    for cands in coarse.values():
        for _, x0 in sorted(cands, key=lambda c: -c[0])[:n_refine]:
            xs = np.array([getattr(x0, k) for k in names], float)
            r = minimize(lambda x, x0=x0: -score(make(x, x0), tgt), xs, method="Nelder-Mead",
                         options={"maxiter": 300, "xatol": 1e-3, "fatol": 1e-4,
                                  "initial_simplex": xs + np.vstack([np.zeros(len(xs)), np.diag(steps)])})
            lay = make(r.x, x0)
            sc = _refine_glyphs(lay, lambda la: score(la, tgt))
            if best is None or -sc < best[0]:
                best = (-sc, lay)
    lay = best[1]
    lay.score = float(-best[0])
    lay.stroke = stroke_for(lay.height)
    return lay


def _refine_glyphs(lay: TextLayout, score, span: float = 0.35, steps: int = 7, passes: int = 2) -> float:
    """Shift each glyph along the path (±span × cap height) where it best matches: hand-cut lettering is
    not evenly spaced. Changes lay.offsets in place; returns the final score."""
    units = lay.units
    lay.offsets = list(lay.offsets or [0.0] * len(units))
    best = score(lay)
    for _ in range(passes):
        for k, ch in enumerate(units):
            if ch == " ":
                continue
            base = lay.offsets[k]
            for d in np.linspace(-span, span, steps) * lay.height:
                lay.offsets[k] = base + d
                sc = score(lay)
                if sc > best + 1e-6:
                    best, base = sc, base + d
            lay.offsets[k] = base
    return best


def fit_words(words: list[dict], grid: Grid, shared: bool = True, metric: str = "dice") -> tuple[list[TextLayout], dict]:
    """Fit the words that share one face with the cap heights a designer gives an inscription.
    words: per word the fit_text arguments (text, target, kind, centre, sides, direction_deg, font, exclude).
    Each word is first fitted freely. A word whose strokes are faint after melting fits too small (Stark's FELL,
    0.66 against 0.95) or wanders to any size (a faint synthetic FELL: 4.1 against 1.1), so the cap comes from the
    ANCHOR, the word whose free fit is best supported (glyphs × Dice). Every other word keeps its free cap when
    that lies within RULES["secondary_cap"] × the anchor's (a second line is set at the anchor's size or a little
    smaller: Stark's FELL is 0.84 × WINTER on the designer file), and is otherwise refitted with its cap pinned to
    the nearer end of that band. Pinning every word to the anchor's cap read FELL as EELL on Stark (run 9).
    shared=False keeps the free fits. metric: fit_text's score ("centreline" is blind to stroke width).
    Returns (layouts, report)."""
    def fit(w, **kw):
        args = {k: w[k] for k in ("kind", "centre", "sides", "direction_deg", "font", "exclude") if k in w}
        return fit_text(w["text"], w["target"], grid, metric=metric, **args, **kw)

    free = [fit(w) for w in words]
    rep = {"free_heights": [round(la.height, 3) for la in free], "free_scores": [round(la.score, 3) for la in free]}
    if metric == "cleaned":  # which words were too faint to clean and fell back to Dice
        rep["clean_fallback"] = [bool(getattr(la, "clean_fallback", False)) for la in free]
    if not shared or len(words) < 2:
        rep["shared_height"] = None
        return free, rep
    support = [max(1, len(w["text"].replace(" ", ""))) * la.score for w, la in zip(words, free)]
    k = int(np.argmax(support))
    h = free[k].height
    lo, hi = (f * h for f in RULES["secondary_cap"])
    lays = [la if i == k or lo - 1e-9 <= la.height <= hi + 1e-9 else fit(w, height=min(hi, max(lo, la.height)))
            for i, (w, la) in enumerate(zip(words, free))]
    rep.update({"shared_height": round(h, 3), "anchor": words[k]["text"], "band": [round(lo, 3), round(hi, 3)],
                "heights": [round(la.height, 3) for la in lays],
                "support": [round(x, 3) for x in support], "scores": [round(la.score, 3) for la in lays]})
    return lays, rep


INK_TOL = 0.08       # mm a stroke's edge may be off its place in a reading (two 0.025 cells and the edge rounding)
INK_SPOT = 0.02      # mm² of missing or extra metal that makes another letter (a 0.25 dot is 0.05)


def ink_match(built: np.ndarray, target: np.ndarray, pitch: float, allowed: np.ndarray | None = None) -> dict:
    """Compares strokes measured on a piece with the strokes that should be there. `allowed`: cells where extra metal
    is no fault (joints, bail eyes). iou: overlap; missing / extra: the largest spot (mm²) of target without metal and
    of metal without target, more than INK_TOL from the other. ok: no such spot of INK_SPOT, so an absent dot, a cut
    bar (F for E) or a closed eye is a fault even where the overlap stays high."""
    extra_ok = target if allowed is None else target | allowed

    def spot(m):
        lab, n = ndi.label(m)
        return float(ndi.sum(m, lab, range(1, n + 1)).max() * pitch ** 2) if n else 0.0

    def far(m, other):
        return m & (ndi.distance_transform_edt(~other) * pitch > INK_TOL) if other.any() else m
    seen = built if allowed is None else built & (target | ~allowed)
    out = {"iou": round(float((seen & target).sum() / max(1, (seen | target).sum())), 3),
           "missing_mm2": round(spot(far(target, built)), 3), "extra_mm2": round(spot(far(built, extra_ok)), 3)}
    return out | {"ok": max(out["missing_mm2"], out["extra_mm2"]) < INK_SPOT}


def _alphabet(text: str) -> str:
    """What a letter could be misread as: capitals and digits, the small letters when the text has any, and the text's
    own signs with and without their accents."""
    base = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789&"
    if any(c.islower() for c in text):
        base += "abcdefghijklmnopqrstuvwxyz"
    own = {c for c in text if c != " " and not text_shape.is_arabic(c)}
    bare = {unicodedata.normalize("NFD", c)[0] for c in own}
    return "".join(sorted(set(base) | own | bare))


def read_text(stroke: np.ndarray, grid: Grid, layout: TextLayout, alphabet: str | None = None) -> dict:
    """Read the lettering back from a stroke mask measured on the built mesh. Each Latin slot of the layout is
    compared (IoU in the slot's box) with every glyph of the alphabet set the same way; the best match is the
    reading. A joined piece of Arabic has no alphabet to compare with: it reads as itself only when its strokes are
    all there and no others are (ink_match). A blobbed, broken or missing letter reads as another glyph or '?'."""
    text = text_shape.normal(layout.text)
    alphabet = alphabet or _alphabet(text)
    U, V = grid.centres()
    out, scores = {}, []
    for (ch, start), (_, o, x, y, a) in zip(text_shape.units(text), layout.glyph_frames()):
        if ch == " ":
            out[start] = " "
            continue
        # the slot: glyph box in its local frame, sampled from the stroke mask
        rel = np.stack([U - o[0], V - o[1]], -1)
        if layout.kind == "arc":
            ang0 = math.atan2(o[1] - layout.cy, o[0] - layout.cx)
            ang = np.arctan2(V - layout.cy, U - layout.cx)
            dang = (ang - ang0 + np.pi) % (2 * np.pi) - np.pi
            sgn = -1.0 if layout.side == "outer" else 1.0
            lx = sgn * dang * layout.r
            rr = np.hypot(U - layout.cx, V - layout.cy)
            ly = (rr - layout.r) if layout.side == "outer" else (layout.r - rr)
        else:
            lx, ly = rel @ x, rel @ y
        h = layout.height
        high = np.concatenate([r[:, 1] for r in layout._glyph(ch)[0]])     # tails and accents leave the plain box
        lo_y, hi_y = min(-0.25, high.min() - 0.05), max(1.25, high.max() + 0.05)
        box = (np.abs(lx) < 0.5 * a + 0.1 * h) & (ly > lo_y * h) & (ly < hi_y * h)
        obs = stroke & box

        def placed(g, o=o, y=y, box=box):
            """The candidate g set in this slot."""
            one = TextLayout(g, layout.kind, layout.cx, layout.cy, layout.r, layout.theta, h, layout.side,
                             layout.tracking, layout.font, stroke=layout.stroke)
            if layout.kind == "arc":
                one.theta = math.atan2(o[1] - layout.cy, o[0] - layout.cx)
            else:
                one.cx, one.cy = (o + 0.5 * h * y).tolist()
            return _raster(one.rings(), grid) & box

        if text_shape.is_arabic(ch):
            others = np.zeros(grid.shape, bool)     # the neighbours reach into the box: not this piece's strokes
            for g, rings in zip(layout.units, layout.glyph_rings()):
                others ^= _raster(rings, grid)
            own = placed(ch)
            m = ink_match(obs, own, grid.pitch, ndi.binary_dilation(others & ~own, _disk(3)))
            best, best_s = (ch if m["ok"] else "?"), m["iou"]
        else:
            best, best_s = "?", 0.0
            for g in alphabet:
                m = placed(g)
                s = (m & obs).sum() / max(1, (m | obs).sum())
                if s > best_s:
                    best, best_s = g, s
            best = best if best_s >= 0.35 else "?"
        out[start] = best
        scores.append(round(float(best_s), 3))
    read = "".join(out[k] for k in sorted(out))
    return {"read": read, "expected": layout.text, "ok": read == text, "glyph_iou": scores}


# --- Texture layers and borders -------------------------------------------------------------------

def border_groove(face: Face, inset: float, width: float):
    """A groove ring following the face outline (an enamel frame): uv rings."""
    cs = cross_section(face.footprint)
    ring = cs.offset(-inset, m3d.JoinType.Round) - cs.offset(-inset - width, m3d.JoinType.Round)
    return [np.asarray(p) for p in ring.to_polygons()]


def texture_strokes(face: Face, pattern: str, pitch: float, width: float, angle_deg: float = 0.0,
                    length: float | None = None, seed: int = 0, region=None):
    """Stroke field for a texture layer, as uv rings clipped to the face (or `region` rings):
    rigato (parallel grooves, lattice.hatch), scale (scale chasing, lattice.scales), hammered (dimples),
    fur (short strokes along `angle_deg` with jitter), bright_cut (short wedge cuts along a hatch)."""
    lo, hi = face.lo, face.hi
    c = (lo + hi) / 2
    rng = np.random.default_rng(seed)
    th = math.radians(angle_deg)
    rot = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    polys = []
    if pattern == "rigato":
        curves, _ = L.hatch(lo - c, hi - c, pitch, angle_deg)
        polys = [_stroke_poly(q + c, width) for q in curves]
    elif pattern == "scale":
        curves, _ = L.scales(lo - c, hi - c, pitch)
        polys = [_stroke_poly(q @ rot.T + c, width) for q in curves]
    elif pattern == "hammered":
        for j, y in enumerate(np.arange(lo[1], hi[1], pitch * 0.87)):
            for x in np.arange(lo[0] + (pitch / 2 if j % 2 else 0), hi[0], pitch):
                p = np.array([x, y]) + rng.normal(0, 0.12 * pitch, 2)
                polys.append(L._circle(p, width / 2, 0.05)[:-1])
    elif pattern in ("fur", "bright_cut"):
        ln = length or 3 * width
        for j, y in enumerate(np.arange(lo[1], hi[1], pitch)):
            for x in np.arange(lo[0] + (pitch / 2 if j % 2 else 0), hi[0], pitch * (1.0 if pattern == "fur" else 1.6)):
                a = th + (rng.normal(0, 0.25) if pattern == "fur" else 0.0)
                d = np.array([math.cos(a), math.sin(a)]) * ln / 2
                p = np.array([x, y])
                if pattern == "fur":
                    polys.append(_stroke_poly(np.array([p - d, p + d]), width))
                else:  # bright-cut: a lozenge facet, widest in the middle, cut at the graver angle
                    nrm = np.array([-d[1], d[0]]) / max(1e-9, np.linalg.norm(d)) * width / 2
                    polys.append(np.array([p - d, p + nrm, p + d, p - nrm]))
    else:
        raise ValueError(f"unknown texture {pattern!r}")
    cs = cross_section(polys) if pattern == "hammered" else m3d.CrossSection([np.asarray(p) for p in polys], m3d.FillRule.NonZero)
    clip = cross_section(region or face.footprint)
    return [np.asarray(p) for p in (cs ^ clip).to_polygons()]


def _stroke_poly(q, width):
    """A polyline swept to a stroke of `width` (round caps), as one ring."""
    seg = [m3d.CrossSection.batch_hull([m3d.CrossSection.circle(width / 2, 12).translate(tuple(a)),
                                        m3d.CrossSection.circle(width / 2, 12).translate(tuple(b))])
           for a, b in zip(q[:-1], q[1:])]
    u = m3d.CrossSection.batch_boolean(seg, m3d.OpType.Add) if len(seg) > 1 else seg[0]
    return max((np.asarray(p) for p in u.to_polygons()), key=len)


# --- Building the cutters and reliefs -------------------------------------------------------------

def _prism(face: Face, cs: m3d.CrossSection, w0: float, w1: float, refine: float | None = None) -> m3d.Manifold:
    """Prism of a uv cross-section from w0 to w1 over h(u, v), warped onto the face along n."""
    if cs.is_empty():
        return m3d.Manifold()
    m = m3d.Manifold.extrude(cs, float(w1 - w0)).translate((0.0, 0.0, float(w0)))
    if refine:
        m = m.refine_to_length(refine)

    def warp(X):
        X = np.asarray(X, float)
        return face.to3d(X[:, 0], X[:, 1], X[:, 2])

    return m.warp_batch(warp)


def profile_levels(depth: float, aspect: float = RULES["aspect_max"], step: float = RULES["terrace_step"]):
    """Stepped V profile: [(inset from the stroke edge, depth)], so depth at distance x from the edge is
    ≤ 2 · aspect · x and the full `depth` is reached only where the stroke is ≥ depth / aspect wide."""
    k = max(1, int(math.ceil(depth / step)))
    z = [depth * (i + 1) / k for i in range(k)]
    return [((z[i - 1] if i else 0.0) / (2 * aspect), z[i]) for i in range(k)]


def engrave(face: Face, rings, depth: float, clear: float = 1.0, aspect: float = RULES["aspect_max"]) -> list:
    """Cutters for intaglio strokes: stepped V grooves `depth` deep (capped by aspect × width)."""
    cs = cross_section(rings)
    out = []
    for inset, z in profile_levels(depth, aspect):
        c = cs.offset(-inset, m3d.JoinType.Round) if inset > 0 else cs
        if c.is_empty():
            break
        out.append(_prism(face, c, -z, clear))
    return out


def emboss(face: Face, rings, height: float, embed: float = 0.3, aspect: float = RULES["aspect_max"]) -> list:
    """Raised strokes `height` proud of h with a stepped draft (no undercut), embedded `embed` below."""
    cs = cross_section(rings)
    out = []
    for inset, z in profile_levels(height, aspect):
        c = cs.offset(-inset, m3d.JoinType.Round) if inset > 0 else cs
        if c.is_empty():
            break
        out.append(_prism(face, c, -embed, z))
    return out


def flatten(face: Face, rings=None, fill: float = 0.6, clear: float = 3.0, refine: float = 0.4,
            gap: float = 0.01):
    """Replace the AI's soft version of the face by h, inside `rings` (default the footprint): a cutter
    clears the soft surface from −fill up, then an exact slab from −fill − 0.05 to h is added back. The
    slab is `gap` wider than the cut, so their walls are never coplanar (coplanar faces leave zero-volume
    slivers and micro-cavities) and no fin of the old surface stands between them (a narrower slab would).
    Returns (cutters, slabs): apply the slab after the cutter (a retainer)."""
    cs = cross_section(rings or face.footprint)
    return [_prism(face, cs, -fill, clear, refine)], \
        [_prism(face, cs.offset(gap, m3d.JoinType.Round), -fill - 0.05, 0.0, refine)]


# --- Crisp raised strokes (a monogram the AI kept in place, but soft) ---------------------------------

def _small_holes(mask: np.ndarray, max_cells: int) -> np.ndarray:
    """The holes of a mask smaller than `max_cells` (sampling pinholes, not real openings)."""
    holes = ndi.binary_fill_holes(mask) & ~mask
    lab, k = ndi.label(holes)
    if not k:
        return holes
    size = ndi.sum(holes, lab, range(1, k + 1))
    return np.isin(lab, np.nonzero(size <= max_cells)[0] + 1)


def raised_strokes(hm: np.ndarray, valid: np.ndarray, pitch: float, region: np.ndarray | None = None,
                   open_mm: float = 2.5, min_height: float = 0.4, min_area: float = 1.0,
                   seed_mm: float = 0.25, edge_frac: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """Bars that stand proud of a sculpted field (CB08's monogram): the field is the heightmap opened with a
    disc of `open_mm` (wider than any bar, narrower than the field's own swell), so a bar's height is read
    against its own surroundings, not one quadric over a sloping sculpt. Each bar is cut at half its own
    height (the half-maximum edge of a blurred step: where image-to-3D melted the wall to). Thin ribs,
    texture and the region's edge go (opened at `seed_mm`), and so do bars under `min_height` or
    `min_area` mm². Returns (label image: 0 = field, k = bar k, the field's height)."""
    h = _fill_nan(hm)
    k = max(1, int(round(0.1 / pitch)))  # the wide opening on a 0.1 mm grid
    fill = float(np.percentile(h[valid], 5)) if valid.any() else 0.0
    small = np.where(valid, h, fill)[::k, ::k]
    r = max(1, int(round(open_mm / 2 / (pitch * k))))
    base = ndi.gaussian_filter(ndi.grey_opening(small, footprint=_disk(r)), r / 3)
    base = ndi.zoom(base, k, order=1)
    base = np.pad(base, [(0, max(0, n - b)) for n, b in zip(h.shape, base.shape)], mode="edge")[: h.shape[0], : h.shape[1]]
    # pinholes (cells no sample reached, single low samples) would eat a bar under the opening below
    valid = valid | _small_holes(valid, int(round(0.1 / pitch ** 2)))
    d = np.where(valid, h - base, 0.0)
    inside = valid if region is None else valid & region
    m0 = (d > min_height / 2) & inside
    lab0, n0 = ndi.label(m0)
    out = np.zeros(h.shape, int)
    rs = max(1, int(round(seed_mm / pitch)))
    nk = 0
    for i in range(1, n0 + 1):
        ci = lab0 == i
        pk = float(np.percentile(d[ci], 90))
        if pk < min_height:
            continue
        # half-maximum, then the bars only: ribs, specks and the region's edge are thinner than the seed
        half = ci & (d > edge_frac * pk)
        half |= _small_holes(half, int(round(0.05 / pitch ** 2)))
        core = ndi.binary_opening(half, structure=_disk(rs))
        lab1, n1 = ndi.label(core)
        for j in range(1, n1 + 1):
            cj = lab1 == j
            if cj.sum() * pitch ** 2 < min_area:
                continue
            nk += 1
            out[cj] = nk
    return out, base


def wall_width(hm: np.ndarray, labels: np.ndarray, base: np.ndarray, pitch: float, reach: float = 1.0) -> list:
    """How soft each raised bar is: the horizontal run of its wall from 90 % to 10 % of its height above the
    field (`base`), from the median profile against the signed distance to its outline (inside < 0). A cast
    bar's wall is a step (one or two cells); image-to-3D melts it over 0.3–1 mm. Per bar: {bar, height_mm,
    wall_mm}."""
    d = _fill_nan(hm) - base
    bars = labels > 0
    dout, (ii, jj) = ndi.distance_transform_edt(~bars, return_indices=True)
    near = labels[ii, jj]  # each cell outside belongs to its nearest bar
    sd = np.where(bars, -ndi.distance_transform_edt(bars), dout) * pitch
    edges = np.arange(-reach, reach + pitch, pitch)
    out = []
    for k in range(1, int(labels.max()) + 1):
        sel = (near == k) & (np.abs(sd) <= reach) & np.isfinite(d)
        core = (labels == k) & (sd < -0.15)
        if not core.any() or not sel.any():
            continue
        top = float(np.percentile(d[core], 75))
        b = np.digitize(sd[sel], edges)
        prof = np.array([np.median(d[sel][b == i]) if np.any(b == i) else np.nan for i in range(1, len(edges))])
        x = 0.5 * (edges[:-1] + edges[1:])
        hi = x[np.isfinite(prof) & (prof >= 0.9 * top)]
        lo = x[np.isfinite(prof) & (prof <= 0.1 * top) & (x > (hi.max() if len(hi) else -reach))]
        w = float(lo.min() - hi.max()) if len(hi) and len(lo) else float("nan")
        out.append({"bar": k, "height_mm": round(top, 3), "wall_mm": round(w, 3)})
    return out


def inpaint_field(hm: np.ndarray, known: np.ndarray, solve: np.ndarray) -> np.ndarray:
    """The field under removed bars: Laplace's equation over `solve` with the heightmap fixed on the
    known cells round it (a membrane, so it meets the kept surface with no step and no overshoot)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    h = _fill_nan(hm)
    out = h.copy()
    unk = solve & ~known
    idx = -np.ones(h.shape, int)
    idx[unk] = np.arange(int(unk.sum()))
    n = int(unk.sum())
    if n == 0:
        return out
    ii, jj = np.nonzero(unk)
    rows, cols, vals = [np.arange(n)], [np.arange(n)], [np.zeros(n)]
    b = np.zeros(n)
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ni, nj = ii + di, jj + dj
        ok = (ni >= 0) & (ni < h.shape[0]) & (nj >= 0) & (nj < h.shape[1])
        vals[0][ok] += 1.0
        a, ni, nj = np.nonzero(ok)[0], ni[ok], nj[ok]
        u = idx[ni, nj] >= 0
        rows.append(a[u]); cols.append(idx[ni[u], nj[u]]); vals.append(-np.ones(int(u.sum())))
        np.add.at(b, a[~u], h[ni[~u], nj[~u]])
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    out[unk] = spsolve(A, b)
    return out


def _field_warp(face: Face, grid: Grid, F: np.ndarray, up: float = 1.0, down: float = 1.0):
    """warp_batch for a prism extruded in z: w = F(u, v) + z·up above 0, + z·down below (F on the grid)."""
    from scipy.interpolate import RegularGridInterpolator
    U, V = grid.centres()
    fi = RegularGridInterpolator((V[:, 0], U[0]), F, bounds_error=False, fill_value=None)

    def warp(X):
        X = np.asarray(X, float)
        f = fi(np.stack([X[:, 1], X[:, 0]], 1))
        z = X[:, 2]
        return face.to3d(X[:, 0], X[:, 1], f + np.where(z > 0, z * up, z * down))
    return warp


def crisp_relief(face: Face, grid: Grid, hm: np.ndarray, labels: np.ndarray, valid: np.ndarray,
                 halo: float = 0.35, fill: float = 0.6, clear: float = 3.0, embed: float = 0.3,
                 chamfer: float = 0.05, refine: float = 0.1, gap: float = 0.01) -> tuple[list, list, dict]:
    """Rebuild soft raised bars as crisp ones on their own field (a sculpt keeps its sculpt).

    The bars and a `halo` round them are cleared; the field under them is a membrane over the kept surface
    round the halo (`inpaint_field`); each bar is re-set on its own outline (castable: strokes ≥ 0.25,
    webs ≥ 0.35) with straight walls, a `chamfer` on the top edge, and a flat top at the height the AI gave
    it above that field (p75 over its core, so the melted shoulders do not lower it). Cutters and slabs
    follow the field (`_field_warp`), not h, so nothing is cut into or stood above the sloping sculpt.
    Returns (cutters, retainers, report)."""
    pitch = grid.pitch
    bars = labels > 0
    rh = max(1, int(round(halo / pitch)))
    zone = ndi.binary_dilation(bars, structure=_disk(rh)) & valid
    known = valid & ~zone
    F = inpaint_field(hm, known, ndi.binary_dilation(zone, structure=_disk(2)))
    F = np.where(zone, ndi.gaussian_filter(F, 1.0), F)
    h = _fill_nan(hm)
    zone_rings = mask_to_rings(zone, grid, simplify=0.02)
    cs = cross_section(zone_rings)
    cut = m3d.Manifold.extrude(cs, fill + clear).translate((0.0, 0.0, -fill)).refine_to_length(refine)
    cutters = [cut.warp_batch(_field_warp(face, grid, F))]
    slab = m3d.Manifold.extrude(cs.offset(gap, m3d.JoinType.Round), fill + 0.05).translate(
        (0.0, 0.0, -fill - 0.05)).refine_to_length(refine)
    retainers = [slab.warp_batch(_field_warp(face, grid, F))]
    rep = {"bars": [], "halo_mm": halo, "zone_mm2": round(float(zone.sum() * pitch ** 2), 2)}
    for k in range(1, int(labels.max()) + 1):
        mk = castable_mask(labels == k, pitch)
        mk = ndi.binary_closing(ndi.binary_opening(mk, structure=_disk(2)), structure=_disk(2))
        if not mk.any():
            continue
        core = ndi.binary_erosion(mk, structure=_disk(max(1, int(round(0.15 / pitch)))))
        top = float(np.percentile((h - F)[core if core.any() else mk], 75))
        top = max(top, RULES["relief_height"])  # never lower than a designer's sigil (0.45 proud)
        rings = mask_to_rings(mk, grid, simplify=0.015)
        cb = cross_section(rings)
        steps = max(1, int(round(chamfer / 0.06)))  # a bevelled top edge in ≈ 0.06 terraces (polish rounds them)
        for inset, z in [(0.0, top - chamfer)] + [(chamfer * i / steps, top - chamfer * (1 - i / steps))
                                                    for i in range(1, steps + 1)]:
            c = cb.offset(-inset, m3d.JoinType.Round) if inset > 0 else cb
            if c.is_empty():
                continue
            p = m3d.Manifold.extrude(c, 2.0).translate((0.0, 0.0, -1.0)).refine_to_length(refine)
            retainers.append(p.warp_batch(_field_warp(face, grid, F, up=z, down=embed)))
        st = stroke_stats(mk, pitch)
        rep["bars"].append({"bar": k, "area_mm2": st["area_mm2"], "height_mm": round(top, 3),
                            "stroke_width_mm": st.get("stroke_width_mm")})
    return cutters, retainers, rep


def milgrain_beads(face: Face, bead_d: float | None = None, inset: float | None = None, rings=None):
    """Milgrain along the face rim: lattice.milgrain bead positions on the footprint outline offset
    inward, half-embedded spheres (ridge = 0.5 × bead, techniques.yaml cad_default)."""
    mg = RULES["milgrain"]
    bead_d = float(bead_d or mg["bead_d"])
    if bead_d < RULES["milgrain_model_min"]:
        return [], {"note": f"hand milgrain after casting (bead {bead_d} < {RULES['milgrain_model_min']})"}
    inset = bead_d / 2 + 0.1 if inset is None else inset
    cs = cross_section(rings or face.footprint).offset(-inset, m3d.JoinType.Round)
    beads = []
    pitch = bead_d * mg["pitch_over_bead"] - mg["overlap"]
    for p in cs.to_polygons():
        p = np.asarray(p)
        loop = np.vstack([p, p[:1]])
        for q in L.milgrain(np.c_[loop, np.zeros(len(loop))], bead_d, pitch):
            c = face.to3d(q[0], q[1], mg["ridge_height_over_bead"] * bead_d - bead_d / 2)
            beads.append(m3d.Manifold.sphere(bead_d / 2, 16).translate(tuple(np.asarray(c).ravel())))
    return beads, {"beads": len(beads), "bead_d": bead_d, "pitch": round(pitch, 3)}


def plate_thickness(mesh: trimesh.Trimesh, face: Face, uv, reach: float = 6.0) -> np.ndarray:
    """Metal under the face at uv points: first metal interval along −n from just above h."""
    uv = np.atleast_2d(np.asarray(uv, float))
    X = face.to3d(uv[:, 0], uv[:, 1], 0.5)
    ivs = sp.metal_intervals(mesh, X, np.broadcast_to(-face.n, X.shape).copy(), reach)
    out = np.full(len(uv), np.nan)
    for k, iv in enumerate(ivs):
        if iv:
            # from h: the face is rebuilt to h (flatten), so a soft AI pit above the cut does not count
            t_in = iv[0][0] if iv[0][0] > 0.5 + 0.6 else 0.5
            out[k] = iv[0][1] - t_in
    return out


# --- The detail layers ----------------------------------------------------------------------------

LAYER_DEFAULTS = {
    # mode, depth/height (mm), technique key (build class from techniques.yaml)
    "lettering": {"mode": "intaglio", "technique": "engraving.relief_cast"},
    "motif": {"mode": "intaglio", "technique": "engraving.relief_cast"},
    "groove": {"mode": "intaglio", "technique": "enamel.champleve", "width": 0.4, "depth": 0.4, "inset": 0.3},
    "milgrain": {"technique": "milgrain"},
    "crisp": {"mode": "relief", "technique": "relief.sigil"},
    "texture": {"mode": "intaglio", "technique": "texture.scale"},
}


def layer_depth(layer: dict) -> float:
    mode = layer.get("mode", "intaglio")
    if "depth" in layer:
        return float(layer["depth"])
    if layer.get("technique") == "engraving.hand":
        return RULES["hand_depth"]
    return RULES["intaglio_depth"] if mode == "intaglio" else RULES["relief_height"]


def build_detail(mesh: trimesh.Trimesh, face: Face, layers: list[dict], flatten_face: bool = True,
                 under_min: float = RULES["metal_under_min"]) -> tuple[Setting, dict]:
    """Turn detail layers (each with uv `rings` or a generator: lettering layout, groove, texture,
    milgrain) into one seats.Setting: flatten the face, cut intaglio strokes, emboss relief, add beads.
    Depths are capped so ≥ `under_min` of metal stays under every cut; a layer with no room there for a
    legible cut (RULES['depth_min']) is not cut and fails the report."""
    # order (seats.apply_settings): clear the soft face (cutters) → exact slab, reliefs, beads (retainers)
    # → engraving (post_cutters), so the cuts go into the new face and nothing fills them back
    bases, cutters, retainers, post, notes, rep = [], [], [], [], [], {"layers": []}
    if flatten_face is not False and flatten_face is not None:
        # True: the whole footprint; a list of uv rings: only there (a table inside its bezel, a monogram
        # patch on a sculpted face that must keep its sculpt)
        c, slab = flatten(face, None if flatten_face is True else flatten_face)
        cutters += c
        retainers += slab
    # metal under the face: caps the cut depth (D C12: ≥ 0.9 under the engraving)
    samp = _sample_footprint(face, 300)
    th = plate_thickness(mesh, face, samp)
    th_ok = th[np.isfinite(th)]
    plate = float(np.percentile(th_ok, 5)) if len(th_ok) else float("nan")
    rep["plate_p5_mm"] = round(plate, 3) if np.isfinite(plate) else None
    face_cap = plate - under_min if np.isfinite(plate) else RULES["intaglio_depth"]
    for layer in layers:
        cap = face_cap  # each layer's own: a reading under one layer's strokes says nothing about the next
        lay = dict(LAYER_DEFAULTS.get(layer.get("kind", "motif"), {}), **layer)
        kind, tech = lay.get("kind", "motif"), lay.get("technique", "")
        build = technique_build(tech) if tech else "modelled"
        lr = {"kind": kind, "technique": tech, "build": build}
        if kind == "crisp":  # crisp_relief: its own cutters and slabs, on the field round the bars
            cutters += lay["cutters"]
            retainers += lay["retainers"]
            lr.update({"mode": "relief", **lay.get("report", {})})
            rep["layers"].append(lr)
            continue
        if kind == "milgrain":
            beads, info = milgrain_beads(face, lay.get("bead_d"), lay.get("inset"))
            retainers += beads
            lr.update(info)
            if "note" in info:
                notes.append(info["note"])
            rep["layers"].append(lr)
            continue
        rings = lay.get("rings")
        if rings is None and kind == "groove":
            rings = border_groove(face, lay["inset"], lay["width"])
        if rings is None and kind == "texture":
            rings = texture_strokes(face, lay["pattern"], lay["pitch"], lay["width"], lay.get("angle_deg", 0.0),
                                    lay.get("length"), region=lay.get("region"))
        if rings is None and "layout" in lay:
            rings = lay["layout"].rings(lay.get("grow", 0.0))
        depth = layer_depth(lay)
        if kind == "texture" and depth < RULES["texture_model_min_depth"]:
            notes.append(f"{lay.get('pattern')} texture {depth} mm deep: finish after casting")
            lr["note"] = notes[-1]
            rep["layers"].append(lr)
            continue
        mode = lay.get("mode", "intaglio")
        if mode == "intaglio" and rings:
            # the metal under THESE strokes (D C12: ≥ 0.9 left under the cut); the face-wide p5 is
            # set by rims and hollow-back walls the cut never reaches
            pts_in = _sample_rings(rings, 200)
            th_in = plate_thickness(mesh, face, pts_in) if len(pts_in) else np.array([])
            th_in = th_in[np.isfinite(th_in)]
            if len(th_in):
                cap = float(np.percentile(th_in, 10)) - under_min
                lr["plate_under_strokes_p10_mm"] = round(cap + under_min, 3)
        if "layout" in lay and lay["layout"].stroke:
            # lettering: webs inside the letters set the depth (a fin no taller than it is wide), and the
            # letters are spaced so the webs between them are as wide as the cut is deep
            L = lay["layout"]
            web = letter_web(L.height, L.stroke)
            lr["web_inside_letters_mm"] = round(web, 3)
            if web < RULES["web_min"]:
                depth = min(depth, max(RULES["depth_min"], web))
            depth = min(depth, RULES["aspect_max"] * L.stroke)
            gap = min(depth, RULES["web_min"])
            lr["spacing_shift_mm"] = round(L.space(gap), 3)
            if L.space_max is not None:  # spacing capped: the cut is no deeper than the webs between letters are wide
                web_between = L.min_gap(gap)
                lr["web_between_letters_mm"] = round(web_between, 3)
                depth = min(depth, max(RULES["depth_min"], web_between))
            rings = L.rings()
        if mode == "intaglio":
            if cap < RULES["depth_min"] - 1e-6:  # the shallowest legible cut would break the metal-under rule
                notes.append(f"build_detail: {kind} not cut: {cap + under_min:.2f} mm of metal under it, needs "
                             f"{under_min + RULES['depth_min']:.2f} ({under_min:.2f} left under a "
                             f"{RULES['depth_min']:.2f} cut)")
                lr.update({"mode": mode, "verdict": "fail", "note": notes[-1]})
                rep["verdict"] = "fail"
                rep["layers"].append(lr)
                continue
            d = min(max(depth, RULES["depth_min"]), cap)
            if d < depth - 1e-6:
                lr["depth_capped_by_plate"] = True
            post += engrave(face, rings, d)
        else:
            d = depth
            retainers += emboss(face, rings, d)
        if build == "post_cast":
            notes.append(f"{tech}: cast-in guide {d:.2f} mm deep; finish by hand after casting")
        lr.update({"mode": mode, "depth_mm": round(d, 3), "rings": len(rings)})
        rep["layers"].append(lr)
    rep["notes"] = notes
    st = Setting(kind="surface_detail", stone_d=0.0, bases=bases, cutters=cutters, retainers=retainers,
                 post_cutters=post, meta={"report": rep})
    return st, rep


def _sample_rings(rings, n: int) -> np.ndarray:
    """About n uv points spread inside the rings (even-odd)."""
    cs = cross_section(rings)
    if cs.is_empty():
        return np.zeros((0, 2))
    b = np.asarray(cs.bounds(), float).ravel()
    lo, hi = b[:2], b[2:]
    g = Grid(lo, hi, max(0.02, float(np.sqrt(max(cs.area(), 1e-6) / n))))
    m = _raster(rings, g)
    U, V = g.centres()
    return np.stack([U[m], V[m]], 1)


def _sample_footprint(face: Face, n: int) -> np.ndarray:
    g = Grid(face.lo, face.hi, max(0.1, float(np.sqrt(np.prod(face.hi - face.lo) / n))))
    m = face.footprint_mask(g)
    U, V = g.centres()
    return np.stack([U[m], V[m]], 1)


def apply(mesh: trimesh.Trimesh, settings: list[Setting], tol: float = 1e-3) -> trimesh.Trimesh:
    """seats.apply_settings, then manifold3d simplify at `tol` (1 µm): the warped cutters leave vertices
    closer than float32 resolution, which an STL would collapse into a broken surface."""
    man = seats.apply_settings(seats.trimesh_to_manifold(mesh), settings).simplify(tol)
    # zero-volume shells where a cut wall meets the old surface edge-on: dropped, never shipped
    parts = [p for p in man.decompose() if abs(p.volume()) > 1e-3]
    if len(parts) != len(man.decompose()):
        man = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]
    raw = seats.manifold_to_trimesh(man)
    # zero-area slivers where a cut grazes the surface: an STL reader splits them off as debris
    m = trimesh.Trimesh(raw.vertices, raw.faces, process=True)
    m.update_faces(m.nondegenerate_faces(height=1e-7))
    m.remove_unreferenced_vertices()
    return m if m.is_watertight and m.is_winding_consistent else raw


def measure(mesh: trimesh.Trimesh, face: Face, grid: Grid, depth: float, mode: str = "intaglio",
            face_mask=None) -> dict:
    """Measured detail on a built mesh: heightmap over h, stroke mask at half depth, stroke widths,
    depths, and the webs between strokes."""
    hm = heightmap(mesh, face, grid, face_mask=face_mask)
    inside = face.footprint_mask(grid)
    inside = ndi.binary_erosion(inside, structure=_disk(2))
    hmf = _fill_nan(hm)  # cells no sample landed in take their neighbour's height
    # strokes at the surface (their top edge), not mid-depth: the V profile narrows downwards
    t = min(0.05, depth / 4)
    m = (hmf < -t) & inside if mode == "intaglio" else (hmf > t) & inside
    lab, k = ndi.label(m)
    if k:  # single-cell specks are sampling noise, not strokes (the floor stroke covers > 70 cells)
        area = ndi.sum(m, lab, range(1, k + 1)) * grid.pitch ** 2
        m = np.isin(lab, np.nonzero(area >= 0.01)[0] + 1)
    out = {"stroke": stroke_stats(m, grid.pitch, inside=inside), "mode": mode}
    if m.any():
        lab, k = ndi.label(m)
        ext = ndi.minimum(hmf, lab, range(1, k + 1)) if mode == "intaglio" else ndi.maximum(hmf, lab, range(1, k + 1))
        ext = np.abs(np.asarray(ext))
        out["depth_mm"] = {"p10": round(float(np.percentile(ext, 10)), 3), "p50": round(float(np.median(ext)), 3),
                           "max": round(float(ext.max()), 3)}
    return out, m, hm


# --- Pictures -------------------------------------------------------------------------------------

def hillshade(hm: np.ndarray, pitch: float, az: float = 315.0, alt: float = 45.0) -> np.ndarray:
    """Shaded relief of a heightmap (uint8, row 0 = top of the face as seen from outside)."""
    z = _fill_nan(hm)
    gy, gx = np.gradient(z, pitch)
    a, e = math.radians(az), math.radians(alt)
    nx, ny, nz = -gx, -gy, np.ones_like(z)
    nn = np.sqrt(nx * nx + ny * ny + 1)
    L = np.array([math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)])
    sh = (nx * L[0] + ny * L[1] + nz * L[2]) / nn
    img = np.clip(255 * (0.15 + 0.85 * sh), 0, 255).astype(np.uint8)
    img[~np.isfinite(hm)] = 255
    return img[::-1]
