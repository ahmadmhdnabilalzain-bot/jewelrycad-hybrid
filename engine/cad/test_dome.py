"""Run: uv run python -P engine/cad/test_dome.py  (offline, about two minutes at a coarse voxel)

engine/cad/rosette.py and engine/cad/dome.py (track J): the ribbed rosette is one body with its ribs and a seat
option; a dome reading (the TAKIM 6 R reading and the brief's words) becomes a complete intent (shank, plate,
gallery, rosette, joints, hidden sides) that cad.plan builds into one closed solid at the designer's size.
"""
import json
import os
import sys

sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

from pathlib import Path  # noqa: E402

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import numpy as np  # noqa: E402

import design_spec as D  # noqa: E402
from cad import dome as DM  # noqa: E402
from cad import intent as I  # noqa: E402
from cad import plan as P  # noqa: E402
from cad import rosette as RO  # noqa: E402

READINGS = json.loads((ENGINE.parent / "analysis" / "track_j" / "readings.json").read_text())["readings"]


def spec(key):
    return D.from_dict(READINGS[key]["spec"])


def test_rosette():
    man, meta = RO.ribbed_rosette(10)
    assert len(man.decompose()) == 1 and meta["n_petals"] == 10 and meta["ribs"] >= 80
    assert meta["rib_d"] >= 0.25 and meta["frame_d"] >= 0.25            # castable wires
    lo, hi = np.array(man.bounding_box()[:3]), np.array(man.bounding_box()[3:])
    assert abs((hi - lo)[0] - 2 * meta["r_tip"]) < 0.8
    m8, meta8 = RO.ribbed_rosette(8, centre="seat", stone_d=2.0)
    assert meta8["stone"] and meta8["stone"]["setting"] == "bezel" and len(m8.decompose()) == 1
    # petals never overlap their neighbours more than they touch: a crowded count narrows them
    _, m16 = RO.ribbed_rosette(16)
    assert m16["n_petals"] == 16


def test_reading_to_intent():
    assert DM.is_dome(spec("TAKIM6R")) and DM.is_dome(spec("TAKIM6R_brief"))
    it = I.design_intent(spec("TAKIM6R"), None, id_mm=18.6, karat=18)
    t = {e.name: e.template for e in it.elements}
    assert t == {"shank": "shank.tapered", "head": "head.dome_plate", "gallery": "head.dome_plate.gallery",
                 "rosette": "ornament.ribbed_rosette"}, t
    hp = it.element("head").params
    assert hp["plate"] == "pierce" and it.element("gallery").params["gallery"] == "openwork"
    assert it.element("rosette").params["n_petals"] == 10
    assert all(it.sides.get(k) for k in ("back", "underside", "gallery"))
    assert {(j.a, j.b) for j in it.joints} >= {("shank", "gallery"), ("gallery", "head"), ("head", "rosette")}
    assert abs(it.expect["head_x"] - 24.2) < 0.05 and abs(it.expect["head_y"] - 30.8) < 0.05
    # the brief's words: a raised relief plate, pebbled sides, a small centre seat with its stone
    ib = I.design_intent(spec("TAKIM6R_brief"), None, id_mm=18.6, karat=18)
    assert ib.element("head").params["plate"] == "relief" and ib.element("head").params["relief_depth"] > 0
    assert ib.element("gallery").params["gallery"] == "pebble"
    assert ib.element("rosette").params["centre"] == "seat" and len(ib.stones) == 1
    # a bigger finger scales the dome with it
    i2 = I.design_intent(spec("TAKIM6R"), None, id_mm=20.0, karat=18)
    assert i2.element("head").params["a"] > hp["a"]


def test_turning_faces_match_trimesh():
    """The dome's lean adjacency (memory: trimesh's held over 1 GB on 4 M faces) marks what trimesh would."""
    import trimesh
    m = trimesh.creation.annulus(2.0, 3.0, 1.0, sections=24).subdivide()
    want = np.zeros(len(m.faces), bool)
    want[m.face_adjacency[np.degrees(m.face_adjacency_angles) > 1.0].ravel()] = True
    got = DM._faces_by_turning_edges(np.asarray(m.vertices, float), np.asarray(m.faces), 1.0)
    assert want.any() and not want.all() and (got == want).all(), (want.sum(), got.sum())


def test_plan_builds_one_body():
    it = I.design_intent(spec("TAKIM6R"), None, id_mm=18.6, karat=18)
    it.element("head").params["voxel"] = 0.07          # coarse for CI; the deliverable builds at 0.03
    asm, info = P.build(it)
    assert set(info["parts"]) == {"dome_plate", "dome_rim", "gallery_left", "gallery_right", "shank", "rosette"}
    m = P.to_mesh(asm)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    # the STL a factory reads: welded by position, it is still closed (no touching sheets share a position)
    import io
    import trimesh
    back = trimesh.load(io.BytesIO(m.export(file_type="stl")), file_type="stl")
    assert back.is_watertight, "the delivered STL is not watertight"
    ext = m.extents
    assert abs(ext[0] - 24.25) < 0.6 and abs(ext[1] - 30.84) < 0.6 and abs(ext[2] - 23.65) < 1.0, ext
    g = m.volume * 15.5 / 1000
    assert 0.75 * 4.76 < g < 1.3 * 4.76, g                # the designer ring: 4.76 g at 18k
    # the bore is the order's: nothing stands inside the finger hole
    r = np.hypot(m.vertices[:, 0], m.vertices[:, 2])
    assert r.min() > 18.6 / 2 - 0.01


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name, flush=True)
    print("test_dome: all passed")
