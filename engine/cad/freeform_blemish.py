"""Blemishes of a rebuilt surface: nicks, stepped patches, pits and beads where the sketch it was built from has
no such thing.

A polish residual or a median over the whole piece does not see them (rg112 passed every gate with all four): each is a
fraction of a mm2 on a ring of 900 mm2. This adds them up patch by patch: a sample of the delivered surface is bad when
it faces a way that no sketch surface near it faces; bad samples that touch are one patch; the patches' area is graded.

It is a comparison, so it says nothing further than REACH_MM from the sketch (exact CAD heads, pads), nor about a
ring's exact finger hole, nor about the seat of a placed stone (prongs, beads, collet, footing). Units mm; reference and delivered mesh in one frame.

Measured (mm2 of patches against their own sketch): the rg112 sketch against itself 0.00; rg112 as delivered on
2026-12-22 (pits, beads, nicks) 0.88; the same build with the cage and corner fixes 0.20; three exact-CAD rings
(five-stone bar, pavé dome, rg173) against themselves 0.00. The bar is BAD_MM2.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import rays
from cad.freeform_function import BAND_GAP_MAX_DEG, BAND_SECTORS, _longest_run

SPACING_MM = 0.06         # one surface sample per SPACING_MM^2
MAX_SAMPLES = 400_000
DELIVERED_R_MM = 0.12     # normals of the delivered surface are averaged over this: facets and grain vanish
REFERENCE_R_MM = 0.20     # ... of the sketch over this: its voxel stairs vanish too
MATCH_MM = 0.15           # sketch surface this much further than the nearest still speaks for a point
MATCH_SAMPLES = 160       # ... at most so many samples of it
FIRST_SAMPLES = 16        # ... of which these, the nearest, settle every point that is plainly no blemish
REACH_MM = 1.0            # delivered surface further from the sketch than this is not compared
BAD_DEG = 30.0            # facing this differently from every sketch surface near it is a blemish
PATCH_MIN_MM2 = 0.05      # smaller bad patches are sampling noise
BORE_COS = 0.995           # a point of the exact finger hole faces the axis this squarely ...
BORE_TOL_MM = 0.015        # ... on one radius within this ...
BORE_SHARE = 0.05          # ... shared by this much of the whole surface: a sketch's own bore is not that round
PAD_SIDE_MM = 0.3          # a pad's junction with the body, beside and above it
PAD_BELOW_MM = 0.8         # ... and its footing under the surface
SEAT_SIDE_MM = 0.9        # a seat's exact metal stands at most this far outside its stone's half width ...
SEAT_ABOVE_MM = 1.5       # ... this far above the girdle centre (prong tips) ...
SEAT_BELOW_MM = 3.0       # ... and this far below it (culet, footing)
SIDE_COS = 0.001           # faces square to a sample's own, give or take rounding, are the other side of an edge: left
#                            out of its normal. At 0 an exact 90 degree edge was in or out by the last bit of the STL's
#                            rounding, and the blurred half read as nicks (a right-angle block against itself: 1.77 mm2).
#                            0.1 took faces from 84 degrees and moved readings on curved pieces (CB22: 0.40 -> 0.68)
BAD_MM2 = 0.40             # the bar on the patches' area together (module docstring)
STEP_MM = 0.035            # two faces that look the same way, this far off each other, beside one another: a step
STEP_MM2 = 0.30            # on a declared band (measured CB03: 0.08 as built, 1.13 with a 0.05 step put in)
LOST_MM = 1.0              # sketch surface this far OUTSIDE the delivered body is a part of it that is gone ...
LOST_MM2 = 2.0             # ... and more than this of it is refused (a 1 mm wire 1 mm long is 3 mm2)


def _sample(mesh: trimesh.Trimesh, radius: float, seed: int):
    """(points, normals averaged over `radius`, mm2 per point)."""
    n = int(min(mesh.area / SPACING_MM ** 2, MAX_SAMPLES))
    points, faces = trimesh.sample.sample_surface(mesh, n, seed=seed)
    raw = np.asarray(mesh.face_normals)[faces]
    tree = cKDTree(points)
    k = int(np.clip(4 * (radius / SPACING_MM) ** 2, 16, 200))
    _, near = tree.query(points, k=k, distance_upper_bound=radius, workers=-1)
    used = near < n
    near = np.where(used, near, 0)
    normals = np.empty_like(raw)
    for i in range(0, n, 50_000):
        around = raw[near[i:i + 50_000]]
        same = used[i:i + 50_000] & (np.einsum("nkj,nj->nk", around, raw[i:i + 50_000]) > SIDE_COS)  # nor a wall's far side
        total = np.einsum("nkj,nk->nj", around, same.astype(float))
        normals[i:i + 50_000] = total / np.maximum(np.linalg.norm(total, axis=1), 1e-12)[:, None]
    return np.asarray(points), normals, mesh.area / n


def _facing(points, normals, ref, ref_normals):
    """(near, best): whether sketch surface lies within REACH_MM of each point, and the largest cosine between the
    point's normal and any sketch normal as close as the nearest one plus MATCH_MM (for a point that faces within
    BAD_DEG, a cosine that large already, not necessarily the largest). Beside an edge of the sketch both
    of its faces are that close, so a sharp or rounded edge is no blemish; a face no sketch surface there shares is."""
    tree = cKDTree(ref)
    near, best = np.zeros(len(points), bool), np.full(len(points), -1.0)
    todo = np.arange(len(points))
    for k in (FIRST_SAMPLES, MATCH_SAMPLES):   # more samples only raise the cosine: ask again for the doubtful ones
        for i in range(0, len(todo), 50_000):
            at = todo[i:i + 50_000]
            d, j = tree.query(points[at], k=k, distance_upper_bound=REACH_MM + MATCH_MM, workers=-1)
            near[at] = d[:, 0] <= REACH_MM
            used = d <= d[:, :1] + MATCH_MM
            dots = np.einsum("nkj,nj->nk", ref_normals[np.where(j < len(ref), j, 0)], normals[at])
            best[at] = np.where(used & (j < len(ref)), dots, -1.0).max(axis=1)
        todo = todo[near[todo] & (best[todo] < np.cos(np.radians(BAD_DEG)))]
    return near, best


def _exact_bore(points: np.ndarray, normals: np.ndarray) -> np.ndarray:
    """Which points lie on a ring's exact finger hole, a true cylinder about Y: CAD by itself, and no blemish where
    it bridges a groove of the sketch. None of a piece without one."""
    radius = np.maximum(np.hypot(points[:, 0], points[:, 2]), 1e-9)
    inward = -(normals[:, 0] * points[:, 0] + normals[:, 2] * points[:, 2]) / radius > BORE_COS
    if not inward.any():
        return inward
    on = inward & (np.abs(radius - np.percentile(radius[inward], 5)) < BORE_TOL_MM)
    return on if on.mean() > BORE_SHARE else np.zeros_like(on)


def _in_seats(points: np.ndarray, stones) -> np.ndarray:
    """Which points lie in the envelope of a placed stone's seat: exact CAD the sketch never had."""
    inside = np.zeros(len(points), bool)
    for s in stones:
        axis = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        rel = points - np.asarray(s.position, float)
        height = rel @ axis
        side = np.linalg.norm(rel - height[:, None] * axis, axis=1)
        inside |= (side <= max(s.size_mm) / 2 + SEAT_SIDE_MM) & (height <= SEAT_ABOVE_MM) & (height >= -SEAT_BELOW_MM)
    return inside


