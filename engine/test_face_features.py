"""Self-check for parts.face_features (#68 MULTIPART §5): pear eyes in closed bezels and a triangular nose cell
found on a synthetic sculpted head, the pavé keepout around them, one watertight body.

Run: uv run python engine/test_face_features.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifold3d as m3d
import parts as PT
import seats as S

# CB16's reading on a 20 × 20 mm head box: two 2.8 × 1.6 pear emeralds pointing to the nose, an onyx nose
FEATURES = [
    {"id": "eye L", "kind": "stone", "shape": "pear", "L": 2.8, "W": 1.6, "u": -0.45, "v": 0.3, "angle_deg": -20,
     "stone_type": "emerald"},
    {"id": "eye R", "kind": "stone", "shape": "pear", "L": 2.8, "W": 1.6, "u": 0.45, "v": 0.3, "angle_deg": 200,
     "stone_type": "emerald"},
    {"id": "nose", "kind": "inlay", "shape": "triangle", "L": 2.2, "W": 3.6, "u": 0.0, "v": 0.45,
     "angle_deg": -90, "material": "onyx"},
]


def head() -> m3d.Manifold:
    """A domed 20 × 20 × 12 mm head, front +Z, top at y = 0."""
    return m3d.Manifold.sphere(1.0, 128).scale([10, 10, 6]).translate([0, -10, 0])


def inside(man: m3d.Manifold, p) -> bool:
    tm = S.manifold_to_trimesh(man)
    return bool(tm.contains([p])[0])


def test_outlines():
    tri = PT.feature_outline("triangle", 2.2, 3.6)
    ext = np.ptp(tri, 0)
    assert abs(ext[0] - 2.2) < 0.05 and abs(ext[1] - 3.6) < 0.05, ext
    assert abs(tri[tri[:, 0].argmax(), 1]) < 0.3  # the point on the axis
    pear = PT.feature_outline("pear", 2.8, 1.6)
    assert abs(np.ptp(pear, 0)[0] - 2.8) < 0.02


def test_clear_of():
    p = np.array([[0, 0, 0], [1, 0, 0], [3, 0, 0.0]])
    ok = PT.clear_of(p, [((0, 0, 0), 2.0)])
    assert ok.tolist() == [False, False, True]
    assert PT.clear_of(p, None).all()


def test_face_features():
    man = head()
    face = PT.face_features(man, FEATURES, karat=18, pave_stone=1.0)
    rep = {r["id"]: r for r in face["report"]}
    assert all(r["placed"] for r in rep.values()), rep
    # the features sit where the photo puts them, on the front, mirrored eyes
    (lx, ly, lz), (rx, ry, rz) = rep["eye L"]["at"], rep["eye R"]["at"]
    assert lx < -3 and rx > 3 and abs(lx + rx) < 0.05 and abs(ly - ry) < 0.05 and min(lz, rz) > 3, (rep["eye L"], rep["eye R"])
    assert rep["nose"]["at"][1] < ly and abs(rep["nose"]["at"][0]) < 0.05
    assert rep["eye L"]["normal"][0] < 0 < rep["eye R"]["normal"][0]  # normals follow the dome
    # walls at the karat floors: bezel ≥ the 0.25 lip floor, the cell rim as bar_link's
    assert rep["eye L"]["wall"] >= 0.4 and rep["nose"]["wall"] >= 0.5
    out = PT.apply_face(man, face)
    bodies = out.decompose()
    assert len(bodies) == 1 and out.status() == m3d.Error.NoError, len(bodies)
    assert S.manifold_to_trimesh(out).is_watertight
    # each eye: the girdle centre is open (the seat is cut), the rim stands above the old surface beside it
    for st in face["stones"]:
        assert not inside(out, st.position), (st.shape, st.position)
    eyes = [s for s in face["stones"] if s.setting == "bezel"]
    nose = [s for s in face["stones"] if s.setting == "inlay"]
    assert len(eyes) == 2 and {s.material for s in eyes} == {"emerald"} and nose[0].material == "onyx"
    assert out.volume() != man.volume()
    for r in rep.values():  # a point just over the rim, beside the feature, is metal now
        n = np.array(r["normal"])
        a = np.array(r["at"])
        # ring of probes at the rim's mid-width: at least one is metal 0.1 above the old surface
        found = False
        for ang in np.linspace(0, 2 * np.pi, 24, endpoint=False):
            d = np.cos(ang) * np.array([1.0, 0, 0]) + np.sin(ang) * np.array([0, 1.0, 0])
            d = d - n * (d @ n)
            d /= np.linalg.norm(d)
            for rad in np.linspace(0.6, 2.0, 15):
                q = a + d * rad + n * 0.08
                if inside(out, q) and not inside(man, q):
                    found = True
                    break
            if found:
                break
        assert found, r["id"]
    # the pavé keepout covers each feature plus its rim and a melee
    for (c, r), f in zip(face["keepout"], FEATURES):
        assert r >= max(f["L"], f["W"]) / 2 + 0.4 + 0.3 + 0.5 - 1e-9


def test_miss():
    face = PT.face_features(head(), [dict(FEATURES[0], u=3.0)], karat=18)
    assert face["report"][0]["placed"] is False and not face["stones"]


def test_plain():
    """A polished area (the ears): a pavé keepout on the surface, no setting, the head unchanged."""
    man = head()
    face = PT.face_features(man, [{"id": "ear", "kind": "plain", "shape": "round", "L": 3.0, "W": 3.0,
                                   "u": 0.0, "v": 0.3}], karat=18, pave_stone=1.0)
    assert face["report"][0]["placed"] and face["report"][0]["kind"] == "plain"
    assert not face["bases"] and not face["cutters"] and not face["stones"]
    (c, r), = face["keepout"]
    assert abs(r - (1.5 + 0.3 + 0.5)) < 1e-9 and c[2] > 3  # on the front surface
    assert abs(PT.apply_face(man, face).volume() - man.volume()) < 1e-6


def main():
    test_outlines()
    test_clear_of()
    test_face_features()
    test_miss()
    test_plain()
    print("face_features OK: 2 bezel eyes + 1 inlay nose placed and cut, one watertight body, keepout discs, a plain keepout")


if __name__ == "__main__":
    main()
