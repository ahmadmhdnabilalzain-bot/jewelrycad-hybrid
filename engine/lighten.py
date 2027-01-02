"""Lightening: the "lightest possible" version of a design, by the methods designers' production files use.

Founder requirement (ledger #41): every design comes in two weight versions:
- **recommended**: the normal durable build, solid where designers make it solid;
- **lightest possible**: gold removed only where it is safe.
The gram estimates per karat (ledger #40) live in `engine/weight.py`.

Methods used (nothing else, so the visible design never changes):
- **open back / U-channel** (`open_back`): metal is scooped out of thick masses from the concealed side (the
  finger bore of a ring, the body side of a pendant, earring or link). A wall stays under every visible face and
  rails stay along the side faces. Rings keep a solid bottom **sizing segment**. Evidence:
  - CONVENTIONS §1 "open backs (U-channels) or openwork, never sealed hollows"; §2 "signets hollowed from the
    back" (Rg112 1.6 deep / 1.4 plate, Stark 1.65 / 1.25); §2 "solid sizing segment 7–9 mm of arc".
  - GROUP_figurative §4.5: panther "open back channel 1.5–2.0 deep with 1.0–1.6 rails"; mermaid "solid
    bottom sizing segment plus rails".
  - GROUP_nonring: pendant heads with an open back.
- **hollow, vented** (`hollow_vented`): a sealed-profile core cavity with vent/drain holes on the concealed
  side. Used only where designers do it: hollow links (91: 0.25 wall + vents; 20: 0.31–0.40 wall, genus 18).
  CONVENTIONS §4 floors for resin (not confirmed for wax): wall ≥ 0.4, vents ≥ 0.8.
- **openwork back** (`openwork_back`): the cavity keeps a liner on the concealed side, and windows are pierced
  only through that concealed liner. Pavedome-style boxes on a 0.6 liner, vented by holes (GROUP_figurative §4.5);
  "open window under each stone" (ADCAD-323). Visible faces are never pierced. Used ONLY when the design already
  has openwork (`versions(openwork=True)`: the DesignSpec says openwork / filigree / lattice); a closed design
  never gets new windows.
- **thinning to the karat minimums**: the wall left under visible faces IS the karat floor (`floors(karat)`), so
  every scoop thins walls and the shank sides down to that floor, and no further. Thin parts (prongs, beads,
  filigree, fashion shanks ≤ 1.4 thick) are never touched, because nothing is removed shallower than `min_depth`.

How (voxel distance field, then an exact boolean):
1. Classify the mesh faces as visible or concealed (`classify_faces`).
2. Voxelise (manifold slices). Distance to visible faces (EDT of densely sampled surface seeds).
3. Cavity = voxels farther than wall (+ one voxel safety margin) from every visible face. Morphological opening
   with a ball of `min_depth / 2` drops slivers and gives the channel a rounded floor. Sizing segment excluded.
4. Cavity → manifold (`Manifold.level_set`), then `metal − cavity`. The surface outside the cavity is the
   input's own triangles (the cavity's level-set slivers are merged by a 1 µm `simplify` before the cut), so the visible
   design is unchanged.
5. Checks: no sealed void, every new wall ≥ the floor from visible faces, manifold. Then `versions` runs
   `engine/castability.py` on each delivered version: a version that castability FAILS while the input did not
   (or that fails a check the input passed) is never delivered; the next lighter safe candidate, else the
   recommended, else the unchanged metal is.

Karat floors come from `engine/karat.py` (knowledge/expert/gold_production/engine_defaults.yaml): the designer
wall/rail (CONVENTIONS) for 18k/14k, × the hardness multiplier for soft 21k/22k (`floors`).
All lengths are in mm.

    res = versions(metal, karat="18k", category="ring")
    res["recommended"].manifold, res["lightest"].manifold, res["lightest"].volume_mm3
"""

from __future__ import annotations

import gc
import math
from dataclasses import asdict, dataclass, field, is_dataclass
from functools import partial

import manifold3d as m3d
import numba as nb
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

import judge as _judge
import karat as _karat
import rays

KARATS = ("18k", "21k", "22k", "14k")

# --- Rules ----------------------------------------------------------------------------------------------------
# wall = metal left under a visible face; rail = metal left behind a side face (the edges that hold the size).
# Designer values (CONVENTIONS, production-proven 18k files) scaled per karat by engine/karat.py:
# - lightest wall 0.6: the thinnest proven open-back wall (pavedome a1 tiles in 18k; hollow figurative shells
#   0.45–0.6). karat 'structural_wall' (flat ×1.24 / ×1.36 for 21k / 22k).
# - lightest rail 1.0: the thin fashion shank floor (CONVENTIONS §2; panther rails 1.0–1.6) = karat
#   'shank_fashion' minimum (1.0 / 1.25 / 1.4 for 18k / 21k / 22k).
# - recommended wall and rail 1.25: the signet plate over a hollow back (Stark 1.25, Rg112 1.4), scaled the same.
DESIGNER = {"lightest": {"wall": ("structural_wall", 0.6), "rail": ("shank_fashion", 1.0)},
            "recommended": {"wall": ("structural_wall", 1.25), "rail": ("structural_wall", 1.25)}}


def floors(karat: str, version: str = "lightest") -> dict:
    """{"wall", "rail"} in mm for this karat and version, from engine/karat.py (never below the designer value)."""
    k = int(str(karat).rstrip("k"))
    return {n: _karat.scale_part(part, mm, k) for n, (part, mm) in DESIGNER[version].items()}


KARAT_FLOORS = {k: floors(k, "lightest") for k in KARATS}
RECOMMENDED = {k: floors(k, "recommended") for k in KARATS}
RULES = {
    "min_depth_lightest": 0.5,   # never cut a channel shallower than this (it saves nothing, traps investment)
    "min_depth_recommended": 1.0,  # recommended scoops only real masses (designer cavities 1.55–1.65 deep)
    "min_cavity_mm3": 1.0,       # drop cavities smaller than this
    "sizing_arc_deg": 60.0,      # solid bottom sizing segment (CONVENTIONS §2: 7–9 mm of arc ≈ 50–60° at US 7)
    "bore_tol": 0.3,             # a face within this of the bore radius, facing the axis, touches the finger
    "max_back_depth": 6.0,       # deepest existing open back looked for (panther haunch 5.1)
    "back_dot": 0.5,             # non-rings: faces whose normal points this much toward the body are concealed
    "side_dot": 0.7,             # side faces (rings: |n·axis|; flat: |n·back| < 1 − side_dot) get the rail floor
    "vent_d": 2.5,               # resin figure, not confirmed for wax: resin.cupping.drain 2.5, over cast.hollow.escape two of 2.0
    "vents_per_cavity": 2,
    "liner": 0.6,                # openwork back: pavedome liner 0.6
    "window_d": 1.6,             # openwork back windows (concealed liner only)
    "window_bridge": 1.2,        # metal between windows
    "max_voxels": 30e6,
    "pitch": 0.1,
    "simplify_mm": 0.001,        # the cavity before the cut (`cut`): collapse edges shorter / flatter than 1 µm
    # the cavity's signed distance is smoothed before its level set (#351): the voxel staircase turned ~20-26°
    # facet to facet and failed the printer bar (detail_metrics.PRINTER, 5°) that the input passed. CB08 lightest:
    # sigma 1.5 at a half-pitch level set reads 4.5°; capping the smoothed cavity at the unsmoothed one brought
    # the staircase back (6.2°). The walls are still graded by `_checks` (every visible face ≥ the floor).
    "smooth_vox": 1.5,           # Gaussian sigma, in voxels
    "level_set_frac": 0.5,       # the cavity's level-set edge, x pitch
    "spline_field": False,       # read the cavity's field as a cubic B-spline (`_spline_voxels`): bench.versions' second pass
}


