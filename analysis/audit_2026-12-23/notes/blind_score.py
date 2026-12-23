"""Scores a bench.start draft against the true mesh. Committed before any blind truth was seen.

The draft is turned into the true frame by the two cameras (so a wrong lean or turn counts), then only slid into place
(translation, closest points): no turn and no scale is fitted. Deviations are surface distances pooled both ways.
Side view: the two silhouettes seen along the true X axis, intersection over union."""
import numpy as np
import trimesh
from PIL import Image, ImageDraw


def aligned(draft: trimesh.Trimesh, truth: trimesh.Trimesh, draft_rot, truth_rot) -> trimesh.Trimesh:
    turned = draft.copy()
    turned.vertices = draft.vertices @ (np.asarray(truth_rot).T @ np.asarray(draft_rot)).T
    turned.vertices += truth.bounds.mean(0) - turned.bounds.mean(0)
    for _ in range(30):
        pts = trimesh.sample.sample_surface(turned, 3000, seed=1)[0]
        near = trimesh.proximity.closest_point(truth, pts)[0]
        move = np.median(near - pts, 0)
        turned.vertices += move
        if np.abs(move).max() < 1e-3:
            break
    return turned


def _side(mesh, lo, px):
    im = Image.new('1', (900, 900))
    d = ImageDraw.Draw(im)
    p = (mesh.vertices[:, 1:] - lo) * px
    for f in mesh.faces:
        d.polygon([tuple(q) for q in p[f]], fill=1)
    return np.asarray(im)


def score(draft, truth, draft_rot, truth_rot) -> dict:
    moved = aligned(draft, truth, draft_rot, truth_rot)
    a = trimesh.sample.sample_surface(moved, 6000, seed=2)[0]
    b = trimesh.sample.sample_surface(truth, 6000, seed=3)[0]
    off = np.r_[trimesh.proximity.closest_point(truth, a)[1], trimesh.proximity.closest_point(moved, b)[1]]
    both = np.vstack([moved.vertices, truth.vertices])[:, 1:]
    lo, px = both.min(0), 890 / float(np.ptp(both, axis=0).max())
    x, y = _side(moved, lo, px), _side(truth, lo, px)
    return dict(side_overlap=round(float((x & y).sum() / (x | y).sum()), 3), median_mm=round(float(np.median(off)), 3),
                p99_mm=round(float(np.percentile(off, 99)), 3), max_mm=round(float(off.max()), 3))
