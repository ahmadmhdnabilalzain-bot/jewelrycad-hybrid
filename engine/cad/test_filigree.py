"""Track M: cad/filigree.py, sculptural filigree (lattice petal sheets, granulated domes, rope wire, loop galleries,
caged shanks) and its routing from a reading through cad.intent and cad.plan. Plain asserts; run from engine/cad
with `python -P` (cad/types.py shadows the stdlib module otherwise).

    cd engine/cad && uv run python -P test_filigree.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import manifold3d as m3d  # noqa: E402

import design_spec as D  # noqa: E402
from cad import filigree as FG  # noqa: E402


def _reading(key):
    for f in (ROOT / "analysis" / "track_m" / "readings.json", ROOT / "analysis" / "understanding" / "readings.json"):
        r = json.loads(f.read_text())["readings"]
        if key in r:
            return D.from_dict(r[key]["spec"])
    raise KeyError(key)


def test_tube():
    """A tube is a closed outward solid of the wire's volume; a closed loop's seam meets itself; a strip section
    keeps its faces on the sheet's normal."""
    V, F = FG.tube_mesh(np.linspace([0, 0, 0], [0, 0, 2.0], 6), 0.25)
    s = FG.mesh_solid(V, F)
    assert s.status() == m3d.Error.NoError
    assert abs(s.volume() - math.pi * 0.125 ** 2 * 2) < 0.01 * math.pi * 0.125 ** 2 * 2 + 0.003, s.volume()
    t = np.linspace(0, 2 * np.pi, 240, endpoint=False)
    V, F = FG.tube_mesh(np.c_[5 * np.cos(t), 5 * np.sin(t), 0.8 * np.sin(3 * t)], 0.5, closed=True)
    s = FG.mesh_solid(V, F)
    assert s.status() == m3d.Error.NoError and s.genus() == 1, (s.status(), s.genus())
    V, F = FG.tube_mesh(np.linspace([0, 0, 0], [2.0, 0, 0], 4), 0.25, up=[0, 0, 1.0], square=True)
    assert np.ptp(V[:-2, 2]) <= 0.25 + 1e-6 and FG.mesh_solid(V, F).volume() > math.pi * 0.125 ** 2 * 2
    assert FG.sides(0.25) >= FG.MIN_SIDES and FG.sides(1.0) > FG.sides(0.25)


def test_asanoha():
    """The star lattice: a triangle grid with every centroid joined to its corners, so its grid nodes carry 12 bars
    and its centroids 3; clipped, each shared bar exists once and every bar reaching the outline runs into the rail."""
    from shapely.geometry import Point
    S = FG.asanoha((-6, -6), (6, 6), 2.0)
    poly = Point(0, 0).buffer(5.0)
    E, N, deg = FG.clip(S, poly, reach=0.1)
    assert len(E) > 100
    assert (deg == 12).sum() >= 10 and (deg == 3).sum() >= 20, np.bincount(deg)
    L = np.linalg.norm(E[:, 1] - E[:, 0], axis=1)
    assert L.max() < 2.0 + 0.2, L.max()
    keys = {tuple(sorted((tuple(np.round(a, 3)), tuple(np.round(b, 3))))) for a, b in E}
    assert len(keys) == len(E), "a shared bar twice"
    r = np.hypot(E[..., 0], E[..., 1]).max()
    assert 5.0 < r <= 5.1 + 1e-6, r


def test_lattice_petal():
    """One cupped, twisted lattice petal: one body, the rail round it, 0.25 bars inside, area of real wire."""
    net = FG.Net()
    ch = FG.PetalChart([3.0, 0, 11.0], 0, 50, curl=0.06, cup=4.0, twist_deg=30, length=8.0, cup_tip=6.0)
    r = FG.lattice_sheet(net, ch, FG.round_petal(8.0, 7.0, 1.5), "asanoha", 1.8)
    s = net.solid()
    assert r["bars"] > 40, r
    assert s.status() == m3d.Error.NoError and len([q for q in s.decompose() if q.volume() > 0.01]) == 1
    assert 80 < s.surface_area() < 400, s.surface_area()
    b = s.bounding_box()
    assert b[5] > 15.0, "the petal rises from its base"


def test_granules_and_rope():
    """A granulated dome: granules on a shell, all one body; a closed rope's strands wind together."""
    net = FG.Net()
    n = FG.granule_dome(net, (0, 0, 0), 2.0, 80.0, 0.48)
    s = net.solid()
    assert 60 < n < 200, n
    assert len([q for q in s.decompose() if q.volume() > 0.01]) == 1
    net = FG.Net()
    t = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    FG.rope(net, np.c_[4 * np.cos(t), 4 * np.sin(t), np.zeros_like(t)], 0.3, closed=True)
    s = net.solid()
    assert s.status() == m3d.Error.NoError and len([q for q in s.decompose() if q.volume() > 0.01]) == 1
    assert s.bounding_box()[3] > 4.0 + 0.2, "two strands round the path, not one wire on it"


