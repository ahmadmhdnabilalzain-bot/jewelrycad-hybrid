"""Self-check for engine/weight.py (offline, synthetic): densities per karat from the CSV, exact grams from a mesh
(union volume, overlapping shells counted once), the early photo estimate's shape (ranges, versions, karats,
sizes) and the estimator fitting on synthetic data."""

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weight as W


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol


def test_densities():
    d = {k: W.density(k) for k in W.KARATS}
    assert d == {"18k": 15.5, "21k": 17.06, "22k": 17.8, "14k": 13.07}, d  # gold_production/engine_defaults.yaml
    assert d["14k"] < d["18k"] < d["21k"] < d["22k"] < W.density("24k")
    assert 16.7 <= d["21k"] <= 17.3  # 875 yellow (brief: about 16.7–17.0; rule of mixtures 16.85–17.26)
    assert W.density("18k", "rose") == 15.18 and W.density("14k", "white") == 14.5  # palladium white default
    assert W.density("22k", "rose") == 17.8  # 22k is always yellow: falls back


def test_exact():
    cube = m3d.Manifold.cube([10, 10, 10])  # 1000 mm³ = 1 cm³
    assert close(W.weight_g(1000, "18k"), 15.5) and close(W.weight_g(1000, "21k"), 17.06)
    # two overlapping cubes in one mesh: union volume, not the sum (CONVENTIONS §7)
    a = trimesh.creation.box([10, 10, 10])
    b = trimesh.creation.box([10, 10, 10])
    b.apply_translation([5, 0, 0])
    soup = trimesh.util.concatenate([a, b])
    assert close(W.volume_mm3(soup), 1500, 1e-3), W.volume_mm3(soup)
    light = cube - m3d.Manifold.cube([10, 6, 6]).translate([0, 2, -1])  # an open channel
    q = W.exact(cube, light)
    assert set(q) == set(W.KARATS)
    for k in W.KARATS:
        assert q[k]["lightest"] < q[k]["recommended"]
        assert close(q[k]["recommended"], round(W.density(k), 2), 0.011)
    assert q["22k"]["recommended"] > q["21k"]["recommended"] > q["18k"]["recommended"] > q["14k"]["recommended"]
    assert close(W.exact(cube)["18k"]["lightest"], 15.5, 1e-9)


def ring_spec(width="medium", height="low", openwork=False, ptype="ring.solitaire", stone=0.3):
    return {"piece": {"category": "ring", "type": ptype}, "openwork": openwork, "techniques": [],
            "shank": {"width_class": width}, "head": {"height_class": height},
            "stones": [{"role": "centre", "shape": "round", "count": 1, "size_rel": stone}] if stone else [],
            "metal": {"colour": "yellow"}}


def test_sealed_hollow_is_not_metal():
    """JUDGE-23: a 10 mm cube with an 8 mm sealed void weighs 488 mm3, not 1000."""
    import manifold3d as m3
    cube = m3.Manifold.cube([10, 10, 10], True) - m3.Manifold.cube([8, 8, 8], True)
    assert abs(W.volume_mm3(cube) - 488.0) < 1e-6
    apart = cube + m3.Manifold.cube([10, 10, 10], True).translate([30, 0, 0])
    assert abs(W.volume_mm3(apart) - 1488.0) < 1e-6


def test_estimate():
    assert close(W.us_to_id(7), 17.32, 0.01) and close(W.us_to_id(10), 19.76, 0.01)  # ring_sizes_us.csv
    e = W.estimate(ring_spec(), 7)
    for k in W.KARATS:
        r, li = e[k]["recommended"], e[k]["lightest"]
        assert 0 < r["lo"] < r["g"] < r["hi"], r
        assert li["g"] <= r["g"] and li["lo"] <= r["lo"]
    assert e["22k"]["recommended"]["g"] > e["18k"]["recommended"]["g"] > e["14k"]["recommended"]["g"]
    assert close(e["size_mm"], 17.32, 0.01)
    # same answer for a US size and its inner diameter
    assert W.estimate(ring_spec(), {"id_mm": W.us_to_id(7)})["18k"] == e["18k"]
    # bigger finger, more gold
    assert W.estimate(ring_spec(), 10)["18k"]["recommended"]["g"] > e["18k"]["recommended"]["g"]
    # solid masses save more in the lightest version than open, thin designs
    solid = W.estimate(ring_spec("very_wide", ptype="ring.signet", stone=0), 9)
    light = W.estimate(ring_spec("thin", openwork=True, ptype="ring.fashion.motif", stone=0.06), 7)
    assert solid["construction"] == "solid" and light["construction"] == "light"
    assert solid["18k"]["saving_pct"] > light["18k"]["saving_pct"]
    # non-rings: pendants scale with the size, station bracelets have a fixed cast part
    p = {"piece": {"category": "pendant", "type": "pendant.solitaire"}, "stones": []}
    assert W.estimate(p, 30)["18k"]["recommended"]["g"] > W.estimate(p, 20)["18k"]["recommended"]["g"]
    st = {"piece": {"category": "bracelet", "type": "bracelet.station"}, "stones": []}
    assert W.estimate(st, 160)["18k"] == W.estimate(st, 200)["18k"]
    txt = W.quote_text(e, ["18k"])
    assert txt.startswith("18k: recommended ≈ ") and "lightest ≈ " in txt and " g (" in txt, txt


