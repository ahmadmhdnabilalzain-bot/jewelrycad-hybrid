"""A nick in a plain face is narrow and deep, and a jeweller sees it: depth counts, not only area."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import Delaunay

import seats
from bench import checklist, nicks, signet


def _plate(deep: float = 0.0, across: float = 0.3, bend: float = 0.0) -> trimesh.Trimesh:
    """A 4 x 4 x 1 mm plate of 0.04 mm facets with a pit `deep` and `across` in its top; bend: the top's dome, mm."""
    m = trimesh.creation.box((4, 4, 1))
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, 0.05, max_iter=20)
    m = trimesh.Trimesh(v, f)
    v = m.vertices.copy()
    top = v[:, 2] > .49
    r = np.hypot(v[:, 0], v[:, 1])
    v[top, 2] += bend * np.cos(v[top, 0] * np.pi / 4) * np.cos(v[top, 1] * np.pi / 4)
    v[top, 2] -= deep * np.clip(1 - (2 * r[top] / across) ** 2, 0, None)
    return trimesh.Trimesh(v, m.faces)


def test_planted_nicks_are_found_with_their_depth():
    for deep in (0.03, 0.055, 0.1):
        found = nicks.find(_plate(deep))
        assert len(found) == 1, (deep, found)
        assert abs(found[0]['depth_mm'] - deep) < 0.35 * deep, (deep, found)
        assert np.linalg.norm(found[0]['at'][:2]) < 0.1, found


def test_planted_nicks_are_found_however_the_piece_is_turned():
    for name, mesh, deep in (('plate', _plate(.03), .03), ('plate', _plate(.1), .1), ('narrow', _plate(.055, .2), .055),
                             ('wide', _plate(.055, .5), .055), ('bead', _pave_row(.055)[0], .055)):
        for turn in range(12):
            m = mesh.copy()
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(30 * turn + .3), (1, 2, 3)))
            found = nicks.find(m)
            assert len(found) == 1 and abs(found[0]['depth_mm'] - deep) < 0.35 * deep, (name, turn, found)


def test_plain_and_gently_waved_faces_have_none():
    assert nicks.find(_plate()) == []
    assert nicks.find(_plate(bend=0.15)) == []
    assert nicks.find(_plate(deep=0.05, across=2.0)) == []          # wide and shallow is a wave, bench.ripple's to judge
    assert nicks.find(trimesh.creation.icosphere(5, 2.0)) == []


def test_a_mark_of_one_lone_edge_is_read_wherever_the_piece_lies():
    """Its two ends are its whole spot, and half their distance rounds to a hair under it: the check crashed."""
    plate = _plate()
    sharp = lambda m: (m.face_adjacency_angles > np.radians(nicks.SHARP_DEG)).sum()
    v, ends = plate.vertices.copy(), plate.vertices[plate.edges_unique]
    on_top = plate.edges_unique[(ends[..., 2] > .49).all(1) & (np.abs(ends[..., :2]).max(axis=(1, 2)) < .6)]
    v[on_top[0], 2] -= .003
    assert sharp(trimesh.Trimesh(v, plate.faces)) == sharp(plate) + 1
    rng, met = np.random.default_rng(5), 0
    for _ in range(2000):                                          # about one place in a hundred rounds that way
        turn = trimesh.transformations.random_rotation_matrix(rng.random(3))[:3, :3]
        laid = v @ turn.T + rng.uniform(-30, 30, 3)
        low, high = laid[on_top[0]].min(0), laid[on_top[0]].max(0)
        if (np.linalg.norm(laid[on_top[0]] - (low + high) / 2, axis=1) > np.linalg.norm(high - low) / 2).all():
            assert nicks.find(trimesh.Trimesh(laid, plate.faces, process=False)) == []
            met += 1
            if met == 3:
                return
    raise AssertionError('no place rounds that way any more: the test proves nothing')


