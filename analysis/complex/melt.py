"""Melt a designer mesh the way image-to-3D does (Phase 0: form right at ~1 mm, pavé melted): a voxel
closing (exact distance transforms) fills the seat holes and cones, an opening removes the beads and prongs thinner than the
ball, then marching cubes and Taubin smoothing. Used to test the construction modules on the designer's own form, with the
designer's crisp detail as the answer.

    melted = melt(mesh)
"""
import numpy as np
import trimesh
from scipy import ndimage as ndi
from skimage.draw import polygon as fill_polygon
from skimage.measure import marching_cubes

import seats


def m3d_box(lo, hi):
    import manifold3d as m3d
    return m3d.Manifold.cube(list(hi - lo)).translate(list(lo))


def voxels(man, pitch):
    """Solid occupancy grid from manifold slices (even-odd fill of each slice's contours)."""
    lo, hi = np.array(man.bounding_box()[:3]), np.array(man.bounding_box()[3:])
    lo, hi = lo - 3 * pitch, hi + 3 * pitch
    shape = np.ceil((hi - lo) / pitch).astype(int) + 1
    grid = np.zeros(shape, bool)
    for k in range(shape[2]):
        z = lo[2] + k * pitch
        sl = np.zeros(shape[:2], bool)
        for poly in man.slice(z).to_polygons():
            p = (np.asarray(poly) - lo[:2]) / pitch
            rr, cc = fill_polygon(p[:, 0], p[:, 1], shape[:2])
            sl[rr, cc] ^= True
        grid[:, :, k] = sl
    return grid, lo


def _dilate(g, r, pitch):
    return ndi.distance_transform_edt(~g, sampling=pitch) <= r


def _erode(g, r, pitch):
    return ndi.distance_transform_edt(g, sampling=pitch) > r


def melt(mesh, pitch=0.035, close_r=0.3, open_r=0.24, box=None, smooth_iters=12):
    """close_r > hole radius (Ø0.4–0.55 holes and their cones fill); open_r just above the bead
    radius (Ø0.35–0.45 beads go) and under half the thinnest skin to keep (0.6 → 0.3).
    box=(lo, hi): melt only inside this box (memory), spliced into the untouched rest."""
    man = seats.trimesh_to_manifold(mesh) if isinstance(mesh, trimesh.Trimesh) else mesh
    if box is not None:
        lo_b, hi_b = np.asarray(box[0], float), np.asarray(box[1], float)
        cube = m3d_box(lo_b, hi_b)
        inner = melt(man ^ m3d_box(lo_b - 1.0, hi_b + 1.0), pitch, close_r, open_r, smooth_iters=smooth_iters)
        return seats.manifold_to_trimesh((man - cube) + (seats.trimesh_to_manifold(inner) ^ cube))
    g, lo = voxels(man, pitch)
    pad = int(np.ceil(close_r / pitch)) + 2
    g = np.pad(g, pad)
    lo = lo - pad * pitch
    g = _erode(_dilate(g, close_r, pitch), close_r, pitch)  # closing
    g = _dilate(_erode(g, open_r, pitch), open_r, pitch)  # opening
    keep = ndi.label(g)[0]
    sizes = np.bincount(keep.ravel())
    sizes[0] = 0
    g = keep == np.argmax(sizes)  # the melted piece is one blob
    v, f, _, _ = marching_cubes(np.pad(g, 1).astype(np.float32), 0.5)
    v = (v - 1) * pitch + lo
    tm = trimesh.Trimesh(v, f[:, ::-1], process=True)
    if tm.volume < 0:
        tm.invert()
    # image-to-3D surfaces are smooth, not voxel-stepped: Taubin smoothing (volume-preserving) takes the
    # 0.035 staircase off without shrinking the form
    trimesh.smoothing.filter_taubin(tm, lamb=0.5, nu=-0.53, iterations=smooth_iters)
    return tm
