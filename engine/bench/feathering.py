"""Plumage in rows on a sculpted skin: raised pointed leaves, each with an enamel cell inside a gold rim.

    leaves = feathering.rows(region, size_px=(20, 32), pitch_px=(22, 27))          # photo pixels, pure layout
    metal, fills = feathering.chase(metal, cam, [('enamel_green', l) for l in leaves], rim_mm=.16)

The leaves are drawn on the photo and carried along the camera's rays, so the far side of the piece gets the same rows
(a flat-on camera: mirrored front to back, as a bird has them). Each leaf stands `lift` mm over the old skin; its cell
is `depth` mm deep from the leaf's top and narrower than the leaf by `rim` mm all round. Metal too thin for a cell is left
whole. Fish scales, petals on a calyx and fur locks are the same job with another outline.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import repair
import trimesh
from matplotlib.path import Path as Outline
from scipy import ndimage

from . import clay as clays
from .camera import Camera
from .photo_cells import prisms

GRID_MM = 0.08
KEEP_MM = 0.5           # metal under a cell's floor: thinner places get the raised leaf but no cell
LEAST_FILL_MM3 = 0.02   # smaller enamel crumbs are not laid in: the cell stays as a chased mark
# a pointed leaf in its own box (x, y in -0.5..0.5; +y is the way it points)
LEAF = ((0, -.5), (.34, -.40), (.50, -.16), (.40, .12), (0, .5), (-.40, .12), (-.50, -.16), (-.34, -.40))


def leaf(centre, size, turn_deg: float = 0.0) -> np.ndarray:
    """One leaf outline in photo pixels, pointing down the picture, turned clockwise by `turn_deg`."""
    a = np.radians(turn_deg)
    turn = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    return np.asarray(centre, float) + (np.array(LEAF) * size) @ turn.T


def rows(region, size_px, pitch_px, holes=()) -> list[np.ndarray]:
    """Leaves in brick-laid rows whose middles lie in `region` (a polygon) and in none of `holes`."""
    region = np.asarray(region, float)
    if len(region) < 3 or min(*size_px, *pitch_px) <= 0:
        raise ValueError(f'feathering.rows: a region of 3 points or more and sizes over 0, got {len(region)} points, '
                         f'size {size_px}, pitch {pitch_px}')
    inside, outside = Outline(region), [Outline(np.asarray(h, float)) for h in holes]
    lo, hi = region.min(0), region.max(0)
    out = []
    for row, v in enumerate(np.arange(lo[1], hi[1] + 1e-9, pitch_px[1])):
        for u in np.arange(lo[0] + (row % 2) * pitch_px[0] / 2, hi[0] + 1e-9, pitch_px[0]):
            if inside.contains_point((u, v)) and not any(h.contains_point((u, v)) for h in outside):
                out.append(leaf((u, v), size_px))
    return out


def _inset(outline: np.ndarray, by: float) -> np.ndarray | None:
    """The outline shrunk towards its middle by about `by` pixels; None when nothing is left."""
    middle = outline.mean(0)
    half = np.ptp(outline, 0) / 2
    scale = (half - by) / half
    return None if scale.min() <= 0.15 else middle + (outline - middle) * scale


def _shape(outline: np.ndarray) -> m3d.CrossSection:
    return m3d.CrossSection([np.asarray(outline, float).tolist()], m3d.FillRule.NonZero)


def _contours(shape: m3d.CrossSection) -> list[np.ndarray]:
    """Contours that do not cross each other, as `prisms` (even-odd) needs them."""
    return [np.asarray(c, float) for c in shape.to_polygons()]


def layered(leaves, rim_px: float) -> tuple[m3d.CrossSection, dict]:
    """(the ground all leaves cover, {material: its cells}). An earlier leaf lies over a later one: a cell is its
    own leaf shrunk by the rim, less every earlier leaf grown by the rim, so no two cells ever meet."""
    covered, cells = m3d.CrossSection(), {}
    for name, outline in leaves:
        inner = _inset(outline, rim_px)
        if inner is not None:
            cell = _shape(inner) - covered.offset(rim_px, m3d.JoinType.Round)
            cells[name] = cells.get(name, m3d.CrossSection()) + m3d.CrossSection.compose(
                [c for c in cell.decompose() if c.area() >= (2 * rim_px) ** 2])
        else:
            cells.setdefault(name, m3d.CrossSection())
        covered = covered + _shape(outline)
    return covered, cells


def _clear_of(pockets: m3d.Manifold, spared: list) -> m3d.Manifold:
    """Only the pockets that keep out of every spared place. A pocket is kept or left whole: trimming one at a
    spared face would leave the skin as a thin roof over a buried cell."""
    if not spared:
        return pockets
    kept = [p for p in pockets.decompose() if all((p ^ s).volume() < 1e-4 for s in spared)]
    return m3d.Manifold.compose(kept)


def _laid_open(fills: list, metal: m3d.Manifold) -> list:
    """The fills whose cell is open in the casting. A cell the skin roofs over has no way in: the casting is taken
    without its void, so that leaf stays whole and takes no enamel."""
    return [(name, mesh) for name, mesh in fills
            if (repair.to_manifold(mesh) ^ metal).volume() < 0.02 * abs(mesh.volume)]


def chase(metal: trimesh.Trimesh, cam: Camera, leaves, lift: float = 0.18, depth: float = 0.30, rim_mm: float = 0.16,
          spare=()) -> tuple[trimesh.Trimesh, list]:
    """(metal with the raised leaves and their cells, [(enamel material, fill mesh)]).
    leaves: (material, outline in photo pixels), upper ones first: where two overlap, the earlier lies on top. spare: manifolds where the skin is not touched at all."""
    if not len(leaves):
        raise ValueError('feathering.chase: no leaves to lay')
    pad = lift + 1.0
    box = np.array([metal.bounds[0] - pad, metal.bounds[1] + pad])
    skin = clays._from_mesh(metal, GRID_MM, box)

    def offset(out_mm: float) -> m3d.Manifold:
        field = ndimage.gaussian_filter(skin.field, 1.0) - out_mm
        return repair.to_manifold(clays.Clay(field.astype(np.float32), skin.lo, skin.step).mesh())

    corners = np.array([[x, y, z] for x in box[:, 0] for y in box[:, 1] for z in box[:, 2]])
    depth_along = (corners - cam.dist * cam.rot[2]) @ -cam.rot[2]
    near, far = float(depth_along.min()) - 1.0, float(depth_along.max()) + 1.0
    body = repair.to_manifold(metal)
    keep_off = [s for s in spare]
    rim_px = rim_mm * cam.px_per_mm
    covered, cells = layered(leaves, rim_px)
    whole = prisms(_contours(covered), cam, near, far)
    for s in keep_off:
        whole = whole - s
    full = body + (offset(lift) ^ whole)    # never (offset - body): its inner wall pinches on the old skin

    half = (depth + KEEP_MM) / 2
    thick = ndimage.distance_transform_edt(skin.field >= -half) * skin.step - half - lift - 3 * skin.step     # to over the leaf
    deep_enough = repair.to_manifold(clays.Clay(thick.astype(np.float32), skin.lo, skin.step).mesh())
    band = (offset(lift + 0.1) - offset(lift - depth)) ^ deep_enough
    fills, cut = [], full
    for name, shape in sorted(cells.items()):
        if shape.is_empty():
            raise ValueError(f'feathering.chase: a rim of {rim_mm} mm leaves no cell in any {name} leaf')
        pockets = _clear_of(prisms(_contours(shape), cam, near, far) ^ band, keep_off)
        fill = full ^ pockets
        cut = cut - pockets
        if not fill.is_empty():
            fills += [(name, repair.from_manifold(b)) for b in fill.decompose() if b.volume() >= LEAST_FILL_MM3]
    solids = sorted(cut.decompose(), key=lambda m: -m.volume())
    crumbs = sum(max(0.0, s.volume()) for s in solids[1:])      # a negative body is a roofed-over cell
    if crumbs > 0.05:
        raise ValueError(f'feathering.chase: the cells cut {crumbs:.3f} mm3 loose from the casting')
    return repair.from_manifold(solids[0]), _laid_open(fills, solids[0])
