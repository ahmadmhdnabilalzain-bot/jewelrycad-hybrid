"""The exact functional CAD on top of a general body (brief 01, engine/cad/freeform.py calls `apply`).

`apply(body, request)` takes a closed solid (manifold3d, mm, canonical frame) and adds, in this order: the back
(flat cut or scooped hollow), the attachment pads, the finger bore, the stone seats. It returns the finished metal,
the stone placements and one record per exact element {element, detail, ...numbers}. A feature that cannot be built
raises FreeformError(step="function", part, message with the number); nothing is skipped.

Seats are engine/seats.py's parts; the voxel raster of the scoop is engine/lighten.py's. A `footing` is a column that
carries a pad or a setting down into the body where the surface falls away; a `bridge` joins it where no level of the
column lies wholly in metal; a `boss_behind` adds metal under a stone where the body is too thin for the pavilion and
the wall. A head whose
pavilion would come nearer the finger hole than the wall is raised until it clears. Prong, claw, bead and pave stones have metal over the girdle. Bezel and flush stones have a rim above the
girdle beside them that the setter burnishes over (seats.collet_setting, CIP-031); as built they do not yet hold
against lifting. Each seat's record says which.
"""
from __future__ import annotations

import itertools
import math

import lighten
import manifold3d as m3d
import numpy as np
import seats as S
import trimesh
from scipy import ndimage
from scipy.spatial import ConvexHull, cKDTree
from skimage.measure import marching_cubes

from cad import freeform_walls, shanks
from cad.freeform_types import FreeformError, Request
from cad.types import StonePlacement

EMBED_MM = 0.2           # how far added metal reaches into the body (seats.RULES['prong_embed'])
CONTAINED_MM3 = 1e-4     # a base slice with less than this outside the metal is wholly inside it
MAX_LOST_MM3 = 0.01      # loose slivers up to this may be dropped after a boolean; more is a broken piece
MAX_LIFT_MM = 3.0        # a head raised further than this is a different design: refused with the number
STONE_OVERLAP_MAX = 0.02  # metal inside the stone, as a share of the stone (brief: <= 2 %)
BORE_SEGMENTS = 720      # facet sag of an 18 mm bore 0.0001 mm
JOIN_DEG = 3.0             # an exact shank runs this far into the body it joins
JOIN_R = 1.0               # mm: inner corners at an exact shank's ends are blended with this radius (about 2 mm of blend)
JOIN_PITCH = 0.04
BAND_SECTORS = 180
BAND_MARGIN_MM = 0.2     # the fill under the surface fit stands this much over min_band: the fit moves it less
BAND_SMOOTH = 7          # sectors the band's width is taken over (median), so the fill's flanks do not step
SLOT_MM = 0.4            # a break across the band this wide, open to the outside, is a gap of the sketch: left open
SLOT_DEPTH_MM = 1.5      # ... no metal begins within this beyond min_band there
ARM_MIN_MM = 0.6         # ... and at least this much band on each side of it (a split shank's arm)
RUN_OUT_MM = 1.5         # the groove that carries an opening's line on fades out over this
TUCK_MM = 0.01           # how far inside the body's outline the fill of the band runs
BAND_GAP_MAX_DEG = 30.0  # a longer arc without metal is not a band that can be completed
SCOOP_PITCH_MM = 0.1
SCOOP_SAFETY_VOXELS = 2.0  # the raster fills every pixel the outline touches (up to 1 voxel) and smoothing moves the skin


def apply(body: m3d.Manifold, request: Request) -> tuple[m3d.Manifold, list[StonePlacement], list[dict]]:
    """The finished metal, its stones and the exact elements added (module docstring)."""
    if body.status() != m3d.Error.NoError or body.is_empty():
        raise _fail(request.part, f"the body is not a solid ({body.status()})")
    n = lighten.n_solids(body)
    if n != request.bodies:
        raise _fail(request.part, f"the body is {n} bodies, the request is for {request.bodies}")
    elements: list[dict] = []
    stones: list[StonePlacement] = []
    if request.back:
        body = _whole(_back(body, request, elements), n, "back")
    for i, pad in enumerate(request.pads):
        body = _whole(_pad(body, pad, f"pad_{i}", elements), n, f"pad_{i}")
    if request.finger_hole:
        body = _whole(_finger_hole(body, request.finger_hole, elements, request.band_known), n, "finger_hole")
    if request.seats:
        body, stones = _seats(body, request, elements)
        body = _whole(body, n, "seats")
    return body, stones, elements


def _fail(part: str, message: str) -> FreeformError:
    return FreeformError("function", part, message)


def _whole(man: m3d.Manifold, n_bodies: int, part: str) -> m3d.Manifold:
    """`man` with boolean slivers dropped; raises when a real piece came loose or the body count changed."""
    if man.status() != m3d.Error.NoError or man.is_empty():
        raise _fail(part, f"the boolean result is not a solid ({man.status()})")
    kept, lost = lighten._drop_specks(man, n_bodies)
    count = lighten.n_solids(kept)
    if lost > MAX_LOST_MM3 or count != n_bodies:
        raise _fail(part, f"the piece falls into pieces: {count} bodies instead of {n_bodies}, {lost:.3f} mm3 loose")
    return kept


# --- Surface queries ----------------------------------------------------------------------------------------------

def _line_hits(body: m3d.Manifold, point, direction) -> list[tuple[float, float]]:
    """(t, outwardness) of every surface crossing of the line point + t * direction; outwardness = normal . direction."""
    bb = np.asarray(body.bounding_box(), float)
    point, d = np.asarray(point, float), np.asarray(direction, float)
    reach = np.linalg.norm(bb[3:] - bb[:3]) + np.linalg.norm(point - (bb[:3] + bb[3:]) / 2) + 1.0
    # off the exact line by 0.1 um so a ray never runs along a mesh edge
    q = point + np.array([1.3e-4, 0.7e-4, 0.9e-4])
    hits = body.ray_cast(tuple(q - reach * d), tuple(q + reach * d))
    return [((h.distance * 2 - 1) * reach, float(np.dot(h.normal, d))) for h in hits]


def _surface_t(body, point, direction) -> float | None:
    """Signed distance along `direction` from `point` to the nearest surface that faces that way."""
    out = [t for t, o in _line_hits(body, point, direction) if o > 0]
    return min(out, key=abs) if out else None


def _anchor(body, point, direction, part: str) -> np.ndarray:
    t = _surface_t(body, point, direction)
    if t is None:
        raise _fail(part, f"no surface of the body faces {np.round(direction, 3)} on the line through "
                          f"{np.round(point, 3)}")
    return np.asarray(point, float) + t * np.asarray(direction, float)


def _thickness(body, frame: np.ndarray, x: float = 0.0, y: float = 0.0) -> float:
    """Metal under the point (x, y, 0) of a surface frame, straight down the frame's -z."""
    p, n = (frame @ [x, y, 0, 1])[:3], frame[:3, 2]
    top = _surface_t(body, p, n)
    if top is None:
        return 0.0
    below = [t for t, o in _line_hits(body, p, n) if o < 0 and t < top - 1e-3]
    return float(top - max(below)) if below else 0.0


