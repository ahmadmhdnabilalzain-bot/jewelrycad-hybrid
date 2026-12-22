"""Self-check for engine/earring.py (offline): drops get a cast eye and a bought hook or lever-back, studs a cast
post seat and a bought post + back, and pairs are mirrored (asymmetric design) or copied (symmetric), laid flat
3 mm apart."""

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import earring as E


def main():
    sym = m3d.Manifold.cylinder(1.2, 5.0, 5.0, 128).translate([0, 0, -0.6])
    asym = sym + m3d.Manifold.cube([4, 3, 1.2]).translate([4, -2, -0.6])
    assert E.mirror_score(sym) < 0.01 and E.mirror_score(asym) > 0.02
    for finding, bought in (("french_hook", ["French ear wire"]), ("lever_back", ["lever-back ear wire"]),
                            ("drop_eye", []), ("post", ["ear post (friction, notched)", "friction ear back"])):
        for piece, pair in ((sym, "copy"), (asym, "mirror")):
            e = E.make_earring(piece, finding=finding)
            assert e.dims["pair"] == pair, (finding, e.dims["pair"])
            assert [b["item"] for b in e.bought] == bought and all(b["qty"] == 2 for b in e.bought)
            assert len(e.left.decompose()) == 1 and E.P.to_trimesh(e.left).is_watertight
            assert abs(e.dims["pair_gap"] - 3.0) < 0.05, e.dims["pair_gap"]
            assert abs(e.left.volume() - e.right.volume()) < 1e-3
            if pair == "mirror":  # the second earring is the mirror image, not a copy
                a = np.asarray(e.left.to_mesh().vert_properties)[:, 0]
                b = np.asarray(e.right.to_mesh().vert_properties)[:, 0]
                la, lb = a.max() - np.median(a), np.median(b) - b.min()
                assert abs(la - lb) < 0.5, (la, lb)
            both = e.paired(piece)  # the form as it was before its finding: on both earrings, inside their metal
            assert len(both.decompose()) == 2 and abs(both.volume() - 2 * piece.volume()) < 1e-3
            assert (both - (e.left + e.right)).volume() < 0.05 * piece.volume(), (finding, pair)
            if finding in ("french_hook", "lever_back"):
                assert len(e.findings) == 2  # one wire per earring, for the 3DM only
    e = E.make_earring(sym, finding="post", karat=22)
    assert e.dims["ear_post"]["d"] == 1.0
    print("earring OK: hook / lever-back / eye / post attached; pairs mirrored or copied")


if __name__ == "__main__":
    main()