def _pave_row(deep: float = 0.0) -> tuple[trimesh.Trimesh, np.ndarray]:
    """A rail of three 0.9 stones on a band (seats.pave_field) with rg154's standing 0.36 beads at their usual facets, and
    a pit `deep` in the band's face 0.7 mm past the last bead. The mesh and the pit's place."""
    radius = 9.755
    frame = np.eye(4)
    frame[:3, :3] = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]]).T
    patch = seats.SurfacePatch('cylinder', frame, 3 * seats.pave_pitch(.9), .9, radius)
    field = seats.pave_field(patch, .9, layout='rail', plate=None, bead_height=seats.pave_bead_height(.9), clearance=.5, karat=18)
    pin = seats.cq_to_manifold(seats.bead_pin(.36, seats.pave_bead_height(.9), seats.RULES['bead_embed']),
                               *seats.bead_tess(.36))
    ring = m3d.CrossSection.circle(radius, 720) - m3d.CrossSection.circle(radius - 1.2, 720)
    band = ring.extrude(1.4, n_divisions=24).translate((0, 0, -.7)).rotate((90, 0, 0))   # vertices all over its face
    metal = (band - m3d.Manifold.batch_boolean(field.cutters, m3d.OpType.Add)
             + m3d.Manifold.batch_boolean([seats.place(pin, f) for f in field.meta['bead_frames']], m3d.OpType.Add))
    beads = np.array([b[:3, 3] for b in field.meta['bead_frames']])
    turn = np.arctan2(beads[:, 0], beads[:, 2]).max() + .7 / radius
    out = np.array([np.sin(turn), 0, np.cos(turn)])
    g = metal.to_mesh()
    mesh = trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts))
    at = out * radius
    if deep:                                     # the face there cut finer (the beads' facets stay), then pushed in
        for _ in range(12):
            corners = mesh.vertices[mesh.faces]
            long = np.linalg.norm(corners - np.roll(corners, 1, 1), axis=2).max(1) > .04
            off = np.linalg.norm(trimesh.triangles.closest_point(corners, np.tile(at, (len(corners), 1))) - at, axis=1)
            near = long & (off < .45)
            if not near.any():
                break
            mesh = mesh.subdivide(np.flatnonzero(near))
        r = np.linalg.norm(mesh.vertices - at, axis=1)
        v = mesh.vertices - out * (deep * np.clip(1 - (r / .15) ** 2, 0, None))[:, None]
        mesh = trimesh.Trimesh(v, mesh.faces, process=False)
    return mesh, at


def test_a_standing_bead_is_no_nick_and_the_nick_beside_it_is_found():
    assert nicks.find(_pave_row()[0]) == []
    mesh, at = _pave_row(.055)
    found = nicks.find(mesh)
    assert len(found) == 1 and np.linalg.norm(np.array(found[0]['at']) - at) < .1, found
    assert abs(found[0]['depth_mm'] - .055) < .02, found


def _hollow_beside_flat() -> trimesh.Trimesh:
    """A hollow left of x = 0, finely cut, and right of it a flat face: a roughened half disc of small facets on the
    join, and beyond that only two large facets' worth of corners. Every corner that far out round the rough place
    lies in the hollow."""
    step, reach = 0.04, 0.3
    x, y = np.meshgrid(np.arange(-1.0, 0.001, step), np.arange(-1.0, 1.001, step))
    a, b = np.meshgrid(np.arange(step, reach + 0.001, step), np.arange(-reach, reach + 0.001, step))
    rough = np.c_[a.ravel(), b.ravel()]
    xy = np.r_[np.c_[x.ravel(), y.ravel()], rough[np.linalg.norm(rough, axis=1) <= reach + 1e-9], [[3, -1], [3, 0], [3, 1]]]
    z = np.where(xy[:, 0] < 0, xy[:, 0] ** 2 / (2 * 0.32), 0.0)
    odd = (np.round(xy[:, 0] / step) + np.round(xy[:, 1] / step)) % 2 == 1
    z[(np.linalg.norm(xy, axis=1) <= reach - 0.02) & odd] -= 0.008          # under DEEP_MM: no nick of its own
    faces = Delaunay(xy).simplices
    v = np.c_[xy, z]
    down = np.cross(v[faces[:, 1]] - v[faces[:, 0]], v[faces[:, 2]] - v[faces[:, 0]])[:, 2] < 0
    faces[down] = faces[down][:, ::-1]
    return trimesh.Trimesh(v, faces, process=False)


def test_a_depth_read_from_one_side_only_is_asked_again_of_the_faces_all_round():
    """A bracelet link's step run out in a window corner was named at four turns in sixty, 0.24 to 1.85 mm "deep":
    the ring's corners lay to one side, and which turn got there hung on an edge of 8.0 degrees."""
    for turn in range(12):
        m = _hollow_beside_flat()
        m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(30 * turn + .3), (1, 2, 3)))
        assert nicks.find(m) == [], turn


def test_the_sign_off_refuses_a_nick_and_says_where_it_cannot_judge():
    ring, _ = signet.ring(17.3, (12, 10))
    v = ring.vertices.copy()
    at = v[v[:, 2].argmin()]                                        # the bottom of the hoop, outside: plain
    r = np.linalg.norm(v - at, axis=1)
    v -= ring.vertex_normals * (.06 * np.clip(1 - (r / .15) ** 2, 0, None))[:, None]
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='nicked')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(trimesh.Trimesh(v, ring.faces), [], order, out, photo_stones=[])
    assert any(n.startswith('nick: ') for n in rep['failing']) and not rep['castable'], rep['failing']
    assert any(r.startswith('nicks not judged by measuring on: ') for r in rep['remarks']), rep['remarks']


def test_where_no_face_is_plain_nothing_is_called_judged():
    assert 'top (100%)' not in nicks.unjudged(_plate())                        # only along its rim
    grooved = _plate()
    v = grooved.vertices.copy()
    v[v[:, 2] > .49, 2] -= .1 * np.abs(np.sin(v[v[:, 2] > .49, 0] * 8))          # hatched all over
    assert 'top (100%)' in nicks.unjudged(trimesh.Trimesh(v, grooved.faces))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