def _on_pads(points: np.ndarray, pads) -> np.ndarray:
    """Which points lie on a bail, post or clasp pad (its record in the build report: surface, top, diameter_mm):
    exact CAD the sketch never had."""
    on = np.zeros(len(points), bool)
    for pad in pads:
        foot, top = np.asarray(pad["surface"], float), np.asarray(pad["top"], float)
        height = np.linalg.norm(top - foot)
        axis = (top - foot) / height
        rel = points - foot
        along = rel @ axis
        side = np.linalg.norm(rel - along[:, None] * axis, axis=1)
        on |= (side <= pad["diameter_mm"] / 2 + PAD_SIDE_MM) & (along >= -PAD_BELOW_MM) & (along <= height + PAD_SIDE_MM)
    return on


def _patches(points: np.ndarray, per_point: float) -> list[dict]:
    """Touching bad points as patches of at least PATCH_MIN_MM2, largest first."""
    if not len(points):
        return []
    pairs = cKDTree(points).query_pairs(2.5 * np.sqrt(per_point), output_type="ndarray")  # the spacing as sampled
    graph = sparse.coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(points),) * 2)
    _, label = connected_components(graph, directed=False)
    size = np.bincount(label)
    keep = np.flatnonzero(size * per_point >= PATCH_MIN_MM2)
    keep = keep[np.argsort(-size[keep], kind="stable")]
    return [{"at": np.round(points[label == k].mean(axis=0), 2).tolist(), "mm2": round(float(size[k] * per_point), 3)}
            for k in keep]


