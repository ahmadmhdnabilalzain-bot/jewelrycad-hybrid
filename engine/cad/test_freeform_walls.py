"""Self-checks of engine/cad/freeform_walls.py (brief 01): synthetic known-answer shapes, plain asserts, no network.
Walls are measured by engine/castability.py, not by the code under test.
Run from the repo root:  uv run python engine/cad/test_freeform_walls.py"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from trimesh.creation import box, cylinder, icosphere  # noqa: E402

import castability  # noqa: E402
import repair  # noqa: E402
import symmetry  # noqa: E402
from cad import freeform_walls as W  # noqa: E402
from cad.freeform_types import FreeformError  # noqa: E402

WALL = 0.6
PITCH = 0.06


def _solid(mesh, bodies=1):
    """The mesh as manifold3d takes it: closed, NoError, the stated number of bodies."""
    man = repair.to_manifold(mesh)
    assert repair._ok(man), man.status()
    assert mesh.is_watertight and mesh.volume > 0
    assert len(man.decompose()) == bodies, len(man.decompose())
    return man


def _thinnest(mesh, bodies=1):
    """Section thickness by castability's own medial-ball measure: the 0.1 percentile over the surface samples. Only
    for shapes without sharp three-face corners, which a medial measure always reads as thin."""
    return float(np.percentile(castability.thickness_field(_solid(mesh, bodies).decompose())['T'], 0.1))


def _at(shape, *xyz):
    shape.apply_translation(xyz)
    return shape


def _join(*meshes):
    return trimesh.util.concatenate(meshes)


def test_thin_sheet_and_wire_reach_the_wall():
    block = icosphere(subdivisions=4, radius=1.5)
    sheet = _at(box((5, 3, 0.02)), 3.5, 0, 0)                      # a third of a voxel thick
    wire = _at(cylinder(radius=0.1, height=5), 0, 0, 3.5)
    out, info = W.solidify(_join(block, sheet, wire), WALL)
    assert _thinnest(out) >= WALL - 0.01, _thinnest(out)
    assert out.bounds[1, 0] >= 6.0 and out.bounds[1, 2] >= 6.0     # thicker, not shorter
    section = out.section([1, 0, 0], [4, 0, 0]).bounds
    assert WALL <= np.ptp(section, axis=0)[2] <= WALL + 2 * PITCH, section
    section = out.section([0, 0, 1], [0, 0, 4]).bounds
    assert WALL <= np.ptp(section, axis=0)[:2].min() and np.ptp(section, axis=0)[:2].max() <= WALL + 2 * PITCH
    assert info["thickened_mm3"] > 5 and info["thin_fraction_before"] > 0.2, info


def test_single_sided_sheet_survives():
    flat = trimesh.Trimesh([[0, 0, 0], [6, 0, 0], [6, 4, 0], [0, 4, 0]], [[0, 1, 2], [0, 2, 3]])
    out, _ = W.solidify(flat, WALL)
    assert _thinnest(out) >= WALL - 0.01
    assert np.all(out.extents[:2] >= [6, 4]) and out.extents[2] <= WALL + 2 * PITCH, out.extents


def test_two_blobs_become_one_with_a_strut():
    a, b = icosphere(subdivisions=4, radius=2), _at(icosphere(subdivisions=4, radius=1.5), 5, 0, 0)
    out, info = W.solidify(_join(a, b), WALL)
    _solid(out, 1)
    assert info["bodies_in"] == 2 and len(info["bridges"]) == 1, info
    strut = info["bridges"][0]
    assert abs(strut["length_mm"] - 1.5) < 0.1 and strut["diameter_mm"] >= WALL, strut
    neck = np.ptp(out.section([1, 0, 0], [2.75, 0, 0]).bounds, axis=0)
    assert neck[1:].min() >= WALL and neck[1:].max() <= WALL + 2 * PITCH, neck
    assert _thinnest(out) >= WALL - 0.01


def _width_at(mesh, z):
    """Extent along x of the section at height z."""
    return float(np.ptp(mesh.section([0, 0, 1], [0, 0, z]).bounds, axis=0)[0])


def test_low_relief_keeps_its_form_and_a_fin_does_not():
    plate = box((8, 8, 2))                                         # top at z = 1
    low, info = W.solidify(_join(plate, _at(box((0.3, 5, 0.6)), 0, 0, 1.2)), WALL)      # 0.5 high
    assert abs(_width_at(low, 1.25) - 0.3) < PITCH and info["thickened_mm3"] < 0.1, (_width_at(low, 1.25), info)
    hair, _ = W.solidify(_join(plate, _at(box((0.1, 5, 0.6)), 0, 0, 1.2)), WALL)
    assert castability.THRESHOLDS['wire']['warn'] <= _width_at(hair, 1.25) < 0.45, _width_at(hair, 1.25)
    fin, _ = W.solidify(_join(plate, _at(box((0.3, 5, 2.6)), 0, 0, 2.2)), WALL)         # 2.5 high
    assert min(_width_at(fin, z) for z in (1.3, 2, 3)) >= WALL


def test_a_short_neck_between_two_bodies_is_not_relief():
    out, _ = W.solidify(_join(icosphere(subdivisions=4, radius=2), _at(icosphere(subdivisions=4, radius=2), 4.4, 0, 0),
                              cylinder(radius=0.1, segment=[[1.5, 0, 0], [3, 0, 0]])), WALL)
    neck = np.ptp(out.section([1, 0, 0], [2.2, 0, 0]).bounds, axis=0)[1:]
    assert neck.min() >= WALL, neck


def test_specks_vanish():
    ball = icosphere(subdivisions=4, radius=2)
    specks = [_at(icosphere(subdivisions=1, radius=0.1), 3, y, 0) for y in (-1, 0, 1)]
    out, info = W.solidify(_join(ball, *specks), WALL)
    _solid(out, 1)
    assert info["specks_dropped"] == 3 and not info["bridges"], info
    assert out.bounds[1, 0] < 2 + PITCH


def test_open_box_is_closed():
    b = box((4, 4, 4))
    b.update_faces(b.face_normals[:, 2] < 0.5)                     # the lid is missing
    assert not b.is_watertight
    out, _ = W.solidify(b, WALL)
    _solid(out, 1)
    assert abs(out.volume / 64 - 1) < 0.03, out.volume


def test_two_bodies_stay_two():
    pair = _join(icosphere(subdivisions=4, radius=2), _at(icosphere(subdivisions=4, radius=2), 6, 0, 0),
                 _at(box((0.3, 0.3, 2)), 9, 0, 0))                 # a loose wire of the second earring
    out, info = W.solidify(pair, WALL, bodies=2)
    _solid(out, 2)
    assert len(info["bridges"]) == 1 and out.bounds[1, 0] > 9, info
    try:
        W.solidify(icosphere(subdivisions=3, radius=2), WALL, bodies=2)
    except FreeformError as e:
        assert e.step == "walls" and "1 separate" in str(e), e
    else:
        raise AssertionError("one ball passed for two bodies")


def test_a_kept_hole_is_not_plugged_by_the_film_across_it():
    """rg193's stone wells hold a film of no thickness (a CAD union leftover): it was thickened into a plug."""
    plate = box((6, 6, 1.2)).difference(cylinder(radius=0.36, height=3, sections=64), engine="manifold")
    film = cylinder(radius=0.36, height=1, sections=64)
    disc = film.faces[(film.triangles[:, :, 2] > 0.49).all(axis=1)]
    film = trimesh.Trimesh(film.vertices * [1, 1, 0], np.r_[disc, disc[:, ::-1]])
    sketch = _join(plate, film)
    down = ([[0.05, 0.03, 5.0]], [[0.0, 0.0, -1.0]])
    plugged, _ = W.solidify(sketch, 0.35)
    assert plugged.ray.intersects_any(*down)[0], "the film no longer plugs the hole: this test shows nothing"
    kept, info = W.solidify(sketch, 0.35, hold=[((0.0, 0.0, 0.0), 0.5)])
    assert not kept.ray.intersects_any(*down)[0], "the kept hole is plugged"
    assert abs(kept.volume - plate.volume) < 0.01 * plate.volume and info["thickened_mm3"] < 0.05, (kept.volume, info)


