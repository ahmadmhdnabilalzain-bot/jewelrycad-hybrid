"""The band of a bangle, cuff or strip: its cross-section, and the braid and twisted-wire surfaces (track K, measured
on EE1/EE2). Each surface is part of ONE swept section, so a band is one closed body by construction. Units mm."""
from __future__ import annotations

import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

from .bangle_curves import Curve, stations, sweep

WRIST_CHAMFER = 0.35  # the wrist-side edges are broken
MIN_GROOVE = 0.8  # a hollow back shallower than this is not worth cutting
# The plait of EE1/EE2: two families of strand bundles at 37 deg, over and under in a checkerboard, each bundle a
# rounded lobe between creases. The strands are 0.5 apart (EE: 0.25): a solid ridge the printer and the polish keep.
BRAID_DEG = 37.0
STRAND_PITCH, STRAND_RISE = 0.5, 0.13
BUNDLE_STRANDS = 7
PILLOW = 0.75  # a bundle's rise over its creases
FOOT_RAMP = 2.0  # the lobes die out over this much of the arch at each edge
# A twisted bangle: three round wires laid round a common axis, fused where they touch.
WIRES = 3
WIRE_OFFSET = 1.05  # wire axis to bar axis, in wire radii (2 / sqrt 3 = 1.155 would only touch)
TWIST_DEG = 42.0  # angle of the wires to the bar at its surface
FACET_MM = 0.09  # widest facet across a curve: under detail_metrics.PRINTER["detail_edge_mm"] (0.1)
TURN_DEG = 3.5  # most one facet turns from the next over a crown: under the detail check's 5 deg
STEP = {"plain": 0.4, "pave": 0.4, "braid": 0.06, "rope": 0.16}


@dataclass(frozen=True)
class Band:
    """The section of a band. depth: inner face to the highest point. wall: metal left over the hollow back
    (None: a solid band)."""
    surface: str  # model.SURFACES
    width: float
    depth: float
    power: float = 2.6  # superellipse of the crown: 2 round, 5 a flat top with soft shoulders
    wall: float | None = None

    @property
    def rise(self) -> float:
        """How far the surface relief stands over the arch."""
        return PILLOW + STRAND_RISE if self.surface == "braid" else 0.0

    def arch(self) -> Arch:
        return Arch(self.width - 2 * STRAND_RISE * (self.surface == "braid"), 0.45 * (self.depth - self.rise),
                    self.depth - self.rise, self.power)


class Arch:
    """The crown line from the foot at y = -w/2 over the top to +w/2, by arc length."""

    def __init__(self, width: float, z_foot: float, z_top: float, power: float, n: int = 721):
        t = np.linspace(-np.pi / 2, np.pi / 2, n)
        e = 2.0 / power
        P = np.c_[width / 2 * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** e,
                  z_foot + (z_top - z_foot) * np.abs(np.cos(t)) ** e]
        self.P, self.width = P, width
        self.s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        self.length = float(self.s[-1])
        T = np.gradient(P, self.s, axis=0)
        self.N = np.c_[-T[:, 1], T[:, 0]] / np.linalg.norm(T, axis=1)[:, None]

    def at(self, s) -> tuple[np.ndarray, np.ndarray]:
        """(point, outward normal) in (y, z) at arc length s."""
        P, N = (np.stack([np.interp(s, self.s, A[:, k]) for k in range(2)], -1) for A in (self.P, self.N))
        return P, N / np.linalg.norm(N, axis=-1, keepdims=True)


def arc_samples(arch: Arch) -> np.ndarray:
    """Arc lengths over a crown line, a facet no wider than the print's detail edge and turning no more than
    TURN_DEG (cad.quality's detail check): a flat top's shoulders are tighter than their length asks for."""
    turn = np.abs(np.diff(np.unwrap(np.arctan2(arch.N[:, 1], arch.N[:, 0]))))
    need = np.r_[0.0, np.cumsum(np.maximum(np.diff(arch.s) / FACET_MM, turn / math.radians(TURN_DEG)))]
    return np.interp(np.linspace(0, need[-1], max(72, int(np.ceil(need[-1])) + 1)), need, arch.s)


def _closed_section(crown: np.ndarray) -> np.ndarray:
    """Crown lines (n, m, 2) from -y to +y closed by the wrist face, counter-clockwise. The broken wrist-side edges
    are cut in facets as fine as the crown's: one wide facet there reads as a coarse curve to the detail check."""
    half = np.abs(crown[:, 0, 0]) - WRIST_CHAMFER
    feet = np.zeros((len(crown), 2, 2))
    feet[:, 0, 0], feet[:, 1, 0] = half, -half
    ends = (crown[:, -1], feet[:, 0]), (feet[:, 1], crown[:, 0])
    widest = max(np.linalg.norm(b - a, axis=1).max() for a, b in ends)
    t = np.linspace(0, 1, max(2, int(np.ceil(widest / FACET_MM)) + 1))[None, :, None]
    down, up = (a[:, None] + (b - a)[:, None] * t for a, b in ends)
    return np.concatenate([crown, down[:, 1:], up[:, :-1]], axis=1)[:, ::-1]


