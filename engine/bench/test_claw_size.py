"""A claw is measured twice: its shaft, and what the stone's seat leaves of it.

    PYTHONPATH=. uv run --no-sync python bench/test_claw_size.py        # from engine/, no pytest
"""
from __future__ import annotations

import tempfile

import manifold3d as m3d
import numpy as np
import trimesh

import export
from bench import checklist, claw_size

W = 5.5                                   # a square-cut stone's side, girdle at z = 0, table up


def _stone(setting='claws'):
    return export.Stone('princess', (W, W), (0.0, 0.0, 0.0), setting=setting)


def _mesh(man) -> trimesh.Trimesh:
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=True)


def _pads(thick, gap=0.03):
    """Four flat claws standing upright beside the stone, as a caster gets them."""
    out = m3d.Manifold()
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        pad = m3d.Manifold.cube((1.09, thick, 1.44), True).translate((x * 2.1, y * (W / 2 + gap + thick / 2), 0.42))
        out += pad
    return out


def _pins(d, at):
    """Four round claws of diameter d with domed tops, `at` from the middle on each axis."""
    out = m3d.Manifold()
    for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pin = m3d.Manifold.cylinder(2.3, d / 2, d / 2, 64).translate((0, 0, -1.3)) + \
            m3d.Manifold.sphere(d / 2, 64).translate((0, 0, 1.0))
        out += pin.translate((x * at, y * at, 0))
    return out


def test_a_flat_claw_beside_its_stone_is_read_across():
    for thick in (0.41, 0.55):
        rows = claw_size.read(_mesh(_pads(thick)), [_stone()])
        assert len(rows) == 4, rows
        assert all(abs(r['shaft'] - thick) < 0.02 for r in rows), rows


def test_a_seat_cut_into_a_claw_is_read_apart_from_its_shaft():
    body = export.gem_mesh(_stone())
    gem = m3d.Manifold(m3d.Mesh(np.asarray(body.vertices, np.float32), np.asarray(body.faces, np.uint32)))
    rows = claw_size.read(_mesh(_pins(0.9, W / 2 + 0.15) - gem), [_stone()])       # the stone bites 0.3 into each
    assert len(rows) == 4, rows
    for r in rows:
        assert abs(r['shaft'] - 0.9) < 0.03 and abs(r['notch'] - 0.6) < 0.05, r


def _domes(d, rim_top):
    """Claws of diameter d whose tops show over a rim that stands higher than the girdle, all round the stone."""
    rim = m3d.Manifold.cube((10, 10, rim_top + 1.0), True).translate((0, 0, (rim_top - 1.0) / 2)) - \
        m3d.Manifold.cube((W + 0.06, W + 0.06, 9), True)
    return rim + _pins(d, W / 2 + d / 2 + 0.05)


def test_a_claw_that_rises_out_of_a_high_rim_is_read_at_its_widest_and_never_dropped():
    rows = claw_size.read(_mesh(_domes(0.9, 0.9)), [_stone()])           # 0.55 of each dome shows
    assert len(rows) == 4 and all(r['emerges'] and r['shaft'] > 0.85 for r in rows), rows
    _, said = claw_size.judge(_mesh(_domes(0.9, 1.3)), [_stone()], 18)       # 0.15 shows: 0.67 across at its foot
    assert said == [], said
    _, said = claw_size.judge(_mesh(_domes(0.6, 1.2)), [_stone()], 18)       # 0.45 across where it shows: says so
    assert len(said) == 1 and 'showing' in said[0] and 'RISKY' not in said[0], said
    _, said = claw_size.judge(_mesh(_domes(0.9, 1.4)), [_stone()], 18)       # 0.05 shows: no claw found, and that is said
    assert len(said) == 1 and 'not read' in said[0], said


def test_one_claw_read_on_a_stone_is_a_stone_not_read():
    one = m3d.Manifold.cube((1.09, 0.55, 1.44), True).translate((2.1, W / 2 + 0.305, 0.42))
    _, said = claw_size.judge(_mesh(one), [_stone()], 18)
    assert len(said) == 1 and 'not read' in said[0], said


def test_the_remarks_say_shaft_notch_and_what_could_not_be_read():
    refused, said = claw_size.judge(_mesh(_pads(0.47)), [_stone()], 18)
    assert refused == [] and len(said) == 1 and 'CD-034' in said[0] and 'RISKY' not in said[0], said
    assert claw_size.judge(_mesh(_pads(0.55)), [_stone()], 18) == ([], [])
    _, said = claw_size.judge(_mesh(m3d.Manifold.cube((9, 9, 0.5), True).translate((0, 0, -3))), [_stone()], 18)
    assert len(said) == 1 and 'not read' in said[0], said
    assert claw_size.judge(_mesh(_pads(0.41)), [_stone('pave')], 18) == ([], [])     # beads keep their own floor


def test_a_shaft_under_the_floor_of_its_karat_refuses():
    for karat in (14, 18):
        refused, said = claw_size.judge(_mesh(_pads(0.44)), [_stone()], karat)
        assert len(refused) == 1 and '0.44 mm' in refused[0] and 'CD-033' in refused[0] and said == [], (refused, said)
        refused, said = claw_size.judge(_mesh(_pads(0.46)), [_stone()], karat)
        assert refused == [] and len(said) == 1 and '0.46 mm' in said[0], (refused, said)
    for karat, floor, row in ((21, 0.52, 'min.prong.21k.derived'), (22, 0.55, 'min.prong.22k.derived')):
        refused, _ = claw_size.judge(_mesh(_pads(floor - 0.01)), [_stone()], karat)
        assert len(refused) == 1 and row in refused[0], (karat, refused)
        assert claw_size.judge(_mesh(_pads(floor + 0.01)), [_stone()], karat) == ([], [])
    refused, said = claw_size.judge(_mesh(_pads(0.41)), [_stone()], 9)                # no row: told only
    assert refused == [] and len(said) == 1 and '0.41 mm' in said[0] and 'no row' in said[0], (refused, said)


def test_a_dome_that_only_shows_over_its_rim_is_never_refused():
    for karat in (18, 22):
        refused, said = claw_size.judge(_mesh(_domes(0.6, 1.2)), [_stone()], karat)   # 0.45 or so showing
        assert refused == [] and len(said) == 1 and 'showing' in said[0], (refused, said)


def test_the_sign_off_refuses_it_on_the_written_file():
    plate = m3d.Manifold.cube((10, 10, 1.0), True).translate((0, 0, -2.0 - 0.5))
    feet = m3d.Manifold.cube((9, 9, 1.8), True).translate((0, 0, -1.3)) - m3d.Manifold.cube((5.56, 9.1, 3), True)
    metal = _mesh(plate + feet + _pads(0.41) + m3d.Manifold.cube((9, 0.7, 2.0), True).translate((0, 3.55, -1.6))
                  + m3d.Manifold.cube((9, 0.7, 2.0), True).translate((0, -3.55, -1.6)))
    order = checklist.Order('pendant', karat='18k', design='claws', bail=checklist.Bail((0, 4, 0), 'Z', 1.0))
    with tempfile.TemporaryDirectory() as folder:
        signed = checklist.sign_off(metal, [_stone()], order, folder, photo_stones=[])
    said = [f for f in signed['failing'] if 'claw shaft' in f]
    assert len(said) == 1 and '0.41 mm' in said[0] and not signed['castable'], signed['failing']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