def test_a_held_place_is_still_measured_thin():
    """`hold` stops the walls thickening; the measure that signs a piece off takes the mesh alone and sees it thin."""
    block = box((4, 4, 2))
    wire = _at(cylinder(radius=0.15, height=4, sections=32), 0, 0, 2.5)
    held, _ = W.solidify(_join(block, wire), WALL, hold=[((0.0, 0.0, 2.8), 2.0)])   # round the whole wire
    field = castability.thickness_field(_solid(held).decompose())
    on_wire = (np.abs(field['P'][:, 2] - 3.0) < 1.0) & (np.hypot(*field['P'][:, :2].T) < 0.5)
    assert on_wire.sum() > 100 and np.median(field['T'][on_wire]) < 0.4, np.median(field['T'][on_wire])


def test_thick_solid_is_unchanged():
    ring = trimesh.creation.annulus(r_min=8, r_max=10, height=3)
    ring.merge_vertices()
    out, info = W.solidify(ring, WALL)
    _solid(out, 1)
    d = np.abs(trimesh.proximity.signed_distance(ring, out.vertices[::97]))
    assert d.max() < PITCH, d.max()
    assert abs(out.volume / ring.volume - 1) < 0.005 and info["thickened_mm3"] < 0.01, info


def test_a_stair_stepped_corner_grows_no_beads():
    """A 3D sketch comes off a voxel grid: its facets point along the stairs, so two of them across a corner of 70
    degrees can face each other. That is a corner, not a thin section (rg112: beads along the edges of the bore)."""
    from skimage.measure import marching_cubes
    pitch = 0.07
    x, y, z = np.meshgrid(*[np.arange(-3.0, 3.0, pitch)] * 3, indexing="ij")
    wedge = (x >= -1.0) & (z >= -1.0) & (z <= 1.0 - np.tan(np.radians(20)) * (x + 1.0)) & (x <= 1.5) & (abs(y) <= 2.0)
    v, f, _, _ = marching_cubes(wedge.astype(np.float32), 0.5, spacing=(pitch,) * 3)
    sketch = trimesh.Trimesh(v - 3.0, f)
    sketch.fix_normals()
    out, info = W.solidify(sketch, WALL)
    assert info["thickened_mm3"] < 0.03, info                     # 0.19 with the facets' own normals
    assert np.abs(trimesh.proximity.signed_distance(sketch, out.vertices[::11])).max() < 0.07


