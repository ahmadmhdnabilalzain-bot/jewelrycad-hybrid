"""bench/facets.py: which facets the turn check means.  python engine/test_bench_facets.py"""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench import facets


def ball(segments: int) -> trimesh.Trimesh:
    return trimesh.creation.uv_sphere(radius=4.0, count=[segments, segments])


def test_a_fine_ball_has_nothing_to_report():
    r = facets.report(ball(160))
    assert r['turn_p95_deg'] <= r['bar_deg'] and r['share_over'] == 0 and r['places'] == [], r


def test_a_coarse_ball_is_deep_all_over():
    r = facets.report(ball(24))
    assert r['turn_p95_deg'] > r['bar_deg'] and r['share_deep'] > .7 and len(r['places']) == 5, r


def test_the_places_lead_to_the_coarse_half():
    fine, coarse = ball(160), ball(24).apply_translation((20, 0, 0))
    r = facets.report(trimesh.util.concatenate([fine, coarse]))
    assert all(np.linalg.norm(np.subtract(p['at'], (20, 0, 0))) < 5 for p in r['places']) and r['places'], r


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
