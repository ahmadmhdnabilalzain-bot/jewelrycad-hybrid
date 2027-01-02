"""bench/blender.py: Blender's modelling tools, run in Blender's own process.  python engine/bench/test_blender.py

Needs Blender (bash render/setup.sh). Every result is one closed solid in mm, the same on every run.
"""
import shutil
import sys
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import blender as B  # noqa: E402

BOX = trimesh.creation.box((10, 2, 1))


def closed(mesh):
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0, 'not a closed solid'
    s = m3d.Manifold(m3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))
    assert s.status() == m3d.Error.NoError, s.status()
    return mesh


def fails(words, call, *args, **more):
    try:
        call(*args, **more)
    except B.BlenderError as e:
        assert words in str(e), f'{words!r} is not said: {e}'
        return
    raise AssertionError(f'{call.__name__} did not fail')


def near(a, b, tol):
    assert np.all(np.abs(np.asarray(a) - np.asarray(b)) <= tol), f'{a} is not {b} within {tol}'


def sheet(n=20, size=8.0):
    """An open square sheet in the xy plane, facing up."""
    x = np.linspace(-size / 2, size / 2, n)
    v = np.array([(a, b, 0.0) for b in x for a in x])
    f = [t for j in range(n - 1) for i in range(n - 1) for p in [j * n + i]
         for t in ((p, p + 1, p + n + 1), (p, p + n + 1, p + n))]
    return trimesh.Trimesh(v, f, process=False)


def test_thicken_makes_a_solid_of_the_given_wall():
    got = closed(B.thicken(sheet(), 0.8))
    near(got.extents, (8, 8, 0.8), 0.02)
    near(got.volume, 8 * 8 * 0.8, 0.5)


def test_bend_curls_the_length_and_keeps_the_volume():
    got = closed(B.bend(BOX, 90, along='x', toward='z'))
    assert got.bounds[1][2] > 2, 'the ends did not rise toward +z'
    near(got.bounds[0][0], -got.bounds[1][0], 0.05)          # curled about the middle
    near(got.volume, BOX.volume, 0.4)
    down = closed(B.bend(BOX, -90, along='x', toward='z'))
    assert down.bounds[0][2] < -2, 'a negative angle bends the other way'


def test_bend_along_another_axis():
    got = closed(B.bend(trimesh.creation.box((2, 10, 1)), 90, along='y', toward='z'))
    assert got.bounds[1][2] > 2 and got.extents[0] < 2.05


def test_twist_turns_one_end_against_the_other():
    got = closed(B.twist(trimesh.creation.box((10, 4, 0.8)), 90, along='x'))
    assert got.extents[2] > 2.5, got.extents
    near(got.extents[0], 10, 0.01)


def test_taper_narrows_one_end():
    got = closed(B.taper(trimesh.creation.box((10, 2, 2)), 1.0, along='x'))
    ends = [np.ptp(got.vertices[np.abs(got.vertices[:, 0] - x) < 0.01][:, 1]) for x in (-5, 5)]
    assert min(ends) < 0.6 * max(ends), ends


def test_lattice_moves_only_what_its_points_hold():
    ball = trimesh.creation.icosphere(subdivisions=4, radius=5)
    got = closed(B.lattice(ball, (2, 2, 2), {(1, 1, 1): (3, 3, 3)}))
    assert got.bounds[1][0] > 5.5 and got.bounds[1][2] > 5.5
    near(got.bounds[0], ball.bounds[0], 0.3)


def test_along_curve_wraps_a_straight_part_round_a_path():
    a = np.linspace(0, np.pi, 40)
    path = np.column_stack([10 * np.cos(a), 10 * np.sin(a), np.zeros_like(a)])
    got = closed(B.along_curve(trimesh.creation.box((20, 1, 1)), path))
    r = np.linalg.norm(got.vertices[:, :2], axis=1)
    assert r.min() > 9.3 and r.max() < 10.7, (r.min(), r.max())
    near((got.vertices[:, 2].min(), got.vertices[:, 2].max()), (-0.5, 0.5), 0.05)      # up stays up
    fails('longer than the path', B.along_curve, trimesh.creation.box((99, 1, 1)), path)


SQUARE = [(-1, -0.5), (1, -0.5), (1, 0.5), (-1, 0.5)]


