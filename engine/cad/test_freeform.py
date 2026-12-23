"""Self-checks of engine/cad/freeform.py (brief 01): synthetic sketches, plain asserts, no network. Run from the repo
root:  uv run python engine/cad/test_freeform.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

from cad import freeform as FF  # noqa: E402
from cad.freeform_types import FingerHole, FreeformError, Request  # noqa: E402


def framed_ring() -> trimesh.Trimesh:
    """A band around the Y axis with a 17 mm hole and a head towards +Z, off centre as a real ring's box is."""
    band = trimesh.creation.torus(9.5, 1.0, major_sections=180, minor_sections=48)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    head = trimesh.creation.icosphere(subdivisions=3, radius=2.0)
    head.apply_translation([0.0, 0.0, 11.0])
    return trimesh.util.concatenate([band, head])


def _as_drawn(mesh: trimesh.Trimesh, bodies: int = 1):
    """A non-ring general body of `mesh`, placed as given."""
    return FF.build(mesh, Request(part="piece", kind="pendant", size_mm=float(mesh.extents.max()), framed=True,
                                  bodies=bodies))


def _holes(mesh: trimesh.Trimesh) -> int:
    return sum((2 - b.euler_number) // 2 for b in mesh.split(only_watertight=False))


def test_a_wire_lattice_keeps_its_openings():
    """Every section was thickened to 0.6 mm, above what designers ship (CONVENTIONS §4): filigree closed (FF-05)."""
    rods = [trimesh.creation.cylinder(0.25, segment=seg) for k in range(5)
            for seg in ([(k, -0.25, 0), (k, 4.25, 0)], [(-0.25, k, 0), (4.25, k, 0)])]
    lattice = trimesh.boolean.union(rods, engine="manifold")
    result = _as_drawn(lattice)
    assert _holes(result.mesh) == _holes(lattice) == 16, _holes(result.mesh)
    assert abs(result.mesh.volume / lattice.volume - 1) < 0.1, (result.mesh.volume, lattice.volume)


def test_a_chain_stays_links():
    """Three interlocked links of 0.5 mm wire stay three bodies, not a rod (FF-05)."""
    links = []
    for k in range(3):
        link = trimesh.creation.torus(1.5, 0.25, major_sections=96, minor_sections=24)
        if k % 2:
            link.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        links.append(link.apply_translation((1.9 * k, 0, 0)))
    chain = trimesh.util.concatenate(links)
    result = _as_drawn(chain, bodies=3)
    walls = result.report["stages"]["walls"]
    assert result.report["bodies"] == 3 and not walls["bridges"], walls
    assert abs(result.mesh.volume / chain.volume - 1) < 0.1, (result.mesh.volume, chain.volume)


def test_a_sketch_that_would_be_thickened_away_is_refused_with_where_and_how_much():
    """A sheet far under the floor was thickened without a word into another shape (FF-05)."""
    try:
        _as_drawn(trimesh.creation.box((8.0, 8.0, 0.12)))
    except FreeformError as e:
        assert e.step == "walls" and "mm3" in str(e) and "around (" in str(e), e
    else:
        raise AssertionError("built a sheet of twice the metal and said nothing")


def test_a_framed_sketch_stays_where_it_is():
    """Stone places are measured on the framed sketch: placing it again must not move or scale it."""
    ring = framed_ring()
    placed, info = FF.place_sketch(ring, Request(part="ring", finger_hole=FingerHole(17.0), framed=True))
    assert info["framed"] is True
    assert placed is not ring and np.array_equal(placed.vertices, ring.vertices)
    assert np.array_equal(placed.faces, ring.faces)


def test_the_delivered_file_has_no_pinch_edge():
    """Exact CAD may leave two sheets meeting along an edge in the file (here: two cubes joined by a neck thinner
    than the reader's weld). Such a body is not delivered."""
    pinched = m3d.Manifold.cube((2, 2, 2)) + m3d.Manifold.cube((2, 2, 2)).translate((2 - 2e-6, 2 - 2e-6, 0))
    apply, FF.FN.apply = FF.FN.apply, lambda body, request: (pinched, [], [])
    try:
        FF.build(trimesh.creation.box((4.0, 4.0, 2.0)), Request(part="tag", kind="pendant", size_mm=4.0))
    except FreeformError as e:
        assert e.step == "function" and "pinch" in str(e), e
    else:
        raise AssertionError("a body with a pinch edge was delivered")
    finally:
        FF.FN.apply = apply


def test_the_finger_band_is_filled_before_the_surface_fit():
    """A wire band thinner than the finger band: its fill is fitted with the surface (no seam and no flat facets
    around the hole, rg112's detail failure), and the exact step only bores."""
    wire = trimesh.creation.torus(9.0, 0.45, major_sections=180, minor_sections=32)
    wire.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    result = FF.build(wire, Request(part="ring", finger_hole=FingerHole(17.0), framed=True))
    assert result.report["stages"]["band"]["sectors_filled"] > 100, result.report["stages"]["band"]
    bore = next(e for e in result.report["exact"] if e["element"] == "finger_hole")
    assert bore["sectors_filled"] == 0, bore


def test_a_sketch_that_is_no_manifold_is_repaired_before_its_frame_is_read():
    """CB05: canonicalise clears the bore with a boolean and stopped on the raw sketch."""
    ring = framed_ring()
    band = ring.split(only_watertight=False)[0]
    a, b = band.vertices[band.faces[0][:2]]
    fin = trimesh.Trimesh([a, b, (a + b) / 2 + [0.0, 0.0, 0.3]], [[0, 1, 2]], process=False)
    torn = trimesh.util.concatenate([ring, fin])
    torn.merge_vertices()
    pipeline = FF._engine("pipeline")
    canonicalise = pipeline.canonicalise

    def clears_the_bore(mesh):  # what canonicalise does where it finds no hole at first
        FF._engine("seats").trimesh_to_manifold(mesh)
        return canonicalise(mesh)

    pipeline.canonicalise = clears_the_bore
    try:
        placed, info = FF.place_sketch(torn, Request(part="ring", finger_hole=FingerHole(17.0)))
    finally:
        pipeline.canonicalise = canonicalise
    assert info["repaired_before_frame"] is True
    assert FF._engine("repair")._ok(FF._engine("repair").to_manifold(placed))
    assert abs(info["hole_found_mm"] * info["scale"] - 17.0) < 0.01, info


def test_a_dense_seamed_sketch_is_read_light_and_stays_closed():
    """FF-06: a sketch arrives at 2 M faces with its texture seams unwelded, and every step paid for them (CB03
    270 s, 5.9 GB). It is read at SKETCH_FACES, welded first so that no seam tears open, and the built solid is the
    same piece."""
    band = trimesh.creation.torus(9.5, 1.0, major_sections=1400, minor_sections=400)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    loose = band.copy()                                   # a seam: every corner of these faces has its own copy
    seam = np.flatnonzero(loose.triangles_center[:, 0] > 9.0)
    faces = loose.faces.copy()
    faces[seam] = len(loose.vertices) + np.arange(3 * len(seam)).reshape(-1, 3)
    sketch = trimesh.Trimesh(np.r_[loose.vertices, loose.triangles[seam].reshape(-1, 3)], faces, process=False)
    assert len(sketch.faces) > 2 * FF.SKETCH_FACES and not sketch.is_watertight

    result = FF.build(sketch, Request(part="ring", finger_hole=FingerHole(17.0), framed=True))

    assert len(result.placed.faces) <= FF.SKETCH_FACES, len(result.placed.faces)
    assert result.placed.is_watertight, "the seam tore open"
    assert result.mesh.is_watertight and result.report["bodies"] == 1
    assert abs(result.mesh.extents[0] - band.extents[0]) < 0.05, result.mesh.extents
    assert result.report["sketch_missed_p99_mm"] < 0.1, result.report["sketch_missed_p99_mm"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name, flush=True)
