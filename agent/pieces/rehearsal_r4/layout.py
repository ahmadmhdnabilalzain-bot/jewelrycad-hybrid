"""Where everything sits on the bangle: one place for the sizes (mm), shared by every module of this piece.

Frame: the bangle lies in the XY plane, its axis is +Z (up in the photo). The camera looks from -Y and above.
phi: angle round the ring, 0 = the ball at the front, positive towards +X (photo right), 180 = the hinge at the back.
psi: angle round the tube's section, 0 = outwards, 90 = top, 180 = inwards, 270 = bottom.
Order: 80 x 78 x 22 mm over all (museum's size).
"""
from __future__ import annotations

import numpy as np

AX, AY = 31.7, 30.2          # semi axes of the tube's middle line (X, Y)
BALL_HALF = (9.6, 8.4, 10.1)  # ball half sizes: along the ring, outwards, up (height 22)
BALL_END_DEG = 14.0          # the ball takes |phi| below this; the beak tips touch it here
CLASP_PHI = 16.0             # front closure: between ball and right head (+phi)
HINGE_PHI = 180.0
# tube half sizes against |phi| (deg): radial a, vertical b. The heads swell, the back is slim.
_PHI = (0, 14, 22, 32, 45, 55, 75, 120, 165, 180)
_A = (5.6, 5.6, 6.8, 7.6, 7.0, 6.2, 5.8, 5.4, 5.0, 5.0)
_B = (6.8, 6.8, 8.0, 8.8, 8.3, 7.4, 6.9, 6.5, 6.2, 6.2)
SECTION_POWER = 2.3          # superellipse of the section: 2 = ellipse
WALL = {'standard': 1.6, 'light': 1.45}      # thinner walls fail the casting-flow check: too many hot spots


def wrap(phi_deg):
    """phi folded into (-180, 180]."""
    return -((-np.asarray(phi_deg, float) + 180.0) % 360.0 - 180.0)


def radii(phi_deg):
    p = np.abs(wrap(phi_deg))
    return np.interp(p, _PHI, _A), np.interp(p, _PHI, _B)


def centre(phi_deg):
    t = np.radians(np.asarray(phi_deg, float))
    return np.stack([AX * np.sin(t), -AY * np.cos(t), np.zeros_like(t)], -1)


def frame(phi_deg):
    """(tangent towards +phi, outward normal in the plane, up) as unit vectors."""
    t = np.radians(np.asarray(phi_deg, float))
    tan = np.stack([AX * np.cos(t), AY * np.sin(t), np.zeros_like(t)], -1)
    tan /= np.linalg.norm(tan, axis=-1, keepdims=True)
    out = np.stack([tan[..., 1], -tan[..., 0], np.zeros_like(t)], -1)
    up = np.zeros_like(tan)
    up[..., 2] = 1.0
    return tan, out, up


def section(psi_deg, a, b):
    """(outward, up) offsets of the section's skin from the middle line."""
    t = np.radians(np.asarray(psi_deg, float))
    c, s = np.cos(t), np.sin(t)
    k = 2.0 / SECTION_POWER
    return a * np.sign(c) * np.abs(c) ** k, b * np.sign(s) * np.abs(s) ** k


def surface(phi_deg, psi_deg, lift=0.0):
    """Point(s) on the plain tube, raised by `lift` mm along the section's normal; also the normal."""
    phi, psi = np.broadcast_arrays(np.asarray(phi_deg, float), np.asarray(psi_deg, float))
    a, b = radii(phi)
    u, v = section(psi, a, b)
    nu = np.sign(u) * np.abs(u / a) ** (SECTION_POWER - 1) / a
    nv = np.sign(v) * np.abs(v / b) ** (SECTION_POWER - 1) / b
    size = np.hypot(nu, nv)
    nu, nv = nu / size, nv / size
    _, out, up = frame(phi)
    normal = out * nu[..., None] + up * nv[..., None]
    point = centre(phi) + out * u[..., None] + up * v[..., None] + normal * np.asarray(lift, float)[..., None]
    return point, normal
