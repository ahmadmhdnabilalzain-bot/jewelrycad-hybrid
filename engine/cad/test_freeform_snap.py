"""Self-checks of engine/cad/freeform_snap.py (brief 01): synthetic known-answer shapes, plain asserts, no network,
no Tripo. Each body is meshed on a turned voxel grid, so no mesh edge lies on a feature by luck, and carries waves of
+-0.05 mm. Run from engine/:  uv run python cad/test_freeform_snap.py"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# run from engine/cad (CI): this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import manifold3d  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402
from skimage.measure import marching_cubes  # noqa: E402

from cad import freeform_snap as FS  # noqa: E402
from cad.freeform_types import FreeformError  # noqa: E402

R = trimesh.transformations.euler_matrix(0.37, -0.21, 0.53)[:3, :3]      # mesh grid frame -> shape frame


def _waves(P, amp, seed):
    """Lumps of +-amp, ~1.5 mm across, as an AI mesh has them."""
    rng = np.random.default_rng(seed)
    out = np.zeros(len(P))
    for _ in range(12):
        k = rng.normal(size=3)
        out += np.sin(P @ (k / np.linalg.norm(k)) * rng.uniform(2.5, 5.0) + rng.uniform(0, 6.3))
    return amp * np.clip(out / 5.0, -1, 1)


def _mesh(sdf, half, pitch, amp, seed=0):
    """Marching cubes of a signed distance with waves; vertices returned in the shape's own frame."""
    n = int(2 * half / pitch) + 1
    g = np.linspace(-half, half, n).astype(np.float32)
    f = np.empty((n, n, n), np.float32)
    yz = np.stack(np.meshgrid(g, g, indexing="ij"), -1).reshape(-1, 2)
    for i, x in enumerate(g):
        P = np.c_[np.full(len(yz), x), yz] @ R.T
        f[i] = (sdf(P) + _waves(P, amp, seed)).reshape(n, n)
    f[np.abs(f) < 1e-3 * pitch] = 1e-3 * pitch
    v, t, _, _ = marching_cubes(f, 0.0, spacing=(g[1] - g[0],) * 3)
    m = trimesh.Trimesh((v - half) @ R.T, t[:, ::-1], process=True)
    if m.volume < 0:
        m.invert()
    assert m.is_watertight
    return m


def _pair(sdf, half, amp=0.05, pitch=0.06):
    """(body, sketch): the sketch has finer grain on top of the same waves."""
    body = _mesh(sdf, half, pitch, amp)
    sketch = _mesh(sdf, half, pitch * 0.8, amp)
    rng = np.random.default_rng(3)
    sketch.vertices += sketch.vertex_normals * rng.normal(0, 0.008, (len(sketch.vertices), 1))
    return body, sketch


def _closed(out, body):
    assert np.array_equal(out.faces, body.faces)                      # same topology
    assert out.is_watertight and out.is_winding_consistent
    man = manifold3d.Manifold(manifold3d.Mesh(np.asarray(out.vertices, np.float32), np.asarray(out.faces, np.uint32)))
    assert man.status() == manifold3d.Error.NoError, man.status()
    assert 0.9 < man.volume() / body.volume < 1.1
    M = FS._Mesh(body)
    assert not FS._inverted(M, np.asarray(out.vertices)).any()
    assert not FS._crossing(M, np.asarray(out.vertices)).any()


BOX = np.array([3.0, 2.0, 1.2])


def _box(P):
    q = np.abs(P) - BOX
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)


