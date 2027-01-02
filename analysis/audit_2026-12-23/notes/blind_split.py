"""Added after the blind result, at the lead's asking; blind_score.py is unchanged. Splits the deviation into the surface
the photo shows and the surface it cannot show: a true point is seen when the straight line to the lens leaves the piece
unhindered. A draft point counts as seen when the true point nearest it is."""
import numpy as np
import trimesh

from blind_score import aligned


def split(draft, truth, cover, draft_rot, truth_rot) -> dict:
    """cover: what else hides the truth in the photo (the stone, the post)."""
    moved = aligned(draft, truth, draft_rot, truth_rot)
    toward = np.asarray(truth_rot)[2]                                           # the lens, in the true frame
    scene = trimesh.util.concatenate([truth, cover])
    pts, face = trimesh.sample.sample_surface(truth, 4000, seed=4)
    seen = (truth.face_normals[face] @ toward > 0) & ~scene.ray.intersects_any(pts + truth.face_normals[face] * .02,
                                                                             np.tile(toward, (len(pts), 1)))
    a = trimesh.sample.sample_surface(moved, 4000, seed=5)[0]
    _, da, fa = trimesh.proximity.closest_point(truth, a)
    near = truth.triangles_center[fa]
    a_seen = np.linalg.norm(pts[seen][None] - near[:, None], axis=2).min(1) < .15
    db = trimesh.proximity.closest_point(moved, pts)[1]
    out = {}
    for name, off in (('seen', np.r_[db[seen], da[a_seen]]), ('unseen', np.r_[db[~seen], da[~a_seen]])):
        out[name] = dict(median_mm=round(float(np.median(off)), 3), worst_mm=round(float(off.max()), 2), points=len(off))
    return out