def test_fit():
    rng = np.random.default_rng(1)
    n = 40
    X = np.column_stack([np.ones(n), np.log(rng.uniform(15, 21, n)), rng.integers(0, 4, n), rng.integers(0, 2, n)])
    beta = np.array([2.0, 1.0, 0.5, -0.5])  # volume ∝ ID (fixed exponent), wider +, openwork −
    y = X @ beta + rng.normal(0, 0.05, n)
    b = W.fit_log_linear(X, y, ridge=1e-6)
    assert b[1] == 1.0 and np.allclose(b, beta, atol=0.1), b
    res = W.loo_errors(X, y, ridge=1e-6)
    assert np.abs(res).max() < 0.25 and len(res) == n
    assert len(W.RING_MODEL["coef"]) == len(W.RING_MODEL["features"]) == len(W.ring_features(ring_spec(), 17.3))
    # the shipped model: wider shanks weigh more, openwork less; the range brackets the estimate
    c = dict(zip(W.RING_MODEL["features"], W.RING_MODEL["coef"]))
    assert c["log_id"] == 1.0 and c["width"] > 0 and c["openwork"] < 0
    assert W.RING_MODEL["band"][0] < 0 < W.RING_MODEL["band"][1]
    for cls in W.SAVING.values():
        for k in W.KARATS:
            assert 0 <= cls[k]["mean"] <= cls[k]["max"] < 0.5


def _training_rings():
    """(key, reading, designer ID, the designer's recommended 18k mm³) for the calibration rings."""
    import json
    root = Path(__file__).resolve().parents[1]
    readings = json.loads((root / "analysis" / "understanding" / "readings.json").read_text())["readings"]
    cal = json.loads((root / "analysis" / "weight_variants" / "estimate_calibration.json").read_text())["pairs"]
    return [(p["key"], readings[p["key"]]["spec"], p["size_mm"], p["rec_mm3"]) for p in cal
            if p["key"] in readings and readings[p["key"]]["spec"]["piece"]["category"] == "ring"]


def test_dome_is_not_openwork():
    """#238: a pavé dome's slits read as openwork, but the dome is a tile shell over a liner. a1 (pavedome, 6.41 g
    at ID 16.56) is inside the quoted band on its own reading, with no slack (it was predicted at 2.3 g)."""
    rings = {k: (spec, idm, rec) for k, spec, idm, rec in _training_rings()}
    spec, idm, rec = rings["pavedome"]
    assert spec["openwork"] and W.is_tile_dome(spec)
    assert W.ring_features(spec, idm)[3] == 0.0
    q = W.estimate(spec, {"id_mm": idm})["18k"]["recommended"]
    assert q["lo"] < W.weight_g(rec, "18k") < q["hi"], (q, W.weight_g(rec, "18k"))
    # a non-dome pavé head read as openwork keeps the openwork term (ring008: a low pavé cluster, 1.4 g)
    spec8 = rings["ring008"][0]
    assert spec8["openwork"] and not W.is_tile_dome(spec8) and W.ring_features(spec8, 18.5)[3] == 1.0
    # an openwork lattice dome (CB11) is open metal: it keeps the openwork term
    lattice = {**spec, "techniques": ["openwork.lattice", "engraving.bright_cut"], "stones": [],
               "head": {"style": "head.none_openwork"}}
    assert not W.is_tile_dome(lattice) and W.ring_features(lattice, idm)[3] == 1.0


def test_check_range_holds_every_designer_ring():
    """verify.check_weight's range (check_band, + its 10 % slack) holds every designer ring at its own size; the
    quoted band is inside it. Full-fit predictions: the LOO version is what calibrate_estimate.py reports."""
    for key, spec, idm, rec in _training_rings():
        g = W.weight_g(rec, "18k")
        c = W.check_range(spec, {"id_mm": idm}, "18k")
        assert c["lo"] <= c["quoted_lo"] + 0.051 and c["quoted_hi"] <= c["hi"] + 0.051, (key, c)
        assert 0.9 * c["lo"] <= g <= 1.1 * c["hi"], (key, g, c)
        light = W.check_range(spec, {"id_mm": idm}, "18k", "lightest")
        assert light["lo"] <= c["lo"] and light["hi"] == c["hi"], (key, light, c)


if __name__ == "__main__":
    test_densities()
    test_exact()
    test_sealed_hollow_is_not_metal()
    test_estimate()
    test_fit()
    test_dome_is_not_openwork()
    test_check_range_holds_every_designer_ring()
    print("test_weight: all passed")
