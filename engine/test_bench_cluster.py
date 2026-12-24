"""bench/cluster.py: a flower read back from the pixels a known camera gives it.  python engine/test_bench_cluster.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench import camera, cluster


def _view() -> camera.Camera:
    """A three-quarter view like a catalogue photo's."""
    back = np.array([0.45, 0.6, 0.66])
    back /= np.linalg.norm(back)
    right = np.cross([0.0, 0.0, 1.0], back)
    right /= np.linalg.norm(right)
    rot = np.stack([right, np.cross(back, right), back])
    return camera.Camera(rot, dist=200.0, focal=18000.0, cx=1000.0, cy=1000.0, width=2000, height=2000)


TRUE = cluster.Flower(np.array([0.1, 0.0, 12.3]), np.array([0.0, 0.0, 1.0]), 1.6, 30.0, 0.4, 0.0)


def test_reads_back_place_pitch_turn_and_lift() -> None:
    cam = _view()
    px = cam.project(TRUE.places())[0]
    fit = cluster.fit_flower(cam, px[0], px[[4, 1, 6, 2, 5, 3]])          # the petals in any order
    assert abs(fit.pitch - 1.6) < 0.05 and abs(fit.lift - 0.4) < 0.08, fit
    assert abs(fit.turn_deg - 30.0) < 2.0 and np.linalg.norm(fit.centre - TRUE.centre) < 0.15, fit
    assert fit.rms_px < 1.0, fit


def test_refuses_readings_that_are_no_flower() -> None:
    cam = _view()
    px = cam.project(TRUE.places())[0]
    px[3] += 60.0
    for petals in (px[1:], px[1:6]):
        try:
            cluster.fit_flower(cam, px[0], petals)
        except ValueError as error:
            assert 'fit_flower' in str(error)
        else:
            raise AssertionError('a misread flower was accepted')


def test_a_flat_flower_of_eight_off_any_finger_is_fitted() -> None:
    cam = _view()
    centre, pitch = np.array([3.0, 2.0, 0.5]), 2.0
    a = np.radians(20 + 45.0 * np.arange(8))
    ring = centre + pitch * np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    px = cam.project(np.vstack([centre, ring]))[0]
    fit = cluster.fit_flower(cam, px[0], px[1:], height_guess=0.0, pitch_guess=2.0, ring=False)
    assert fit.places().shape == (9, 3) and fit.rms_px < 1.0, fit
    assert np.linalg.norm(cam.project(fit.places()[0])[0] - px[0]) < 1.0 and abs(fit.pitch - 2.0) < .15, fit


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
