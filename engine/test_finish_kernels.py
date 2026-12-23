"""surface_kernels against the numpy lines it replaced (kept here as the reference): the quadric fit, the mean normal of
the base and the smallest dot product, on a wavy cloud with neighbours missing, with none at all, and on the far skin;
and finish_surface gives the same numbers on one thread and on four."""
import os

import numpy as np
import trimesh

import finish_surface as FS
import surface_kernels as K


def fit(q, qn, u, v, P, N, idx, ok, robust, same_side):
    D = P[idx] - q[:, None, :]
    x, y, h = (np.einsum("nkj,nj->nk", D, a) for a in (u, v, qn))
    w = (ok & (np.einsum("nkj,nj->nk", N[idx], qn) > same_side)).astype(float)
    A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1)
    for it in range(robust + 1):
        AtA = np.einsum("nki,nk,nkj->nij", A, w, A) + 1e-9 * np.eye(6)
        coef = np.linalg.solve(AtA, np.einsum("nki,nk,nk->ni", A, w, h)[..., None])[..., 0]
        res = h - np.einsum("nki,ni->nk", A, coef)
        if it < robust:
            s = 1.4826 * np.median(np.abs(np.where(w > 0, res, np.nan)), axis=1, keepdims=True)
            c = 4.685 * (np.nan_to_num(s, nan=1.0) + 1e-6)
            w = (w > 0) * np.clip(1 - (res / c) ** 2, 0, None) ** 2
    return coef, res, w


def mean_normal(qn, N, idx, ok):
    nb = N[idx] * (ok & (np.einsum("nkj,nj->nk", N[idx], qn) > 0.0))[..., None]
    out = nb.sum(1) + 1e-9 * qn
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def least_dot(qn, N, idx, ok):
    dots = np.einsum("nkj,nj->nk", N[idx], qn)
    return np.where(ok & (dots > -0.5), dots, 1.0).min(1)


def cloud(n=6000, seed=5):
    """Points on a wavy sheet with beads on it, one in ten turned to face away; their neighbours within 0.6 mm."""
    rng = np.random.default_rng(seed)
    x, y = rng.uniform(-3, 3, (2, n))
    z = 0.3 * np.sin(x) * np.cos(y) + np.where(np.hypot(x % 1 - 0.5, y % 1 - 0.5) < 0.2, 0.15, 0) + rng.normal(0, 0.002, n)
    N = np.stack([-0.3 * np.cos(x) * np.cos(y), 0.3 * np.sin(x) * np.sin(y), np.ones(n)], -1) + rng.normal(0, 0.05, (n, 3))
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    N[rng.random(n) < 0.1] *= -1
    P = np.stack([x, y, z], -1)
    d, idx = FS.cKDTree(P).query(P[:800], k=48, distance_upper_bound=0.6)
    ok = np.isfinite(d)
    ok[:5] = False                              # five points with no neighbour at all
    ok[5:205] &= rng.random((200, 48)) > 0.3    # two hundred with holes
    return P, N, np.where(np.isfinite(d), idx, 0), ok


P, N, IDX, OK = cloud()
Q, QN = P[:800], N[:800]
U, V = FS._frame(QN)


def test_fit():
    for robust in (0, 2):
        new, old = (f(Q, QN, U, V, P, N, IDX, OK, robust, 0.3) for f in (K.fit, fit))
        full = OK.sum(1) >= 24                  # fewer than six neighbours leave the equations to the ridge alone
        assert full.sum() > 300, full.sum()
        for name, a, b in zip(("coefficients", "residuals", "weights"), new, old):
            assert np.abs(a[full] - b[full]).max() < 1e-7, (robust, name, np.abs(a[full] - b[full]).max())
        assert np.isfinite(new[0]).all()


def test_normals():
    assert np.abs(K.mean_normal(QN, N, IDX, OK) - mean_normal(QN, N, IDX, OK)).max() < 1e-12
    assert np.abs(K.least_dot(QN, N, IDX, OK) - least_dot(QN, N, IDX, OK)).max() < 1e-12


def test_threads():
    """One thread and four: the same bits."""
    ball = trimesh.creation.icosphere(subdivisions=5, radius=3.0)
    beads = [trimesh.creation.icosphere(subdivisions=2, radius=0.25).apply_translation(
        (3.0 * np.cos(a), 3.0 * np.sin(a), 0)) for a in np.linspace(0, 2 * np.pi, 24, endpoint=False)]
    mesh, before, got = trimesh.util.concatenate([ball, *beads]), os.environ.get("FINISH_THREADS"), []
    try:
        for threads in ("1", "4"):
            os.environ["FINISH_THREADS"] = threads
            got.append((FS.heights(mesh, 0.9, 0.05)[2], FS.curvature_noise(mesh), FS.find_elements(mesh)))
    finally:
        os.environ.pop("FINISH_THREADS")
        if before is not None:
            os.environ["FINISH_THREADS"] = before
    assert np.array_equal(got[0][0], got[1][0]) and got[0][1:] == got[1][1:]
    assert len(got[0][2]) >= 24, len(got[0][2])     # it compared something


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
