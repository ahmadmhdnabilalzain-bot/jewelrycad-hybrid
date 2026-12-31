"""A short neck under the 0.5 mm a casting service takes is told, though neither side covers the area a thin place
needs; the rule that finds it finds nothing on a tip, a knife edge or an engraved line.

    uv run python test_neck.py
"""
import manifold3d as m3d
import numpy as np

import castability
import seats


def cube(x, y, z, at=(0, 0, 0)):
    return m3d.Manifold.cube((x, y, z), True).translate(at)


def told(solid) -> tuple[list, list]:
    """(the report's risky lines, what the neck rule found)."""
    found, rule = [], castability.neck_patches

    def spy(*args, **kw):
        found[:] = rule(*args, **kw)
        return found
    castability.neck_patches = spy
    try:
        rep, _ = castability.analyse(seats.manifold_to_trimesh(solid).triangles, kind='pendant', scale=1.0)
    finally:
        castability.neck_patches = rule
    return rep['risky'], [round(mm, 2) for _, mm in found]


def test_a_short_neck_is_told_with_its_thickness_and_place():
    """.35 thick, .8 wide, .3 long between two blocks: .24 mm2 a side."""
    bar = cube(2, 2, 2, (-1.15, 0, 0)) + cube(2, 2, 2, (1.15, 0, 0)) + cube(.4, .8, .35)
    said, found = told(bar)
    assert found == [.35] and any('0.35 mm at [' in line for line in said), (found, said)


def test_a_pointed_tip_a_knife_edge_and_an_engraved_line_are_no_neck():
    """The knife's 30 degree edge is told as a blade by thin_patches already; the neck rule adds nothing."""
    base = cube(3, 3, 1.0, (0, 0, -.5))
    tip = base + m3d.Manifold.cylinder(1.5, .6, 0.0, 96)
    edge = m3d.CrossSection([[(0, 0), (np.tan(np.radians(30)), 1.0), (0, 1.0)]]).extrude(1.5)
    knife = base + edge.rotate((90, 0, 0)).translate((0, .75, 0)).mirror((0, 0, 1)).translate((0, 0, 1.0))
    engraved = cube(4, 4, 1.0) - cube(.2, 5, .4, (0, 0, .5))
    for name, solid in (('tip', tip), ('knife edge', knife), ('engraved line', engraved)):
        said, found = told(solid)
        assert not found, (name, found)
        assert name == 'knife edge' or not [line for line in said if 'narrow gap' not in line], (name, said)


def test_a_true_wall_under_a_quarter_is_said_with_its_place_and_an_edge_is_not():
    web = cube(2, 2, 2, (-1.6, 0, 0)) + cube(2, 2, 2, (1.6, 0, 0)) + cube(1.4, 1.2, .2)
    said = [line for line in told(web)[0] if 'walls under 0.25 mm' in line]
    assert not said, said      # over .25 mm2 it is refused now: test_true_walls
    said = [line for line in told(cube(2, 2, 2, (-1.1, 0, 0)) + cube(2, 2, 2, (1.1, 0, 0)) + cube(.4, .4, .2))[0]
            if 'walls under 0.25 mm' in line]
    assert len(said) == 1 and '0.20 mm over' in said[0] and ' at [' in said[0], said
    edge = m3d.CrossSection([[(0, 0), (np.tan(np.radians(30)), 1.0), (0, 1.0)]]).extrude(1.5)
    knife = cube(3, 3, 1.0, (0, 0, -.5)) + edge.rotate((90, 0, 0)).translate((0, .75, 0)).mirror((0, 0, 1)).translate((0, 0, 1.0))
    assert not [line for line in told(knife)[0] if 'walls under' in line]


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