def test_box_flat_and_straight():
    body, sketch = _pair(_box, 4.2)
    V0 = np.asarray(body.vertices)
    top = (V0[:, 2] > 0.9) & (np.abs(V0[:, 0]) < 2.8) & (np.abs(V0[:, 1]) < 1.8)
    assert np.ptp(V0[top, 2]) > 0.06                                  # the body is wavy to begin with
    out, rep = FS.snap(body, sketch)
    print("  ", rep["max_move_mm"], rep["reverted_vertices"], rep["seconds"], [p["rms_mm"] for p in rep["primitives"]])
    assert [p["type"] for p in rep["primitives"]] == ["plane"] * 6, rep["primitives"]
    assert len(rep["edges"]) == 12 and all(e["convex"] and e["round_mm"] == 0 for e in rep["edges"]), rep["edges"]
    V = np.asarray(out.vertices)
    worst_line = 0.0
    for ax in range(3):
        for s in (-1, 1):
            o = [k for k in range(3) if k != ax]
            face = (V0[:, ax] * s > BOX[ax] - 0.3) & (np.abs(V0[:, o]) < BOX[o] - 0.2).all(1)
            c, vt = FS._plane_fit(V[face])
            assert np.abs((V[face] - c) @ vt[2]).max() < 0.005, (ax, s)
            assert abs(abs(c[ax]) - BOX[ax]) < 0.03
        # the four edges along `ax`: the outermost vertex of every 0.1 mm slice lies on one straight line
        for su in (-1, 1):
            for sv in (-1, 1):
                u, v = [k for k in range(3) if k != ax]
                e = (V[:, u] * su > BOX[u] - 0.4) & (V[:, v] * sv > BOX[v] - 0.4) & (np.abs(V[:, ax]) < BOX[ax] - 0.3)
                P = V[e]
                far = P[:, u] * su / 1 + P[:, v] * sv
                b = np.floor(P[:, ax] / 0.1).astype(int)
                tip = np.array([np.flatnonzero(b == k)[np.argmax(far[b == k])] for k in np.unique(b)])
                L = P[tip]
                c, vt = FS._plane_fit(L)
                off = np.linalg.norm((L - c) - np.outer((L - c) @ vt[0], vt[0]), axis=1).max()
                worst_line = max(worst_line, off)
    print("   edge off its line by", round(worst_line, 5))
    assert worst_line < 0.005
    assert rep["max_move_mm"] < 0.12 + 0.06
    _closed(out, body)


def _torus(P):
    return np.hypot(np.hypot(P[:, 0], P[:, 1]) - 6.0, P[:, 2]) - 1.0


def test_torus_band_round():
    body, sketch = _pair(_torus, 7.4, pitch=0.08)
    assert np.abs(_torus(np.asarray(body.vertices))).max() > 0.04
    out, rep = FS.snap(body, sketch)
    print("  ", rep["max_move_mm"], rep["reverted_vertices"], rep["seconds"], rep["primitives"])
    assert [p["type"] for p in rep["primitives"]] == ["torus"]
    p = rep["primitives"][0]["params"]
    assert abs(p["ring_radius"] - 6.0) < 0.02 and abs(p["tube_radius"] - 1.0) < 0.02 and abs(p["axis"][2]) > 0.9999
    V = np.asarray(out.vertices)
    q = V - p["centre"]
    a = np.array(p["axis"])
    z = q @ a
    tube = np.hypot(np.linalg.norm(q - z[:, None] * a, axis=1) - p["ring_radius"], z)
    assert np.ptp(tube) < 0.01, np.ptp(tube)                          # round everywhere
    _closed(out, body)


def _rod(P):
    q = np.c_[np.hypot(P[:, 0], P[:, 1]) - 1.5, np.abs(P[:, 2]) - 3.0]
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)


def test_cylinder_round_with_crisp_rims():
    body, sketch = _pair(_rod, 3.8)
    out, rep = FS.snap(body, sketch)
    print("  ", rep["max_move_mm"], rep["reverted_vertices"], rep["seconds"], rep["primitives"])
    assert sorted(p["type"] for p in rep["primitives"]) == ["cylinder", "plane", "plane"], rep["primitives"]
    p = next(p["params"] for p in rep["primitives"] if p["type"] == "cylinder")
    assert abs(p["radius"] - 1.5) < 0.02 and p["side"] == "outside" and abs(p["axis"][2]) > 0.9999
    V = np.asarray(out.vertices)
    q = V - p["point"]
    a = np.array(p["axis"])
    r = np.linalg.norm(q - np.outer(q @ a, a), axis=1)
    side = np.abs(V[:, 2]) < 2.8
    assert np.ptp(r[side]) < 0.01, np.ptp(r[side])
    rim = np.abs(np.abs(V[:, 2]) - 3.0) < 0.1
    assert len(rep["edges"]) == 2 and r[rim].max() < p["radius"] + 0.005
    _closed(out, body)


