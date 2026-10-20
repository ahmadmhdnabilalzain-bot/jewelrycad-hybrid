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
  CONVENTIONS §4 floors for resin: wall ≥ 0.4, vents ≥ 0.8.
- **openwork back** (`openwork_back`): the cavity keeps a liner on the concealed side, and windows are pierced
  only through that concealed liner. Pavedome-style boxes on a 0.6 liner, vented by holes (GROUP_figurative §4.5);
  "open window under each stone" (ADCAD-323). Visible faces are never pierced.
- **thinning to the karat minimums**: the wall left under visible faces IS the karat floor (`KARAT_FLOORS`), so
  every scoop thins walls and the shank sides down to that floor, and no further. Thin parts (prongs, beads,
  filigree, fashion shanks ≤ 1.4 thick) are never touched, because nothing is removed shallower than `min_depth`.

How (voxel distance field, then an exact boolean):
1. Classify the mesh faces as visible or concealed (`classify_faces`).
2. Voxelise (manifold slices). Distance to visible faces (EDT of densely sampled surface seeds).
3. Cavity = voxels farther than wall (+ one voxel safety margin) from every visible face. Morphological opening
   with a ball of `min_depth / 2` drops slivers and gives the channel a rounded floor. Sizing segment excluded.
4. Cavity → manifold (`Manifold.level_set`), then `metal − cavity`. The surface outside the cavity is the
   input's own triangles, so the visible design is bit-identical.
5. Checks: no sealed void, every new wall ≥ the floor from visible faces, manifold, no new bodies, and
   `engine/castability.analyse` may not gain a failing check (`castability_verdict`).

Karat floors: the 18k designer floors scaled for soft 21k/22k by engine/karat.py (gold-production knowledge).
All lengths are in mm.

    res = versions(metal, karat="18k", category="ring")
    res["recommended"].manifold, res["lightest"].manifold, res["lightest"].volume_mm3
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

try:  # engine/ on sys.path (CI runs tests from engine/) or the package layout
    import judge as _judge
    import karat as _karat
except ImportError:  # pragma: no cover
    from . import judge as _judge
    from . import karat as _karat

KARATS = ("18k", "21k", "22k", "14k")

# --- Rules ----------------------------------------------------------------------------------------------------
# Walls at 18k (the designer floors). wall = metal left under a visible face; rail = metal left behind a side face
# (the edges that hold the ring size). Lightest: open-back wall 0.7 (a1 tiles 0.6 in 18k; hollow figurative shells
# 0.45–0.6; brief 0.6–1.2), rails 0.9 (panther 1.0–1.6). Recommended = designer-standard durable build: only masses
# designers would hollow are scooped (signet plate 1.25–1.4 over a 1.55–1.65 deep back, CONVENTIONS §2 / D C12).
BASE_FLOORS = {"lightest": {"wall": 0.7, "rail": 0.9}, "recommended": {"wall": 1.25, "rail": 1.25}}


def floors(karat: str, version: str = "lightest") -> dict:
    """Walls per karat: soft 21k/22k scale the 18k floor by the gold-production 'flat' multiplier for a structural
    wall (engine/karat.py ← knowledge/expert/gold_production/engine_defaults.yaml: 21k ×1.24, 22k ×1.36, rounded
    up to 0.05); 14k keeps the 18k floor (the designer floors stay the floors)."""
    k = int(karat.rstrip("k"))
    return {n: _karat.scale_part("structural_wall", v, k) for n, v in BASE_FLOORS[version].items()}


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
    "vent_d": 0.8,               # CONVENTIONS §4: hollow links vented, ≥ 0.8 for resin
    "vents_per_cavity": 2,
    "liner": 0.6,                # openwork back: pavedome liner 0.6
    "window_d": 1.6,             # openwork back windows (concealed liner only)
    "window_bridge": 1.2,        # metal between windows
    "max_voxels": 30e6,
    "pitch": 0.1,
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


def classify_faces(mesh: trimesh.Trimesh, frame: Frame, man: m3d.Manifold | None = None
                   ) -> tuple[np.ndarray, np.ndarray]:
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
            man = man or as_manifold(mesh)
            L = float(np.ptp(mesh.bounds, axis=0).max())
            start = c[deep] + 0.02 * n[deep]
            ax = frame.axis
            hidden = [bool(man.ray_cast(p, p + L * ax)) and bool(man.ray_cast(p, p - L * ax)) for p in start]
            concealed[deep[np.asarray(hidden)]] = True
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


