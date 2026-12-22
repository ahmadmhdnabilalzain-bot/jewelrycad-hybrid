"""Self-check for surface_detail.build_detail's metal-left-under rule (audit SURFACE-19): a plate too thin for the
shallowest legible cut is not engraved and the report fails; one layer's thickness reading never caps another's.

usage: cd engine && uv run python test_engrave_floor.py
"""

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface_detail as SD  # noqa: E402

UNDER, DEPTH_MIN = SD.RULES['metal_under_min'], SD.RULES['depth_min']


def stroke(u0, u1):
    return [np.array([[u0, -0.2], [u1, -0.2], [u1, 0.2], [u0, 0.2]])]


def plate(t):
    m = trimesh.creation.box([10, 10, t])
    m.apply_translation([0, 0, -t / 2])
    return m


def cut(mesh, layers):
    face = SD.top_face(mesh, np.array([0.0, 0.0, 1.0]), n=40_000)
    return SD.build_detail(mesh, face, layers, flatten_face=False)


def motif(rings, depth=0.4):
    return {'kind': 'motif', 'rings': rings, 'depth': depth}


def test_thin_plate_is_not_cut():
    for t in (0.3, 0.6, 0.9):
        setting, rep = cut(plate(t), [motif(stroke(-2, 2))])
        layer = rep['layers'][0]
        assert rep['verdict'] == 'fail' and layer['verdict'] == 'fail', (t, rep)
        assert 'depth_mm' not in layer and not setting.post_cutters, (t, layer)
        assert f'{t:.2f} mm of metal' in layer['note'], layer['note']


def test_cut_never_goes_under_the_rule():
    for t in (UNDER + DEPTH_MIN + 0.05, 2.0):
        setting, rep = cut(plate(t), [motif(stroke(-2, 2))])
        d = rep['layers'][0]['depth_mm']
        assert setting.post_cutters and 'verdict' not in rep and DEPTH_MIN <= d, rep
        assert t - d >= UNDER - 1e-3, (t, d)


def test_cap_does_not_leak_between_layers():
    # a 1.1 mm plate (cap 0.2) with a thick rib under it: the first layer's strokes lie over the rib, the second
    # layer's off the metal, so they give no reading and must fall back to the face's cap, not the first layer's
    top, rib = plate(1.1), trimesh.creation.box([2, 10, 2.0])
    rib.apply_translation([2, 0, -1.5])
    mesh = trimesh.boolean.union([top, rib], engine='manifold')
    _, rep = cut(mesh, [motif([r[:, ::-1] for r in stroke(1.7, 2.3)]), motif(stroke(20, 24))])
    first, second = rep['layers']
    assert first['depth_mm'] == 0.4, first
    assert second['depth_mm'] == 0.2 and second['depth_capped_by_plate'], second


if __name__ == '__main__':
    for test in (test_thin_plate_is_not_cut, test_cut_never_goes_under_the_rule, test_cap_does_not_leak_between_layers):
        test()
        print('ok', test.__name__)
