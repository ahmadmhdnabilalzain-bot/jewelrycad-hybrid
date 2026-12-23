"""Run: uv run python engine/test_hold_places.py. A bead-set stone is held at three separate places or refused by
number; two will do only where a wall or a channel holds it."""
import manifold3d as m3d
import numpy as np

import export
import seats
from cad import quality as Q

D = 1.2
G = seats.girdle_level("round", D, kind="seat")


def lips(*sectors, setting="pave"):
    """A stone with metal reaching over its girdle only in the sectors (start, end) degrees."""
    ring = m3d.Manifold.cylinder(0.2, D / 2 + 0.2, D / 2 + 0.2, 180) - m3d.Manifold.cylinder(0.2, D / 2 - 0.09, D / 2 - 0.09, 180)
    ring = ring.translate([0, 0, G])
    kept = []
    for a, b in sectors:
        t = np.radians(np.linspace(a, b, 12))
        wedge = m3d.CrossSection([[(0.0, 0.0)] + [(2 * np.cos(x), 2 * np.sin(x)) for x in t]])
        kept.append(ring ^ m3d.Manifold.extrude(wedge, 1.0).translate([0, 0, G - 0.4]))
    metal = m3d.Manifold.batch_boolean(kept, m3d.OpType.Add)
    return Q.stone_checks(metal, [export.Stone("round", (D,), (0, 0, G), (0, 0, 1), setting)])["rows"][0]


two = lips((20, 90), (200, 270))
assert two["hold_gap_deg"] <= Q.STONE["hold_gap_deg"], two  # no open arc to see: the count is what refuses it
assert any(p.startswith("held at 2 places") for p in two["problems"]), two["problems"]
three = lips((0, 40), (120, 160), (240, 280))
assert not any("held at" in p or "not retained" in p for p in three["problems"]), three["problems"]
channel = lips((20, 90), (200, 270), setting="channel")
assert not any("held at" in p for p in channel["problems"]), channel["problems"]
print("test_hold_places: OK")
