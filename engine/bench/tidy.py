"""Clay cleanup before `clay.finish`: what a carve or a cut leaves behind that cannot be cast.

    clay = tidy.no_slivers(clay, wall=0.3, slot=0.24)        # fins and slits that no caster fills, gone
    clay, gone = tidy.clear_loose(clay, under_mm3=5.0)       # lumps a cut set free; say in NOTES what went
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy import ndimage

from bench.clay import Clay


def no_slivers(clay: Clay, wall: float = 0.26, slot: float = 0.22) -> Clay:
    """Metal thinner than `wall` mm is taken off and slots narrower than `slot` mm are filled: a cell cut across a
    generated form's own groove leaves both. The clay is only touched where there is such a fin or slot; every other
    voxel keeps its value, so the skin elsewhere does not move."""
    def to(mask: np.ndarray, level: float) -> np.ndarray:
        """Distance to the surface field == level that bounds `mask`, good between voxels: to the nearest voxel of the
        mask, less how far that voxel already lies beyond the surface."""
        dist, idx = ndimage.distance_transform_edt(~mask, return_indices=True)
        beyond = np.abs(clay.field[tuple(idx)] - level)
        return np.where(mask, -np.abs(clay.field - level), dist * clay.step - beyond).astype(np.float32)
    field = clay.field
    touched = np.zeros(field.shape, bool)

    def take(new: np.ndarray) -> np.ndarray:
        # under half a step is the grid's own noise, not a fin or a slot
        here = ndimage.binary_dilation(np.abs(new - field) > 0.6 * clay.step, iterations=3) & (np.abs(field) < 1.0)
        touched[here] = True
        return np.where(here, new, field)
    if wall:
        r = wall / 2
        core = field < -r                                        # what stays metal after shrinking by r ...
        field = take(np.maximum(field, to(core, -r) - r))        # ... grown back: nothing reaches further than it did
    if slot:
        r = slot / 2
        air = field >= r                                         # what stays air after growing the metal by r ...
        field = take(np.minimum(field, r - to(air, r)))          # ... shrunk back
    # the new skin is stepped at voxel scale and would fold in the mesh: smooth it there, and only there
    return replace(clay, field=np.where(touched, ndimage.gaussian_filter(field, 1.0), field).astype(np.float32))


def clear_loose(clay: Clay, under_mm3: float) -> tuple[Clay, list[tuple[float, np.ndarray]]]:
    """The floating lumps smaller than `under_mm3` taken away, and each one's volume and middle (mm), to be read: a
    lump at or over the limit stays, so `clay.finish` still raises and the part has to be joined or trimmed by hand."""
    lab, n = ndimage.label(clay.field < 0)
    if n < 2:
        return clay, []
    size = np.bincount(lab.ravel())[1:] * clay.step ** 3
    gone = [k + 1 for k in range(n) if size[k] < under_mm3 and size[k] < size.max()]
    where = [(float(size[k - 1]), clay.lo + np.array(ndimage.center_of_mass(lab == k)) * clay.step) for k in gone]
    field = clay.field.copy()
    field[np.isin(lab, gone)] = clay.step
    return replace(clay, field=field), where
