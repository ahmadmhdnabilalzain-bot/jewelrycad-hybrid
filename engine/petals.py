"""Layered petals: parametric pavé blades stacked in rings with a castable gap (issue #73 item 4).

Tripo merges overlapping petals into one lump: on CB09 (a lotus of two stacked rings of eight pavé
petals, the back ring turned half a petal) the layers came back as flat plates and one leaf was lost
(judge PARTIAL). A petal is a small, regular part, so it is built, not repaired:

1. petal_blade: a pointed lens outline (half-width W/2 · sin(πx/L)^p, base and tip both pointed), a
   pavé field as a thin skin (SURFACE_RULES skin 0.6–0.9; the skin alone is what keeps the underside
   open, light and lit from below) and a polished rim standing proud of the field (0.5 wide). The blade is
   cupped across its width and curls up toward its tip.
2. flower: rings of blades around a hub, each ring with its own count, size, tilt (rise from the
   flower's plane), phase and height. stack_layers raises each upper ring until the clear gap to the
   ring under it is ≥ GAP_MIN (0.3: CONVENTIONS' minimum clearance that still casts open; closer
   petals fuse in the investment), measured outside the hub, where the rings must stay apart.
3. The pavé itself is surface_pave's job on each blade's field (a SurfaceRegion of the skin's top
   inside the rim); nothing here re-implements a seat.

Local frame: the flower's axis is +z, its plane z = 0, the hub at the origin; a blade lies along +x
with its field facing +z. mm throughout.

    rings = [Ring(8, 9.0, 4.2, tilt_deg=12), Ring(8, 7.5, 3.8, tilt_deg=28, phase_deg=22.5)]
    man, rep = flower(rings, hub_r=2.2)
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import manifold3d as m3d
import numpy as np

import surface_pave as sp

GAP_MIN = 0.3  # clear gap between stacked petal rings (CONVENTIONS: under 0.3 the investment bridges)
RIM = {"width": 0.5, "proud": 0.35}  # polished rim around a pavé field: 0.5 wide, standing above the skin
SKIN = sp.SURFACE_RULES["skin_range"][0]  # 0.6: the thinnest pavé skin the designers ship
TIP_P = 0.75  # outline exponent: < 1 fuller shoulders and a sharper tip (lotus); 1 a plain vesica


@dataclass
class Ring:
    """One ring of petals: count, blade length and width, rise of the blade from the flower's plane,
    angular phase, and the blade's cup (edge rise across the width) and curl (tip rise)."""
    count: int
    length: float
    width: float
    tilt_deg: float = 15.0
    phase_deg: float = 0.0
    z: float = 0.0
    r0: float = 0.0  # radius of the blade's base (default: inside the hub, so every blade is held)
    cup: float = 0.5
    curl: float = 0.6
    skin: float = SKIN
    meta: dict = field(default_factory=dict)

    def to_json(self):
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in asdict(self).items() if k != "meta"}


def outline(length: float, width: float, p: float = TIP_P, n: int = 64) -> np.ndarray:
    """The blade's lens outline in its local plane (x along the blade, 0 → length), counter-clockwise."""
    x = length * (1 - np.cos(np.linspace(0, math.pi, n))) / 2  # denser at the points
    y = width / 2 * np.sin(math.pi * x / length) ** p
    lower = np.stack([x, -y], 1)  # base → tip along y < 0, then back along y > 0: counter-clockwise
    upper = np.stack([x[::-1], y[::-1]], 1)
    return np.vstack([lower[:-1], upper[:-1]])


def petal_blade(length: float, width: float, cup: float = 0.5, curl: float = 0.6, skin: float = SKIN,
                rim_w: float = RIM["width"], rim_proud: float = RIM["proud"], step: float = 0.25) -> m3d.Manifold:
    """One blade: the skin (pavé field) and a proud rim, cupped and curled. Base at the origin, along +x."""
    if width < 2 * rim_w + 0.6:
        raise ValueError(f"blade {width} mm wide leaves no field inside a {rim_w} rim")
    cs = m3d.CrossSection([outline(length, width)])
    blade = cs.extrude(skin) + (cs - cs.offset(-rim_w, m3d.JoinType.Round)).extrude(skin + rim_proud)
    blade = blade.refine_to_length(step)
    hw = width / 2

    def bend(v):
        v = np.array(v, float)
        v[:, 2] += cup * (v[:, 1] / hw) ** 2 + curl * (v[:, 0] / length) ** 2
        return v

    return blade.warp_batch(bend)


