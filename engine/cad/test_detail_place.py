"""The detail gate names a failure where that failure is.  python -P cad/test_detail_place.py  (from engine/)"""
import numpy as np
import trimesh

from cad import quality


def test_a_turn_failure_is_placed_at_the_turned_facets_and_not_at_the_coarsest_chord():
    """piece-2: "turn p95 5.75 over 5.0" named a smooth place at the back of a band. Here the coarsest chord is said to
    lie at the origin, and the only facets that turn sharply are a thin rod's, 45 mm away."""
    drum = trimesh.creation.cylinder(30.0, 3.0, sections=90)                 # flats far off the circle, 4 degrees apart
    rod = trimesh.creation.cylinder(0.7, 14.0, sections=24)                  # 15 degrees apart
    rod.apply_translation((45.0, 0, 0))
    was = quality.coarse_map
    quality.coarse_map = lambda mesh: (np.zeros((200, 3)), np.full(200, 18.0))
    try:
        said = quality.detail_check(trimesh.util.concatenate([drum, rod]))
    finally:
        quality.coarse_map = was
    turned = [r for r in said['rejects'] if 'turn' in r['what']]
    assert turned, said['failing']
    assert abs(turned[0]['where'][0] - 45.0) < 1.5 and 'chord' not in turned[0]['what'], turned[0]
    assert all(r['where'][0] == 0 for r in said['rejects'] if 'chord' in r['what'])


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