def measure(mesh: trimesh.Trimesh, reference: trimesh.Trimesh, stones=(), pads=()) -> dict:
    """{'patches', 'bad_mm2', 'compared_mm2', 'worst': [{'at', 'mm2'}]} of `mesh` against the sketch `reference`."""
    points, normals, per_point = _sample(mesh, DELIVERED_R_MM, seed=0)
    fine, coarse = (_sample(reference, r, seed=s) for s, r in ((1, DELIVERED_R_MM), (2, REFERENCE_R_MM)))
    # the sketch at both scales: its beads and grooves as they are, and its faces without the voxel stairs
    ref, ref_normals = (np.concatenate([a[::2], b[::2]]) for a, b in zip(fine[:2], coarse[:2]))
    compared, best = _facing(points, normals, ref, ref_normals)
    compared &= ~_exact_bore(points, normals) & ~_in_seats(points, stones) & ~_on_pads(points, pads)
    bad = compared & (best < np.cos(np.radians(BAD_DEG)))
    patches = _patches(points[bad], per_point)
    return {"patches": len(patches), "bad_mm2": round(float(sum(p["mm2"] for p in patches)), 3),
            "compared_mm2": round(float(compared.sum() * per_point), 1), "worst": patches[:10]}


def steps_mm2(mesh: trimesh.Trimesh, band: trimesh.Trimesh, near: float = 0.3) -> float:
    """Area of `mesh`, on the declared band and its join, beside a step: a neighbour 0.05 to 0.2 mm away faces the same
    way but lies STEP_MM off the plane. A fillet or a round face turns as it moves away and never does (the finger
    hole is left to its own check)."""
    points, normals, per_point = _sample(mesh, 0.04, seed=0)
    at = cKDTree(_sample(band, 0.08, seed=1)[0]).query(points, distance_upper_bound=near)[0]
    keep = (at < near) & ~_exact_bore(points, normals)
    points, normals = points[keep], normals[keep]
    i, j = cKDTree(points).query_pairs(0.2, output_type="ndarray").T
    alike = (normals[i] * normals[j]).sum(1) > 0.985
    i, j = i[alike], j[alike]
    mean = normals[i] + normals[j]
    off = np.abs(((points[j] - points[i]) * mean).sum(1)) / np.linalg.norm(mean, axis=1) > STEP_MM
    seen = np.bincount(np.r_[i[off], j[off]], minlength=len(points))
    return round(float((seen >= 3).sum() * per_point), 3)


def unbacked_band(mesh: trimesh.Trimesh, sketch: trimesh.Trimesh) -> dict:
    """Finger-hole surface with no sketch within REACH_MM (and outside it): a declared band vouches for itself in
    `check`, so it is read against the sketch alone here, the whole way round.

    {'deg', 'mm2', 'at'}: in the lower half, the longest arc whose surface is mostly so, its area and middle. A gap in
    a sketch's band may be completed (BAND_GAP_MAX_DEG), a band the form never had may not.
    {'head_mm2', 'head_at'}: in the upper half, under the head, the area of it: a strip laid across a hollow is surface
    the sketch does not have (CB03, CB13)."""
    points, normals, per_point = _sample(mesh, DELIVERED_R_MM, seed=0)
    points = points[_exact_bore(points, normals)]
    none = {"deg": 0.0, "mm2": 0.0, "at": None, "head_mm2": 0.0, "head_at": None}
    if not len(points):
        return none
    ref, faces = trimesh.sample.sample_surface(sketch, MAX_SAMPLES, seed=1)
    distance, j = cKDTree(ref).query(points, workers=-1)
    outside = ((points - ref[j]) * np.asarray(sketch.face_normals)[faces[j]]).sum(1) > 0   # a cut into metal is backed
    bare = outside & (distance > REACH_MM)
    head = _patches(points[bare & (points[:, 2] >= 0)], per_point)
    under = {"head_mm2": round(float(sum(p["mm2"] for p in head)), 3), "head_at": head[0]["at"] if head else None}
    low = points[:, 2] < 0
    points, bare = points[low], bare[low]
    if not bare.any():
        return {**none, **under}
    sector = ((np.arctan2(points[:, 2], points[:, 0]) / (2 * np.pi)) % 1 * BAND_SECTORS).astype(int) % BAND_SECTORS
    every = np.bincount(sector, minlength=BAND_SECTORS)
    gone = np.bincount(sector, weights=bare.astype(float), minlength=BAND_SECTORS) > 0.5 * np.maximum(every, 1)
    largest = _patches(points[bare], per_point)
    return {"deg": float(_longest_run(gone) * 360 / BAND_SECTORS), "mm2": round(float(bare.sum() * per_point), 3),
            "at": largest[0]["at"] if largest else None, **under}