def test_sweep_keeps_section_scale_and_twist():
    line = [(0, 0, 0), (5, 0, 0), (10, 0, 0)]
    got = closed(B.sweep(line, SQUARE))
    near(got.extents, (10, 2, 1), 0.02)
    slim = closed(B.sweep(line, SQUARE, scale=[1, 1, 0.3]))
    assert slim.volume < 0.85 * got.volume
    turned = closed(B.sweep(line, SQUARE, twist_deg=[0, 45, 90]))
    far = turned.vertices[turned.vertices[:, 0] > 9.99]
    near(np.ptp(far, axis=0)[1:], (1, 2), 0.05)


def test_displace_raises_the_picture_in_mm():
    plate = trimesh.creation.box((10, 10, 2))
    picture = np.zeros((64, 64))
    picture[:32] = 1.0                                       # the upper half of the picture is +y
    got = closed(B.displace(plate, picture, (-5, -5, 5, 5), 0.5, edge_mm=0.25))
    near(got.bounds[1][2], 1.5, 0.02)
    near(got.bounds[0][2], -1.0, 0.001)                      # the back is not touched
    top = got.vertices[got.vertices[:, 2] > 0.99]
    assert top[top[:, 1] < -1, 2].max() < 1.05 < 1.4 < top[top[:, 1] > 1, 2].mean()
    with tempfile.TemporaryDirectory() as d:
        Image.fromarray((picture * 255).astype(np.uint8)).save(f'{d}/p.png')
        from_file = B.displace(plate, f'{d}/p.png', (-5, -5, 5, 5), 0.5, edge_mm=0.25)
    near(from_file.volume, got.volume, 0.01)


def test_drape_lays_a_part_on_a_curved_surface_and_keeps_its_height():
    ball = trimesh.creation.icosphere(subdivisions=5, radius=10)
    strip = trimesh.creation.box((8, 1, 0.6))
    got = closed(B.drape(strip, ball, sink_mm=0.1))
    r = np.linalg.norm(got.vertices, axis=1)
    near((r.min(), r.max()), (9.9, 10.5), 0.15)
    fails('misses the target', B.drape, trimesh.creation.box((40, 1, 0.6)), ball)


def test_smooth_takes_off_noise_and_keeps_the_volume_and_the_sharp_edges():
    ball = trimesh.creation.icosphere(subdivisions=4, radius=5)
    rough = ball.copy()
    rough.vertices *= 1 + 0.02 * np.random.default_rng(1).standard_normal(len(ball.vertices))[:, None]
    got = closed(B.smooth(rough, strength=0.6, iterations=5))
    assert np.std(np.linalg.norm(got.vertices, axis=1)) < 0.5 * np.std(np.linalg.norm(rough.vertices, axis=1))
    near(got.volume, rough.volume, 0.02 * rough.volume)
    cube = trimesh.creation.box((4, 4, 4)).subdivide().subdivide()
    kept = closed(B.smooth(cube, strength=1.0, iterations=10, keep_edges_deg=60))
    near(kept.extents, (4, 4, 4), 0.01)


def test_remesh_fuses_overlapping_bodies_into_one_even_skin():
    a = trimesh.creation.icosphere(subdivisions=3, radius=3)
    b = a.copy().apply_translation((4, 0, 0))
    got = closed(B.remesh([a, b], voxel_mm=0.2))
    assert got.body_count == 1
    near(got.extents, (10, 6, 6), 0.4)
    assert got.volume < a.volume + b.volume and got.edges_unique_length.max() < 0.6
    fails('voxel', B.remesh, trimesh.creation.box((500, 500, 500)), voxel_mm=0.02)


def test_remesh_does_not_lose_a_part_thinner_than_its_cells_without_saying():
    ball = trimesh.creation.icosphere(subdivisions=3, radius=3)
    fin = trimesh.creation.box((3, 3, 0.1)).apply_translation((4, 0, 0.13))
    fails('thinner than the voxel', B.remesh, [ball, fin], voxel_mm=0.4)
    closed(B.remesh([ball, fin.copy().apply_scale((1, 1, 8)).apply_translation((0, 0, -0.91))], voxel_mm=0.2))   # kept


