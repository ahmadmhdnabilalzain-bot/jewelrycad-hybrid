"""Self-check for engine/pendant.py (offline): each bail type is attached to a synthetic pendant as ONE watertight
cast body, sits at the top of the piece, and the chain (bought) only appears in the spec-sheet list."""

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pendant as P


def main():
    disc = m3d.Manifold.cylinder(1.5, 6.0, 6.0, 128).translate([0, 0, -0.75])  # Ø12 face in XY, front +Z
    v0 = disc.volume()
    ap = P.attachment_point(disc)
    assert abs(ap["height"] - 6.0) < 0.01 and abs(ap["x_mid"]) < 0.05
    for bail in ("rabbit_ear", "hidden", "flat_ring", "drop_eye", "none"):
        p = P.make_pendant(disc, bail=bail, chain_width=1.5, karat=18)
        assert p.metal.status() == m3d.Error.NoError
        assert len(p.metal.decompose()) == 1, (bail, len(p.metal.decompose()))
        assert P.to_trimesh(p.metal).is_watertight
        items = [b["item"] for b in p.bought]
        assert items[-1].startswith("chain"), items
        bb = p.metal.bounding_box()
        if bail == "none":
            assert abs(p.metal.volume() - v0) < 1e-6
            continue
        assert p.metal.volume() > v0 + 1.0, bail
        if bail in ("flat_ring", "drop_eye", "rabbit_ear"):
            assert bb[4] > 6.0 + 1.5, (bail, bb[4])  # the bail rises above the piece
        if bail == "hidden":
            assert bb[4] <= 6.0 + 1e-6 and bb[2] < -0.75 - 1.0  # hidden behind the head, not above it
        if bail in ("flat_ring", "drop_eye"):
            assert "jump ring" in items  # the chain ring is bought
    # the rabbit-ear void opens for a 2.8 mm chain; 22k thickens the wire
    p = P.make_pendant(disc, bail="rabbit_ear", chain_width=2.8, karat=22)
    assert p.dims["rabbit_ear_bail"]["void_front_back"] >= 3.3 and p.dims["rabbit_ear_bail"]["wire_eq_d"] > 1.07
    # extra eyes for connectors (Y-necklace centres, station ends)
    m, f = P.add_eye(disc, (6.0, 0.0, 0.0), (1, 0, 0))
    assert len(m.decompose()) == 1 and m.bounding_box()[3] > 6.0 + 2.0
    meta = P.spec_meta("test", 21, p.bought, {"volume_mm3": 100.0})
    assert meta["metal"] == "gold_21k_yellow" and "chain" in meta["notes"]
    import export as X
    assert meta["metal"] in X.METALS
    print("pendant OK: 4 bail types attached as one watertight body; chain listed, not modelled")


if __name__ == "__main__":
    main()
