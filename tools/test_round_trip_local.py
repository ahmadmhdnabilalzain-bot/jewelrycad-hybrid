"""The local line of the round trip: a lost claw, a lost engraved line, a moved or flattened motif must fail; a copy a
jeweller would call the same must pass.

    uv run python tools/test_round_trip_local.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from trimesh.transformations import rotation_matrix

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]
import round_trip as R  # noqa: E402


def plate(leaf_at=(-3.0, 0.0), tall=0.6, claw=True, groove=True) -> trimesh.Trimesh:
    """A 16 x 10 plate with a leaf, a claw and an engraved line on the face the camera sees."""
    body = trimesh.creation.box((16, 10, 2))
    leaf = trimesh.creation.icosphere(subdivisions=4, radius=1.0).apply_scale((2.5, 1.2, tall))
    body = trimesh.boolean.union([body, leaf.apply_translation((*leaf_at, 1.0))], engine='manifold')
    if claw:
        post = trimesh.creation.cylinder(radius=0.35, height=1.2, sections=48).apply_translation((4, 2, 1.4))
        body = trimesh.boolean.union([body, post], engine='manifold')
    if groove:
        cut = trimesh.creation.box((5, 0.3, 0.6)).apply_translation((2, -2.5, 1.0))
        body = trimesh.boolean.difference([body, cut], engine='manifold')
    return body


TOWARDS = (0.2, -0.3, 1.0)
original = plate()


def local(ours) -> dict:
    ours = ours.copy().apply_transform(rotation_matrix(0.4, (1, 2, 3)))
    ours.apply_transform(R.align(ours, original)[1])
    return R.local_miss(ours, original, TOWARDS)


skin = plate()
skin.vertices = skin.vertices + 0.05 * skin.vertex_normals
for name, copy in (('itself', plate()), ('1 % bigger', plate().apply_scale(1.01)), ('0.05 skin', skin)):
    said = local(copy)
    assert said['area_mm2'] <= R.LOCAL_AREA, (name, said)

for name, faulty in (('claw gone', plate(claw=False)), ('line gone', plate(groove=False)),
                     ('leaf moved 1 mm', plate(leaf_at=(-2.0, 0.0))), ('leaf 30 % shallower', plate(tall=0.42))):
    said = local(faulty)
    assert said['area_mm2'] > R.LOCAL_AREA, (name, said)

claw = local(plate(claw=False))
assert np.linalg.norm(np.array(claw['at'])[:2] - (4, 2)) < 1.0, claw                    # it says where
print('ok')
