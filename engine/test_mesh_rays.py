"""mesh_rays: rays that run exactly through edges, corners and walls lose no crossing.  python engine/test_mesh_rays.py"""
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mesh_rays

STEP = 0.25


def _triangles(solid: m3d.Manifold) -> np.ndarray:
    mesh = solid.to_mesh64()
    mesh = trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts, process=False)
    assert mesh.is_watertight
    return np.asarray(mesh.triangles)


def _plate_on_the_lattice() -> m3d.Manifold:
    """A 10 x 8 x 2 plate with a pocket and a three-cornered hollow whose edges, corners and walls all lie on rays."""
    def on(i):
        return (i - mesh_rays.OFFSET) * STEP
    pocket = m3d.Manifold.cube((on(20) - on(8), on(24) - on(10), 3)).translate((on(8), on(10), 1))
    corner = m3d.CrossSection([[(on(24), on(4)), (on(34), on(4)), (on(34), on(14))]]).extrude(3).translate((0, 0, .5))
    return m3d.Manifold.cube((10, 8, 2)) - pocket - corner


def test_edges_on_the_rays_lose_no_crossing():
    solid = _plate_on_the_lattice()
    crossings, _ = mesh_rays.lattice(_triangles(solid), STEP)
    assert crossings.open_rays == 0, crossings.open_rays                          # 52 before the tie was broken one way
    _, lo, hi, winding = crossings.spans()
    assert set(winding.tolist()) <= {0, 1}, 'metal counted twice, or empty space read as inside out'
    _, start, end = crossings.runs()
    assert abs((end - start).sum() * STEP ** 2 / solid.volume() - 1) < 0.01


def test_metal_counted_twice_is_still_seen():
    solid = _plate_on_the_lattice()
    twice = np.concatenate([_triangles(solid), _triangles(m3d.Manifold.cube((1, 1, 1)).translate((.5, .5, .5)))])
    _, lo, hi, winding = mesh_rays.lattice(twice, STEP)[0].spans()
    assert abs((hi - lo)[winding == 2].sum() * STEP ** 2 - 1) < 0.3


def test_radial_rays_through_corners_of_a_band():
    """An octagonal band whose corners stand exactly on rays, its axis +Y."""
    n, turn = 8, mesh_rays.OFFSET * np.radians(1)
    angles = turn + np.arange(n) * 2 * np.pi / n
    ring = [m3d.CrossSection([[(r * np.cos(a), r * np.sin(a)) for a in angles]]) for r in (9.0, 8.0)]
    band = (ring[0] - ring[1]).extrude(3).rotate((90, 0, 0))
    # rotate() turns +Y into +Z, so angle a in the drawing is the ray at angle a round the finger
    crossings = mesh_rays.radial(_triangles(band), np.radians(1), STEP).crossings
    assert crossings.open_rays == 0 and set(crossings.winding.tolist()) == {0, 1}
    _, start, end = crossings.runs()
    assert .9 < (end - start).min() and (end - start).max() < 1.0 + 1e-6


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
