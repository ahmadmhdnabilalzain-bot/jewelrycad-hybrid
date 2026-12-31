"""Metal that only just breaks a face: named with its place.  python -P test_stray.py  (from engine/bench)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manifold3d as m3d
import numpy as np

import seats
from bench import stray


def plate():
    return m3d.Manifold.cube([8.0, 6.0, 1.2], True)                          # top face at z = 0.6


def wire(tip, proud, tilt=8.0, r=0.4, length=2.5):
    """A round wire under the top face, its end at `tip` rising `tilt` degrees so that it breaks through by `proud`."""
    rod = m3d.Manifold.cylinder(length, r, circular_segments=48).rotate([0, 90 - tilt, 0])
    end = rod.to_mesh().vert_properties[:, :3]
    return rod.translate([tip - end[:, 0].max(), 0, 0.6 + proud - end[:, 2].max()])


def said(solid):
    return stray.check(seats.manifold_to_trimesh(solid))


def test_a_wire_end_that_just_breaks_the_face_is_named_with_its_place():
    lines = said(plate() + wire(1.0, 0.05))
    assert len(lines) == 1 and 'proud' in lines[0], lines
    at = np.array(stray.places(seats.manifold_to_trimesh(plate() + wire(1.0, 0.05)))[0]['at'])
    assert np.linalg.norm(at - [0.8, 0, 0.62]) < 0.6, at


def test_wanted_detail_is_not_named():
    bead = m3d.Manifold.sphere(0.25, 48).translate([1.0, 0, 0.6])            # a pave bead, half sunk
    boss = m3d.Manifold.cylinder(0.3, 0.5, circular_segments=48).translate([-2.0, 0, 0.6])
    ring = seats.trimesh_to_manifold(__import__('trimesh').creation.torus(8.0, 0.8, 128, 48))
    for solid in (plate(), plate() + bead, plate() + boss, ring):
        assert said(solid) == [], said(solid)


def test_the_sign_off_tells_it_as_a_note_and_refuses_nothing_for_it():
    from bench import checklist, test_sign_off_written as written
    order = checklist.Order('pendant', length_mm=8)
    rep, _ = written.sheet(plate() + wire(1.0, 0.05), order)
    assert any(n.startswith('stray metal') for n in rep['notes']), rep['notes']
    assert not any('stray' in line for line in (*rep['failing'], *rep['remarks'])), rep['failing']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