# --- Frame and face classification ------------------------------------------------------------------------------

@dataclass
class Frame:
    kind: str  # "ring" or "flat"
    center: np.ndarray
    axis: np.ndarray  # ring: finger axis; flat: unit vector pointing to the body (the back)
    up: np.ndarray | None = None  # ring: head direction (the sizing segment is opposite)
    radius: float = 0.0  # ring: bore radius (ID / 2)


def as_manifold(mesh) -> m3d.Manifold:
    """Trimesh or Manifold → Manifold. Dirty meshes must go through engine/repair.py first."""
    if isinstance(mesh, m3d.Manifold):
        return mesh
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status() != m3d.Error.NoError:  # an STL is a triangle soup: weld identical vertices and retry
        welded = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(welded.vertices, np.float32),
                                    tri_verts=np.asarray(welded.faces, np.uint32)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f"not a manifold solid ({man.status()}): run engine/repair.py first")
    return man


def to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)


def detect_frame(mesh: trimesh.Trimesh, category: str | None = None, back: np.ndarray | None = None) -> Frame:
    """Ring frame from the finger bore (engine/judge.py), else a flat frame whose back is the flatter side of the
    thinnest axis (pendants and links are built with a flat back). `back` overrides the flat-frame direction."""
    pts, _ = _judge.sample_surface(mesh, 60000, 0)
    if category in (None, "ring") and back is None:
        bore = _judge.find_bore(pts)
        if bore is not None and (category == "ring" or bore["circularity"] > 0.6):
            rot = _judge.canonical_frame(pts, bore)
            axis, up, c = rot[2], rot[1], np.asarray(bore["center"])
            # refine the head direction (judge bins it to 5°): mean direction of the outermost metal near it
            q = pts - c
            rad = q - np.outer(q @ axis, axis)
            r = np.linalg.norm(rad, axis=1)
            u = rad / np.maximum(r, 1e-9)[:, None]
            near = u @ up > math.cos(math.radians(45))
            top = near & (r >= np.quantile(r[near], 0.9))
            up2 = u[top].sum(0)
            up2 -= (up2 @ axis) * axis
            if np.linalg.norm(up2) > 0:
                up = up2 / np.linalg.norm(up2)
            return Frame("ring", c, axis, up, float(bore["radius"]))
    c = mesh.vertices.mean(0)
    if back is None:
        _, _, vt = np.linalg.svd(pts - pts.mean(0), full_matrices=False)
        b = vt[2]
        n, a = mesh.face_normals, mesh.area_faces
        # the flat side: more area exactly facing it
        if a[n @ -b > 0.95].sum() > a[n @ b > 0.95].sum():
            b = -b
        back = b
    return Frame("flat", c, np.asarray(back, float) / np.linalg.norm(back))


def classify_faces(mesh: trimesh.Trimesh, frame: Frame) -> tuple[np.ndarray, np.ndarray]:
    """(concealed, side) boolean masks per face. Everything not concealed is visible and keeps its wall.

    Ring: a face touches the finger when it faces the axis within `bore_tol` of the bore. A deeper inward face
    is concealed too when metal hides it along the finger axis on both sides (the inside of an existing open back
    between its rails); a gallery under a raised head is seen from the side, so it stays visible."""
    n = mesh.face_normals
    c = mesh.triangles_center
    if frame.kind == "ring":
        q = c - frame.center
        radial = q - np.outer(q @ frame.axis, frame.axis)
        r = np.linalg.norm(radial, axis=1)
        inward = -(radial / np.maximum(r, 1e-9)[:, None])
        facing = np.einsum("ij,ij->i", n, inward) > 0.3
        # local bore radius per 2° of angle: bores are not round (oval sides, flat chords under heads)
        x = np.cross(frame.up, frame.axis)
        b = ((np.arctan2(q @ x, q @ frame.up) + np.pi) / (2 * np.pi) * 180).astype(int) % 180
        r_bin = np.full(180, np.inf)
        np.minimum.at(r_bin, b[facing], r[facing])
        r_bin[~np.isfinite(r_bin)] = frame.radius
        r_bin = np.minimum(r_bin, np.minimum(np.roll(r_bin, 1), np.roll(r_bin, -1)))
        concealed = facing & (r < r_bin[b] + RULES["bore_tol"])
        deep = np.flatnonzero(facing & ~concealed & (r < frame.radius + RULES["max_back_depth"]))
        if len(deep):
            above, below = rays.metal_along(mesh, c[deep] + 0.02 * n[deep], frame.axis)
            concealed[deep[above & below]] = True
        side = np.abs(n @ frame.axis) > RULES["side_dot"]
    else:
        d = n @ frame.axis
        concealed = d > RULES["back_dot"]
        side = np.abs(d) < 1 - RULES["side_dot"]
    return concealed, side & ~concealed


# --- Voxel field ---------------------------------------------------------------------------------------------

@dataclass
class Field:
    """Everything karat-independent: grid, inside mask, distances to visible / side / concealed faces (mm)."""
    man: m3d.Manifold
    mesh: trimesh.Trimesh
    frame: Frame
    pitch: float
    origin: np.ndarray  # world position of voxel (0,0,0) centre
    inside: np.ndarray
    d_top: np.ndarray  # to visible non-side faces
    d_side: np.ndarray  # to visible side faces
    d_con: np.ndarray  # to concealed faces
    allowed: np.ndarray  # voxels a cavity may occupy (sizing segment excluded)
    concealed: np.ndarray = field(repr=False, default=None)
    visible_pts: np.ndarray = field(repr=False, default=None)
    verdict_in: dict | None = None  # castability of the input (lightening must not make it worse)

    @property
    def cast_kind(self) -> str:
        return "ring" if self.frame.kind == "ring" else "pendant"


