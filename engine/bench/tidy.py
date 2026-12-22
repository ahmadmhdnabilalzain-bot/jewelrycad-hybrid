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
    """Metal thinner than `wall` mm is taken off and slots narrower than `slot` mm are filled, everywhere: a cell cut
    across a generated form's own groove leaves both. Everything thicker or wider keeps its surface; only edges are
    rounded, by half the figure."""
    def to(mask: np.ndarray) -> np.ndarray:
        return (ndimage.distance_transform_edt(~mask) * clay.step).astype(np.float32)
    field = clay.field
    if wall:
        r = wall / 2
        core = field < -r                                   # what stays metal after shrinking by r ...
        field = np.maximum(field, to(core) - r)             # ... grown back: nothing reaches further than it did
    if slot:
        r = slot / 2
        grown = field < r
        deep = (ndimage.distance_transform_edt(grown) * clay.step).astype(np.float32)
        field = np.minimum(field, np.where(grown, r - deep, field))
    return replace(clay, field=field.astype(np.float32))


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
