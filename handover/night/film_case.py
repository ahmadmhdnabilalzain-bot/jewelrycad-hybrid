"""For the casting session: the flow reading takes a hollow with a very thin film across it for solid.

    PYTHONPATH=engine uv run --no-sync python handover/night/film_case.py

A box shell open on both sides, with and without a 0.005 mm film across the hollow. Seen 2026-12-31: with the film,
`analyse(...)['checks']['flow']` names a rod mass 3.0 mm thick at about [0.1, 1.0, 0.3], in the empty hollow, and counts
21 abrupt thick-to-thin steps; the twin has neither. A film of 0.012 mm reads like the twin. The film itself is told by
place (`castability.paper_skins`), and 0.02 and 0.05 mm are refused by the thickness check. Not a test: it prints.
"""
import manifold3d as m3d
import numpy as np
import trimesh

import castability


def hollow(film: float) -> trimesh.Trimesh:
    box = lambda x, y, z, at=(0, 0, 0): m3d.Manifold.cube((x, y, z), True).translate(at)
    man = box(8, 8, 5) - box(6, 6, 3.6) - box(5, 5, 3, (0, 0, -2.5)) - box(3, 3, 3, (0, 0, 2.5))
    if film:
        man += box(6.2, 6.2, film, (0, 0, 0.3))
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts))


if __name__ == '__main__':
    for film in (0, 0.005):
        report, _ = castability.analyse(hollow(film).triangles, kind='pendant', karat=18, scale=1.0)
        flow = report['checks']['flow']
        print('film', film, flow['reasons'], [(k['mass_thickness_mm'], k['centre']) for k in flow['isolated_masses']])