def _footprint(body, frame: np.ndarray, radius: float) -> list[float]:
    """Surface height (frame z) over a disk of `radius`: centre and two rings; points off the body are left out."""
    pts = [(0.0, 0.0)] + [(r * math.cos(a), r * math.sin(a)) for r in (radius / 2, radius)
                          for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
    heights = []
    for x, y in pts:
        t = _surface_t(body, (frame @ [x, y, 0, 1])[:3], frame[:3, 2])
        if t is not None and abs(t) <= 2 * radius + 2.0:  # further off is another limb of the piece
            heights.append(float(t))
    return heights


# --- Added metal --------------------------------------------------------------------------------------------------

def _column(frame: np.ndarray, radius: float, z0: float, z1: float) -> m3d.Manifold:
    return S.place(m3d.Manifold.cylinder(z1 - z0, radius, radius, 128).translate((0, 0, z0)), frame)


def _footing(body, frame: np.ndarray, radius: float, top: float) -> tuple[m3d.Manifold, float, bool]:
    """A column of `radius` from inside the body up to frame z = `top`: (solid, base z, bridged). The base is the
    highest level whose whole disk lies in metal; where there is none, a bridge (hull of the base disk and a ball
    inside the wall under the anchor) joins the column to the body."""
    heights = _footprint(body, frame, radius)
    start = min(heights + [0.0]) - EMBED_MM
    for base in np.arange(start, start - 2 * radius - 0.01, -0.1):
        if (_column(frame, radius, base - 0.05, base) - body).volume() < CONTAINED_MM3:
            return _column(frame, radius, base - 0.05, top), float(base), False
    t = _thickness(body, frame)
    if t <= 0:
        raise _fail("footing", f"no metal under the anchor at {np.round(frame[:3, 3], 2)}")
    depth = min(t / 2, 2 * radius)  # never a ball as wide as the piece: the line may run along a whole plate
    ball = m3d.Manifold.sphere(min(0.45 * t, radius / 2), 48).translate((0, 0, -depth))
    disk = m3d.Manifold.cylinder(0.05, radius, radius, 128).translate((0, 0, -EMBED_MM))
    bridge = S.place(m3d.Manifold.batch_hull([ball, disk]), frame)
    return bridge + _column(frame, radius, -EMBED_MM, top), float(-depth), True


# --- Back ---------------------------------------------------------------------------------------------------------

def _back(body: m3d.Manifold, request: Request, elements: list) -> m3d.Manifold:
    back = request.back
    if back.style == "flat":
        return _flat_back(body, back, elements)
    return _scooped_back(body, back, max(back.wall_mm, request.min_wall_mm), elements)


def _flat_back(body, back, elements):
    n = np.asarray(back.normal)
    top = float((np.asarray(body.to_mesh().vert_properties)[:, :3] @ n).max())
    level = top - back.depth_mm
    out = body.trim_by_plane(tuple(-n), -level)  # keeps p . n <= level
    removed = body.volume() - out.volume()
    if out.is_empty() or removed <= 0:
        raise _fail("back", f"a flat cut {back.depth_mm} mm deep removes {removed:.3f} mm3 and leaves "
                            f"{out.volume():.3f} mm3")
    tm = lighten.to_trimesh(out)
    face = (tm.face_normals @ n > 0.999) & (np.abs(tm.triangles_center @ n - level) < 1e-3)
    elements.append({"element": "back", "detail": "flat", "depth_mm": back.depth_mm,
                     "face_mm2": round(float(tm.area_faces[face].sum()), 3), "removed_mm3": round(removed, 3)})
    return out


def _scooped_back(body, back, wall: float, elements: list) -> m3d.Manifold:
    """Hollow from behind: the body swept towards the back, eroded by the wall, is cut away. The sweep makes the back
    open (every cavity point has a clear way out along the normal) while front and sides keep `wall`."""
    n = np.asarray(back.normal)
    rot = trimesh.geometry.align_vectors(n, [0, 0, 1.0])  # the back looks along +z
    local = body.transform(rot[:3])
    bb = np.asarray(local.bounding_box(), float)
    size = bb[3:] - bb[:3] + [0, 0, wall]
    pitch = max(min(SCOOP_PITCH_MM, wall / 6), (np.prod(size + 1) / lighten.RULES["max_voxels"]) ** (1 / 3))
    origin = bb[:3] - 3 * pitch
    hi = bb[3:] + [3 * pitch, 3 * pitch, wall + 6 * pitch]
    shape = tuple(int(x) for x in np.ceil((hi - origin) / pitch) + 1)
    swept = np.logical_or.accumulate(lighten._rasterize(local, origin, pitch, shape), axis=2)
    deep = ndimage.distance_transform_edt(swept) * pitch
    cavity = _surface_of(deep - (wall + SCOOP_SAFETY_VOXELS * pitch), origin, pitch)
    cavity = cavity.transform(np.linalg.inv(rot)[:3])
    out = body if cavity.is_empty() else lighten.cut(body, cavity)
    removed = body.volume() - out.volume()
    if removed < 0.5:
        raise _fail("back", f"nothing to scoop with a {wall} mm wall: only {removed:.3f} mm3 is deeper than the wall")
    measured = _scoop_wall(body, cavity, n, pitch)
    if measured < wall - 0.02:
        raise _fail("back", f"the scoop leaves a {measured:.3f} mm wall, asked {wall} mm")
    elements.append({"element": "back", "detail": "scooped", "wall_mm": wall, "wall_measured_mm": round(measured, 3),
                     "removed_mm3": round(removed, 3), "voxel_mm": round(pitch, 4)})
    return out


def _surface_of(field: np.ndarray, origin, pitch: float) -> m3d.Manifold:
    """The solid where `field` (mm, on the voxel grid) is positive, smoothed by the safety voxels (marching cubes;
    lighten's level set calls Python per point and takes minutes at this pitch)."""
    if not (field > 0).any():
        return m3d.Manifold()
    soft = ndimage.gaussian_filter(np.minimum(field, 3 * pitch), lighten.RULES["smooth_vox"], mode="nearest")
    v, f, _, _ = marching_cubes(np.pad(soft, 1, constant_values=-3 * pitch), level=0.0)
    tm = trimesh.Trimesh(origin + (v - 1) * pitch, f, process=False)
    if tm.volume < 0:
        tm.invert()
    return S.trimesh_to_manifold(tm).simplify(pitch / 20)


def _scoop_wall(body, cavity, n, pitch: float) -> float:
    """Smallest distance from the cavity's skin inside the body to the body's front and side faces."""
    tm = lighten.to_trimesh(body)
    front = tm.triangles[tm.face_normals @ n < 0.2]
    pts = np.asarray(cavity.to_mesh().vert_properties)[:, :3]
    pts = pts[:: max(1, len(pts) // 4000)]
    inside = np.array([sum(t > 0 for t, _ in _line_hits(body, p, n)) % 2 == 1 for p in pts])
    if not inside.any():
        return float("inf")
    dist, _ = cKDTree(lighten._surface_points(front, pitch / 2)).query(pts[inside])
    return float(dist.min())


# --- Pads ---------------------------------------------------------------------------------------------------------

def _outermost(body, direction, part: str) -> np.ndarray:
    """The outermost surface point along `direction` over the centre of mass; where that line misses the body (the
    centre of a ring), the point of the outermost 0.05 mm nearest to the line."""
    d = np.asarray(direction, float)
    com = lighten.to_trimesh(body).center_mass
    out = [t for t, o in _line_hits(body, com, d) if o > 0]
    if out:
        return com + max(out) * d
    v = np.asarray(body.to_mesh().vert_properties)[:, :3].astype(float)
    h = v @ d
    top = v[h > h.max() - 0.05]
    q = top - com
    return _anchor(body, top[np.argmin(np.linalg.norm(q - np.outer(q @ d, d), axis=1))], d, part)


def _pad(body, pad, part: str, elements: list) -> m3d.Manifold:
    p = (_outermost(body, pad.direction, part) if pad.position is None
         else _anchor(body, pad.position, pad.direction, part))
    frame = S.frame_at(p, pad.direction)
    radius = pad.diameter_mm / 2
    # height_mm is measured from the highest surface under the pad, so a notch cannot swallow it
    top = max(_footprint(body, frame, radius) + [0.0]) + pad.height_mm
    solid, base, bridged = _footing(body, frame, radius, top)
    out = body + solid
    elements.append({"element": "pad", "detail": pad.purpose, "diameter_mm": pad.diameter_mm,
                     "height_mm": pad.height_mm, "surface": _rounded(p), "top": _rounded((frame @ [0, 0, top, 1])[:3]),
                     "base_below_surface_mm": round(-base, 3), "bridged": bridged,
                     "added_mm3": round(out.volume() - body.volume(), 3)})
    return out


def _rounded(v) -> list[float]:
    return [round(float(x), 4) for x in v]


# --- Finger hole --------------------------------------------------------------------------------------------------

def _bore(body, frame: np.ndarray, radius: float) -> m3d.Manifold:
    bb = np.asarray(body.bounding_box(), float)
    half = np.linalg.norm(bb[3:] - bb[:3]) + np.linalg.norm(frame[:3, 3] - (bb[:3] + bb[3:]) / 2) + 1.0
    return S.place(m3d.Manifold.cylinder(2 * half, radius, radius, BORE_SEGMENTS, True), frame)


def _band_extent(local: m3d.Manifold, radius: float, min_band: float) -> tuple[np.ndarray, list]:
    """The body's inner band in each sector around the bore axis (local z): (sectors, 2) its axial extent, NaN where
    the sector has no metal near the bore, and the (r, z) outline of its cross-section there."""
    tm = lighten.to_trimesh(local)
    pts, _ = trimesh.sample.sample_surface(tm, int(min(600_000, max(100_000, tm.area / 0.003))), seed=0)
    pts = np.r_[pts, tm.vertices]
    r = np.hypot(pts[:, 0], pts[:, 1])
    sector = ((np.arctan2(pts[:, 1], pts[:, 0]) / (2 * math.pi)) % 1 * BAND_SECTORS).astype(int) % BAND_SECTORS
    inner = np.full(BAND_SECTORS, np.inf)
    np.minimum.at(inner, sector, r)
    start = np.maximum(inner, radius)[sector]
    window = (r >= start - 0.5) & (r <= start + min_band)
    extent, outlines = np.full((BAND_SECTORS, 2), np.nan), [None] * BAND_SECTORS
    breaks = [[] for _ in range(BAND_SECTORS)]
    rz, sector = np.c_[r[window], pts[window, 2]], sector[window]
    order = np.argsort(sector, kind="stable")
    cuts = np.searchsorted(sector[order], np.arange(BAND_SECTORS + 1))
    for i in range(BAND_SECTORS):
        own = rz[order[cuts[i]:cuts[i + 1]]]
        if len(own) < 3 or np.ptp(own[:, 1]) < 0.1:
            continue
        extent[i] = own[:, 1].min(), own[:, 1].max()
        outlines[i] = own[ConvexHull(own, qhull_options="QJ").vertices]
        if inner[i] > radius + min_band:
            continue  # nothing near the bore here: a break in what the window saw is not one in a band
        z = np.sort(own[:, 1])
        breaks[i] = [(z[k], z[k + 1]) for k in np.flatnonzero(np.diff(z) > SLOT_MM)]
    return extent, outlines, breaks


def _under_head(frame: np.ndarray) -> np.ndarray:
    """Which sectors lie in the upper half of the hoop, towards the head (+Z). None of them for a bore along Z."""
    down = frame[:3, :3].T @ np.array([0.0, 0.0, -1.0])
    if np.linalg.norm(down[:2]) < 0.5:
        return np.zeros(BAND_SECTORS, bool)
    theta = (np.arange(BAND_SECTORS) + 0.5) * 2 * math.pi / BAND_SECTORS
    return np.cos(theta - math.atan2(down[1], down[0])) < 0


def _hoop_extent(extent: np.ndarray, frame: np.ndarray) -> np.ndarray:
    """The band's width per sector: the lower half of the hoop (away from the head, +Z) says how wide it is, and a
    sector of the upper half is never wider than that: under a head, what stands near the bore is the head, not the
    band. A bore along Z has no lower half and keeps what it measured."""
    lower = ~_under_head(frame)
    known = lower & ~np.isnan(extent[:, 0])
    if not known.any():
        return extent
    idx = np.arange(BAND_SECTORS)
    hoop = np.stack([np.interp(idx, idx[known], extent[known, k], period=BAND_SECTORS) for k in (0, 1)], 1)
    narrow = np.c_[np.fmax(extent[:, 0], hoop[:, 0]), np.fmin(extent[:, 1], hoop[:, 1])]
    apart = narrow[:, 1] - narrow[:, 0] < 0.1  # the head stands beside the hoop's plane: the hoop's width
    narrow[apart] = hoop[apart]
    return np.where(lower[:, None], extent, narrow)


def _open_slots(local, breaks: list, extent: np.ndarray, radius: float, band: float, far: float) -> list[list]:
    """Per sector, the breaks across the band that are openings of the sketch: inside the band's width, and no metal
    begins near the bore there (a groove in the inside of a band is not one)."""
    slots = []
    for i, found in enumerate(breaks):
        mid = (i + 0.5) * 2 * math.pi / BAND_SECTORS
        lo, hi = extent[i]
        open_ = [(max(a, lo), min(b, hi)) for a, b in found if b > lo and a < hi and not any(
            r < radius + band + SLOT_DEPTH_MM for r, _ in _radial_spans(local, mid, float(a + b) / 2, far))]
        # a rail that leaves the hoop's width shows only a sliver inside it: the opening runs out to the edge, as long
        # as most of the band stays (under a head a break at one edge would otherwise take the band away: CB03)
        if open_ and open_[0][0] - lo < ARM_MIN_MM and open_[0][1] - lo <= (hi - lo) / 2:
            open_[0] = (lo, open_[0][1])
        if open_ and hi - open_[-1][1] < ARM_MIN_MM and hi - open_[-1][0] <= (hi - lo) / 2:
            open_[-1] = (open_[-1][0], hi)
        open_ = [(a, b) for a, b in open_ if not ((a == lo or b == hi) and b - a > (hi - lo) / 2)]
        edges = [lo, *[v for slot in open_ for v in slot], hi]
        slots.append(open_ if all(b == a or b - a >= ARM_MIN_MM for a, b in zip(edges[::2], edges[1::2])) else [])
    return slots


def _slot_wedges(slots: list[list], radius: float, top: float) -> list[m3d.Manifold]:
    """The openings as solids, to be taken out of the fill (never out of the body)."""
    step = 2 * math.pi / BAND_SECTORS
    out = []
    for i, found in enumerate(slots):
        angles = (i * step - 0.02 * step, (i + 1) * step + 0.02 * step)
        for lo, hi in found:
            out.append(m3d.Manifold.hull_points([(r * math.cos(a), r * math.sin(a), z)
                                                 for r in (radius - 0.5, top) for a in angles for z in (lo, hi)]))
    return out


def _run_outs(body: m3d.Manifold, slots: list, breaks: list, radius: float, band: float, far: float) -> list[m3d.Manifold]:
    """Where an opening has narrowed to about SLOT_MM and ends in metal: its round end, and the line carried on as an
    outside groove as deep as it is wide (never into the band's `band` mm), fading over RUN_OUT_MM. Without them the two rails end in a V and the line
    the sketch draws stops dead. Solids to take out of the body (bore along z)."""
    step = 2 * math.pi / BAND_SECTORS
    cutters = []
    def gap(k: int, lo: float, hi: float):
        """The sketch's break of sector k that the opening (lo, hi) is part of."""
        return next(((a, b) for a, b in breaks[k % BAND_SECTORS] if a < hi and b > lo), None)

    for i, found in enumerate(slots):
        for lo, hi in found:
            for way in (1, -1):
                if any(a < hi and b > lo for a, b in slots[(i + way) % BAND_SECTORS]):
                    continue  # it runs on
                # a split ending in metal: its own width (not what the band's edge left of it) has come down to the
                # least that stays open, over an opening that was there and wider before
                here, back = gap(i, lo, hi), gap(i - 5 * way, lo - 0.3, hi + 0.3)
                if not here or not back or here[1] - here[0] > SLOT_MM + 0.15 or back[1] - back[0] < here[1] - here[0] + 0.1:
                    continue
                if not all(slots[(i - k * way) % BAND_SECTORS] for k in range(6)):
                    continue
                end, z, w = (i + (way > 0)) * step, sum(here) / 2, SLOT_MM
                tops = [max((b for _, b in _radial_spans(body, end + way * 0.5 * step, z + side * (w / 2 + 0.05), far)),
                            default=0.0) for side in (-1, 1)]
                top = min(t for t in tops if t > radius) if max(tops) > radius else 0.0
                if not top:
                    continue
                along = lambda a: (math.cos(a), math.sin(a))
                rings = []
                for s in np.linspace(0.0, 1.0, 9):
                    a = end + way * s * RUN_OUT_MM / top
                    half = max(min(w / 2 * (1 - s), (top - radius - band) / 2), 0.005)
                    deep = [(top - half * (1 + math.sin(t)), z + half * math.cos(t)) for t in np.linspace(0, math.pi, 9)]
                    rings.append([(r * along(a)[0], r * along(a)[1], h)
                                  for r, h in [*deep, (top + 0.6, z - half), (top + 0.6, z + half)]])
                cutters += [m3d.Manifold.hull_points(p + q) for p, q in itertools.pairwise(rings)]
                u = np.array([*along(end), 0.0])
                round_end = m3d.Manifold.cylinder(top + 0.6 - radius + 0.5, w / 2, w / 2, 48)
                turn = np.c_[np.cross([0.0, 0.0, 1.0], u), [0.0, 0.0, 1.0], u, u * (radius - 0.5) + [0.0, 0.0, z]]
                cutters.append(round_end.transform(turn))
    return cutters


def _arms(extent: np.ndarray, slots: list) -> list[tuple[float, float]]:
    """The parts of a band's width that are metal: the width less its openings."""
    edges = [extent[0], *[v for slot in sorted(slots) for v in slot], extent[1]]
    return [(float(a), float(b)) for a, b in zip(edges[::2], edges[1::2]) if b - a >= 0.1]


def _sleeve_section(outline, extent: np.ndarray, radius: float, r_out: float) -> np.ndarray:
    """(r, z) points whose hull is the metal the band needs at one angle: its own outline carried down to the bore
    (never wider than the band is further out) and the middle half of its width out to r_out."""
    lo, hi = extent
    own = np.empty((0, 2)) if outline is None else outline
    z = np.r_[own[:, 1], lo, hi]
    down = np.c_[np.full(len(z), radius - 0.1), z]
    mid, quarter = (lo + hi) / 2, (hi - lo) / 4
    return np.r_[own, down, [[r_out, mid - quarter], [r_out, mid + quarter]]]


def _radial_spans(local, angle: float, z: float, far: float) -> list[tuple[float, float]]:
    """Metal intervals (r_in, r_out) along the ray from the bore axis at `angle`, height z."""
    end = (far * math.cos(angle), far * math.sin(angle), z)
    spans, enter = [], None
    for h in local.ray_cast((0.0, 0.0, z), end):
        outward = h.normal[0] * end[0] + h.normal[1] * end[1]
        r = h.distance * far
        if outward < 0:
            enter = r
        else:
            spans.append((0.0 if enter is None else enter, r))
            enter = None
    return spans


def _band_holds(local, angle, extent, radius, min_band, far, heights=((0.5, 0.05), (0.25, 0.25), (0.75, 0.25))) -> bool:
    """True when metal reaches from the bore to min_band across the band: exactly at mid-width, and within 0.25 mm
    at the quarter widths (a comfort-fit inside curves away there)."""
    lo, hi = extent
    for f, slack in heights:
        spans = _radial_spans(local, angle, lo + f * (hi - lo), far)
        need = min_band if f == 0.5 else 0.7 * min_band
        if not any(a <= radius + slack and b - max(a, radius) >= need - 0.02 for a, b in spans):
            return False
    return True


def _longest_run(flags: np.ndarray) -> int:
    if flags.all():
        return len(flags)
    rolled = np.roll(flags, -int(np.argmin(flags)))
    best = run = 0
    for f in rolled:
        run = run + 1 if f else 0
        best = max(best, run)
    return best


def _zip(p: np.ndarray, q: np.ndarray, i0: int, j0: int) -> list[tuple[int, int, int]]:
    """The band of triangles between two convex counter-clockwise (r, z) rings at successive angles; vertex indices
    start at i0 and j0. Both rings are walked by their direction from their own centre."""
    orders = []
    for ring in (p, q):
        d = ring - ring.mean(axis=0)
        turn = np.arctan2(d[:, 1], d[:, 0])
        first = int(np.argmin(turn))
        order = np.roll(np.arange(len(ring)), -first)
        orders.append((order, turn[order]))
    (a, ta), (b, tb) = orders
    n, m, i, j, faces = len(a), len(b), 0, 0, []
    while i < n or j < m:
        next_a = ta[i + 1] if i + 1 < n else ta[0] + 2 * math.pi if i < n else math.inf
        next_b = tb[j + 1] if j + 1 < m else tb[0] + 2 * math.pi if j < m else math.inf
        here_a, here_b = i0 + a[i % n], j0 + b[j % m]
        if next_a <= next_b:
            faces.append((here_a, here_b, i0 + a[(i + 1) % n]))
            i += 1
        else:
            faces.append((here_b, j0 + b[(j + 1) % m], here_a))
            j += 1
    return faces


def _loft(angles: np.ndarray, rings: list[np.ndarray], closed: bool) -> m3d.Manifold:
    """One solid through the convex (r, z) rings standing at `angles` about the bore axis. Neighbouring angles share
    their ring's vertices: separate wedges would meet in faces that differ in the last bit and leave slivers that
    pinch the file."""
    pts = np.concatenate([np.c_[r[:, 0] * math.cos(a), r[:, 0] * math.sin(a), r[:, 1]] for a, r in zip(angles, rings)])
    start = np.r_[0, np.cumsum([len(r) for r in rings])]
    faces = []
    for k in range(len(rings) - (0 if closed else 1)):
        j = (k + 1) % len(rings)
        faces += _zip(rings[k], rings[j], start[k], start[j])
    if not closed:
        first, last = len(rings[0]), len(rings[-1])
        faces += [(0, i, i + 1) for i in range(1, first - 1)]
        faces += [(start[-2], start[-2] + i + 1, start[-2] + i) for i in range(1, last - 1)]
    solid = m3d.Manifold(m3d.Mesh64(vert_properties=pts, tri_verts=np.asarray(faces, np.uint64)))
    if solid.status() != m3d.Error.NoError or solid.volume() <= 0:
        raise _fail("finger_hole", f"the fill of the band is not a solid ({solid.status()}, {solid.volume():.3f} mm3)")
    return solid


def _sleeves(sections: dict[int, tuple], extent, outlines, radius: float) -> list[m3d.Manifold]:
    """The fill of every run of neighbouring sectors that need it. `sections`: sector -> (r_out,). The ring on the
    boundary of two sectors is shared by both: their outlines together, the mean of their widths, the further r_out."""
    n = BAND_SECTORS
    full = len(sections) == n
    starts = [0] if full else [i for i in sections if (i - 1) % n not in sections]
    out = []
    for s in starts:
        length = n if full else next(k for k in range(1, n) if (s + k) % n not in sections)
        rings, angles = [], []
        for b in range(s, s + length + (0 if full else 1)):
            lo, hi = (b - 1) % n, b % n
            joined = [o for o in (outlines[lo], outlines[hi]) if o is not None]
            r_out = max(sections[k] for k in (lo, hi) if k in sections)
            pts = _sleeve_section(np.concatenate(joined) if joined else None, (extent[lo] + extent[hi]) / 2,
                                  radius, r_out)
            ring = pts[ConvexHull(pts).vertices]                 # counter-clockwise in 2D
            # the outline is points of the body's own surface: held just inside it, or the two surfaces graze and the
            # boolean leaves slivers between them
            inward = ring.mean(axis=0) - ring
            rings.append(ring + inward * (TUCK_MM / np.maximum(np.linalg.norm(inward, axis=1), TUCK_MM))[:, None])
            angles.append(2 * math.pi * hi / n)                  # the same float for both of a boundary's sectors
        out.append(_loft(angles, rings, full))
    return out


def _band_filled(body, hole, band: float,
                 floor: float | None = None, known: tuple | None = None) -> tuple:
    """(body, the same with its band filled to `band` mm around the hole, the band's axial extent per sector, its
    openings per sector, the sectors filled, the sketch's breaks per sector, the hollow sectors), both in the bore's
    frame (axis z). No bore is cut.
    A sector under the head where the band that would be laid meets no metal of the sketch is hollow: no
    band is laid there, the hollow's edge runs out into the band (N3: a strip across it was surface the
    sketch does not have).
    `known`: (extent, openings, breaks, hollow) of an earlier reading of this band, used instead of reading it anew.
    `floor`: sectors are filled only within BAND_SMOOTH of one that holds less than this (default: every one under
    `band`), so a band that is nowhere under its floor stays as the sketch has it."""
    radius = hole.id_mm / 2
    frame = S.frame_at(hole.centre, hole.axis)
    local = body.transform(np.linalg.inv(frame)[:3])
    bb = np.asarray(local.bounding_box(), float)
    far = 2 * float(np.abs(bb).max()) + radius + band + 1.0
    extent, outlines, breaks = _band_extent(local, radius, band)
    extent = _hoop_extent(extent, frame)
    empty = np.isnan(extent[:, 0])
    gap = _longest_run(empty) * 360 / BAND_SECTORS
    if gap > BAND_GAP_MAX_DEG:
        raise _fail("finger_hole", f"the body has no band over {gap:.0f} degrees around the {hole.id_mm} mm hole")
    idx = np.arange(BAND_SECTORS)
    extent = np.stack([np.interp(idx, idx[~empty], extent[~empty, k], period=BAND_SECTORS) for k in (0, 1)], 1)
    extent = ndimage.median_filter(extent, size=(BAND_SMOOTH, 1), mode="wrap")
    # what stands beside the band (a head's wings) is not in its section: moved into it, it pulls the fill out to it
    outlines = [None if o is None else o[(o[:, 1] >= extent[i][0] - 0.05) & (o[:, 1] <= extent[i][1] + 0.05)]
                for i, o in enumerate(outlines)]
    outlines = [None if o is None or not len(o) else o for o in outlines]
    step = 2 * math.pi / BAND_SECTORS
    head = _under_head(frame)
    if known is None:
        slots = _open_slots(local, breaks, extent, radius, band, far)
        cast = radius + hole.min_band_mm + BAND_MARGIN_MM    # the laid band would meet the sketch's metal
        hollow = np.array([bool(head[i]) and not any(
            a <= cast and b > radius for arm in _arms(extent[i], slots[i])
            for a, b in _radial_spans(local, (i + 0.5) * step, sum(arm) / 2, far)) for i in range(BAND_SECTORS)])
    else:
        extent, slots, breaks, hollow = known
    reaches: dict[int, float] = {}
    def short(of: float) -> np.ndarray:
        return np.array([not all(_band_holds(local, (i + 0.5) * step, arm, radius, of, far)
                                 for arm in _arms(extent[i], slots[i])) for i in range(BAND_SECTORS)])

    wanted = short(band) & ~hollow
    if floor is not None:  # only near a place under the floor, and running into it, so the fill makes no steps
        near = short(floor) & ~hollow
        wanted &= np.any([np.roll(near, k) for k in range(-BAND_SMOOTH, BAND_SMOOTH + 1)], axis=0)
    for i in np.flatnonzero(wanted):
        mid = (i + 0.5) * step
        spans = [s for arm in _arms(extent[i], slots[i]) for s in _radial_spans(local, mid, sum(arm) / 2, far)]
        reach = min((a for a, b in spans if b > radius + band), default=0.0)  # a hole wider than the finger
        if any(a <= radius + band for a, _ in spans):
            reach = 0.0  # the band is here already, only thinner than asked: nothing above it to join
        if head[i] and reach > radius + band + SLOT_DEPTH_MM:
            reach = 0.0  # metal near the finger, a hollow above it: not a block up to the head's far wall
        reaches[int(i)] = max(radius + band, reach + EMBED_MM) / math.cos(math.pi / BAND_SECTORS)
    filled = local
    if reaches:
        fill = m3d.Manifold.batch_boolean(_sleeves(reaches, extent, outlines, radius), m3d.OpType.Add)
        wedges = _slot_wedges(slots, radius, radius + band + SLOT_DEPTH_MM)
        if wedges:
            fill -= m3d.Manifold.batch_boolean(wedges, m3d.OpType.Add)
        filled = local + fill
    return local, filled, extent, slots, len(reaches), breaks, hollow


def fill_band(body: m3d.Manifold, hole) -> tuple[m3d.Manifold, dict]:
    """The body with the metal its finger band needs, BAND_MARGIN_MM to spare, and no bore yet: what the surface
    step is fitted to, so that the fill's outside and its joint with the body are smoothed with the rest. `apply`
    then cuts the exact bore."""
    local, filled, extent, slots, sectors, breaks, hollow = _band_filled(body, hole, hole.min_band_mm + BAND_MARGIN_MM,
                                                                floor=hole.min_band_mm)
    info = {"sectors_filled": sectors, "added_mm3": round(filled.volume() - local.volume(), 3),
            "known": (extent, slots, breaks, hollow)}                  # for `apply`: the band is read once
    return filled.transform(S.frame_at(hole.centre, hole.axis)[:3]), info


def _blend(solid: m3d.Manifold, at: np.ndarray, half: float, bore_r: float) -> m3d.Manifold:
    """`solid` (bore along z) with the inner corners near `at` filled as a ball of JOIN_R would leave them (a closing on
    voxels, kept one voxel under the true surface so flat and round faces stay the exact ones). Gaps narrower than
    2 JOIN_R there close too."""
    cube = m3d.Manifold.cube((2 * half,) * 3, True)
    crop = (solid ^ cube.translate(tuple(at))).translate(tuple(-at))
    if crop.is_empty():
        return solid
    mesh = S.manifold_to_trimesh(crop)
    g = freeform_walls.Grid(mesh.bounds, JOIN_PITCH, JOIN_R + 4 * JOIN_PITCH)
    inside = freeform_walls._inside(np.ascontiguousarray(mesh.triangles, np.float64), g)
    grown = ndimage.distance_transform_edt(~inside, sampling=g.pitch) <= JOIN_R
    depth = ndimage.gaussian_filter(ndimage.distance_transform_edt(grown, sampling=g.pitch).astype(np.float32), 1.0)
    v, f, _, _ = marching_cubes(np.pad(depth, 1), JOIN_R + g.pitch, spacing=(g.pitch,) * 3)
    closed = trimesh.Trimesh(v + g.lo - g.pitch, f, process=False)
    if closed.volume < 0:
        closed.invert()
    keep = m3d.Manifold.cube((2 * (half - JOIN_R),) * 3, True).translate(tuple(at))
    bore = m3d.Manifold.cylinder(2 * (half + abs(at[2])), bore_r, bore_r, 720, True)
    return solid + ((S.trimesh_to_manifold(closed).translate(tuple(at)) ^ keep) - bore)


def plain_shank(hole, width: float | None = None, thickness: float | None = None, arc_deg: float = 180.0,
                section=None) -> dict:
    """The plain part of an `exact_shank` of the same arguments, as bench.checklist.Order's plain_arc_deg (each side of
    the bottom: the band, less what the blend of its two ends can touch) and plain_section (degrees, thickness)."""
    samples = tuple(sorted(section or ((0.0, width, thickness), (180.0, width, thickness))))
    seam = float(np.interp(arc_deg / 2, *np.asarray(samples)[:, [0, 2]].T))
    reach = seam + 1.5 * JOIN_R            # the side of `_blend`'s cube of added metal, from the band's end
    return {"plain_arc_deg": round(arc_deg / 2 - math.degrees(reach / (hole.id_mm / 2)), 1),
            "plain_section": tuple((float(d), float(t)) for d, _, t in samples)}


def exact_shank(body: m3d.Manifold, hole, width: float | None = None, thickness: float | None = None,
                arc_deg: float = 180.0, profile: str = "flat", section=None) -> m3d.Manifold:
    """The body with the lower `arc_deg` of its hoop (away from the head, +Z) replaced by the catalogue's plain band
    (cad.shanks), so a plain shank carries none of the sketch's ripple. The band runs JOIN_DEG into the kept body; inner
    corners at its two ends are blended (JOIN_R), the bore stays round. One `width` and `thickness` all round, or
    `section`: (degrees from the bottom, width, thickness) samples read on the photo, for a shank that tapers."""
    samples = tuple(sorted(section or ((0.0, width, thickness), (180.0, width, thickness))))
    (_, width, thickness), seam = samples[0], float(np.interp(arc_deg / 2, *np.asarray(samples)[:, [0, 2]].T))
    frame = S.frame_at(hole.centre, hole.axis)
    local = body.transform(np.linalg.inv(frame)[:3])
    down = frame[:3, :3].T @ np.array([0.0, 0.0, -1.0])
    bottom = math.atan2(down[1], down[0])
    band = shanks.build(shanks.ShankParams(style="plain", id_mm=hole.id_mm, profile=profile, width_bottom=width,
                                           thickness_bottom=thickness, width_top=width, thickness_top=thickness,
                                           section=samples if section else None))[0]
    far = 4 * float(np.abs(np.asarray(local.bounding_box(), float)).max())

    def wedge(half_deg: float) -> m3d.Manifold:
        angles = bottom + np.radians(np.linspace(-half_deg, half_deg, 90))
        ring = [(0.0, 0.0), *zip(far * np.cos(angles), far * np.sin(angles))]
        return m3d.CrossSection([ring]).extrude(2 * far).translate((0.0, 0.0, -far))

    # measured samples are swept as a mesh already; one section all round comes as exact CAD
    solid = band.shape if isinstance(band.shape, m3d.Manifold) else S.cq_to_manifold(band.shape, 0.005, 0.05)
    # the catalogue's head is +y of its own frame: turned so that its bottom is the hoop's
    swept = solid.rotate((0.0, 0.0, math.degrees(bottom) + 90.0)) ^ wedge(arc_deg / 2 + JOIN_DEG)
    joined = (local - wedge(arc_deg / 2)) + swept
    for end in bottom + np.radians([-arc_deg / 2, arc_deg / 2]):
        middle = (hole.id_mm / 2 + seam / 2) * np.array([math.cos(end), math.sin(end), 0.0])
        joined = _blend(joined, middle, seam + 2.5 * JOIN_R, hole.id_mm / 2)
    return joined.transform(frame[:3])


def _finger_hole(body, hole, elements: list, known: tuple | None = None) -> m3d.Manifold:
    """The exact bore. `known`: `fill_band`'s reading of the band (its width and openings on the sketch). The fitted
    surface narrows an opening; read anew, it passed for a thin band and was bridged (rg168, N4, rg173)."""
    radius, band = hole.id_mm / 2, hole.min_band_mm
    frame = S.frame_at(hole.centre, hole.axis)
    local, filled, extent, slots, sectors, breaks, hollow = _band_filled(body, hole, band, known=known)
    bb = np.asarray(local.bounding_box(), float)
    far = 2 * float(np.abs(bb).max()) + radius + band + 1.0
    step = 2 * math.pi / BAND_SECTORS
    out = filled - _bore(filled, np.eye(4), radius)
    bad = [i for i in np.flatnonzero(~hollow)    # under a hollow head the head's walls are the ring, not the hole's
           if not all(_band_holds(out, (i + 0.5) * step, arm, radius, band, far, heights=((0.5, 0.05),))
                      for arm in _arms(extent[i], slots[i]))]
    if bad:
        raise _fail("finger_hole", f"less than {band} mm of metal stays around the hole in {len(bad)} of "
                                   f"{BAND_SECTORS} sectors (first at {bad[0] * 360 / BAND_SECTORS:.0f} degrees)")
    run_outs = _run_outs(out, slots, breaks, radius, band, far)    # after the check: a round end is opening, not thin band
    if run_outs:
        out -= m3d.Manifold.batch_boolean(run_outs, m3d.OpType.Add)
    elements.append({"element": "finger_hole", "detail": "exact cylinder bore", "id_mm": hole.id_mm,
                     "min_band_mm": band, "sectors_filled": sectors,
                     "added_mm3": round(filled.volume() - local.volume(), 3),
                     "removed_mm3": round(filled.volume() - out.volume(), 3)})
    return out.transform(frame[:3])


# --- Seats --------------------------------------------------------------------------------------------------------

def _stone_metrics(seat, part: str) -> tuple[float, float, float, float]:
    """(L, W, girdle bottom above the seat plane, culet below the seat plane) of the requested stone."""
    W = min(seat.size_mm)
    L = max(seat.size_mm)
    if seat.shape not in S.FANCY_SHAPES:
        raise _fail(part, f"unknown cut {seat.shape!r}")
    if seat.shape == "round":
        L = W = seat.size_mm[0]
        girdle = S.girdle_height(W, "collet" if seat.setting == "bezel" else "seat")  # a collet's girdle sits on the ledge
        pavilion = W / 2 * math.tan(math.radians(S.GEM["pavilion_deg"]))
    else:
        girdle = S.fancy_girdle_height(seat.shape, W)
        pavilion = S.pavilion_depth(seat.shape, W)
    return L, W, girdle, pavilion - girdle


def _prong_height(W: float, girdle: float, part: str) -> float:
    lo, hi = S.RULES["prong_height_range"]
    top = girdle + S.GEM["girdle"] * W
    if top + 0.15 > hi:
        raise _fail(part, f"a {W} mm stone's girdle top stands {top:.2f} mm over the seat: prongs up to {hi} mm "
                          "cannot close over it")
    return float(min(hi, max(S.RULES["prong_height"], top + 0.25, lo)))


def _outline(shape: str, L: float, W: float) -> m3d.CrossSection:
    return m3d.CrossSection([S.stone_outline(shape, L, W).tolist()])


def _fancy_setting(seat, frame, L, W, girdle, culet, part) -> tuple[S.Setting, float, float]:
    """Prong or bezel head of a non-round cut: a solid body of the stone's outline up to the seat plane
    (seats.fancy_seat cuts the stone into it) with seats.prong pins or a burnish wall. Returns the setting,
    the seat plane's height over the surface and the footprint radius."""
    sink = S.RULES["sink"]
    height = max(S.RULES["cup_height"], culet + sink + 0.1) - sink
    plane = S.offset_frame(frame, dz=height)
    lip = girdle + S.GEM["girdle"] * W + S.RULES["collet_seat_below_lip"]
    st = S.fancy_seat(seat.shape, L, W, plane, height + sink)
    foot = _outline(seat.shape, L, W)
    if seat.setting == "bezel":
        wall = foot.offset(S.RULES["collet_base_wall"], m3d.JoinType.Round, 2.0, 48)
        st.bases.append(S.place(m3d.Manifold.extrude(wall, height + sink + lip).translate((0, 0, -height - sink)),
                                plane))
        radius = math.hypot(L, W) / 2
    else:
        pd = S.prong_diameter(W)
        style = "tapered" if seat.setting == "claw" else "waisted"
        pin = S.cq_to_manifold(S.prong(pd, _prong_height(W, girdle, part), height + sink + EMBED_MM, style))
        outline = S.stone_outline(seat.shape, L, W, 360)
        outline = np.concatenate([outline + f * (np.roll(outline, -1, 0) - outline) for f in np.arange(20) / 20])
        unit = outline / [L, W]
        for k in range(seat.n_prongs):
            a = math.pi / seat.n_prongs + 2 * math.pi * k / seat.n_prongs
            i = int(np.argmax(unit @ [math.cos(a), math.sin(a)] / np.linalg.norm(unit, axis=1)))
            xy = outline[i]
            xy = xy + xy / np.linalg.norm(xy) * (pd / 2 - S.RULES["prong_girdle_overlap"] * pd)
            st.retainers.append(S.place(pin, S.offset_frame(plane, dx=xy[0], dy=xy[1])))
        st.bases.append(S.place(m3d.Manifold.extrude(foot, height + sink).translate((0, 0, -height - sink)), plane))
        radius = max(L, W) / 2 + pd * 2 / 3
    return st, height, radius


def _bead_setting(body, frame, W, culet, part, karat: int) -> S.Setting:
    """A seat cut into the surface with four bead pins (seats' pave bead size and height), each pin long enough
    to reach into a surface that falls away."""
    bd = S.pave_bead(W, karat)
    st = S.seat_only(W, frame, culet + 0.2)
    for x, y in S.prong_positions(W, 4, prong_d=bd):
        t = _surface_t(body, (frame @ [x, y, 0, 1])[:3], frame[:3, 2])
        if t is None or t < -1.5:
            raise _fail(part, f"a bead of the {W} mm stone falls off the body")
        pin = S.bead_pin(bd, S.pave_bead_height(W), S.RULES["bead_embed"] + max(0.0, -t))
        st.retainers.append(S.place(S.cq_to_manifold(pin, *S.bead_tess(bd)), S.offset_frame(frame, dx=x, dy=y)))
    return st


def _setting(body, seat, frame, part, metrics, karat: int) -> tuple[S.Setting, float, float]:
    """The seats.Setting of one request, the seat plane's height over the surface and the radius of its base."""
    L, W, girdle, culet = metrics
    kind, sink = seat.setting, S.RULES["sink"]
    if kind == "flush":
        low = min(_footprint(body, frame, max(L, W) / 2), default=0.0)
        height = low - girdle - S.GEM["girdle"] * W - 0.1  # girdle top 0.1 under the lowest rim: burnished over
        if -height > 1.0:
            raise _fail(part, f"a flush seat would sit {-height:.2f} mm deep on this curve; its mouth reaches 1.0 mm")
        plane = S.offset_frame(frame, dz=height)
        if seat.shape == "round":
            return S.seat_only(W, plane, culet + 0.2), height, 0.0
        return S.fancy_seat(seat.shape, L, W, plane, culet + 0.2), height, 0.0
    if kind in ("pave", "bead"):
        if seat.shape != "round":
            raise _fail(part, f"{kind} setting takes round stones, not {seat.shape}")
        return _bead_setting(body, frame, W, culet, part, karat), 0.0, 0.0
    if kind not in ("prong", "claw", "bezel"):
        raise _fail(part, f"setting {kind!r} is not prong, claw, bezel, pave, bead or flush")
    if seat.shape != "round":
        return _fancy_setting(seat, frame, L, W, girdle, culet, part)
    if kind == "bezel":
        ledge = S.RULES["collet_height"] - S.RULES["collet_seat_below_lip"] - sink
        st = S.collet_setting(W, frame, host_depth=max(0.5, culet - ledge + 0.1))
        return st, ledge, (W + S.RULES["collet_od_add"]) / 2
    cup = max(S.RULES["cup_height"], culet + sink + 0.1)
    st = S.prong_head(W, frame, n_prongs=seat.n_prongs, style="tapered" if kind == "claw" else "waisted",
                      cup_height=cup, prong_height=_prong_height(W, girdle, part))
    return st, cup - sink, W / 2  # the prongs are fused to the cup's side: the cup is what needs footing


def _finger_wall(tip: np.ndarray, hole) -> float:
    """Metal between a point and the finger hole, mm."""
    a, w = np.asarray(hole.axis), tip - np.asarray(hole.centre)
    return float(np.linalg.norm(w - (w @ a) * a)) - hole.id_mm / 2


def _lift_needed(tip: np.ndarray, up: np.ndarray, hole, wall: float) -> float:
    """How far the culet at `tip` must move along `up` to leave `wall` to the finger hole (0: it does already; inf:
    moving that way never does)."""
    if _finger_wall(tip, hole) >= wall:
        return 0.0
    a, w = np.asarray(hole.axis), tip - np.asarray(hole.centre)
    w, u = w - (w @ a) * a, up - (up @ a) * a
    A, B, C = u @ u, 2 * (w @ u), w @ w - (hole.id_mm / 2 + wall) ** 2
    if A < 1e-9:
        return math.inf
    return float((-B + math.sqrt(B * B - 4 * A * C)) / (2 * A)) + 1e-3


def _seat(body, seat, part: str, min_wall: float, finger_hole, elements: list, karat: int):
    """One seat on the body's surface: (setting, placement, gem frame). A head whose pavilion would reach the finger
    stands higher on its footing (record `lift_mm`). Adds the footing and the boss behind to the setting's bases."""
    p = _anchor(body, seat.position, seat.direction, part)
    surface = S.frame_at(p, seat.direction, seat.x_axis)
    metrics = _stone_metrics(seat, part)
    L, W, girdle, culet = metrics
    st, height, radius = _setting(body, seat, surface, part, metrics, karat)
    culet_below, lift, frame = culet - height, 0.0, surface
    if finger_hole:
        lift = _lift_needed(p - culet_below * surface[:3, 2], surface[:3, 2], finger_hole, min_wall)
        if lift:
            # a head (radius > 0) can stand higher on a footing; a stone cut into the surface cannot
            wall = _finger_wall(p - culet_below * surface[:3, 2], finger_hole)
            if not radius or lift > MAX_LIFT_MM:
                raise _fail(part, f"the pavilion leaves {wall:.2f} mm to the finger hole, the wall is {min_wall} mm"
                                  f"{'' if not radius else f', and the head would stand {lift:.2f} mm higher'}")
            frame = S.offset_frame(surface, dz=lift)
            st, height, radius = _setting(body, seat, frame, part, metrics, karat)
            culet_below = culet - height
    record = {"element": "seat", "detail": f"{seat.setting} {seat.shape}", "name": part,
              "size_mm": list(seat.size_mm), "surface": _rounded(p), "seat_height_mm": round(height, 3)}
    if lift:
        record["lift_mm"] = round(lift, 3)
    if radius and (lift or min(_footprint(body, surface, radius), default=-1.0) < -0.05):
        solid, base, bridged = _footing(body, surface, radius, lift)
        st.bases.append(solid)
        record.update(footing_mm=round(-base, 3), bridged=bridged)
    culet_below -= lift                 # from here on: how far under the body's surface the culet reaches
    if not lift:                        # a raised head is carried by its footing
        need = max(culet_below, 0.0) + min_wall
        have = min(_thickness(body, surface, x, y) for x, y in ((0, 0), (W / 4, 0), (-W / 4, 0), (0, W / 4), (0, -W / 4)))
        record["metal_under_mm"] = round(max(have, need), 3)
        if have < need:
            if have <= 0:
                raise _fail(part, f"no metal under the stone at {np.round(p, 2)}")
            st.bases.append(_column(surface, max(L, W) / 2 + min_wall / 2, -need, -have / 2))
            elements.append({"element": "boss_behind", "detail": part, "needed_mm": round(need, 3),
                             "body_mm": round(have, 3), "diameter_mm": round(max(L, W) + min_wall, 3)})
    elements.append(record)
    centre = S.offset_frame(frame, dz=height + girdle + S.GEM["girdle"] * W / 2)
    placement = StonePlacement(seat.shape, (W,) if seat.shape == "round" else (L, W), tuple(centre[:3, 3]),
                               seat.direction, seat.setting,
                               None if seat.shape == "round" else tuple(frame[:3, 0]), seat.material, part)
    if seat.setting not in ("bezel", "flush"):
        # prongs and beads are notched to the stone they hold (seats' cast-in-place post cut): as measured designer
        # overlaps (a third of a prong) alone a small stone would sit in 4 % metal
        st.post_cutters.append(_gem(placement))
    return st, placement


def _gem(placement: StonePlacement) -> m3d.Manifold:
    """The stone body where the placement puts it (seats' gem of the cut, girdle bottom at z = 0)."""
    W = min(placement.size_mm)
    L = max(placement.size_mm)
    frame = S.frame_at(placement.position, placement.direction, placement.x_axis)
    body = S.round_brilliant(W) if placement.shape == "round" else S.fancy_body(placement.shape, L, W)
    return S.place(body, S.offset_frame(frame, dz=-S.GEM["girdle"] * W / 2))


def _over_girdle(metal, placement: StonePlacement, grow: float) -> float:
    """Metal (mm3) standing above the stone's girdle top inside its girdle outline grown by `grow`."""
    W = min(placement.size_mm)
    frame = S.frame_at(placement.position, placement.direction, placement.x_axis)
    prism = m3d.Manifold.extrude(_outline(placement.shape, max(placement.size_mm), W)
                                 .offset(grow, m3d.JoinType.Round, 2.0, 64), 1.0)
    return (metal ^ S.place(prism.translate((0, 0, S.GEM["girdle"] * W / 2)), frame)).volume()


def _check_stone(metal, gem, placement: StonePlacement, record: dict) -> None:
    """Stone free of metal (<= 2 %) and held: prongs, claws and beads stand over its girdle; a bezel or flush rim
    stands above the girdle right beside it, for the setter to burnish."""
    share = (metal ^ gem).volume() / gem.volume()
    if share > STONE_OVERLAP_MAX:
        raise _fail(placement.part, f"metal fills {100 * share:.1f} % of the stone")
    burnished = placement.setting in ("bezel", "flush")
    holding = _over_girdle(metal, placement, 0.15 if burnished else 0.0)
    if holding < 1e-3:
        raise _fail(placement.part, f"the stone is not retained: {holding:.4f} mm3 of metal above its girdle")
    held = "rim above the girdle, burnished by the setter" if burnished else "metal over the girdle"
    record.update(overlap_pct=round(100 * share, 3), retained=held, holding_mm3=round(holding, 4))


def _seats(body, request: Request, elements: list) -> tuple[m3d.Manifold, list[StonePlacement]]:
    hole = request.finger_hole
    built = [_seat(body, seat, f"seat_{i}", request.min_wall_mm, hole, elements, request.karat)
             for i, seat in enumerate(request.seats)]
    metal = S.apply_settings(body, [st for st, _ in built], max_faces=None)
    if hole:  # heads, footings and bosses stay out of the finger
        metal = metal - _bore(metal, S.frame_at(hole.centre, hole.axis), hole.id_mm / 2)
    stones = [p for _, p in built]
    gems = [_gem(p) for p in stones]
    records = {e["name"]: e for e in elements if e["element"] == "seat"}
    for i, (gem, placement) in enumerate(zip(gems, stones)):
        for j in range(i):
            if (gem ^ gems[j]).volume() > 1e-3:
                raise _fail(placement.part, f"its stone runs into the stone of seat_{j}")
        _check_stone(metal, gem, placement, records[placement.part])
    return metal, stones
