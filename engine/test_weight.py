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
    assert d == {"18k": 15.5, "21k": 17.1, "22k": 17.8, "14k": 13.0}, d
    assert d["14k"] < d["18k"] < d["21k"] < d["22k"] < W.density("24k")
    assert 16.7 <= d["21k"] <= 17.3  # 875 yellow (brief: about 16.7–17.0; rule of mixtures 16.85–17.26)
    assert W.density("18k", "rose") == 15.1 and W.density("14k", "white") == 12.6
    assert W.density("22k", "rose") == 17.8  # no 22k rose row: falls back to yellow


def test_exact():
    cube = m3d.Manifold.cube([10, 10, 10])  # 1000 mm³ = 1 cm³
    assert close(W.weight_g(1000, "18k"), 15.5)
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
    X = np.column_stack([np.ones(n), np.log(rng.uniform(15, 21, n)), rng.integers(0, 4, n), rng.integers(0, 4, n),
                         rng.integers(0, 2, n), np.log1p(rng.uniform(0, 8, n)), rng.integers(0, 2, n)])
    beta = np.array([-1.0, 2.0, 0.3, 0.2, -0.4, 0.1, 0.5])
    y = X @ beta + rng.normal(0, 0.05, n)
    b = W.fit_log_linear(X, y, ridge=1e-6)
    assert np.allclose(b, beta, atol=0.1), b
    res = W.loo_errors(X, y, ridge=1e-6)
    assert np.abs(res).max() < 0.25 and len(res) == n
    assert len(W.RING_MODEL["coef"]) == len(W.RING_MODEL["features"]) == len(W.ring_features(ring_spec(), 17.3))


if __name__ == "__main__":
    test_densities()
    test_exact()
    test_estimate()
    test_fit()
    print("test_weight: all passed")
