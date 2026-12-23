"""closure.split on a stand-in body: run from engine/ with PYTHONPATH=.:../agent/pieces/rehearsal_r4."""
from __future__ import annotations

import closure
import layout as L
import manifold3d as m3d
import numpy as np
from cad.bracelets import check
from cad.bracelets.model import Piece

SOLID_ARC = 4.5  # mm of solid metal the body guarantees on both sides of each cut


def tube(lift: float, phi0: float = -180.0, phi1: float = 180.0, n: int = 360, m: int = 144) -> m3d.Manifold:
    """The tube raised by `lift`: a closed ring over 360 degrees, else a capped piece."""
    closed = phi1 - phi0 >= 360.0
    phi = np.linspace(phi0, phi1, n, endpoint=not closed)
    p, _ = L.surface(phi[:, None], np.linspace(0, 360, m, endpoint=False)[None, :], lift)
    i, j = np.meshgrid(np.arange(n if closed else n - 1), np.arange(m), indexing="ij")
    a, b = i * m + j, (i + 1) % n * m + j
    c, d = (i + 1) % n * m + (j + 1) % m, i * m + (j + 1) % m
    faces = [np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)]
    if not closed:
        k = np.arange(1, m - 1)
        faces += [np.stack([0 * k, k, k + 1], -1), (n - 1) * m + np.stack([0 * k, k + 1, k], -1)]
    out = m3d.Manifold(m3d.Mesh(p.reshape(-1, 3).astype(np.float32), np.vstack(faces).astype(np.uint32)))
    assert out.status() == m3d.Error.NoError and out.volume() > 0
    return out


def body(lift: float, hollow: bool) -> m3d.Manifold:
    ball = m3d.Manifold.sphere(1.0, 128).scale(L.BALL_HALF).translate(L.centre(0.0).tolist())
    out = tube(lift) + ball
    if hollow:
        clasp, hinge = (np.degrees(SOLID_ARC / r) for r in (L.AY, L.AX))
        out -= tube(-1.0, L.CLASP_PHI + clasp, L.HINGE_PHI - hinge)
        out -= tube(-1.0, -L.HINGE_PHI + hinge, -L.BALL_END_DEG)
    return out


def check_closure(lift: float, hollow: bool) -> None:
    c = closure.split(body(lift, hollow))
    assert closure.failures(c) == []
    piece = Piece("bangle_hinged", c.halves, 0.0, 0.0, hardware=c.pins, links=c.links)
    assert check.assembly_failures(piece) == []


def test_closure_works():
    for lift in (0.0, 1.5):
        for hollow in (False, True):
            check_closure(lift, hollow)


def test_failures_sees_a_fused_pair():
    c = closure.split(body(0.0, False))
    (na, a), (nb, b) = c.halves
    bad = closure.Closure([(na, a), (nb, b.translate([-0.5, 0, 0]))], c.pins, c.links, c.bought, c.notes)
    assert any(f.startswith("overlap") for f in closure.failures(bad))


if __name__ == "__main__":
    test_closure_works()
    test_failures_sees_a_fused_pair()
    print("closure: all passed")
