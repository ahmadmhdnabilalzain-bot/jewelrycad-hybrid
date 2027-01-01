"""A plain polished band shows ripple in its reflection: the sign-off measures the faces the builder declares plain."""
import sys
import tempfile
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import seats
import trimesh
from cad import shanks
from cad.freeform_types import FingerHole
from shapely.geometry import Polygon

from bench import checklist, ripple

R_IN = 17.35 / 2


def _waved(peak_mm: float, inner: bool = False) -> trimesh.Trimesh:
    ring = trimesh.creation.annulus(R_IN, R_IN + 1.7, 3.0, sections=720).subdivide_to_size(0.2)
    v = np.array(ring.vertices)
    r = np.hypot(v[:, 0], v[:, 1])
    face = r < R_IN + 0.01 if inner else r > R_IN + 1.69
    v[:, :2] *= ((r + face * peak_mm / 2 * np.sin(33 * np.arctan2(v[:, 1], v[:, 0]))) / r)[:, None]
    ring = trimesh.Trimesh(v, ring.faces)
    ring.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))     # bore along Y
    return ring


def test_honest_plain_bands_are_within_the_limit():
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        tapered = shanks.build(shanks.ShankParams(style='plain', id_mm=17.35, profile='comfort', width_bottom=2.2,
                                                  thickness_bottom=1.7, width_top=4.0, thickness_top=2.2))[0]
    hole = FingerHole(17.35)
    frame = seats.frame_at(hole.centre, hole.axis)[:3]
    comfort = seats.manifold_to_trimesh(seats.cq_to_manifold(tapered.shape, 0.005, 0.05).transform(frame))
    for name, mesh in (('flat', _waved(0.0)), ('tapered comfort', comfort)):
        worst = ripple.measure(mesh, 120.0)
        print(name, worst)
        assert worst is not None and worst < 0.02, (name, worst)


def _open_behind(peak_mm: float, half_gap_deg: float = 12.0) -> trimesh.Trimesh:
    """_waved with the bottom of the hoop cut away: a toe ring open behind."""
    ring = _waved(peak_mm)
    far = 3 * R_IN
    half = far * np.tan(np.radians(half_gap_deg))
    wedge = trimesh.creation.extrude_polygon(Polygon([(0, 0), (-half, -far), (half, -far)]), 10.0)
    wedge.apply_translation((0, 0, -5.0))
    wedge.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))     # (x, y) -> (x, z)
    return trimesh.boolean.difference([ring, wedge], engine='manifold')


def test_a_band_open_behind_is_measured_either_side_of_its_opening():
    honest = _open_behind(0.0)
    assert ripple.measure(honest, 150.0) is None, 'read as a closed band it has no arc through the bottom'
    worst = ripple.measure(honest, 150.0, open_behind=True)
    assert worst is not None and worst < 0.02, worst
    assert ripple.measure(_open_behind(0.1), 150.0, open_behind=True) > ripple.LIMIT_MM
    assert ripple.measure(_open_behind(0.0, 60.0), 150.0, open_behind=True) is None, 'that is no band open behind'
    assert ripple.off_section(honest, 150.0, ((0.0, 1.7), (180.0, 1.7)), open_behind=True) < 0.005
    closed = _waved(0.05)                                   # open_behind changes nothing on a band with its bottom
    assert ripple.measure(closed, 120.0, open_behind=True) == ripple.measure(closed, 120.0)


def test_ripple_on_a_declared_plain_face_is_caught_outside_and_inside():
    for peak in (0.05, 0.1, 0.2):
        for inner in (False, True):
            worst = ripple.measure(_waved(peak, inner), 120.0)
            assert worst > ripple.LIMIT_MM, (peak, inner, worst)


def test_the_sign_off_stops_a_rippled_plain_band_and_says_when_none_was_declared():
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_waved(0.05), [], checklist.Order('ring', inner_diameter_mm=17.25, plain_arc_deg=120.0),
                                 out, photo_stones=[])
        assert not rep['castable'] and any('ripple' in line for line in rep['failing']), rep['failing']
        unsaid = checklist.sign_off(_waved(0.05), [], checklist.Order('ring', inner_diameter_mm=17.25), out,
                                    photo_stones=[])
        assert any('ripple not measured' in line for line in unsaid['notes']), unsaid['notes']


def test_a_long_wave_is_caught_against_the_declared_section():
    """A wave longer than a third of the arc is form, not ripple: only the section the band was meant to have shows it.
    Planted: 0.1 mm, one period over three quarters of the declared arc (over half it, ripple reads 0.030: the limit)."""
    ring = _waved(0.0)
    v = np.array(ring.vertices)
    theta, r = np.arctan2(v[:, 0], -v[:, 2]), np.hypot(v[:, 0], v[:, 2])
    on = (np.abs(theta) < np.radians(90)) & (r > R_IN + 1.69)
    v[:, [0, 2]] *= ((r + on * 0.05 * np.sin(2 * theta)) / r)[:, None]
    waved = trimesh.Trimesh(v, ring.faces)
    assert ripple.measure(waved, 120.0) <= ripple.LIMIT_MM, 'ripple alone would catch it: the test says nothing'
    section = ((0.0, 1.7), (180.0, 1.7))
    assert ripple.off_section(_waved(0.0), 120.0, section) < 0.005
    order = checklist.Order('ring', inner_diameter_mm=17.25, plain_arc_deg=120.0, plain_section=section)
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(waved, [], order, out, photo_stones=[])
        assert any('declared section' in line for line in rep['failing']), rep['failing']


def test_a_band_the_reading_calls_plain_must_declare_its_arc():
    """A note guards nothing: where the reading names a plain band, saying no arc is an open line at sign-off."""
    plain = [{'name': 'shank.plain', 'technique': 'plain'}]
    with tempfile.TemporaryDirectory() as out:
        unsaid = checklist.sign_off(_waved(0.05), [], checklist.Order('ring', inner_diameter_mm=17.25), out,
                                    photo_stones=[], elements=plain)
        assert not unsaid['castable'] and any('plain_arc_deg' in line for line in unsaid['failing']), unsaid['failing']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
