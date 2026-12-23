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


def plate(leaf_at=(-3.0, 0.0), tall=0.6, claw=True, groove=True, fine=True, soft=0.0) -> trimesh.Trimesh:
    """A 16 x 10 plate with a leaf, a claw and an engraved line on the face the camera sees."""
    body = trimesh.creation.box((16, 10, 2))
    if soft:                                                            # the same plate, its edges rounded
        ball = trimesh.creation.icosphere(subdivisions=4, radius=soft)
        body = trimesh.util.concatenate([ball.copy().apply_translation((x * (8 - soft), y * (5 - soft), z * (1 - soft)))
                                         for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]).convex_hull
    leaf = trimesh.creation.icosphere(subdivisions=4, radius=1.0).apply_scale((2.5, 1.2, tall))
    body = trimesh.boolean.union([body, leaf.apply_translation((*leaf_at, 1.0))], engine='manifold')
    if claw:
        post = trimesh.creation.cylinder(radius=0.35, height=1.2, sections=48).apply_translation((4, 2, 1.4))
        body = trimesh.boolean.union([body, post], engine='manifold')
    if groove:
        cut = trimesh.creation.box((5, 0.3, 0.6)).apply_translation((2, -2.5, 1.0))
        body = trimesh.boolean.difference([body, cut], engine='manifold')
    if fine:                                                            # a fine line, 0.2 wide and 0.2 deep
        cut = trimesh.creation.box((5, 0.2, 0.4)).apply_translation((-3, 3, 1.0))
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

# line 9: what lies too shallow or too narrow for line 8
for name, copy in (('itself', plate()), ('1 % bigger', plate().apply_scale(1.01)), ('0.05 skin', skin),
                   ('edges 0.05 rounded', plate(soft=0.05))):
    said = local(copy)['fine']
    assert said['area_mm2'] <= R.FINE_AREA, (name, said)
for name, faulty in (('fine line gone', plate(fine=False)), ('edges softened 0.3', plate(soft=0.3))):
    said = local(faulty)['fine']
    assert said['area_mm2'] > R.FINE_AREA, (name, said)

# an even skin on a ring is not a size: scaled away it would double the error on the inner face
ring = trimesh.creation.annulus(r_min=9.0, r_max=10.5, height=5, sections=360)
thick = ring.subdivide().subdivide().copy()
thick.vertices = thick.vertices + 0.05 * thick.vertex_normals
said = R.local_miss(thick, ring, (0.5, 0.2, 1.0))['fine']
assert said['area_mm2'] <= R.FINE_AREA, said
left = lambda skin: np.median(R.distances(R._points(R._unsized(thick, ring, skin), 2000, 3)[0], ring))
assert left(R.FINE_SKIN) < 0.01 < 0.03 < left(0.0), (left(R.FINE_SKIN), left(0.0))       # fitted and taken out

# every patch over the limit is listed, and whether the picture could have shown how far off it is
said = local(plate(claw=False, groove=False))
assert len(said['patches']) >= 2 and {p['off'] for p in said['patches']} <= {'across the picture', 'along the line of sight'}, said
sunk = plate(tall=0.2)                                                  # lower, seen from nearly straight above
assert local(sunk)['patches'][0]['off'] == 'along the line of sight'

claw = local(plate(claw=False))
assert np.linalg.norm(np.array(claw['at'])[:2] - (4, 2)) < 1.0, claw                    # it says where
print('ok')