def test_rounded_edge_straight_and_details_kept():
    """A box with 0.3 mm rounds, its top milled with 0.05 mm ridges: the rounds stay rounds of one radius along
    straight edges, the plain faces go flat, the milling is not wiped off."""
    r = 0.3

    def sdf(P):
        q = np.abs(P) - (BOX - r)
        d = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
        return d + 0.05 * np.sin(2 * np.pi * P[:, 0] / 0.45) * np.clip((P[:, 2] - 1.0) / 0.1, 0, 1)

    body, sketch = _pair(sdf, 4.2, amp=0.03)
    out, rep = FS.snap(body, sketch)
    print("  ", rep["max_move_mm"], rep["reverted_vertices"], rep["seconds"], rep["edges"], rep["primitives"])
    V, V0 = np.asarray(out.vertices), np.asarray(body.vertices)
    top = (V0[:, 2] > 1.0) & (np.abs(V0[:, 0]) < 2.4) & (np.abs(V0[:, 1]) < 1.4)
    assert np.array_equal(V[top], V0[top])
    base = (V0[:, 2] < -1.0) & (np.abs(V0[:, 0]) < 2.4) & (np.abs(V0[:, 1]) < 1.4)
    c, vt = FS._plane_fit(V[base])
    assert np.abs((V[base] - c) @ vt[2]).max() < 0.005
    # the round between the base and the side at -y: one radius around one straight centre line
    e = (V0[:, 2] < -1.0) & (V0[:, 1] < -1.8) & (np.abs(V0[:, 0]) < 2.2)
    pair = [d for d in rep["edges"] if {rep["primitives"][k]["params"]["normal"][ax] < -0.99 for k, ax in
                                        zip(sorted(d["between"], key=lambda k: abs(rep["primitives"][k]["params"]["normal"][1])),
                                            (2, 1))} == {True}]
    assert len(pair) == 1 and abs(pair[0]["round_mm"] - r) < 0.08, rep["edges"]

    def off_round(X):
        line = lambda t: np.c_[t[0] + t[1] * X[e][:, 0], t[2] + t[3] * X[e][:, 0]]      # noqa: E731
        f = least_squares(lambda t: np.linalg.norm(X[e][:, 1:] - line(t), axis=1) - pair[0]["round_mm"],
                          [-BOX[1] + r, 0, -BOX[2] + r, 0])
        return np.abs(f.fun).max()
    before, after = off_round(V0), off_round(V)
    print("   round: off by", round(before, 4), "->", round(after, 4), "mm")
    assert before > 0.015 and after < 0.005
    _closed(out, body)


def _blob(P):
    r = np.linalg.norm(P, axis=1)
    u = P / np.maximum(r, 1e-6)[:, None]
    return r - (3.0 + 0.35 * np.sin(3 * u[:, 0] + 1) * np.cos(2 * u[:, 1]) + 0.3 * u[:, 2] ** 3 + 0.25 * u[:, 0] * u[:, 2])


def test_organic_untouched():
    for sdf, half in ((_blob, 4.4), (lambda P: np.linalg.norm(P, axis=1) - 3.0, 3.4)):
        body, sketch = _pair(sdf, half)
        out, rep = FS.snap(body, sketch)
        assert rep["primitives"] == [] and rep["moved_vertices"] == 0 and rep["max_move_mm"] == 0, rep
        assert np.array_equal(out.vertices, body.vertices)


def _raises(f, words):
    try:
        f()
    except FreeformError as e:
        assert e.step == "snap" and words in str(e), e
        return
    raise AssertionError(f"no error: {words}")


def test_bad_input():
    m = trimesh.creation.icosphere(subdivisions=3)
    open_ = trimesh.Trimesh(m.vertices, m.faces[1:], process=False)
    _raises(lambda: FS.snap(open_, m), "not a closed manifold")
    _raises(lambda: FS.snap(m, m, tol_mm=0), "tol_mm")
    _raises(lambda: FS.snap(m, None), "NoneType")
    far = m.copy()
    far.apply_translation([5, 0, 0])
    _raises(lambda: FS.snap(m, far), "frame")


def test_checks_catch_damage():
    """The guards see a face turned over and a wall pushed through another."""
    m = trimesh.creation.box((2, 2, 0.1))
    for _ in range(4):
        m = m.subdivide()
    M = FS._Mesh(m)
    X = M.V.copy()
    top = X[:, 2] > 0
    X[top & (np.hypot(X[:, 0], X[:, 1]) < 0.3), 2] -= 0.15            # through the bottom
    assert FS._crossing(M, X).any() and not FS._crossing(M, M.V.copy()).any()
    X, back = FS._revert(M, X, FS._crossing)
    assert back.any() and not FS._crossing(M, X).any()
    X = M.V.copy()
    i = np.argmin(np.linalg.norm(X - [0, 0, 0.05], axis=1))
    X[i, 0] += 0.4
    assert FS._inverted(M, X).any()


def main():
    t0 = time.time()
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    if len(sys.argv) > 1:
        tests = [t for t in tests if any(a in t.__name__ for a in sys.argv[1:])]
    for t in tests:
        t1 = time.time()
        t()
        print(f"ok {t.__name__} {time.time() - t1:.1f}s", flush=True)
    print(f"{len(tests)} passed in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