def check(mesh: trimesh.Trimesh, reference: trimesh.Trimesh | None, stones=(), pads=(), band=None) -> dict:
    """engine/cad/quality.py's shape of a check. Without a reference there is nothing to grade."""
    if reference is None:
        return {"pass": True, "graded": False}
    bare = {"deg": 0.0, "head_mm2": 0.0} if band is None else unbacked_band(mesh, reference)
    if band is not None:  # a part we declare we built (the finger band): sketch and band together are the reference
        reference = trimesh.util.concatenate([reference, band])
    found = measure(mesh, reference, stones, pads)
    step = 0.0 if band is None else steps_mm2(mesh, band)
    ok = found["bad_mm2"] <= BAD_MM2 and step <= STEP_MM2 and bare["deg"] <= BAND_GAP_MAX_DEG and bare["head_mm2"] <= BAD_MM2
    why = [] if found["bad_mm2"] <= BAD_MM2 else [f"{found['patches']} blemishes of {found['bad_mm2']} mm2 that the sketch does not have"]
    rejects = [] if found["bad_mm2"] <= BAD_MM2 else [{"check": "blemish", "what": "nicks, steps or pits the sketch does not have (largest)",
                              "where": found["worst"][0]["at"], "value": found["bad_mm2"], "bar": BAD_MM2,
                              "unit": " mm2"}]
    if step > STEP_MM2:
        why.append(f"a step on the declared band or its join ({step} mm2 beside it)")
        rejects.append({"check": "blemish", "what": "a step on the declared band", "where": None, "value": step,
                        "bar": STEP_MM2, "unit": " mm2"})
    if bare["deg"] > BAND_GAP_MAX_DEG:
        why.append(f"the sketch has no band over {bare['deg']:.0f} degrees under the finger: {bare['mm2']} mm2 at "
                   f"{bare['at']} of band it does not have; build that band as exact CAD (the bench path)")
        rejects.append({"check": "blemish", "what": "a finger band where the sketch has none", "where": bare["at"],
                        "value": bare["deg"], "bar": BAND_GAP_MAX_DEG, "unit": " degrees"})
    if bare["head_mm2"] > BAD_MM2:
        why.append(f"a band across the hollow under the head: {bare['head_mm2']} mm2 at {bare['head_at']} of finger hole "
                   "the sketch does not have")
        rejects.append({"check": "blemish", "what": "a band across the hollow under the head", "where": bare["head_at"],
                        "value": bare["head_mm2"], "bar": BAD_MM2, "unit": " mm2"})
    return {"pass": ok, "graded": True, **found, "step_mm2": step, "unbacked_deg": bare["deg"],
            "unbacked_mm2": bare["head_mm2"], "failing": why, "rejects": rejects}


def lost_mm2(mesh: trimesh.Trimesh, reference: trimesh.Trimesh) -> float:
    """mm2 of the sketch that the delivered body no longer reaches: `check` asks only for surface the sketch does not
    have, so a body with a whole arm gone passed it. Faces a sketch carries inside the body count for nothing."""
    near, _ = trimesh.sample.sample_surface(mesh, int(min(mesh.area / SPACING_MM ** 2, MAX_SAMPLES)), seed=1)
    points, _ = trimesh.sample.sample_surface(reference, int(min(reference.area / SPACING_MM ** 2, MAX_SAMPLES)), seed=2)
    far = points[cKDTree(near).query(points, distance_upper_bound=LOST_MM, workers=-1)[0] > LOST_MM]
    if not len(far):
        return 0.0
    up = np.tile((0.0, 0.0, 1.0), (len(far), 1))
    hit, normal = rays.first_hit(mesh, far, up)
    outside = ~(np.isfinite(hit) & (normal[:, 2] > 0))     # from inside a closed body the first wall is met from behind
    return float(outside.sum() * reference.area / len(points))
