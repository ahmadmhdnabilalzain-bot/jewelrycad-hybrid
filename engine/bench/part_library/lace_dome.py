"""A pierced dome: openings traced on the photo, seen from the top, cut through a shell.

    holes = [trace.to_chart(cam, trace.Flat(), px) for px in traced]       # each opening's edge, mm
    metal = dome(across=16, rise=6, holes=holes, repeat=10)                # one sector traced, ten cut

Exact CAD. Each opening is cut towards the middle of the sphere, so its walls stand square to the surface, and it is
where the photo shows it when seen from the top. Honeycomb lace on a pillow is `bench.pierced`; lattice and filigree
are `filigree.petal` and `patterns` on a `patterns.Dome`.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import repair
import shapely
import trimesh
from shapely.geometry import Polygon

from .. import pierced, wires

ACROSS = (5.0, 40.0)      # mm over the rim
RISE_FROM = 1.0           # mm
RISE_PER_ACROSS = 0.4     # higher than this the openings near the rim cannot be read from the top
THICKNESS = (0.5, 1.2)    # mm
RIM = 0.6                 # mm of solid metal along the edge
FOOT = 0.3                # mm of upright face round the foot: a shallow dome cut flat ends in a knife edge there
SEGMENTS = 360            # of the sphere


def dome(across: float, rise: float, holes, *, repeat: int = 1, thickness: float = 0.7) -> trimesh.Trimesh:
    """across, rise: mm, the dome's outside; its rim is at z = 0 and its axis is Z. holes: (x, y) mm round each opening
    as seen from the top; repeat: each is cut this many times, evenly round the axis."""
    if not ACROSS[0] <= across <= ACROSS[1]:
        raise ValueError(f'a dome {across:g} mm across: {ACROSS[0]:g} to {ACROSS[1]:g} mm are built')
    if not RISE_FROM <= rise <= RISE_PER_ACROSS * across:
        raise ValueError(f'a rise of {rise:g} mm: {RISE_FROM:g} to {RISE_PER_ACROSS * across:g} mm on this dome')
    if not THICKNESS[0] <= thickness <= THICKNESS[1]:
        raise ValueError(f'a thickness of {thickness:g} mm: {THICKNESS[0]:g} to {THICKNESS[1]:g} mm are built')
    up = rise - FOOT
    r = ((across / 2) ** 2 + up ** 2) / (2 * up)
    # each opening as seen from the sphere's middle, on the plane one unit above it: a straight cut there is a cone here
    flat = []
    for i, hole in enumerate(holes):
        p = np.asarray(hole, float)
        for k in range(repeat):
            a = 2 * np.pi * k / repeat
            q = p @ [[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]
            if np.hypot(*q.T).max() >= across / 2:
                raise ValueError(f'opening {i} runs off the dome')
            flat.append(Polygon(q / np.sqrt(r * r - (q ** 2).sum(1))[:, None]))
    _check(flat, r, float(np.arccos(1 - up / r)))
    shell = m3d.Manifold.sphere(r, SEGMENTS) - m3d.Manifold.sphere(r - thickness, SEGMENTS)
    shell = shell.translate((0, 0, rise - r))
    shell = shell ^ m3d.Manifold.cylinder(rise + 1, across / 2, across / 2, SEGMENTS)
    low = 0.5 * (r - thickness) * (1 - rise / r)                          # below the inside of the rim
    cuts = []
    for opening in flat:
        ring = np.asarray(opening.exterior.coords)[:-1]
        ring = ring if opening.exterior.is_ccw else ring[::-1]
        cone = m3d.CrossSection([(low * ring).tolist()]).extrude(r + 1 - low, scale_top=((r + 1) / low,) * 2)
        cuts.append(cone.translate((0, 0, low + rise - r)))
    return wires.one_body(repair.from_manifold(shell - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)))


def _check(flat: list, r: float, rim_angle: float) -> None:
    """Openings, webs and rim in true mm. One unit on the plane is at least r * cos² mm on the sphere."""
    def true_mm(length: float, at) -> float:
        return length * r / (1 + np.sum(np.square(at)))

    for i, a in enumerate(flat):
        if not a.is_valid:
            raise ValueError(f'the outline of opening {i} crosses itself')
        circle = shapely.maximum_inscribed_circle(a, 1e-5)
        if true_mm(2 * circle.length, circle.coords[0]) < pierced.HOLE_MIN:
            raise ValueError(f'an opening is under {pierced.HOLE_MIN} mm across: it closes in casting')
        far = max(np.linalg.norm(a.exterior.coords, axis=1))
        if (rim_angle - np.arctan(far)) * r < RIM:
            raise ValueError(f'an opening leaves under {RIM} mm of rim')
        for b in flat[:i]:
            here = shapely.shortest_line(a, b)
            if true_mm(here.length, here.coords[0]) < pierced.WEB_MIN:
                raise ValueError(f'the web between two openings is under {pierced.WEB_MIN} mm')
