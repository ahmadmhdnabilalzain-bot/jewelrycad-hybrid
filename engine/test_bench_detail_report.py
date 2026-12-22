"""bench.detail_report: python engine/test_bench_detail_report.py (from the repo root)."""
import manifold3d as m3d
import numpy as np
import trimesh

import detail_metrics as DM
from bench import detail_report

BUMP = np.array([0.0, 0.0, 4.0])   # middle of the coarse bead on the second casting
BUMP_R = 0.8


def ball(radius, subdivisions, at=(0, 0, 0)):
    out = trimesh.creation.icosphere(subdivisions=subdivisions, radius=radius)
    out.apply_translation(at)
    return out


def union(a, b):
    solids = [m3d.Manifold(m3d.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
              for m in (a, b)]
    out = (solids[0] + solids[1]).to_mesh()
    return trimesh.Trimesh(out.vert_properties[:, :3], out.tri_verts)


def two_castings():
    """A fine ball, and beside it a fine ball carrying one coarse bead on top, and a loose triangle."""
    fine = ball(5.0, 6, at=(-15, 0, 0))
    spoiled = union(ball(4.0, 6), ball(BUMP_R, 2, at=BUMP))
    speck = trimesh.Trimesh([[30, 0, 0], [30.1, 0, 0], [30, 0.1, 0]], [[0, 1, 2]])
    return trimesh.util.concatenate([fine, spoiled, speck])


def test_the_report_names_the_coarse_casting_and_the_place_on_it():
    mesh = two_castings()
    r = detail_report.report(mesh)
    assert r.debris >= 1 and len(r.castings) == 2          # the triangle (and any splinter of the union)
    fine, spoiled = r.castings                               # largest first
    assert fine.centre[0] < -10 and not fine.gate_lines and not fine.grades
    assert spoiled.gate_lines and spoiled.closed
    grades = {g.name: g for g in spoiled.grades}
    assert {'edge', 'turn'} <= set(grades)
    for g in grades.values():
        assert g.value > g.bar and g.spots
        place = g.spots[0]
        assert place.local > g.bar and place.over > 0
        assert np.linalg.norm(np.array(place.where) - BUMP) < BUMP_R * 1.05, (g.name, place)
    assert grades['edge'].bar == DM.PRINTER['detail_edge_mm'] and grades['turn'].bar == DM.PRINTER['turn_deg']
    said = detail_report.text(r)
    assert 'casting 1: pass' in said and 'casting 2: FAIL' in said and 'turn: ' in said
    assert not detail_report.passed(r)


def test_the_places_are_read_from_the_pairs_the_gate_grades():
    mesh = union(ball(4.0, 6), ball(BUMP_R, 2, at=BUMP))
    measured, pairs = DM.measure(mesh), DM.graded_pairs(mesh)
    for name, (value, _, _) in detail_report.READ.items():
        points, values = pairs[name]
        assert len(points) == len(values)
        assert abs(np.percentile(values, DM.GRADE_PCT) - value(measured)) <= 0.0051, name


def test_a_chord_failure_gets_its_own_places():
    at = np.array([20.0, 0.0, 0.0])
    casting, = detail_report.report(ball(4.0, 2, at=at)).castings
    chord = next(g for g in casting.grades if g.name == 'chord')
    assert chord.value > chord.bar == DM.PRINTER['chord_um']
    for place in chord.spots:
        assert place.local > chord.bar
        assert 3.5 < np.linalg.norm(np.array(place.where) - at) <= 4.0, place    # on the ball's skin


def test_a_fine_mesh_passes():
    r = detail_report.report(ball(5.0, 6))
    assert detail_report.passed(r) and 'FAIL' not in detail_report.text(r)


if __name__ == '__main__':
    test_the_report_names_the_coarse_casting_and_the_place_on_it()
    test_the_places_are_read_from_the_pairs_the_gate_grades()
    test_a_chord_failure_gets_its_own_places()
    test_a_fine_mesh_passes()
    print('ok')
