"""The shared frame of the Met armlet (57.88a-c): what hoop.py and clasp.py must agree on. All lengths in mm.

Axes (the ring convention of bench.camera): the wrist runs along Y, the clasp faces +Z, +X is the wearer's picture right.
theta is measured in the XZ plane from +Z towards +X. The hoop's middle line is the ellipse (A sin t, 0, B cos t).
Sizes come from the museum's two figures (clasp 64 high, 105 across at most) and pixel ratios on its photographs.

Four castings, delivered closed: 'right', 'left' (one half each: hoop plus clasp half), 'pin_front', 'pin_rear'.
hoop.py owns theta in [CLASP_DEG, 360 - CLASP_DEG] and the rear hinge; clasp.py owns everything in front of that.
Each module has parts() -> dict[str, trimesh.Trimesh] with the keys above that it owns.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

import numpy as np

A, B = 58.0, 37.5               # semi-axes of the hoop's middle line, X and Z
TUBE_R = 7.6                    # hoop tube radius over the flutes
FACET = 0.096                   # widest facet across a bead or wire: over 0.1 a printer shows it and the detail check fails
WALL = 0.8                      # one wall everywhere, under granules too: the original is hollow sheet gold. A thinner
                                # one is a neck that freezes before the knobs and joints behind it are fed
LIGHT_WALL = 0.72               # the same in the lightweight version: hidden faces alone move. Thinner, the skin freezes before the thick
                                # joints at the collars are fed: the left half then wants 17 to 18 feeders (.64, .68), here 15 of 16
CLASP_DEG = 28.9                # the hoop ends and the clasp's beaded collar sits here, both sides
HINGE_DEG = 113.0               # rear hinge: on the back right, its axis parallel to the front pin's
CLASP_TILT_DEG = -22.76         # the clasp's face, and with it the front pin, leans back from the hoop's plane; fitted (build.py)
FRONT_HINGE_Z = 34.0            # front hinge: axis parallel to Y at x = 0, at this z
CLEAR = 0.3                     # gap between parts that move against each other: cast in place, a narrower one fuses
COLLAR_OVERLAP = 1.0            # the collar reaches this far along the hoop, so the union is one body
INTO_COLLAR = 1.6               # the hoop's plain end goes on this far under the collar. The collar tilts with the clasp: on its
                                # low side it stops just short of the hoop's end, and held nothing there


_skin: ContextVar[float] = ContextVar('skin', default=WALL)


def skin_wall() -> float:
    """The wall behind the outer skin of the hoop, the sleeves and their bosses, in the version that is being built. The hinges,
    the pins, the cups, every sheet that is seen from both sides, and what one looks into (the domes through their openings, the
    tube at the rear joint) keep WALL: the light version may not show that metal is gone (bench.shown_loss)."""
    return _skin.get()


@contextmanager
def weight(light: bool) -> Iterator[None]:
    was = _skin.set(LIGHT_WALL if light else WALL)
    try:
        yield
    finally:
        _skin.reset(was)


def ball_facets(radius: float) -> int:
    """Segments round a manifold3d sphere whose triangles are at most FACET across."""
    return 4 * int(np.ceil(radius / (0.52 * FACET)))


def wire_facets(radius: float) -> int:
    """Facets round a wire or a small ring of that radius."""
    return int(np.ceil(2 * np.pi * radius / FACET))


def hoop_point(theta_deg: float) -> np.ndarray:
    t = np.radians(theta_deg)
    return np.array([A * np.sin(t), 0.0, B * np.cos(t)])


def hoop_tangent(theta_deg: float) -> np.ndarray:
    """Unit tangent towards increasing theta."""
    t = np.radians(theta_deg)
    v = np.array([A * np.cos(t), 0.0, -B * np.sin(t)])
    return v / np.linalg.norm(v)


def pin_axis() -> np.ndarray:
    """The direction of both pins, upwards. They must be parallel: the front knuckles leave each other across their pin, and only a
    turn about a parallel axis moves them so. With the rear pin 19 degrees off they met after one degree."""
    t = np.radians(CLASP_TILT_DEG)
    return np.array([0.0, np.cos(t), np.sin(t)])
