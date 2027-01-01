"""A skin under SEAM_MM is no metal for the flow sums: a hollow with a .005 film across it flows like the same hollow
without (handover/night/film_case.py's case). The film is still told as paper metal.

    uv run python test_paper_flow.py
"""
import manifold3d as m3d

import castability
import seats


def hollow(film: float):
    def box(x, y, z, at=(0, 0, 0)):
        return m3d.Manifold.cube((x, y, z), True).translate(at)
    solid = box(8, 8, 5) - box(6, 6, 3.6) - box(5, 5, 3, (0, 0, -2.5)) - box(3, 3, 3, (0, 0, 2.5))
    if film:
        solid += box(6.2, 6.2, film, (0, 0, .3))
    return seats.manifold_to_trimesh(solid).triangles


def test_a_film_across_a_hollow_is_no_mass_and_no_step():
    plain, filmed = (castability.analyse(hollow(f), kind='pendant', scale=1.0)[0] for f in (0, .005))
    was, is_ = plain['checks']['flow'], filmed['checks']['flow']
    assert is_['reasons'] == was['reasons'], (was['reasons'], is_['reasons'])
    assert max(m['mass_thickness_mm'] for m in is_['isolated_masses']) < 1.5, is_['isolated_masses']
    assert any('film or flap' in line for line in filmed['risky']), filmed['risky']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