def _surface_points(tri: np.ndarray, spacing: float) -> np.ndarray:
    """Points covering each triangle at ≤ spacing (barycentric grid per triangle, grouped by subdivision)."""
    e = np.stack([np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1), np.linalg.norm(tri[:, 2] - tri[:, 1], axis=1),
                  np.linalg.norm(tri[:, 0] - tri[:, 2], axis=1)], 1).max(1)
    k = np.maximum(1, np.ceil(e / spacing)).astype(int)
    out = []
    for kk in np.unique(k):
        t = tri[k == kk]
        i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1), indexing="ij")
        sel = i + j <= kk
        w1, w2 = i[sel] / kk, j[sel] / kk
        w0 = 1 - w1 - w2
        out.append((np.einsum("p,nj->npj", w0, t[:, 0]) + np.einsum("p,nj->npj", w1, t[:, 1])
                    + np.einsum("p,nj->npj", w2, t[:, 2])).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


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
            back=None) -> Field:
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
    concealed, side = classify_faces(tm, frame, man)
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
    return Field(man, tm, frame, pitch, origin, inside, d_top, d_side, d_con, allowed, concealed,
                 vis[:: max(1, len(vis) // 200000)])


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


def _to_manifold(mask: np.ndarray, f: Field) -> m3d.Manifold:
    """Binary voxel cavity → watertight manifold via level set of a signed distance (positive inside)."""
    if not mask.any():
        return m3d.Manifold()
    idx = np.argwhere(mask)
    lo = np.maximum(idx.min(0) - 3, 0)
    hi = np.minimum(idx.max(0) + 4, mask.shape)
    sub = mask[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    sd = (ndimage.distance_transform_edt(sub) - ndimage.distance_transform_edt(~sub)).astype(np.float64)
    # crossing exactly between an inside and an outside voxel centre
    sd = np.where(sd > 0, sd - 0.5, sd + 0.5) * f.pitch
    sd = np.clip(sd, -3 * f.pitch, 3 * f.pitch)
    sd = np.pad(sd, 1, constant_values=-3 * f.pitch)
    mv = memoryview(np.ascontiguousarray(sd))
    o = f.origin + (lo - 1) * f.pitch
    p = f.pitch
    nx, ny, nz = sd.shape

    def fn(x, y, z):
        u, v, w = (x - o[0]) / p, (y - o[1]) / p, (z - o[2]) / p
        i, j, k = int(u), int(v), int(w)
        if i < 0 or j < 0 or k < 0 or i >= nx - 1 or j >= ny - 1 or k >= nz - 1:
            return -3 * p
        a, b, c = u - i, v - j, w - k
        c00 = mv[i, j, k] * (1 - a) + mv[i + 1, j, k] * a
        c10 = mv[i, j + 1, k] * (1 - a) + mv[i + 1, j + 1, k] * a
        c01 = mv[i, j, k + 1] * (1 - a) + mv[i + 1, j, k + 1] * a
        c11 = mv[i, j + 1, k + 1] * (1 - a) + mv[i + 1, j + 1, k + 1] * a
        return (c00 * (1 - b) + c10 * b) * (1 - c) + (c01 * (1 - b) + c11 * b) * c

    b0 = o + 0.5 * p
    b1 = o + (np.array(sd.shape) - 1.5) * p
    return m3d.Manifold.level_set(fn, [*b0, *b1], p)


def _protect(f: Field, wall: float, rail: float) -> np.ndarray:
    """Voxels at least wall (rail behind side faces) + one voxel of safety from every visible face."""
    m = f.pitch
    return (f.d_top > wall + m) & (f.d_side > rail + m) & f.allowed


def _line_of_sight(f: Field, cav: np.ndarray) -> np.ndarray:
    """Cavity voxels with a straight, metal-free line to the concealed side (radially inward on a ring, toward the
    body on a flat piece): a U-channel without undercuts, which investment fills and a polisher reaches."""
    idx = np.argwhere(cav)
    if not len(idx):
        return cav
    pts = f.origin + idx * f.pitch
    if f.frame.kind == "ring":
        q = pts - f.frame.center
        rad = q - np.outer(q @ f.frame.axis, f.frame.axis)
        dirs = -rad / np.maximum(np.linalg.norm(rad, axis=1), 1e-9)[:, None]
    else:
        dirs = np.broadcast_to(f.frame.axis, pts.shape)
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


def open_back_mask(f: Field, wall: float, rail: float, min_depth: float) -> np.ndarray:
    cav = _clean(_line_of_sight(f, _protect(f, wall, rail) & f.inside), f, min_depth)
    # an open back must open: keep only cavities that reach the air on the concealed side (never a sealed void)
    lab, n = ndimage.label(cav)
    if n:
        near_air = ndimage.binary_dilation(~f.inside, iterations=2)
        cav = np.isin(lab, np.unique(lab[cav & near_air]))
    # extend one or two voxels through the concealed face so the boolean cuts cleanly (never toward visible faces)
    grow = ndimage.binary_dilation(cav, iterations=2) & ~f.inside & _protect(f, wall, rail)
    return cav | grow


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
        if chosen:
            opened[sl] |= sub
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

def castability_verdict(man: m3d.Manifold, kind: str | None = None) -> dict:
    """engine/castability.analyse (pass / warn / fail per check); a stub (manifold + sealed voids) if it is missing."""
    try:
        import castability  # noqa: PLC0415
    except ImportError:  # pragma: no cover
        castability = None
    if castability is not None and hasattr(castability, "analyse"):
        rep, _ = castability.analyse(np.asarray(to_trimesh(man).triangles), kind=kind)
        return {"source": "engine/castability.py", "verdict": rep["verdict"], "passed": rep["verdict"] != "fail",
                "checks": {k: v["verdict"] for k, v in (rep.get("checks") or {}).items()},
                **({"reason": rep["reason"]} if "reason" in rep else {})}
    parts = man.decompose()
    sealed = sum(1 for p in parts if p.volume() < 0)
    return {"source": "stub (engine/castability.py missing)", "passed": man.status() == m3d.Error.NoError
            and sealed == 0, "sealed_voids": sealed, "bodies": len(parts)}


def _regression(vin: dict, vout: dict) -> tuple[bool, list, list]:
    """Lightening must not make castability worse: no check may become 'fail' (new warnings are reported)."""
    ci, co = vin.get("checks", {}), vout.get("checks", {})
    new_fail = [c for c, v in co.items() if v == "fail" and ci.get(c) != "fail"]
    new_warn = [c for c, v in co.items() if v == "warn" and ci.get(c) == "pass"]
    worse = bool(new_fail) or (vin["passed"] and not vout["passed"])
    if "sealed_voids" in vout:
        worse |= vout["sealed_voids"] > vin.get("sealed_voids", 0)
    return worse, new_fail, new_warn


def _checks(f: Field, cavity: m3d.Manifold, out: m3d.Manifold, wall: float, rail: float) -> dict:
    """The cheap geometric checks (the castability verdict is added by `cast_check`)."""
    ch = {"manifold": out.status() == m3d.Error.NoError, "empty": cavity.is_empty()}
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
    ch["passed"] = bool(ch["manifold"] and ch["visible_unchanged"] and ch["bodies_out"] <= ch["bodies_in"])
    return ch


def cast_check(f: Field, r: "LightenResult") -> "LightenResult":
    """Add the castability verdict to a result; an unsafe one falls back to the unchanged metal."""
    if f.verdict_in is None:
        f.verdict_in = castability_verdict(f.man, f.cast_kind)
    ch = r.checks
    if ch.get("empty") or r.manifold is f.man:
        cv = dict(f.verdict_in)
        worse, new_fail, new_warn = False, [], []
    else:
        cv = castability_verdict(r.manifold, f.cast_kind)
        worse, new_fail, new_warn = _regression(f.verdict_in, cv)
    cv.update(passed_in=f.verdict_in["passed"], verdict_in=f.verdict_in.get("verdict"), regression=worse,
              new_fail=new_fail, new_warn=new_warn)
    ch["castability"] = cv
    if worse and ch["passed"]:
        ch["passed"] = False
        ch["fallback"] = "unchanged (castability got worse)"
        r.manifold = f.man
        r.volume_mm3 = f.man.volume()
    return r


def n_solids(man: m3d.Manifold) -> int:
    """Separate metal bodies (inner void shells, which have negative volume, are not bodies)."""
    return sum(1 for p in man.decompose() if p.volume() >= 0)


def _drop_specks(man: m3d.Manifold, n_bodies: int) -> tuple[m3d.Manifold, float]:
    """The voxel staircase can leave loose specks (≪ 0.01 mm³) where a cavity mouth meets a curved face: keep the
    `n_bodies` largest bodies (the input's count) and report the volume dropped."""
    parts = man.decompose()
    voids = [p for p in parts if p.volume() < 0]  # inner shells of a void: never a speck (the checks judge them)
    solids = sorted((p for p in parts if p.volume() >= 0), key=lambda p: -p.volume())
    if len(solids) <= n_bodies:
        return man, 0.0
    dropped = sum(p.volume() for p in solids[n_bodies:])
    keep = solids[:n_bodies] + voids
    return (m3d.Manifold.compose(keep) if len(keep) > 1 else keep[0]), float(dropped)


# --- Strategies ----------------------------------------------------------------------------------------------

STRATEGIES = ("open_back", "hollow_vented", "openwork_back")


def lighten(f: Field, strategy: str, karat: str = "18k", version: str = "lightest", cast: bool = True
            ) -> LightenResult:
    """One strategy at one karat. cast=False skips the (slow) castability verdict; `versions` adds it only to the
    candidates it is about to choose."""
    floors = (KARAT_FLOORS if version == "lightest" else RECOMMENDED)[karat]
    wall, rail = floors["wall"], floors["rail"]
    min_depth = RULES["min_depth_lightest" if version == "lightest" else "min_depth_recommended"]
    params = {"wall": wall, "rail": rail, "min_depth": min_depth, "pitch": round(f.pitch, 3)}
    if strategy == "open_back":
        cav_mask = open_back_mask(f, wall, rail, min_depth)
        cavity = _to_manifold(cav_mask, f)
    elif strategy in ("hollow_vented", "openwork_back"):
        liner = RULES["liner"] if strategy == "openwork_back" else wall
        cav_mask = hollow_mask(f, wall, min_depth, liner)
        if strategy == "hollow_vented":
            holes, cav_mask = _drill(f, cav_mask, RULES["vent_d"], None, RULES["vents_per_cavity"])
            params.update(vent_d=RULES["vent_d"], vents=len(holes))
        else:
            holes, cav_mask = _drill(f, cav_mask, RULES["window_d"], RULES["window_d"] + RULES["window_bridge"], 0)
            params.update(liner=liner, window_d=RULES["window_d"], windows=len(holes))
        cavity = _to_manifold(cav_mask, f)  # only cavities that got a vent or window: never a sealed hollow
        if holes:
            cavity = cavity + m3d.Manifold.batch_boolean(holes, m3d.OpType.Add) if len(holes) > 1 \
                else cavity + holes[0]
    else:
        raise ValueError(f"unknown strategy {strategy!r}; use one of {STRATEGIES}")
    out = f.man - cavity if not cavity.is_empty() else f.man
    out, specks = _drop_specks(out, n_solids(f.man))
    params["specks_dropped_mm3"] = round(specks, 4)
    vin = f.man.volume()
    ch = _checks(f, cavity, out, wall, rail)
    ch["specks_ok"] = specks <= 0.005 * vin
    ch["passed"] = ch["passed"] and ch["specks_ok"]
    if not ch["passed"]:  # never deliver an unsafe lightening: fall back to the unchanged metal
        ch["fallback"] = "unchanged (a check failed)"
        out = f.man
    r = LightenResult(strategy, karat, version, out, vin, out.volume(), params, ch)
    return cast_check(f, r) if cast else r


def default_strategies(f: Field, category: str | None = None, piece_type: str | None = None) -> list[str]:
    """Which methods designers use for this kind of piece (CONVENTIONS §1, GROUP_* weight strategies)."""
    if piece_type and any(s in piece_type for s in ("link", "chain", "curb", "rope")):
        return ["hollow_vented", "open_back"]  # 91, 20: hollow vented links
    if f.frame.kind == "ring":
        return ["open_back", "openwork_back"]
    return ["open_back", "openwork_back", "hollow_vented"]


def versions(mesh, karat: str = "18k", category: str | None = None, piece_type: str | None = None,
             field_: Field | None = None, strategies: list[str] | None = None) -> dict[str, LightenResult]:
    """The two weight versions of one design for one karat.

    recommended = designer-standard: open back only under masses deep enough that designers hollow them
    (signet-style 1.0+ deep scoops, durable walls); otherwise the metal as built.
    lightest = every allowed method at the karat floors; the lightest result that passes every check.
    """
    f = field_ or prepare(mesh, category)
    rec = lighten(f, "open_back", karat, "recommended")
    cands = [lighten(f, s, karat, "lightest", cast=False) for s in strategies or default_strategies(f, category,
                                                                                                       piece_type)]
    best = None
    for r in sorted((c for c in cands if c.checks["passed"]), key=lambda c: c.volume_mm3):
        if cast_check(f, r).checks["passed"]:  # the lightest candidate that also casts
            best = r
            break
    if best is None or best.volume_mm3 > rec.volume_mm3:
        best = LightenResult(rec.strategy, karat, "lightest", rec.manifold, rec.volume_in_mm3, rec.volume_mm3,
                             rec.params, {**rec.checks, "note": "no lighter safe option than recommended"})
    return {"recommended": rec, "lightest": best}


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