def _surface_points(tri: np.ndarray, spacing: float, max_chunk: int = 2_000_000,
                    max_points: int = 20_000_000) -> np.ndarray:
    """Points covering each triangle at ≤ spacing (barycentric grid per triangle, grouped by subdivision).
    Long thin triangles (the rails of the 197 mm bracelet 91: 183 M points, 10 GB) make k² grid points on little
    area: above `max_points` the points are built in chunks and thinned to one sample per spacing/2 cell (actual
    surface samples, so nothing moves)."""
    e = np.stack([np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1), np.linalg.norm(tri[:, 2] - tri[:, 1], axis=1),
                  np.linalg.norm(tri[:, 0] - tri[:, 2], axis=1)], 1).max(1)
    k = np.maximum(1, np.ceil(e / spacing)).astype(int)
    thin = int(((k + 1) * (k + 2) // 2).sum()) > max_points
    out = []
    for kk in np.unique(k):
        t_all = tri[k == kk]
        i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1), indexing="ij")
        sel = i + j <= kk
        w1, w2 = i[sel] / kk, j[sel] / kk
        w0 = 1 - w1 - w2
        step = max(1, max_chunk // len(w0)) if thin else len(t_all)
        for c in range(0, len(t_all), step):
            t = t_all[c:c + step]
            p = (np.einsum("p,nj->npj", w0, t[:, 0]) + np.einsum("p,nj->npj", w1, t[:, 1])
                 + np.einsum("p,nj->npj", w2, t[:, 2])).reshape(-1, 3)
            out.append(_thin(p, spacing / 2) if thin else p)
    if not out:
        return np.zeros((0, 3))
    return _thin(np.concatenate(out), spacing / 2) if thin else np.concatenate(out)


def _thin(p: np.ndarray, cell: float) -> np.ndarray:
    """One point per cell (the first one in it)."""
    if len(p) < 2:
        return p
    _, idx = np.unique(np.floor(p / cell).astype(np.int64), axis=0, return_index=True)
    return p[np.sort(idx)]


def _rasterize(man: m3d.Manifold, origin: np.ndarray, pitch: float, shape) -> np.ndarray:
    """Inside mask from manifold slices (even-odd fill per z layer)."""
    nx, ny, nz = shape
    inside = np.zeros(shape, bool)
    for k in range(nz):
        z = origin[2] + k * pitch
        polys = man.slice(z).to_polygons()
        if not len(polys):
            continue
        acc = np.zeros((ny, nx), bool)
        for p in polys:
            p = np.asarray(p)
            if len(p) < 3:
                continue
            px = (p - origin[:2]) / pitch  # voxel-centre coordinates: centre i sits at i
            img = Image.new("1", (nx, ny))
            ImageDraw.Draw(img).polygon([(float(a), float(b)) for a, b in px], fill=1)
            acc ^= np.asarray(img, bool)
        inside[:, :, k] = acc.T
    return inside


def _edt_to(points: np.ndarray, origin, pitch, shape) -> np.ndarray:
    seed = np.ones(shape, bool)
    if len(points):
        idx = np.rint((points - origin) / pitch).astype(int)
        idx = idx[np.all((idx >= 0) & (idx < np.array(shape)), 1)]
        seed[idx[:, 0], idx[:, 1], idx[:, 2]] = False
    if seed.all():
        return np.full(shape, np.inf, np.float32)
    return (ndimage.distance_transform_edt(seed) * pitch).astype(np.float32)


def prepare(mesh, category: str | None = None, frame: Frame | None = None, pitch: float | None = None,
            back=None, classify=None) -> Field:
    """classify: (trimesh, frame) -> (concealed, side) in place of `classify_faces` (complex_seats'
    core scoop: a bangle's wrist side seen along the radius)."""
    man = as_manifold(mesh)
    tm = to_trimesh(man)
    frame = frame or detect_frame(tm, category, back)
    bb = np.asarray(man.bounding_box(), float)
    lo, hi = bb[:3], bb[3:]
    pitch = pitch or RULES["pitch"]
    pad = 3 * pitch
    vol = np.prod(hi - lo + 2 * pad)
    pitch = max(pitch, (vol / RULES["max_voxels"]) ** (1 / 3))
    origin = lo - pad
    shape = tuple(int(x) for x in np.ceil((hi - lo + 2 * pad) / pitch) + 1)
    inside = _rasterize(man, origin, pitch, shape)
    concealed, side = (classify or classify_faces)(tm, frame)
    tri = tm.triangles
    sp = pitch * 0.5
    p_top = _surface_points(tri[~concealed & ~side], sp)
    p_side = _surface_points(tri[side], sp)
    p_con = _surface_points(tri[concealed], sp)
    d_top = _edt_to(p_top, origin, pitch, shape)
    d_side = _edt_to(p_side, origin, pitch, shape)
    d_con = _edt_to(p_con, origin, pitch, shape)
    allowed = np.ones(shape, bool)
    if frame.kind == "ring":
        g = _grid_points(origin, pitch, shape)
        q = g - frame.center
        x = np.cross(frame.up, frame.axis)
        ang = np.degrees(np.arctan2(q @ x, q @ -frame.up))  # 0 = bottom of the shank
        allowed = (np.abs(ang) > RULES["sizing_arc_deg"] / 2).reshape(shape)
    vis = np.concatenate([p_top, p_side])
    tm._cache.clear()   # the Field keeps the mesh for its bounds; its triangle caches (0.7 GB on CB18) go (#376)
    return Field(man, tm, frame, pitch, origin, inside, d_top, d_side, d_con, allowed, concealed,
                 vis[:: max(1, len(vis) // 200000)])


def keep_visible(f: Field, points: np.ndarray) -> None:
    """Take the skin at these points for a visible face from now on, whatever `classify_faces` made of it (an inner wall
    seen through an openwork head): it keeps its full wall like every other one."""
    f.d_top = np.minimum(f.d_top, _edt_to(points, f.origin, f.pitch, f.inside.shape))
    f.visible_pts = np.concatenate([f.visible_pts, points])


def _grid_points(origin, pitch, shape) -> np.ndarray:
    ii = [origin[a] + np.arange(shape[a]) * pitch for a in range(3)]
    return np.stack(np.meshgrid(*ii, indexing="ij"), -1).reshape(-1, 3)


def _ball(r_vox: float) -> np.ndarray:
    n = int(math.ceil(r_vox))
    g = np.mgrid[-n:n + 1, -n:n + 1, -n:n + 1]
    return (g ** 2).sum(0) <= r_vox ** 2 + 1e-9


# --- Cavities ------------------------------------------------------------------------------------------------

@dataclass
class LightenResult:
    strategy: str
    karat: str
    version: str  # "recommended" or "lightest"
    manifold: m3d.Manifold
    volume_in_mm3: float
    volume_mm3: float
    params: dict
    checks: dict

    @property
    def saved_frac(self) -> float:
        return 1 - self.volume_mm3 / self.volume_in_mm3 if self.volume_in_mm3 else 0.0

    def summary(self) -> dict:
        return {"strategy": self.strategy, "karat": self.karat, "version": self.version,
                "volume_in_mm3": round(self.volume_in_mm3, 2), "volume_mm3": round(self.volume_mm3, 2),
                "saved_pct": round(100 * self.saved_frac, 1), "params": self.params, "checks": self.checks}


def _clean(mask: np.ndarray, f: Field, min_depth: float) -> np.ndarray:
    """Keep only metal deep enough to be worth removing; drop tiny cavities."""
    solid = mask & f.inside
    r = (min_depth / 2) / f.pitch
    if r >= 1:
        solid = ndimage.binary_opening(solid, structure=_ball(r))
    lab, n = ndimage.label(solid)
    if n:
        sizes = ndimage.sum(solid, lab, range(1, n + 1)) * f.pitch ** 3
        solid = np.isin(lab, 1 + np.flatnonzero(sizes >= RULES["min_cavity_mm3"]))
    return solid


@nb.njit(cache=True)
def _between_voxels(sd: np.ndarray, ox: float, oy: float, oz: float, p: float, x: float, y: float, z: float) -> float:
    """sd at the point (x, y, z), linear between its voxels: ox, oy, oz is where voxel 0 lies, p the pitch; far outside
    the grid. Compiled because `Manifold.level_set` asks for one point at a time, 50 million of them for the scoop of a
    ring: as Python that took 192 s of the 211 s `lighten` needed, the same arithmetic to the last bit."""
    u, v, w = (x - ox) / p, (y - oy) / p, (z - oz) / p
    i, j, k = int(u), int(v), int(w)
    if i < 0 or j < 0 or k < 0 or i >= sd.shape[0] - 1 or j >= sd.shape[1] - 1 or k >= sd.shape[2] - 1:
        return -3 * p
    a, b, c = u - i, v - j, w - k
    c00 = sd[i, j, k] * (1 - a) + sd[i + 1, j, k] * a
    c10 = sd[i, j + 1, k] * (1 - a) + sd[i + 1, j + 1, k] * a
    c01 = sd[i, j, k + 1] * (1 - a) + sd[i + 1, j, k + 1] * a
    c11 = sd[i, j + 1, k + 1] * (1 - a) + sd[i + 1, j + 1, k + 1] * a
    return (c00 * (1 - b) + c10 * b) * (1 - c) + (c01 * (1 - b) + c11 * b) * c


@nb.njit(cache=True)
def _spline(t: float):
    """The weights of a cubic B-spline's four voxels round a point t of the way from the second to the third."""
    return ((1 - t) ** 3 / 6, (3 * t ** 3 - 6 * t ** 2 + 4) / 6, (-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) / 6, t ** 3 / 6)


@nb.njit(cache=True)
def _spline_voxels(sd: np.ndarray, ox: float, oy: float, oz: float, p: float, x: float, y: float, z: float) -> float:
    """`_between_voxels` without its kinks: a cubic B-spline over the voxels. Linear between voxels the field has a kink at
    every voxel plane, the level set leaves needle facets 0.002-0.02 mm high there, and a shallow scoop can fail the
    printer's turn grade on them alone (plain band 21.0 x 1.3: 7.7 deg against 5; with this 1.8). It rounds by 0.6 voxel
    more than the linear reading, so it is the second pass only; the walls are checked on the cut metal."""
    u, v, w = (x - ox) / p, (y - oy) / p, (z - oz) / p
    i, j, k = int(u), int(v), int(w)
    if u < 1 or v < 1 or w < 1 or i >= sd.shape[0] - 2 or j >= sd.shape[1] - 2 or k >= sd.shape[2] - 2:
        return -3 * p
    wx, wy, wz = _spline(u - i), _spline(v - j), _spline(w - k)
    out = 0.0
    for a in range(4):
        for b in range(4):
            for c in range(4):
                out += wx[a] * wy[b] * wz[c] * sd[i - 1 + a, j - 1 + b, k - 1 + c]
    return out


def _to_manifold(mask: np.ndarray, f: Field) -> m3d.Manifold:
    """Binary voxel cavity → watertight manifold via level set of a signed distance (positive inside)."""
    if not mask.any():
        return m3d.Manifold()
    idx = np.argwhere(mask)
    lo = np.maximum(idx.min(0) - 4, 0)  # room for the smoothing kernel
    hi = np.minimum(idx.max(0) + 5, mask.shape)
    sub = mask[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    sd = (ndimage.distance_transform_edt(sub) - ndimage.distance_transform_edt(~sub)).astype(np.float64)
    # crossing exactly between an inside and an outside voxel centre
    sd = np.where(sd > 0, sd - 0.5, sd + 0.5)
    if RULES["smooth_vox"] > 0:  # a smooth cavity surface, not the voxel staircase
        sd = ndimage.gaussian_filter(sd, RULES["smooth_vox"], mode="nearest")
    sd = sd * f.pitch
    sd = np.clip(sd, -3 * f.pitch, 3 * f.pitch)
    sd = np.pad(sd, 1, constant_values=-3 * f.pitch)
    o = f.origin + (lo - 1) * f.pitch
    p = f.pitch
    read = _spline_voxels if RULES["spline_field"] else _between_voxels
    distance = partial(read, sd, float(o[0]), float(o[1]), float(o[2]), float(p))
    b0 = o + 0.5 * p
    b1 = o + (np.array(sd.shape) - 1.5) * p
    return m3d.Manifold.level_set(distance, [*b0, *b1], p * RULES["level_set_frac"])


def cut(man: m3d.Manifold, cavity: m3d.Manifold) -> m3d.Manifold:
    """metal − cavity. The cavity's level-set slivers are merged (simplify_mm) before the boolean, never after it:
    a simplify of the result re-triangulated the untouched visible skin too (CB08, #351: 1.49 M → 0.95 M faces,
    its turn p95 4.5° → 17°, failing the printer bar)."""
    if cavity.is_empty():
        return man
    return man - cavity.simplify(RULES["simplify_mm"])


def _protect(f: Field, wall: float, rail: float) -> np.ndarray:
    """Voxels at least wall (rail behind side faces) + one voxel of safety from every visible face."""
    m = f.pitch
    return (f.d_top > wall + m) & (f.d_side > rail + m) & f.allowed


def _sight(f: Field, pts: np.ndarray) -> np.ndarray:
    """From each point, the way to the concealed side: radially inward on a ring, toward the body on a flat piece."""
    if f.frame.kind == "ring":
        q = pts - f.frame.center
        rad = q - np.outer(q @ f.frame.axis, f.frame.axis)
        return -rad / np.maximum(np.linalg.norm(rad, axis=1), 1e-9)[:, None]
    return np.broadcast_to(f.frame.axis, pts.shape)


def _carried_out(f: Field, cav: np.ndarray, reach: int) -> np.ndarray:
    """The air `reach` voxels straight beyond each mouth of the cavity, whatever floors pass near: there is no metal there
    to keep, and a floor held in the air left the mouth narrower than the scoop, its lips a knife edge."""
    out = np.zeros_like(cav)
    mouth = np.argwhere(cav & ndimage.binary_dilation(~f.inside))
    if not len(mouth):
        return out
    pts = f.origin + mouth * f.pitch
    dirs = _sight(f, pts)
    for step in np.arange(0.5, reach + 0.25, 0.5):
        at = np.clip(np.rint((pts + step * f.pitch * dirs - f.origin) / f.pitch).astype(int), 0, np.array(cav.shape) - 1)
        out[tuple(at.T)] = True
    return out & ~f.inside


def _line_of_sight(f: Field, cav: np.ndarray, region: np.ndarray | None = None) -> np.ndarray:
    """Cavity voxels with a straight, metal-free line to the concealed side (radially inward on a ring, toward the
    body on a flat piece): a U-channel without undercuts, which investment fills and a polisher reaches. With a
    `region`, only the cavity in the region and its channel out to the concealed side are kept."""
    if region is not None:
        cav = cav & _shadow(f, cav, region)
    idx = np.argwhere(cav)
    if not len(idx):
        return cav
    pts = f.origin + idx * f.pitch
    dirs = _sight(f, pts)
    nxt = np.rint((pts + 1.5 * f.pitch * dirs - f.origin) / f.pitch).astype(int)
    nxt = np.clip(nxt, 0, np.array(cav.shape) - 1)
    flat_next = np.ravel_multi_index(nxt.T, cav.shape)
    own = np.ravel_multi_index(idx.T, cav.shape)
    reach = (~f.inside).reshape(-1).copy()
    got = np.zeros(len(idx), bool)
    for _ in range(int(20 / f.pitch)):
        new = ~got & reach[flat_next]
        if not new.any():
            break
        got |= new
        reach[own[new]] = True
    out = np.zeros_like(cav)
    out[tuple(idx[got].T)] = True
    return out


def _shadow(f: Field, cav: np.ndarray, region: np.ndarray) -> np.ndarray:
    """The region plus the cavity voxels on its straight way out (towards the concealed side, as `_line_of_sight`
    walks): the channel a local scoop needs from the core to its mouth."""
    out = region & cav
    idx = np.argwhere(out)
    if not len(idx):
        return out
    pts = f.origin + idx * f.pitch
    if f.frame.kind == "ring":
        q = pts - f.frame.center
        rad = q - np.outer(q @ f.frame.axis, f.frame.axis)
        dirs = -rad / np.maximum(np.linalg.norm(rad, axis=1), 1e-9)[:, None]
    else:
        dirs = np.broadcast_to(f.frame.axis, pts.shape)
    hi = np.array(cav.shape) - 1
    alive = np.ones(len(pts), bool)
    for k in range(1, int(20 / f.pitch)):
        q = np.clip(np.rint((pts + k * f.pitch * dirs - f.origin) / f.pitch).astype(int), 0, hi)
        alive &= cav[tuple(q.T)]
        if not alive.any():
            break
        out[tuple(q[alive].T)] = True
    return out


def _square_mouth(f: Field, raw: np.ndarray, cav: np.ndarray, min_depth: float) -> np.ndarray:
    """`_clean`'s opening rounds the cavity's rim where it meets the concealed face, which leaves a knife-edge
    fillet of metal around the whole mouth (0.10 mm on H5's pendant, #251: castability FAILs it as a web). Give back
    the protected voxels within the opening radius of both the air and the cleaned cavity, so the channel walls
    run straight out to the concealed face, as a designer's U-channel does."""
    k = int(math.ceil(min_depth / 2 / f.pitch)) + 1
    if not cav.any() or k < 2:
        return cav
    ball = _ball(k)
    near = ndimage.binary_dilation(cav, structure=ball) & ndimage.binary_dilation(~f.inside, structure=ball)
    return cav | (raw & near)


def open_back_mask(f: Field, wall: float, rail: float, min_depth: float, region: np.ndarray | None = None
                   ) -> np.ndarray:
    """region: voxels the cavity may start in (a local scoop); its line of sight to the concealed side may leave it."""
    raw = _line_of_sight(f, _protect(f, wall, rail) & f.inside, region)
    cav = _square_mouth(f, raw, _clean(raw, f, min_depth), min_depth)
    # an open back must open: keep only cavities that reach the air on the concealed side (never a sealed void)
    lab, n = ndimage.label(cav)
    if n:
        near_air = ndimage.binary_dilation(~f.inside, iterations=2)
        cav = np.isin(lab, np.unique(lab[cav & near_air]))
    # carried through the concealed face past the reach of the smoothing (4 sigma), never toward visible faces: two voxels
    # left the rounded end of the cut inside the metal, a film of 0.001 to 0.16 mm over the channel along its mouth
    reach = max(2, int(math.ceil(4 * RULES["smooth_vox"])))
    grow = ndimage.binary_dilation(cav, iterations=reach) & ~f.inside & _protect(f, wall, rail)
    # the straight columns end in a staircase of voxels at the mouth, which turned the surface of a plain band's channel
    # 4.9 degrees: one voxel wider takes it to 1.8. The wider voxel takes metal only where `_protect` allows; air needs no
    # safety voxel, only the floors themselves (the band's mouth lies just there). Air nearer a visible face than its floor
    # fails visible_unchanged and the head's core scoop was thrown away
    carried = _carried_out(f, cav, reach)
    air = ~f.inside & (f.d_top > wall) & (f.d_side > rail) & f.allowed
    return cav | grow | carried | (ndimage.binary_dilation(carried) & (air | _protect(f, wall, rail)))


def hollow_mask(f: Field, wall: float, min_depth: float, liner: float | None = None) -> np.ndarray:
    """Sealed core: wall from visible faces AND a liner (default = wall) from concealed faces."""
    liner = wall if liner is None else liner
    keep = _protect(f, wall, wall) & (f.d_con > liner + f.pitch)
    return _clean(keep, f, min_depth)


def _exit_through_concealed(f: Field, origin: np.ndarray, d: np.ndarray) -> float | None:
    """Distance at which a ray from a cavity point leaves the metal, if it leaves through a concealed face."""
    L = float(np.ptp(f.mesh.bounds, axis=0).max())
    hits = f.man.ray_cast(origin, origin + L * d)
    if not hits:
        return None
    return hits[0].distance * L if f.concealed[hits[0].face_id] else None


def _drill_dir(f: Field, p: np.ndarray) -> np.ndarray:
    if f.frame.kind == "ring":
        q = p - f.frame.center
        rad = q - (q @ f.frame.axis) * f.frame.axis
        return -rad / max(np.linalg.norm(rad), 1e-9)
    return f.frame.axis


def _drill(f: Field, cav: np.ndarray, d: float, spacing: float | None, per_cavity: int
           ) -> tuple[list[m3d.Manifold], np.ndarray]:
    """Holes of Ø d from each cavity component out through the concealed side. spacing=None → `per_cavity`
    vents per cavity (far apart); a spacing → windows on a grid over the cavity's concealed side.
    Returns the holes and the cavity voxels whose component got at least one (the rest must not be cut)."""
    holes = []
    opened = np.zeros_like(cav)
    need = d / 2 + 2 * f.pitch + _wall_of(f, cav)
    lab, _ = ndimage.label(cav)
    for c, sl in enumerate(ndimage.find_objects(lab), 1):  # per cavity, inside its own bounding box
        sub = lab[sl] == c
        idx = np.argwhere(sub) + np.array([q.start for q in sl])
        pts = f.origin + idx * f.pitch
        # room for the hole: its rim stays outside the visible-face walls
        room = (f.d_top[tuple(idx.T)] > need) & (f.d_side[tuple(idx.T)] > need)
        idx, pts = idx[room], pts[room]
        if not len(idx):
            continue
        dcon = f.d_con[tuple(idx.T)]
        # candidate spots: cavity voxels nearest the concealed side, with room for the hole
        cand = pts[np.argsort(dcon)[: max(200, len(pts) // 4)]]
        chosen = []
        if spacing:  # windows: greedy over the spots nearest the concealed side, `spacing` apart
            order = range(len(cand))
        else:  # vents: farthest-point order, so a cavity's vents sit at its opposite ends
            far = np.linalg.norm(cand - cand[0], axis=1)
            order = [0] + list(np.argsort(-far))
        tried = set()
        for i in order:
            if i in tried:
                continue
            tried.add(i)
            p = cand[i]
            if chosen and min(np.linalg.norm(p - q) for q in chosen) < (spacing or 2 * d):
                continue
            dirn = _drill_dir(f, p)
            t = _exit_through_concealed(f, p, dirn)
            if t is None:
                continue
            chosen.append(p)
            # from inside the cavity to just past the concealed face, never across the bore to the far side
            cyl = m3d.Manifold.cylinder(t + 0.3 + f.pitch, d / 2, d / 2, 24).translate([0, 0, -f.pitch])
            holes.append(cyl.transform(_align_z(dirn, p)))
            if not spacing and len(chosen) >= per_cavity:
                break
        if len(chosen) >= (1 if spacing else per_cavity):      # one vent alone lets nothing wash through
            opened[sl] |= sub
        else:
            del holes[len(holes) - len(chosen):]
    return holes, opened


def _wall_of(f: Field, cav: np.ndarray) -> float:
    """Smallest visible-face distance inside the cavity (= the wall it was built with)."""
    return float(min(f.d_top[cav].min(), f.d_side[cav].min())) if cav.any() else 0.0


def _align_z(d: np.ndarray, p: np.ndarray) -> np.ndarray:
    z = d / np.linalg.norm(d)
    x = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.column_stack([x, y, z, p])  # 3×4 affine


# --- Checks --------------------------------------------------------------------------------------------------

def castability_verdict(man: m3d.Manifold, kind: str | None = None, karat: str | None = None,
                       max_points: int = 1_500_000) -> dict:
    """engine/castability.py on a version: verdict, the verdict per check, and the SOFT_KARAT warnings.
    kind: 'ring' forces the shank rule, anything else disables it (castability.analyse)."""
    try:
        import castability as C  # noqa: PLC0415  (heavy; imported only when a verdict is asked for)
    except ImportError:  # pragma: no cover
        from . import castability as C
    m = man.to_mesh()   # the triangles to_trimesh(man).triangles gives, without a trimesh and its caches (#376)
    tris = np.asarray(m.vert_properties)[:, :3].astype(np.float64)[np.asarray(m.tri_verts)]
    del m
    k = int(str(karat).rstrip("k")) if karat else None
    rep, _ = C.analyse(tris, kind=kind, karat=k, max_points=max_points, solid=man, scale=1.0)
    del tris
    checks = {n: c.get("verdict") for n, c in (rep.get("checks") or {}).items()}
    return {"source": "engine/castability.py", "verdict": rep["verdict"], "passed": rep["verdict"] != "fail",
            "checks": checks, "karat_warnings": [w["code"] for w in rep.get("karat_warnings") or []],
            "seconds": rep.get("seconds")}


def castability_regression(v_in: dict, v_out: dict) -> bool:
    """A version is worse than its input when it fails castability while the input did not, or fails a check the
    input passed. An input that already fails is repair's job; lightening must just not add a failure."""
    if v_out["verdict"] != "fail":
        return False
    if v_in["verdict"] != "fail":
        return True
    fails_in = {n for n, v in v_in["checks"].items() if v == "fail"}
    return any(v == "fail" and n not in fails_in for n, v in v_out["checks"].items())


def _checks(f: Field, cavity: m3d.Manifold, out: m3d.Manifold, wall: float, rail: float) -> dict:
    """The cheap geometric checks (`versions` adds the castability verdict to the versions it delivers)."""
    ch = {"manifold": out.status() == m3d.Error.NoError}
    if cavity.is_empty():
        ch.update(min_wall_mm=None, visible_unchanged=True)
    else:
        cv = np.asarray(cavity.to_mesh().vert_properties)[:, :3]
        dist, _ = cKDTree(cv).query(f.visible_pts, k=1)
        ch["min_wall_mm"] = round(float(dist.min()), 3)
        # vertex spacing of the cavity is ≤ pitch, so the true surface clearance is ≥ dist − pitch
        ch["visible_unchanged"] = bool(dist.min() >= min(wall, rail) - f.pitch * 0.5)
    ch["bodies_in"] = n_solids(f.man)
    ch["bodies_out"] = n_solids(out)
    ch["sealed_voids"] = n_voids(out) - n_voids(f.man)
    ch["passed"] = bool(ch["manifold"] and ch["visible_unchanged"] and ch["bodies_out"] <= ch["bodies_in"]
                        and ch["sealed_voids"] <= 0)
    return ch


SPECK_MM3 = 1e-3  # a part this small (either sign) is a zero-volume sliver of the boolean, not a body or a void


def n_solids(man: m3d.Manifold) -> int:
    """Separate metal bodies (inner void shells, which have negative volume, and slivers are not bodies)."""
    return sum(1 for p in man.decompose() if p.volume() >= SPECK_MM3)


def n_voids(man: m3d.Manifold) -> int:
    return sum(1 for p in man.decompose() if p.volume() <= -SPECK_MM3)


def _drop_specks(man: m3d.Manifold, n_bodies: int) -> tuple[m3d.Manifold, float]:
    """The voxel staircase can leave loose specks (≪ 0.01 mm³) where a cavity mouth meets a curved face, and the
    boolean / simplify zero-volume slivers: keep the `n_bodies` largest bodies (the input's count) and the real
    voids (the checks judge them), and report the volume dropped."""
    parts = man.decompose()
    voids = [p for p in parts if p.volume() <= -SPECK_MM3]
    solids = sorted((p for p in parts if p.volume() > -SPECK_MM3), key=lambda p: -p.volume())
    if len(solids) <= n_bodies and len(solids) + len(voids) == len(parts):
        return man, 0.0
    dropped = sum(p.volume() for p in solids[n_bodies:])
    keep = solids[:n_bodies] + voids
    return (m3d.Manifold.compose(keep) if len(keep) > 1 else keep[0]), float(dropped)


# --- Strategies ----------------------------------------------------------------------------------------------

STRATEGIES = ("open_back", "hollow_vented", "openwork_back")


def karat_key(karat) -> str:
    """18, "18" or "18k" → "18k"."""
    return f"{int(str(karat).lower().rstrip('k'))}k"


def lighten(f: Field, strategy: str, karat: str = "18k", version: str = "lightest", wall: float | None = None,
            rail: float | None = None, region: np.ndarray | None = None) -> LightenResult:
    """wall / rail: a thicker wall than the karat floor where a later step needs it (complex_seats: the pavé's
    seat, skin and cavity sit in the wall left under a sculpted figure); never thinner than the floor."""
    karat = karat_key(karat)
    fl = (KARAT_FLOORS if version == "lightest" else RECOMMENDED)[karat]
    wall, rail = max(fl["wall"], wall or 0.0), max(fl["rail"], rail or 0.0)
    min_depth = RULES["min_depth_lightest" if version == "lightest" else "min_depth_recommended"]
    params = {"wall": wall, "rail": rail, "min_depth": min_depth, "pitch": round(f.pitch, 3)}
    if strategy == "open_back":
        cav_mask = open_back_mask(f, wall, rail, min_depth, region)
        cavity = _to_manifold(cav_mask, f)
    elif strategy in ("hollow_vented", "openwork_back"):
        liner = RULES["liner"] if strategy == "openwork_back" else wall
        cav_mask = hollow_mask(f, wall, min_depth, liner)
        if strategy == "hollow_vented":
            core = cav_mask
            # the back is opened first, as the designer does (metals_casting/README.md); vents only for what that
            # does not reach, and what neither opens stays solid
            scoop = open_back_mask(f, wall, rail, min_depth, region=core)
            opened = ndimage.label(scoop)[1]
            left = core & ~scoop
            holes, cav_mask = _drill(f, left, RULES["vent_d"], None, RULES["vents_per_cavity"]) if left.any() \
                else ([], left)
            cav_mask = cav_mask | scoop
            params.update(vent_d=RULES["vent_d"] if holes else None, vents=len(holes) + opened, open_backs=opened)
        else:
            holes, cav_mask = _drill(f, cav_mask, RULES["window_d"], RULES["window_d"] + RULES["window_bridge"], 0)
            params.update(liner=liner, window_d=RULES["window_d"], windows=len(holes))
        cavity = _to_manifold(cav_mask, f)  # only cavities that got a vent or window: never a sealed hollow
        if holes:
            cavity = cavity + m3d.Manifold.batch_boolean(holes, m3d.OpType.Add) if len(holes) > 1 \
                else cavity + holes[0]
    else:
        raise ValueError(f"unknown strategy {strategy!r}; use one of {STRATEGIES}")
    out = cut(f.man, cavity)
    out, specks = _drop_specks(out, n_solids(f.man))
    params["specks_dropped_mm3"] = round(specks, 4)
    vin = f.man.volume()
    ch = _checks(f, cavity, out, wall, rail)
    ch["specks_ok"] = specks <= 0.005 * vin
    ch["passed"] = ch["passed"] and ch["specks_ok"]
    if not ch["passed"]:  # never deliver an unsafe lightening: fall back to the unchanged metal
        ch["fallback"] = "unchanged (a check failed)"
        ch["would_save_pct"] = round(100 * (1 - out.volume() / vin), 1)
        out = f.man
    return LightenResult(strategy, karat, version, out, vin, out.volume(), params, ch)


OPENWORK_WORDS = ("openwork", "filigree", "lattice", "lace", "pierced", "dome")


def has_openwork(spec=None, piece_type: str | None = None) -> bool:
    """The design already has openwork (DesignSpec `openwork`, filigree/lattice techniques, or such a type)."""
    words = [piece_type or ""]
    if spec is not None:
        s = (spec.to_dict() if hasattr(spec, "to_dict") else asdict(spec) if is_dataclass(spec) else dict(spec))
        if s.get("openwork"):
            return True
        words += [str((s.get("piece") or {}).get("type", ""))] + [str(t) for t in s.get("techniques") or []]
    return any(w in x for x in words for w in OPENWORK_WORDS)


def default_strategies(f: Field, category: str | None = None, piece_type: str | None = None,
                       openwork: bool = False) -> list[str]:
    """Which methods designers use for this kind of piece (CONVENTIONS §1, GROUP_* weight strategies).
    New windows (openwork_back) only where the design already has openwork."""
    if piece_type and any(s in piece_type for s in ("link", "chain", "curb", "rope")):
        out = ["hollow_vented", "open_back"]  # 91, 20: hollow vented links
    elif f.frame.kind == "ring":
        out = ["open_back"]
    else:
        out = ["open_back", "hollow_vented"]
    return out + (["openwork_back"] if openwork else [])


def input_verdict(f: Field) -> dict:
    """Castability of the input, once per Field (the karat only adds warnings, never changes a verdict)."""
    if f.verdict_in is None:
        f.verdict_in = castability_verdict(f.man, f.cast_kind)
    return f.verdict_in


def _cast_ok(f: Field, r: LightenResult) -> bool:
    """Run engine/castability.py on a version (unchanged metal reuses the input's verdict) and record it."""
    vin = input_verdict(f)
    v = dict(vin) if r.manifold is f.man else castability_verdict(r.manifold, f.cast_kind, r.karat)
    v["verdict_in"] = vin["verdict"]
    v["regression"] = castability_regression(vin, v)
    r.checks["castability"] = v
    return not v["regression"]


def _why_not(r: LightenResult) -> str:
    """Why a candidate is not the lighter version, with the numbers a builder needs to make one by hand."""
    ch = r.checks
    if ch["passed"]:
        return f"{r.strategy} takes out {100 * r.saved_frac:.1f} %"
    said = {"manifold": (not ch["manifold"], "the metal is no closed solid"),
            "wall": (not ch["visible_unchanged"], f"{ch['min_wall_mm']} mm left under a visible face, "
                                                  f"{min(r.params['wall'], r.params['rail']):g} needed"),
            "bodies": (ch["bodies_out"] > ch["bodies_in"], f"it falls into {ch['bodies_out']} bodies, not {ch['bodies_in']}"),
            "voids": (ch["sealed_voids"] > 0, f"{ch['sealed_voids']} sealed hollows"),
            "specks": (not ch["specks_ok"], f"{r.params['specks_dropped_mm3']} mm3 comes off loose")}
    return f"{r.strategy} would take out {ch['would_save_pct']} %, but " + ", ".join(t for bad, t in said.values() if bad)


def _unchanged(f: Field, karat: str, version: str, note: str) -> LightenResult:
    return LightenResult("none", karat, version, f.man, f.man.volume(), f.man.volume(), {}, {"passed": True,
                         "note": note})


def versions(mesh, karat: str = "18k", category: str | None = None, piece_type: str | None = None,
             field_: Field | None = None, strategies: list[str] | None = None, openwork: bool | None = None,
             spec=None, castability: bool = True, figurative: bool | None = None) -> dict[str, LightenResult]:
    """The two weight versions of one design for one karat.

    recommended = designer-standard: open back only under masses deep enough that designers hollow them
    (signet-style 1.0+ deep scoops, durable karat walls); otherwise the metal as built.
    lightest = every allowed method at the karat floors; the lightest candidate that passes every check.
    castability: each delivered version goes through engine/castability.py; one that castability rates worse than
    the input is replaced by the next safe candidate (finally the unchanged metal). openwork: None = from `spec` /
    `piece_type` (`has_openwork`). figurative: None = from `spec` / `piece_type` (`sculpt.is_figurative`); a sculpted
    figure goes to `engine/sculpt.py` (open-back scoop + vented reverse hollowing + feed-path checks, #77).
    """
    if figurative is None:
        figurative = field_ is None and not strategies and _sculpt().is_figurative(spec, piece_type)
    if figurative:
        return _sculpt().figure_versions(mesh, karat, category)
    karat = karat_key(karat)
    f = field_ or prepare(mesh, category)
    if openwork is None:
        openwork = has_openwork(spec, piece_type)
    rec = lighten(f, "open_back", karat, "recommended")
    if not rec.checks["passed"]:
        rec = _unchanged(f, karat, "recommended", "recommended scoop failed a geometry check")
    if castability and not _cast_ok(f, rec):
        bad = rec.checks["castability"]
        rec = _unchanged(f, karat, "recommended", "recommended scoop failed castability: metal as built")
        rec.checks["rejected_castability"] = bad
        _cast_ok(f, rec)
    cands, refused = [], []
    for s in strategies or default_strategies(f, category, piece_type, openwork):
        r = lighten(f, s, karat, "lightest")
        if r.checks["passed"] and r.volume_mm3 < rec.volume_mm3:  # a dropped one frees its solid now, not at the end
            cands.append(r)                                       # (CB18: 4.2 M faces a candidate, #376)
        else:
            refused.append(_why_not(r))
        del r
    cands.sort(key=lambda r: r.volume_mm3)
    best, rejected = None, []
    while cands:
        r = cands.pop(0)                                         # tried candidates are released as they fail
        if not castability or _cast_ok(f, r):
            best = r
            break
        rejected.append({"strategy": r.strategy, "castability": r.checks["castability"]})
    del cands
    if best is None:
        best = LightenResult(rec.strategy, karat, "lightest", rec.manifold, rec.volume_in_mm3, rec.volume_mm3,
                             rec.params, {**rec.checks, "note": "no lighter safe option than recommended"})
    best.checks["refused"] = refused
    if rejected:
        best.checks["rejected_castability"] = rejected
    return {"recommended": rec, "lightest": best}


def printer_guard(mesh: trimesh.Trimesh, vs: dict[str, LightenResult], f_man: m3d.Manifold | None = None
                  ) -> dict[str, LightenResult]:
    """The printer bar no worse (#351): a version whose cavity fails a printer grade (detail_metrics.printer_ready)
    that the input passed is replaced by the metal as built, with the reason recorded. The cavity is smoothed
    (RULES smooth_vox), so this only fires on a surface the smoothing could not save."""
    import detail_metrics as D
    m0, out, man, seen = None, {}, f_man, []
    for name, r in vs.items():
        if r.strategy == "none" or r.manifold is man:
            out[name] = r
            continue
        # each mesh is measured once, on a view of its own arrays so trimesh's caches (1.3 GB of face adjacency on
        # CB18's 4.2 M faces, left on the job's mesh) go with it; the lightest version is often the recommended scoop
        # again (CB18: open_back twice), the same metal, so its measure is reused (#376)
        m0 = m0 or _measure(D, mesh.vertices, mesh.faces)
        mesh_r = r.manifold.to_mesh()
        m1 = next((m for mr, m in seen if _same_mesh(mr, mesh_r)), None)
        if m1 is None:
            m1 = _measure(D, np.asarray(mesh_r.vert_properties)[:, :3], np.asarray(mesh_r.tri_verts))
            seen.append((mesh_r, m1))
        why = D.printer_regressions(m0, m1)
        r.checks["printer"] = {"turn_deg": m1.get("turn_wide_deg", m1["turn_deg"]), "chord_um": m1["chord_um"]["p95"],
                               "turn_in_deg": m0.get("turn_wide_deg", m0["turn_deg"]), "regressions": why}
        if why:
            man = man if man is not None else as_manifold(mesh)
            u = LightenResult("none", r.karat, name, man, r.volume_in_mm3, r.volume_in_mm3, {},
                              {"passed": True, "note": "the scoop failed the printer bar: metal as built",
                               "rejected_printer": {"strategy": r.strategy, "saved_pct": round(100 * r.saved_frac, 1),
                                                    "regressions": why}})
            vin = (r.checks.get("castability") or {}).get("verdict_in")
            if vin is not None:
                u.checks["castability"] = {"verdict": vin, "verdict_in": vin, "regression": False}
            r = u
        out[name] = r
    if out.get("lightest") is not None and out.get("recommended") is not None \
            and out["lightest"].volume_mm3 > out["recommended"].volume_mm3:  # the lightest is never heavier
        rec = out["recommended"]
        out["lightest"] = LightenResult(rec.strategy, rec.karat, "lightest", rec.manifold, rec.volume_in_mm3,
                                        rec.volume_mm3, rec.params, {**rec.checks, "note": "no lighter safe option "
                                                                     "than recommended (printer bar)"})
    return out


def _measure(D, vertices, faces) -> dict:
    """detail_metrics.measure on a fresh view of the arrays: its trimesh caches are freed with the view."""
    m = D.measure(trimesh.Trimesh(vertices, faces, process=False))
    gc.collect()
    return m


def _same_mesh(a, b) -> bool:
    """Two manifold3d meshes with the same vertices and triangles (the same metal, from two candidates)."""
    ta, tb, va, vb = (np.asarray(x) for x in (a.tri_verts, b.tri_verts, a.vert_properties, b.vert_properties))
    return ta.shape == tb.shape and va.shape == vb.shape and np.array_equal(ta, tb) and np.array_equal(va, vb)


def _sculpt():
    try:
        import sculpt  # noqa: PLC0415  (engine/sculpt.py imports this module)
    except ImportError:  # pragma: no cover
        from . import sculpt
    return sculpt


def shank_floor(karat: str, style: str = "classic") -> dict:
    """Minimum shank section for engine/shank.py's lightest version: thickness from engine/karat.py (CONVENTIONS §2
    floors 1.0 fashion / 1.7 classic, scaled for 21k/22k); width = the designer minimum (1.28 fashion, 2.0
    classic, 4.0 band)."""
    k = int(karat.rstrip("k"))
    part = {"fashion": "shank_fashion", "classic": "shank_classic", "band": "shank_fashion"}[style]
    width = {"fashion": 1.28, "classic": 2.0, "band": 4.0}[style]
    t = _karat.part_minimum(part, k)
    if style == "band":
        t = max(t, _karat.scale_part("structural_wall", 1.4, k))  # wide bands ship 1.4–1.75 thick
    return {"thickness": t, "width": width}