def place(blade: m3d.Manifold, ring: Ring, k: int) -> m3d.Manifold:
    """Blade k of the ring: base at r0, raised by the ring's tilt, turned to its angle, at the ring's z."""
    return (blade.rotate([0, -ring.tilt_deg, 0]).translate([ring.r0, 0, ring.z])
            .rotate([0, 0, ring.phase_deg + 360.0 * k / ring.count]))


def ring_solid(ring: Ring) -> m3d.Manifold:
    blade = petal_blade(ring.length, ring.width, ring.cup, ring.curl, ring.skin)
    return m3d.Manifold.batch_boolean([place(blade, ring, k) for k in range(ring.count)], m3d.OpType.Add)


def _outside(man: m3d.Manifold, r: float) -> m3d.Manifold:
    return man - m3d.Manifold.cylinder(200, r, r, 96).translate([0, 0, -100])


def ring_gap(lower: m3d.Manifold, upper: m3d.Manifold, hub_r: float, reach: float = 1.0) -> float:
    """Clear gap between two rings outside the hub (+ 0.3, where the rings run into the hub and join), up to
    `reach` (farther reads as reach). Overlapping rings read 0 from a quick intersection: min_gap is slow
    while two meshes interpenetrate (every close pair is within reach)."""
    lo, up = _outside(lower, hub_r + 0.3), _outside(upper, hub_r + 0.3)
    if not (lo ^ up).is_empty():
        return 0.0
    return float(lo.min_gap(up, reach))


def stack_layers(rings: list[Ring], hub_r: float, gap: float = GAP_MIN, step: float = 0.05,
                 max_lift: float = 4.0) -> tuple[list[m3d.Manifold], list[dict]]:
    """Build the rings bottom (first) to top, raising each upper ring until it clears every ring below it
    by `gap`. Returns the ring solids and per-ring {z, lift, gap}."""
    solids, rows = [], []
    for ring in rings:
        lift = 0.0
        while True:
            s = ring_solid(ring)
            g = min([ring_gap(b, s, hub_r) for b in solids], default=math.inf)
            if g >= gap - 1e-6 or lift >= max_lift:
                break
            d = max(step, gap - g) if g > 0 else 2 * step  # overlapping: climb until apart, then close in
            ring.z += d
            lift += d
        solids.append(s)
        rows.append({"z": round(ring.z, 3), "lift": round(lift, 3), "gap": None if math.isinf(g) else round(g, 3)})
    return solids, rows


def flower(rings: list[Ring], hub_r: float = 2.0, hub_h: float | None = None,
           gap: float = GAP_MIN) -> tuple[m3d.Manifold, dict]:
    """Rings of petals stacked on a hub (the centre stone's head sits on it). Every blade's base runs into
    the hub, so the flower is one body; the rings stay ≥ gap apart outside it."""
    for ring in rings:
        if ring.r0 == 0.0:
            ring.r0 = hub_r * 0.6
    solids, rows = stack_layers(rings, hub_r, gap)
    top = max(r.z for r in rings) + max(r.skin + RIM["proud"] for r in rings) + 0.4
    hub_h = hub_h if hub_h is not None else top + 0.6
    hub = m3d.Manifold.cylinder(hub_h, hub_r, hub_r * 0.85, 64).translate([0, 0, -0.6])
    man = m3d.Manifold.batch_boolean(solids + [hub], m3d.OpType.Add)
    rep = {"rings": [dict(r.to_json(), **row) for r, row in zip(rings, rows)], "hub_r": hub_r,
           "hub_h": round(hub_h, 3), "bodies": len(man.decompose()), "genus": int(man.genus()),
           "volume_mm3": round(man.volume(), 2), "gap_min": gap}
    return man, rep
