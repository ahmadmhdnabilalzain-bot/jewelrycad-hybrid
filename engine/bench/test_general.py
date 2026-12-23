"""bench/general.py: a form turned and scaled any way comes back in the photo's pose and the order's size as a closed
solid, and a build that closes a see-through opening is refused. Synthetic shapes, plain asserts, no network.
Run from engine/bench:  PYTHONPATH=.. uv run python test_general.py"""
import json
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image
from scipy.spatial.transform import Rotation

from bench import camera, fit_photo, general


def _mesh(man: m3d.Manifold) -> trimesh.Trimesh:
    out = man.refine_to_length(0.5).to_mesh()
    mesh = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    return mesh


def pendant() -> trimesh.Trimesh:
    """A flat pendant, its face +Z and +Y up, rounded as a generated form is: a loop with a drop of wire hanging to
    one side of it, about 16 x 22 x 2.6 mm."""
    loop = trimesh.creation.torus(6.0, 1.3, major_sections=96, minor_sections=32)
    ball = m3d.Manifold.sphere(1.3, 48)
    drop = m3d.Manifold.batch_hull([ball.translate((2, -6, 0)), ball.translate((7, -14, 0))])
    foot = m3d.Manifold.batch_hull([ball.translate((7, -14, 0)), ball.translate((2, -14.5, 0))])
    mesh = _mesh(general.FF._engine('seats').trimesh_to_manifold(loop) + drop + foot)
    mesh.apply_translation(-mesh.bounds.mean(axis=0))
    return mesh


def loose(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """`mesh` as a 3D model hands it over: about one unit across and turned any way."""
    out = mesh.copy()
    out.apply_scale(1.0 / mesh.extents.max())
    turn = np.eye(4)
    turn[:3, :3] = Rotation.from_euler('xyz', (70, -35, 110), degrees=True).as_matrix()
    out.apply_transform(turn)
    return out


def photo_of(mesh: trimesh.Trimesh, rot=None) -> np.ndarray:
    """The mask a 800 px photo of `mesh` would show, the lens 2 m away."""
    cam = camera.Camera(np.eye(3) if rot is None else rot, 2000.0, 2000.0 * 24.0, 400.0, 400.0, 800, 800)
    return fit_photo.shadow(cam, mesh)


def test_a_pendant_comes_back_in_the_photos_pose_and_the_orders_size():
    truth = pendant()
    mask = photo_of(truth)

    result, cam, report = general.build(loose(truth), mask, 'pendant', size_mm=float(truth.extents.max()))

    assert report['refused'] == [], report['refused']
    assert result.mesh.is_watertight and result.report['bodies'] == 1
    assert report['overlap_with_photo'] > 0.93, report['overlap_with_photo']   # the bail stands over the top
    np.testing.assert_allclose(result.placed.extents, truth.extents, atol=0.3)  # x across, y up, z to the lens
    assert abs(fit_photo.shadow(cam, result.placed).sum() / mask.sum() - 1) < 0.03
    assert [e['detail'] for e in result.report['exact'] if e['element'] == 'pad'] == ['bail']


def test_a_ring_is_stood_on_the_ordered_finger_with_the_photos_camera():
    band = trimesh.creation.torus(9.6, 1.1, major_sections=180, minor_sections=48)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    head = trimesh.creation.box((5.0, 4.0, 3.0))
    head.apply_translation([1.0, 0.0, 11.5])
    truth = _mesh(band.to_manifold() + head.to_manifold() if hasattr(band, 'to_manifold') else
                  general.FF._engine('seats').trimesh_to_manifold(band) +
                  general.FF._engine('seats').trimesh_to_manifold(head))
    rot = Rotation.from_euler('xy', (65, 20), degrees=True).as_matrix()
    mask = photo_of(truth, rot)
    marks = []      # the head's top corners, as clicked on the photo: they settle which side is seen
    cam = camera.Camera(rot, 2000.0, 2000.0 * 24.0, 400.0, 400.0, 800, 800)
    placed, _ = general.FF.place_sketch(loose(truth), general.FF.Request(part='ring', kind='ring',
                                                                         finger_hole=general.FF.FingerHole(17.0)))
    # a mark is a place on the form as placed on the finger, which is turned and shifted against `truth`
    onto = trimesh.registration.icp(truth.vertices, placed, max_iterations=100, scale=False, reflection=False)[0]
    for p in ([3.5, 2.0, 13.0], [-1.5, -2.0, 13.0]):
        marks.append((trimesh.transform_points([p], onto)[0], cam.project(np.array(p))[0]))

    result, cam, report = general.build(loose(truth), mask, 'ring', bore_mm=17.0, marks=marks)

    assert result.mesh.is_watertight and result.report['bodies'] == 1
    assert report['overlap_with_photo'] > 0.93, report['overlap_with_photo']
    across = np.hypot(*result.mesh.vertices[:, [0, 2]].T)
    assert abs(across.min() - 8.5) < 0.02, across.min()                         # the finger hole, exact


def test_a_closed_opening_is_named_and_a_kept_one_is_not():
    truth = pendant()
    cam = camera.Camera(np.eye(3), 2000.0, 2000.0 * 24.0, 400.0, 400.0, 800, 800)
    filled = truth.convex_hull

    assert general.dropped_openings(truth, truth, cam) == []
    dropped = general.dropped_openings(truth, filled, cam)
    assert {'photo', 'front'} <= {d['view'] for d in dropped}, dropped


def test_a_bracelets_ordered_length_is_its_size():
    truth = pendant()
    placed, _ = general.place(loose(truth), photo_of(truth), 'bracelet', order={'length_mm': 180.0})
    assert abs(placed.extents.max() - 180.0 / np.pi) < 0.01, placed.extents


def test_no_size_is_guessed():
    truth = pendant()
    try:
        general.place(loose(truth), photo_of(truth), 'pendant')
    except ValueError as e:
        assert 'how large' in str(e), e
    else:
        raise AssertionError('a pendant was placed at a size nothing named')


def test_the_command_writes_no_stl_for_a_refused_build():
    truth = pendant()
    original = general.freeform_blemish.check
    general.freeform_blemish.check = lambda *a, **k: {'pass': False, 'failing': ['a pit that the sketch does not have']}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            loose(truth).export(tmp / 'form.stl')
            rgba = np.zeros((800, 800, 4), np.uint8)
            rgba[photo_of(truth)] = (200, 170, 80, 255)
            Image.fromarray(rgba).save(tmp / 'photo.png')
            (tmp / 'out').mkdir()
            (tmp / 'out' / 'piece.stl').write_text('an earlier run')
            code = general.main([str(tmp / 'form.stl'), str(tmp / 'photo.png'), str(tmp / 'out'),
                                 '--kind', 'pendant', '--size', str(float(truth.extents.max()))])
            report = json.loads((tmp / 'out' / 'report.json').read_text())
            assert code == 1 and not (tmp / 'out' / 'piece.stl').exists()
            assert report['refused'] and (tmp / 'out' / 'over.png').exists()
    finally:
        general.freeform_blemish.check = original


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok', name, flush=True)