def test_cage_shank():
    """A caged shank: rails, a cross-wire grid, and a solid sizing plate filling the band's section at the bottom."""
    net = FG.Net()
    p = {"id_mm": 17.3, "w_bottom": 3.2, "w_top": 4.5, "t": 1.0, "rail_d": 0.6, "grid_u": 1.0, "grid_v": 0.9,
         "plate_deg": 40, "plate_w": 3.2, "plate_t": 1.3}
    rep = FG.cage_shank(net, p)
    s = net.solid()
    assert rep["bars"] > 40, rep
    parts = [q for q in s.decompose() if q.volume() > 0.01]
    assert len(parts) == 1, [q.volume() for q in parts]
    cut = s ^ m3d.Manifold.cube([0.2, 20.0, 20.0], True).translate([0.0, 0.0, -10.0])   # the bottom section
    area = cut.volume() / 0.2
    assert area > 0.8 * 3.2 * 1.3, area
    top = s ^ m3d.Manifold.cube([0.2, 20.0, 20.0], True).translate([0.0, 0.0, 10.0])
    assert top.volume() / 0.2 < 0.5 * area, "the top of a cage is open, not a solid band"


def test_reading_routes():
    """The readings route to the filigree builder: 011 (ten cupped star-lattice petals, a lattice dome, a cage) and
    the sunflower (a granulated dome, pointed and rope petals, granule leaves, a loop gallery, a lattice shank);
    a solitaire reading does not."""
    from cad import intent as I
    s011 = _reading("011")
    assert FG.is_filigree(s011)
    it = I.design_intent(s011, None, id_mm=20.0)
    tps = [e.template for e in it.elements]
    assert tps == ["shank.cage", "head.filigree"], tps
    head = it.element("head").params
    assert head["construction"] == "lattice_flower" and head["rings"][0]["n"] == 10
    assert head["rings"][0]["pattern"] == "asanoha" and head["rings"][0]["cup"] is not None
    assert head["centre"]["kind"] == "lattice_dome" and not head.get("gallery")
    sh = it.element("shank").params
    assert sh["kind"] == "cage" and sh["plate_deg"] > 0
    sun = _reading("sunflower")
    assert FG.is_filigree(sun)
    p, rows = FG.reading_params(sun, 18.93)
    assert p["construction"] == "granule_flower" and p["centre"]["kind"] == "granule_dome"
    assert [r["kind"] for r in p["rings"]] == ["wire", "rope"]
    assert p["leaves"] and p["leaves"][0]["fill"] == "granules" and p["gallery"]
    assert p["shank"]["kind"] == "cage" and p["shank"]["mid_rope"]
    # proportions scale with the finger, gauges do not
    q, _ = FG.reading_params(sun, 2 * 18.93)
    assert abs(q["rings"][1]["length"] - 2 * p["rings"][1]["length"]) < 0.01
    assert q["rings"][1]["strand_d"] == p["rings"][1]["strand_d"]
    # no filigree reading: a solitaire with a centre stone
    sol = D.from_dict({"piece": {"category": "ring", "type": "ring.solitaire"}, "techniques": ["filigree"],
                       "stones": [{"role": "centre", "shape": "round", "count": 1, "arrangement": "single",
                                   "setting": "prong"}], "head": {"style": "head.prong_4"}})
    assert not FG.is_filigree(sol)


def test_figurative_plangap_routes():
    """The sunflower's old engine intent (a figurative head, no sketch) no longer hits PlanGap: cad.plan routes it to
    the filigree builder from its reading terms."""
    d = json.loads((ROOT / "analysis" / "designer_vs_ours" / "intents" / "sunflower.intent.json").read_text())
    fd = FG.route(d, None)
    assert fd is not None and fd is not d
    assert [e["template"] for e in fd["elements"]] == ["shank.cage", "head.filigree"]
    assert fd["elements"][1]["params"]["construction"] == "granule_flower"


def test_small_ring_builds():
    """A small filigree ring through cad.plan: one watertight body, no stones, bore clear."""
    from cad import plan as P
    p, _ = FG.reading_params(_reading("011"), 16.0)
    p["rings"] = [dict(p["rings"][0], n=5, cell=2.6, strip=0, echo=0), ]
    p["centre"]["cell"] = 1.4
    head = {k: v for k, v in p.items() if k != "shank"}
    d = {"id_mm": 16.0, "piece": "ring.cocktail", "karat": 18,
         "elements": [{"name": "shank", "role": "shank", "template": "shank.cage", "params": dict(p["shank"], grid_u=1.2, grid_v=1.2)},
                      {"name": "head", "role": "head", "template": "head.filigree", "params": head}], "stones": []}
    asm, rep = P.build(d)
    m = P.to_mesh(asm)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    assert not asm.stones()
    r = np.hypot(m.vertices[:, 0], m.vertices[:, 2])
    assert r.min() >= 8.0 - 0.01, r.min()
    assert any("head.filigree" in str(x.get("built")) for x in rep["report"])


if __name__ == "__main__":
    test_tube()
    test_asanoha()
    test_lattice_petal()
    test_granules_and_rope()
    test_cage_shank()
    test_reading_routes()
    test_figurative_plangap_routes()
    test_small_ring_builds()
    print("PASS")
