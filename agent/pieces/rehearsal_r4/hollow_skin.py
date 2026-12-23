"""One even wall under the whole outside: the cavity is the finished union, shrunk by the wall on a voxel grid.

Thick ornament (beaks, curls, knobs, the ball) is hollowed like the rest, so no heavy lump freezes behind a thin neck.
Metal stays solid round the joints and the stone seats. A pocket that no drain window reaches stays solid.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from skimage import measure

from mesh import union

STEP = .35                   # mm, voxel: a finer cavity skin is millions of hidden faces the sign-off cannot hold
LEAST_MM3 = 25.0             # smaller pockets stay solid
SMOOTH_PASSES, MOVE_MM = 3, .25      # of the cavity skin, and the furthest it may move a point on each axis
BLUR_MM = .45                # of the depth field, so the cavity has no voxel steps


def _inside(solid: m3d.Manifold, lo: np.ndarray, shape: tuple) -> np.ndarray:
    """Voxel centres inside the solid, layer by layer."""
    out = np.zeros(shape, bool)
    for k in range(shape[2]):
        layer = np.zeros(shape[:2], bool)
        for loop in solid.slice(float(lo[2] + k * STEP)).to_polygons():
            image = Image.new('1', (shape[1], shape[0]))
            px = (np.asarray(loop) - lo[:2]) / STEP
            ImageDraw.Draw(image).polygon([(float(y), float(x)) for x, y in px], fill=1)
            layer ^= np.asarray(image, bool)
        out[:, :, k] = layer
    return out


def cavity(solid: m3d.Manifold, wall: float, keep: list, drains: list) -> m3d.Manifold:
    """keep: solids round which nothing is hollowed. drains: the windows; a pocket must meet one."""
    box = np.array(solid.bounding_box())
    lo = box[:3] - 4 * STEP
    shape = tuple(((box[3:] - lo) / STEP).astype(int) + 5)
    metal = _inside(solid, lo, shape)
    depth = ndimage.distance_transform_edt(metal) * STEP - STEP / 2 - wall
    depth[_inside(union(keep), lo, shape)] = -1.0
    field = ndimage.gaussian_filter(np.clip(depth, -.6, .6).astype(np.float32), BLUR_MM / STEP)
    labels, count = ndimage.label(field > 0)
    reached = np.unique(labels[_inside(union(drains), lo, shape)])
    sizes = np.bincount(labels.ravel(), minlength=count + 1) * STEP ** 3
    good = [i for i in reached if i and sizes[i] >= LEAST_MM3]
    if not good:
        raise ValueError(f'no pocket meets a drain window (wall {wall} mm)')
    field[(field > 0) & ~np.isin(labels, good)] = -.3
    verts, faces, _, _ = measure.marching_cubes(field, 0.0, allow_degenerate=False)
    mesh = trimesh.Trimesh(verts * STEP + lo, faces, process=True)
    before = mesh.vertices.copy()                # bounded: unbounded Taubin threw blades of void across the piece
    trimesh.smoothing.filter_taubin(mesh, lamb=.5, nu=.53, iterations=SMOOTH_PASSES)
    mesh.vertices = before + np.clip(mesh.vertices - before, -MOVE_MM, MOVE_MM)
    if mesh.volume < 0:
        mesh.invert()
    void = m3d.Manifold(m3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))
    if void.status() != m3d.Error.NoError:
        raise ValueError(f'cavity skin is not closed: {void.status()}')
    return void
