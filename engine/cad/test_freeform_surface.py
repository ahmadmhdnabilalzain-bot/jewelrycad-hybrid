"""cad/freeform_surface.py: the fitted surface is closed once its file is read back. `uv run python engine/cad/test_freeform_surface.py`"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import trimesh

from cad import freeform_surface as SF
from cad import sculpt as S
from cad.freeform_types import FreeformError


def _welded(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    out = mesh.copy()
    out.merge_vertices()
    return out


def test_sliver_on_an_edge_is_dropped():
    """What a pinch leaves behind: a zero-volume shell on an edge of the body. Each is closed by its indices, the
    welded file is not."""
    box = trimesh.creation.box((4, 4, 4))
    a, b = box.vertices[box.faces[0][0]], box.vertices[box.faces[0][1]]
    c = (a + b) / 2 + box.face_normals[0]
    d = (a + b + c) / 3  # in the plane of a, b, c: no volume
    sliver = trimesh.Trimesh([a, b, c, d], [[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]], process=False)
    pinched = trimesh.util.concatenate([box, sliver])
    assert not _welded(pinched).is_watertight
    out, info = SF.sealed(pinched, "pinched")
    assert _welded(out).is_watertight, info
    assert np.isclose(out.volume, 64.0, atol=0.01), out.volume


def test_a_pinch_the_reader_would_weld_is_refused():
    """Two cubes joined by a neck of 2e-6 mm: closed as built, but the reader's weld (engine/export.py) makes its
    two sheets one edge of four faces. It must not pass as sealed."""
    import manifold3d as m3d

    neck = m3d.Manifold.cube((2, 2, 2)) + m3d.Manifold.cube((2, 2, 2)).translate((2 - 2e-6, 2 - 2e-6, 0))
    out = neck.to_mesh()
    mesh = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    try:
        SF.sealed(mesh, "neck")
    except FreeformError as e:
        assert "pinch" in str(e), e
    else:
        raise AssertionError("a pinched surface was sealed")


def test_fitted_surface_welds_closed():
    body = trimesh.creation.box((6, 4, 2))
    out, info = SF.fit_surface(body, 0.4, 0.1, "box")
    assert _welded(out).is_watertight, info


def test_the_delivered_surface_is_refined_without_the_cage_matrix():
    """The composed matrix of sculpt.subdivide ran pairs and large pieces out of memory at the delivered level."""
    cube = trimesh.creation.box((4, 4, 4))
    poly = S.Poly(np.asarray(cube.vertices, float), np.c_[cube.faces, -np.ones(len(cube.faces), int)], {})
    whole, _ = S.subdivide(poly, 3)
    composed, S.subdivide = S.subdivide, None
    try:
        fine = SF.refine(poly, 3)
    finally:
        S.subdivide = composed
    assert np.allclose(fine.V, whole.V) and np.array_equal(fine.F, whole.F)
    import inspect
    assert "S.subdivide(" not in inspect.getsource(SF.fit_surface)


def test_a_body_the_decimation_tears_still_gets_a_coarse_cage():
    """CB17: at every edge of the ladder the quadric decimation left holes, and the last rung gave a cage four times
    finer than asked, so the delivered level ran out of memory."""
    ball = trimesh.creation.icosphere(subdivisions=6, radius=5.0)
    decimate = S.decimate

    def tears_fine_meshes(mesh, edge_mm):
        if len(mesh.faces) > 20_000:
            raise ValueError("torn")
        return decimate(mesh, edge_mm)

    S.decimate = tears_fine_meshes
    try:
        cage, info = SF.robust_cage(ball, 0.6, "ball")
    finally:
        S.decimate = decimate
    assert info["method"] == "quadric" and info["presimplified_mm"] > 0, info
    assert cage.is_watertight and 0.3 < cage.edges_unique_length.mean() < 0.9, cage.edges_unique_length.mean()


def test_two_sheets_that_only_touch_are_plugged_and_the_body_keeps_its_detail():
    """rg168: a seat grazing the surface left an edge of four faces; only a 2 µm collapse of the whole body parted
    it, which took three faces in four and failed the detail gate."""
    import manifold3d as m3d
    ball = m3d.Manifold.sphere(3.0, 256).translate((-6.0, 0.0, 0.0))
    cubes = m3d.Manifold.cube((1, 1, 1)) + m3d.Manifold.cube((1, 1, 1)).translate((1.0, 1.0, 0.0))
    bar = m3d.Manifold.cube((5.0, 0.6, 0.6)).translate((-4.0, 0.2, 0.2))
    out = (ball + bar + cubes).to_mesh()
    mesh = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    welded = mesh.copy()
    welded.merge_vertices()
    assert not welded.is_watertight, "the contact is there"
    sealed, info = SF.sealed(mesh, "x")
    sealed.merge_vertices()
    assert sealed.is_watertight and info["tol_mm"] == SF.SEAL_TOL_MM[0] and info.get("plugged_mm") in SF.PLUG_MM, info
    assert len(sealed.faces) > 0.9 * len(mesh.faces), (len(sealed.faces), len(mesh.faces))


def test_the_cage_of_an_exact_face_has_no_slivers():
    """A filled finger band is exact CAD: long flat faces, which the decimation leaves as triangles of several mm, and
    the surface fitted over them had pits and creases (rg112, a 9.7 mm cage edge)."""
    body = trimesh.creation.annulus(r_min=8.65, r_max=10.0, height=6.0, sections=180)
    cage, info = SF.robust_cage(body, 0.4, "x")
    assert info["method"] == "quadric", info
    assert cage.edges_unique_length.max() <= SF.CAGE_MAX * 0.4 + 1e-9, cage.edges_unique_length.max()
    assert cage.is_watertight and cage.is_winding_consistent and S.is_closed_manifold(
        np.c_[cage.faces, -np.ones(len(cage.faces), int)])
    assert abs(cage.volume / body.volume - 1) < 0.02, cage.volume / body.volume


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
