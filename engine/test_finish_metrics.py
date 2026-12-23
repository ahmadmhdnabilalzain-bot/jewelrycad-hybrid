"""Run: uv run python engine/test_finish_metrics.py (offline, synthetic meshes with a known answer)."""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import finish_metrics as F  # noqa: E402


def noisy(m, sigma, seed=0):
    """A copy with every vertex pushed along its normal by N(0, sigma) mm: a rippled, unpolished surface."""
    m = m.copy()
    rng = np.random.default_rng(seed)
    m.vertices = m.vertices + m.vertex_normals * rng.normal(0, sigma, (len(m.vertices), 1))
    return m


def test_polish():
    clean = trimesh.creation.icosphere(subdivisions=6, radius=4.0)
    rough = noisy(clean, 0.015)
    a = F.measure(clean, parts=('surface',))
    b = F.measure(rough, parts=('surface',))
    assert a['surface_noise_um'] < 2.0, a
    assert b['surface_noise_um'] > 3 * a['surface_noise_um'] and b['normal_jitter_deg'] > a['normal_jitter_deg'], (a, b)
    print(f"polish: sphere {a['surface_noise_um']} µm, rippled {b['surface_noise_um']} µm")


def test_crisp_edges():
    box = trimesh.creation.box((6, 4, 2)).subdivide_to_size(0.2)
    rounded = box.copy()
    for _ in range(25):  # Laplacian smoothing rolls every edge (what a blurred AI edge looks like)
        trimesh.smoothing.filter_laplacian(rounded, lamb=0.5, iterations=1)
    a = F.measure(box, parts=('surface',))
    b = F.measure(rounded, parts=('surface',))
    assert a['edge_crispness'] is not None and a['edge_crispness'] > 0.3, a
    assert b['edge_crispness'] is None or b['edge_crispness'] < a['edge_crispness'] - 0.15, (a, b)
    assert a['sharp_edge_share'] > b['sharp_edge_share'], (a, b)
    print(f"edges: box crispness {a['edge_crispness']}, rounded {b['edge_crispness']}")


def beads(sizes, pitch=1.0):
    """A 0.6 mm plate with a row of domed beads of the given diameters, one solid (manifold3d union)."""
    import manifold3d as m3d
    solid = m3d.Manifold.cube((len(sizes) * pitch + 1, 3, 0.6), center=True)
    for i, d in enumerate(sizes):
        solid = solid + m3d.Manifold.sphere(d / 2, 96).translate(((i - (len(sizes) - 1) / 2) * pitch, 0, 0.3))
    m = solid.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts))


def test_repeated_elements():
    even = F.caps(beads([0.6] * 10))
    rng = np.random.default_rng(3)
    uneven = F.caps(beads(list(rng.uniform(0.4, 0.95, 10))))
    assert 8 <= even['count'] <= 12, even
    assert even['size_cv'] < 0.12, even
    assert uneven['size_cv'] is not None and uneven['size_cv'] > even['size_cv'] + 0.08, (even, uneven)
    print(f"beads: even {even['count']} caps cv {even['size_cv']}, uneven cv {uneven['size_cv']}")


def test_symmetry_and_grade():
    m = trimesh.creation.torus(9.0, 1.0, major_sections=128, minor_sections=48)
    s = F.symmetry(m, ring=False)
    assert s['score'] > 0.95 and s['error_mm'] < 0.05, s
    g = F.house_level({'surface_noise_um': 1.0, 'edge_crispness': 0.5, 'repeated_size_cv': None}, castability='warn')
    assert g['passed'] and set(g['metrics']) == {'surface_noise_um', 'castability'}, g  # crispness: same-design only
    g = F.house_level({'surface_noise_um': 99.0, 'normal_jitter_deg': 1.0}, castability='fail')
    assert not g['passed'] and set(g['failing']) == {'surface_noise_um', 'castability'}, g
    assert F.house_level({})['passed'] is None  # SURFACE-23: nothing measured is no pass
    print(f"symmetry: torus score {s['score']}, error {s['error_mm']} mm; grading ok")


if __name__ == '__main__':
    test_polish()
    test_crisp_edges()
    test_repeated_elements()
    test_symmetry_and_grade()
    print('finish_metrics: all checks passed')