def test_inner_junk_and_cavities_are_metal():
    outer, cavity = icosphere(subdivisions=4, radius=3), icosphere(subdivisions=3, radius=1)
    cavity.invert()
    out, _ = W.solidify(_join(outer, cavity, _at(box((0.5, 0.5, 0.01)), 0, 0, 2)), WALL)
    _solid(out, 1)
    assert abs(out.volume / outer.volume - 1) < 0.01, out.volume


def test_mirror_keeps_a_one_sided_wire():
    body = icosphere(subdivisions=4, radius=3)
    wire = _at(cylinder(radius=0.15, height=4), 1.5, 0, 3)           # on the +x side only
    plane = symmetry.Plane((1.0, 0.0, 0.0), 0.0, 1.0, 0.0, 0.1)
    out, _ = W.solidify(_join(body, wire), WALL, plane=plane)
    _solid(out, 1)
    left = out.vertices[out.vertices[:, 0] < 0]
    right = out.vertices[out.vertices[:, 0] > 0]
    assert left[:, 2].max() > 4.9 and right[:, 2].max() > 4.9
    assert _thinnest(out) >= WALL - 0.01


def test_garbage_is_refused_by_name():
    for bad in (trimesh.Trimesh(np.zeros((3, 3)), [[0, 1, 2]], process=False), icosphere(radius=0.1)):
        try:
            W.solidify(bad, WALL)
        except FreeformError as e:
            assert e.step == "walls", e
        else:
            raise AssertionError("no metal, no error")


def main():
    t0 = time.time()
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        t1 = time.time()
        t()
        print(f"ok {t.__name__} {time.time() - t1:.1f}s", flush=True)
    print(f"{len(tests)} passed in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
