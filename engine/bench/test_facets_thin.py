"""bench.facets.thin: a grid's skin thinned without slivers. python -P test_facets_thin.py, in this folder, PYTHONPATH=engine."""
import numpy as np
import trimesh

import seats
from bench import facets, trace, wires


def lean(mesh):
    return float(np.degrees(mesh.face_adjacency_angles).max())


def test_a_plain_band_is_thinned_without_slivers():
    skin = wires.solid(trace.Flat(0.0), [], wires.RingBand(17.35, 2.0, 1.4, 2.0, 1.4), step=.04)
    bare = seats.manifold_to_trimesh(seats.trimesh_to_manifold(skin).simplify(facets.THIN_MM))
    out = seats.manifold_to_trimesh(facets.thin(skin))
    print(f'  grid {lean(skin):.1f} deg, simplify alone {lean(bare):.1f}, thin {lean(out):.1f}; faces {len(skin.faces)} to {len(out.faces)}')
    assert lean(skin) < 10 and lean(bare) > 30, 'the fault this helper is for is gone: is it still needed?'
    assert lean(out) < 15, lean(out)
    assert len(out.faces) < .6 * len(skin.faces) and out.is_watertight
    assert abs(out.volume - skin.volume) < 1e-4 * skin.volume, (out.volume, skin.volume)


def test_a_crisp_edge_stays_where_it_is():
    box = trimesh.creation.box((4, 2, 1))
    for _ in range(4):
        box = box.subdivide()
    out = seats.manifold_to_trimesh(facets.thin(box))
    assert out.is_watertight and abs(out.volume - 8) < 1e-9 and np.allclose(out.extents, (4, 2, 1))
    angles = np.degrees(out.face_adjacency_angles)
    assert np.all((angles < 1e-3) | (abs(angles - 90) < 1e-3)), angles.max()


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
