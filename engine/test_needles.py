"""needles.py: the zero-area faces a flip cannot remove.  uv run python engine/test_needles.py"""
import export
import needles
import numpy as np
import trimesh


def box_with_needle(along: float) -> trimesh.Trimesh:
    """A closed 1 mm box, one edge split `along` it from its start on one side only: a face of no area."""
    box = trimesh.creation.box((1, 1, 1))
    f = box.faces.tolist()
    a, c = f[0][0], f[0][1]
    m = len(box.vertices)
    edge = box.vertices[c] - box.vertices[a]
    v = np.r_[box.vertices, [box.vertices[a] + edge * along]]
    other = next(t for t in f[1:] if a in t and c in t)
    k = other.index(c)                                           # it runs the shared edge the other way: c -> a
    d = other[(k + 2) % 3]
    rest = [t for t in f if t != other]
    return trimesh.Trimesh(v, rest + [[c, m, d], [m, a, d], [a, c, m]], process=False)


def flat_faces(mesh: trimesh.Trimesh) -> int:
    return int((mesh.area_faces < export.DEGENERATE_MM2).sum())


def test_a_needle_with_a_very_short_edge_is_collapsed():
    mesh = box_with_needle(1e-5)
    assert flat_faces(mesh) == 1 and mesh.is_watertight
    out, done = needles.collapse(mesh, export.DEGENERATE_MM2)
    assert done == 1 and flat_faces(out) == 0 and out.is_watertight and abs(out.volume - 1.0) < 1e-5   # the corner moves 1e-5 mm


def test_a_needle_with_long_edges_is_left_for_the_flip():
    mesh = box_with_needle(0.5)
    out, done = needles.collapse(mesh, export.DEGENERATE_MM2)
    assert done == 0 and out is mesh


def test_a_clean_mesh_comes_back_as_it_is():
    box = trimesh.creation.box((1, 1, 1))
    assert needles.collapse(box, export.DEGENERATE_MM2) == (box, 0)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
