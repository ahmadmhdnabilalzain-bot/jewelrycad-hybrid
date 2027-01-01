"""Metal that only the photo or only the build has: a charm left out, a gap closed up, a stone missing at the edge.

    lines = patches.lines(seen, built, px_per_mm)      # two masks of one size, the photo's piece and the drawn build

The outline's floor lets such a thing pass (it counts what share of the whole is covered). Here a patch is named when it
is at least as thick as the piece's own thinnest element, as the photo shows it: what a camera a little off leaves behind
is a sliver along an edge, thinner than that. Never thinner than LEAST_MM, our judgement: the fitted camera may put a
place NEAR_MM = 0.2 beside the photo's (bench.break_through), so an edge can show a sliver that wide on either side of it.
Never thicker than MOST_MM, our judgement too: on a broad piece a charm or a gap is not as thick as the piece.

NOT seen: anything inside the silhouette (a stone missing over metal); a see-through of the build (the hole check's); a thing thinner than the thinnest element; the
side the photo does not show.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

LEAST_MM = 0.5       # see the top
MOST_MM = 1.5        # and a broad piece's thinnest element never hides a thing this thick (a 1.6 mm gap closed up)
LEAST_PX = 5         # and this many pixels of the photo: a cut-out's rim is blurred over 2 to 3
LONG = 1.5           # a thin element is at least this many widths long; a corner the brush cannot reach is half a width


def thinnest_mm(seen: np.ndarray, px_per_mm: float) -> float | None:
    """The width of the photo's thinnest element: the smallest round brush that no longer reaches all along a part of it.
    None: nothing thin, the piece is broad all over."""
    inside = ndimage.distance_transform_edt(np.pad(seen, 1))
    for r in range(1, int(inside.max()) + 1):
        core = inside > r
        if not core.any():
            break
        lost = (inside > 0) & (ndimage.distance_transform_edt(~core) > r)
        parts, n = ndimage.label(lost, structure=np.ones((3, 3)))
        width = 2 * r - 1
        for where in ndimage.find_objects(parts):
            if where is not None and max(s.stop - s.start for s in where) >= LONG * width and \
                    (parts[where] > 0).sum() >= width * width:
                return width / px_per_mm
    return None


def apart(seen: np.ndarray, built: np.ndarray, px_per_mm: float) -> list[dict]:
    """The patches, thickest first: {'side': 'photo' | 'build', 'at': (x, y) px, 'wide_mm', 'area_mm2'}."""
    thin = thinnest_mm(seen, px_per_mm)
    least = max(LEAST_MM, LEAST_PX / px_per_mm, min(thin or MOST_MM, MOST_MM)) * px_per_mm
    out = []
    through = ndimage.binary_fill_holes(built) & ~built        # bench.break_through asks about each of these
    for side, differs in (('photo', seen & ~built & ~through), ('build', built & ~seen)):
        parts, _ = ndimage.label(differs, structure=np.ones((3, 3)))
        for i, where in enumerate(ndimage.find_objects(parts), 1):
            patch = np.pad(parts[where] == i, 1)
            inside = ndimage.distance_transform_edt(patch)
            if (wide := 2 * inside.max() - 1) < least:
                continue
            y, x = np.unravel_index(inside.argmax(), inside.shape)
            out.append({'side': side, 'at': (where[1].start + int(x) - 1, where[0].start + int(y) - 1),
                        'wide_mm': float(wide / px_per_mm), 'area_mm2': float(patch.sum() / px_per_mm ** 2)})
    return sorted(out, key=lambda p: -p['wide_mm'])


def lines(seen: np.ndarray, built: np.ndarray, px_per_mm: float) -> list[str]:
    """One line for every patch, for the builder to look at: nothing is refused on it."""
    said = {'photo': 'only the photo has metal', 'build': 'only the build has metal'}
    return [f"look at the photo: look here at ({p['at'][0]}, {p['at'][1]}) px: {said[p['side']]}, {p['wide_mm']:.1f} mm thick, "
            f"{p['area_mm2']:.1f} mm2" for p in apart(seen, built, px_per_mm)]
