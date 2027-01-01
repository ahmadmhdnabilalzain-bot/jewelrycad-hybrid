"""The wall line says the thinnest metal there is: a wall that faces along the finger (beside a passage) is not seen
by rays from the finger, and the line said 1 mm and more over a .6 one (rehearsal_r1's knob foot).

    uv run python test_wall_said.py
"""
import manifold3d as m3d

import final_check as F
import seats


def ring(beside: float | None):
    """A band 3.6 thick and 4 wide; a tunnel runs round a third of it, `beside` mm under one side face."""
    def tube(r_out, r_in, h, y):
        t = m3d.Manifold.cylinder(h, r_out, r_out, 360) - m3d.Manifold.cylinder(h, r_in, r_in, 360)
        return t.translate((0, 0, -h / 2)).rotate((90, 0, 0)).translate((0, y, 0))
    band = tube(12.2, 8.6, 4.0, 0)
    if beside is None:
        return seats.manifold_to_trimesh(band)
    tunnel = tube(11.0, 9.8, 1.4, 2.0 - beside - .7) ^ m3d.Manifold.cube((30, 10, 12), True).translate((0, 0, -14))
    drain = m3d.Manifold.cylinder(3.1, .5, .5, 48).translate((0, 1.3 - beside, -13.6))    # open, as a passage is
    return seats.manifold_to_trimesh(band - tunnel - drain)


def said(beside: float) -> str:
    m = ring(beside)
    return F.check_wall(m, F.Expected('ring', 1, 17.2)).reason


def test_the_line_names_the_wall_beside_a_passage():
    line = said(.6)
    assert '0.60 mm straight across at [' in line, line


def test_the_line_adds_nothing_where_no_wall_is_thinner():
    line = said(1.3)
    assert 'straight across' not in line, line


def test_the_line_names_a_small_thin_place():
    """A bore .6 under a face, .14 long: under .25 mm2 of faces, both sides, as round a casting passage's mouth."""
    band = ring(None)
    bore = m3d.Manifold.cylinder(.14, 1.0, 1.0, 180, center=True).rotate((0, 90, 0)).translate((0, 2.0 - .6 - 1.0, -10.4))
    drain = m3d.Manifold.cylinder(2.4, .3, .3, 48).translate((0, 2.0 - .6 - 1.0, -10.4))         # out to the finger
    m = seats.manifold_to_trimesh(m3d.Manifold(m3d.Mesh(vert_properties=band.vertices.astype('float32'),
                                                       tri_verts=band.faces.astype('uint32'))) - bore - drain)
    line = F.check_wall(m, F.Expected('ring', 1, 17.2)).reason
    assert '0.6' in line.split('straight across at')[0][-12:], line


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