def test_bevel_rounds_the_edges_inside_the_old_size():
    cube = trimesh.creation.box((4, 4, 4))
    got = closed(B.bevel(cube, 0.5, segments=4))
    near(got.extents, (4, 4, 4), 0.001)
    assert 0.9 * cube.volume < got.volume < 0.99 * cube.volume


def test_cloth_hangs_folds_over_a_form():
    form = trimesh.creation.icosphere(subdivisions=3, radius=3)
    got = closed(B.cloth(form, size_mm=(12, 12), thickness_mm=0.6, voxel_mm=0.25, frames=30))
    # it lies ON the form with its whole thickness: its top at least 3.0 + 0.6, less a cell; its under side never in the form
    assert got.bounds[0][2] < 1.5 and 3.35 < got.bounds[1][2] < 4.2, got.bounds
    assert np.linalg.norm(got.vertices, axis=1).min() > 2.85, 'the cloth runs into the form'
    assert got.extents[0] < 12, 'the cloth did not fall into folds'


def test_the_same_call_gives_the_same_bytes():
    for call in (lambda: B.bend(BOX, 60), lambda: B.remesh(BOX, voxel_mm=0.2),
                 lambda: B.cloth(trimesh.creation.icosphere(2, 3), (10, 10), 0.6, voxel_mm=0.4, frames=15)):
        a, b = call(), call()
        assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.faces, b.faces)


def test_a_solid_of_manifold3d_is_taken_as_it_is():
    closed(B.bend(m3d.Manifold.cube((10, 2, 1), True), 30))


def test_a_result_is_taken_as_input_again():
    """A chain of calls, and arrays that are read-only."""
    once = B.bend(BOX, 20)
    closed(B.twist(once, 20))
    locked = np.array(BOX.vertices)
    locked.flags.writeable = False                           # as a mesh cut out of manifold3d's buffers is
    closed(B.twist(trimesh.Trimesh(locked, BOX.faces, process=False), 20))


def test_bad_input_is_refused_with_words_that_help():
    open_box = trimesh.Trimesh(BOX.vertices, BOX.faces[:-2], process=False)
    fails('not a closed solid', B.bend, open_box, 45)
    fails('not finite', B.bend, BOX, float('nan'))
    fails('along', B.bend, BOX, 45, along='w')
    fails('differ', B.bend, BOX, 45, along='z', toward='z')
    fails('thickness_mm', B.thicken, sheet(), 0)
    fails('closed already', B.thicken, BOX, 1)
    fails('at least 2 points', B.sweep, [(0, 0, 0)], SQUARE)
    fails('section', B.sweep, [(0, 0, 0), (1, 0, 0)], [(0, 0), (1, 1)])
    fails('one per point', B.sweep, [(0, 0, 0), (1, 0, 0)], SQUARE, scale=[1, 2, 3])
    fails('picture', B.displace, BOX, np.zeros(5), (-1, -1, 1, 1), 0.2)
    fails('box', B.displace, BOX, np.zeros((4, 4)), (1, 1, -1, -1), 0.2)
    fails('not a point of the lattice', B.lattice, BOX, (2, 2, 2), {(5, 0, 0): (1, 0, 0)})
    fails('not a trimesh', B.bend, 'box.stl', 45)


def test_a_result_that_crosses_itself_is_refused():
    fails('crosses itself', B.bend, trimesh.creation.box((10, 1, 4)), 350)     # thicker than the curl's radius


def test_a_call_past_its_time_limit_is_stopped():
    fails('time limit', B.remesh, BOX, voxel_mm=0.2, timeout_s=0.01)


def test_it_works_from_inside_the_agents_sandbox():
    if not shutil.which('bwrap'):
        print('skipped: bubblewrap is not installed', flush=True)
        return
    from jeweller.workshop import Workshop
    with tempfile.TemporaryDirectory() as d:
        shop = Workshop(Path(d) / 'bench')
        shop.use('write', {'path': 'a.py', 'text': 'import trimesh\nfrom bench import blender\n'
                           "got = blender.bend(trimesh.creation.box((10, 2, 1)), 90)\nprint('closed', got.is_watertight)"})
        said = shop.use('run', {'script': 'a.py'})[0]['text']
    assert said.startswith('finished') and 'closed True' in said, said


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
