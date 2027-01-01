"""The one coordinate frame of rehearsal_r2 and what every part module hands back.

Pixels (u, v) are read on the photo scaled to 1568 x 2335 (original 2686 x 4000, x 1.713).
mm: +X right, +Y up, +Z towards the viewer; the origin is the photo pixel under the lens's middle ray,
z = 0 the bird's middle plane (the chains hang in it). Scale: 73.0 mm (ordered, over all) from the top
of the top loop (v 180) to the bottom of the lower pearl (v 2103). Camera taken square on (studio shot).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

PHOTO_SIZE = (2686, 4000)
SHOWN = 1568 / 2686                     # shown px per photo px
TOP_V, BOTTOM_V, HEIGHT_MM = 180.0, 2103.0, 73.0
GOLD_LOW_V = 1864.0         # the lowest gold is the eye the lower pearl hangs in; below it only the bought pin and pearl
PX_PER_MM = (BOTTOM_V - TOP_V) / HEIGHT_MM          # shown px
CENTRE = (1568 / 2, 2335 / 2)
RING_Z = -1.6               # mm the bird's two chain rings stand behind the middle: the right chain then passes clear of the head pearl


def mm(u: float, v: float, z: float = 0.0) -> np.ndarray:
    """A shown pixel as (x, y, z) in mm."""
    return np.array([(u - CENTRE[0]) / PX_PER_MM, (CENTRE[1] - v) / PX_PER_MM, z])


def length(px: float) -> float:
    """A length in shown px as mm."""
    return px / PX_PER_MM


@dataclass
class Parts:
    """What one module adds to the piece. Meshes are closed trimesh.Trimesh in the frame above."""

    metal: list = field(default_factory=list)       # cast gold, each a closed solid (overlap what must fuse)
    cuts: list = field(default_factory=list)        # taken out of the metal (enamel cells, pearl seats)
    fills: list = field(default_factory=list)       # (material, mesh): enamel_<colour> in a cell, or pearl
    findings: list = field(default_factory=list)    # (name, mesh): bought parts, never cast


def camera(size_px: tuple[int, int] = PHOTO_SIZE):
    """The square-on camera in the photo's own pixels: its centre is shown pixel CENTRE, the frame's origin."""
    from bench import flat_camera

    ends = [(CENTRE[0] / SHOWN, TOP_V / SHOWN), (CENTRE[0] / SHOWN, BOTTOM_V / SHOWN)]
    return flat_camera.camera_from_length(size_px, ends, HEIGHT_MM)