def plain_sections(band: Band, us) -> np.ndarray:
    arch = band.arch()
    P, _ = arch.at(arc_samples(arch))
    sec = _closed_section(P[None])
    return np.broadcast_to(sec, (len(us), *sec.shape[1:])).copy()


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def braid_height(u, s) -> np.ndarray:
    """The plait's height over the arch at (u along, s across from the centre)."""
    bundle, th = BUNDLE_STRANDS * STRAND_PITCH, math.radians(BRAID_DEG)
    qa, qb = -u * math.sin(th) + s * math.cos(th), u * math.sin(th) + s * math.cos(th)
    ia, ib = np.floor(qa / bundle), np.floor(qb / bundle)
    fa, fb = qa / bundle - ia - 0.5, qb / bundle - ib - 0.5
    over = np.where(np.mod(ia + ib, 2) == 0, qa, qb)  # the family on top here
    strand = np.cos(np.pi * over / STRAND_PITCH) ** 2
    lobe = np.cos(np.pi * fa) * np.cos(np.pi * fb)
    e = 0.05  # a crease with a finite slope
    lobe = ((lobe + e) ** 0.6 - e ** 0.6) / ((1 + e) ** 0.6 - e ** 0.6)
    return PILLOW * lobe + STRAND_RISE * strand * _smooth(lobe / 0.35)


def braid_repeat() -> float:
    """Length after which the plait repeats along the band."""
    return BUNDLE_STRANDS * STRAND_PITCH / math.sin(math.radians(BRAID_DEG))


def _whole_repeats(us, length: float, repeat: float, closed: bool) -> np.ndarray:
    """us stretched so that a closed loop holds a whole number of repeats."""
    return us * (max(1, round(length / repeat)) * repeat / length) if closed else us


def braid_sections(band: Band, us, length: float, closed: bool) -> np.ndarray:
    arch = band.arch()
    ss = np.linspace(0, arch.length, int(np.ceil(arch.length / STEP["braid"])) + 1)
    P, N = arch.at(ss)
    U, S = np.meshgrid(_whole_repeats(us, length, braid_repeat(), closed), ss, indexing="ij")
    foot = _smooth(np.minimum(S, arch.length - S) / FOOT_RAMP)
    h = braid_height(U, S - arch.length / 2) * foot
    return _closed_section(P[None] + h[..., None] * N[None])


def rope_sections(band: Band, us, length: float, closed: bool, n: int = 144) -> tuple[np.ndarray, int]:
    """The outline of the wires (their union seen from the bar's axis) turning along the bar, and the seam: how many
    points the outline has turned by the end of a closed loop. The points turn with the wires, so every crease is a
    mesh line."""
    R = band.depth / 2
    wire = R / (1 + WIRE_OFFSET)
    offset = WIRE_OFFSET * wire
    repeat = 2 * math.pi * R / math.tan(math.radians(TWIST_DEG)) / WIRES  # the next wire comes round
    turns = _whole_repeats(us, length, repeat, closed) / repeat
    local = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rel = np.abs((local + np.pi / WIRES) % (2 * np.pi / WIRES) - np.pi / WIRES)  # from the nearest wire's centre
    r = offset * np.cos(rel) + np.sqrt(np.maximum(wire ** 2 - (offset * np.sin(rel)) ** 2, 0.0))
    ang = local[None] + 2 * math.pi / WIRES * turns[:, None]
    return (np.stack([r * np.cos(ang), R + r * np.sin(ang)], -1),
            max(1, round(length / repeat)) * (n // WIRES) % n)


def _round_ends(band: Band, us, secs, u0: float, u1: float) -> np.ndarray:
    """The section drawn in towards both ends: half round in plan, softened in height."""
    d = np.minimum(us - u0, u1 - us)

    def shrink(radius: float) -> np.ndarray:
        return np.sqrt(np.clip(1 - (1 - np.clip(d / radius, 0, 1)) ** 2, 1e-4, 1))

    out, mid = secs.copy(), band.depth / 2
    out[..., 0] *= shrink(band.width / 2)[:, None]
    out[..., 1] = mid + (out[..., 1] - mid) * shrink(band.depth / 2)[:, None]
    return out


def solid_band(curve: Curve, band: Band, u0: float, u1: float, rounded: bool = False) -> m3d.Manifold:
    """The band from u0 to u1 (the whole loop when that is the curve's length), without its hollow back."""
    closed = curve.closed and u1 - u0 >= curve.length - 1e-9
    us, seam = stations(u0, u1, STEP[band.surface], closed, band.width / 2 if rounded else 0.0, FACET_MM), 0
    if band.surface == "braid":
        secs = braid_sections(band, us, curve.length, closed)
    elif band.surface == "rope":
        secs, seam = rope_sections(band, us, curve.length, closed)
    else:
        secs = plain_sections(band, us)
    if rounded:
        secs = _round_ends(band, us, secs, u0, u1)
    return sweep(curve, us, secs, closed, seam)


def groove(curve: Curve, band: Band, u0: float, u1: float) -> m3d.Manifold | None:
    """The cutter of the hollow, open back between u0 and u1 (EE1/EE2 are open U-channels); None for a solid band."""
    if band.wall is None or band.depth - band.rise - band.wall < MIN_GROOVE:
        return None
    closed = curve.closed and u1 - u0 >= curve.length - 1e-9
    top = band.depth - band.rise - band.wall
    arch = Arch(band.width - 2 * band.wall, 0.4 * top, top, band.power)
    P, _ = arch.at(arc_samples(arch))
    sec = np.r_[P, [[P[-1, 0], -1.0], [P[0, 0], -1.0]]][::-1]
    us = stations(u0, u1, 0.5, closed)
    return sweep(curve, us, np.broadcast_to(sec, (len(us), *sec.shape)), closed)


__all__ = ["Arch", "Band", "groove", "solid_band"]
