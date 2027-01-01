"""True walls (faces within 20 degrees of parallel) under .25 mm, .20 at a stone's rim, are refused from .25 mm2 of
faces added up over the piece; below that they are said.

    uv run python test_true_walls.py
"""
import manifold3d as m3d
import numpy as np

import castability
import export
import seats


def cube(x, y, z, at=(0, 0, 0)):
    return m3d.Manifold.cube((x, y, z), True).translate(at)


def ball(d, at):
    return m3d.Manifold.sphere(d / 2, 64).translate(at)


def read(solid, stones=()) -> tuple[bool, list, list]:
    """(refused for its true walls, the thickness reasons about them, the risky lines about them)."""
    rep, _ = castability.analyse(seats.manifold_to_trimesh(solid).triangles, kind='pendant', scale=1.0, stones=stones)
    thick = rep['checks']['thickness']
    why = [line for line in thick['reasons'] if line.startswith('walls under')]
    said = [line for line in rep['risky'] if 'walls under' in line]
    assert not why or thick['verdict'] == 'fail', thick
    return bool(why), why, said


def fins(t, n):
    """n short walls t thick on a bar, .2 mm2 of faces each (under .25 alone), .6 apart."""
    out = cube(.6 * n + 1, 2, 1, (0, 0, -.5))
    for i in range(n):
        out += cube(t, .4, .26, (.6 * (i - (n - 1) / 2), 0, .12))
    return out


def web(t):
    return cube(2, 2, 2, (-1.6, 0, 0)) + cube(2, 2, 2, (1.6, 0, 0)) + cube(1.4, 1.2, t)


def rim(t):
    """A cup rim t thick standing .5 above the girdle of a 2 mm stone."""
    ring = m3d.Manifold.cylinder(.6, 1.0 + t, 1.0 + t, 160) - m3d.Manifold.cylinder(1.0, 1.0, 1.0, 160).translate((0, 0, -.2))
    return ring.translate((0, 0, -.1)) + cube(4, 4, 1.0, (0, 0, -.55))


STONE = [export.Stone('round', (2.0,), (0, 0, 0), (0, 0, 1))]


def test_a_rim_of_018_repeated_30_times_is_refused_by_its_sum():
    refused, why, _ = read(fins(.18, 30))
    assert refused and 30 <= int(why[0].split(' place')[0].split()[-1]) <= 36 and '0.18 mm' in why[0] and ' at [' in why[0] and 'thicken' in why[0], why
    refused, _, said = read(fins(.18, 1))
    assert not refused and len(said) == 1 and '1 place,' in said[0], (refused, said)


def test_a_plain_wall_of_024_is_refused_and_025_passes():
    assert read(web(.24))[0]
    assert read(web(.25)) == (False, [], [])


def test_at_a_stones_rim_020_passes_and_018_is_refused():
    assert read(rim(.20), STONE) == (False, [], [])
    assert read(rim(.18), STONE)[0]
    assert read(rim(.20))[0], 'without a stone the same wall is a wall like any other'


def test_beads_milgrain_a_claw_tip_and_a_wedge_of_25_degrees_pass():
    base = cube(8, 3, 1.0, (0, 0, -.5))
    beads = base
    for i in range(20):
        beads += ball(.3, (.32 * (i - 9.5), 0, .1))
    bead = base + ball(.45, (0, 0, .2))
    claw = base + m3d.Manifold.cylinder(1.0, .35, .35, 64) + ball(.7, (0, 0, 1.0))
    edge = m3d.CrossSection([[(0, 0), (np.tan(np.radians(25)), 1.0), (0, 1.0)]]).extrude(2.0)
    wedge = base + edge.rotate((90, 0, 0)).translate((0, 1.0, 0)).mirror((0, 0, 1)).translate((0, 0, 1.0))
    for name, solid in (('milgrain', beads), ('bead', bead), ('claw', claw), ('wedge', wedge)):
        assert read(solid) == (False, [], []), name


def test_a_skin_of_002_is_seen_between_the_seam_and_the_film():
    """.015 to .03 was read by neither the film line nor the walls."""
    refused, why, _ = read(web(.02))
    assert refused and 'thinnest 0.02 mm' in why[0], why


def test_a_designer_files_own_wall_is_told_not_refused():
    rep, _ = castability.analyse(seats.manifold_to_trimesh(web(.2)).triangles, kind='pendant', scale=1.0,
                                 designer_file=True)
    assert not [line for line in rep['checks']['thickness']['reasons'] if line.startswith('walls under')]
    assert any('walls under' in line for line in rep['risky']), rep['risky']


def test_a_true_wall_under_a_quarter_is_said_with_its_place_and_an_edge_is_not():
    web2 = cube(2, 2, 2, (-1.6, 0, 0)) + cube(2, 2, 2, (1.6, 0, 0)) + cube(1.4, 1.2, .2)
    refused, _, said = read(web2)
    assert refused and not [line for line in said if 'walls under' in line], said      # over .25 mm2: refused, not said
    said = [line for line in read(cube(2, 2, 2, (-1.1, 0, 0)) + cube(2, 2, 2, (1.1, 0, 0)) + cube(.4, .4, .2))[2]
            if 'walls under 0.25 mm' in line]
    assert len(said) == 1 and '0.20 mm over' in said[0] and ' at [' in said[0], said
    edge = m3d.CrossSection([[(0, 0), (np.tan(np.radians(30)), 1.0), (0, 1.0)]]).extrude(1.5)
    knife = cube(3, 3, 1.0, (0, 0, -.5)) + edge.rotate((90, 0, 0)).translate((0, .75, 0)).mirror((0, 0, 1)).translate((0, 0, 1.0))
    assert not [line for line in read(knife)[2] if 'walls under' in line]


def test_a_step_that_stands_out_less_than_it_is_thick_is_no_wall_and_a_longer_lip_is():
    def lip(out, t):        # a lip t thick, 10 mm long, standing `out` from a block: the top of a channel's groove
        return cube(10, 2, 1) + cube(10, out + .5, t, (0, 1 + out / 2 - .25, .5 - t / 2))
    for out in (.06, .16):
        refused, why, said = read(lip(out, .18))
        assert not refused and not said, (out, why, said)
    for out in (.20, .40):
        refused, why, _ = read(lip(out, .18))
        assert refused and '0.18 mm' in why[0], (out, why)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
