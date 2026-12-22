"""Self-checks of engine/cad/sculpt.py (track D, #291): synthetic known-answer shapes, plain asserts, no network,
no Tripo. Run from engine/:  uv run python cad/test_sculpt.py"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# run from engine/cad (CI): this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

from cad import sculpt as S  # noqa: E402

CUBE_V = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
CUBE_F = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])


def _all_sharp(F, s):
    E, _, _, _ = S.edge_table(F)
    return {(int(a), int(b)): s for a, b in E}


def test_catmull_clark():
    smooth, M = S.subdivide(S.Poly(CUBE_V, CUBE_F), 4)
    m = smooth.to_trimesh()
    assert m.is_watertight and m.is_winding_consistent
    assert 0.30 < m.volume < 0.36, m.volume                        # the CC limit of a unit cube is a rounded blob
    assert np.allclose(M.sum(1), 1.0)                              # affine: every child is a weighted mean
    sharp, _ = S.subdivide(S.Poly(CUBE_V, CUBE_F, _all_sharp(CUBE_F, 10.0)), 3)
    assert abs(sharp.to_trimesh().volume - 1.0) < 1e-9            # infinitely sharp creases keep the cube exact
    semi, _ = S.subdivide(S.Poly(CUBE_V, CUBE_F, _all_sharp(CUBE_F, 2.0)), 4)
    v = semi.to_trimesh().volume
    assert 0.9 < v < 1.0, v                                       # semi-sharp: crisp, slightly rounded edges
    ico = trimesh.creation.icosahedron()
    tri, _ = S.subdivide(S.Poly(ico.vertices.copy(), np.c_[ico.faces, -np.ones(20, int)]), 3)
    r = np.linalg.norm(tri.V, axis=1)
    assert tri.to_trimesh().is_watertight and r.std() / r.mean() < 0.01   # triangles are handled (mixed cages)


def test_split_pinches():
    # two tetrahedra glued on one edge: that edge has 4 faces
    V = np.array([[0, 0, 0], [0, 0, 1], [1, 0, 0.5], [0, 1, 0.5], [-1, 0, 0.5], [0, -1, 0.5]], float)
    F = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2],
                  [0, 4, 1], [0, 5, 4], [1, 4, 5], [0, 1, 5]])
    assert not S.is_closed_manifold(np.c_[F, -np.ones(len(F), int)])
    V2, F2 = S.split_pinches(V, F)
    assert S.is_closed_manifold(np.c_[F2, -np.ones(len(F2), int)]) and len(V2) == len(V) + 2


def test_touching_sheets_stay_apart_in_the_stl():
    """The pinch repair leaves two vertices on one spot; an STL welds them back into a four-face edge."""
    V = np.array([[0, 0, 0], [0, 0, 1], [1, 0, 0.5], [0, 1, 0.5], [-1, 0, 0.5], [0, -1, 0.5]], float)
    F = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2], [0, 4, 1], [0, 5, 4], [1, 4, 5], [0, 1, 5]])
    V = np.vstack([V, V[:2]])                       # the second tetrahedron gets its own copy of the shared edge
    F[4:] = np.where(F[4:] < 2, F[4:] + 6, F[4:])
    touching = trimesh.Trimesh(V, F, process=False)
    welded = lambda m: trimesh.Trimesh(np.asarray(m.vertices, np.float32), m.faces, process=True)
    assert not welded(touching).is_watertight
    assert welded(S.separate_touches(touching)).is_watertight


def test_cage_closes_between_thin_walls():
    """A comb of 0.5 walls 0.1 apart: the decimation presses neighbouring sheets onto shared edges; the pinch repair
    must still give every edge two faces."""
    walls = [trimesh.creation.box((0.5, 3, 2)) for _ in range(8)]
    for i, w in enumerate(walls):
        w.apply_translation((i * 0.6, 0, 1))
    base = trimesh.creation.box((4.8, 3, 0.5))
    base.apply_translation((2.1, 0, 0))
    clean, _ = S.clean_volume(trimesh.boolean.union(walls + [base], engine="manifold"))
    cage = S.decimate(clean, 0.4)
    assert cage.is_watertight and cage.is_winding_consistent
    assert abs(cage.volume - clean.volume) < 0.05 * clean.volume, (cage.volume, clean.volume)


def _noisy_sphere(r=3.0, noise=0.02, seed=0):
    m = trimesh.creation.icosphere(subdivisions=6, radius=r)
    rng = np.random.default_rng(seed)
    m.vertices += m.vertex_normals * rng.normal(0, noise, (len(m.vertices), 1))
    return m


def test_fit_denoises():
    ref = _noisy_sphere()
    P, N = S._sample(ref, 0.03)
    cage = S.decimate(trimesh.creation.icosphere(subdivisions=5, radius=3.0), 0.6)
    poly = S.pair_quads(cage)
    assert (poly.sizes == 4).sum() > 0.3 * len(poly.F)            # quad-dominant
    poly = S.fit_cage(poly, P, N, levels=2, iters=3)
    fin, _ = S.subdivide(poly, 2)
    r = np.linalg.norm(fin.V, axis=1)
    assert abs(r.mean() - 3.0) < 0.01, r.mean()                    # the form is kept
    assert r.std() < 0.4 * 0.02, r.std()                          # the 20 µm noise is mostly gone


def _soft_box(r=0.15, pitch=0.03):
    """A 4 x 3 x 2 box whose edges Tripo-style rounded over r = 0.15 (marching cubes of a rounded-box SDF)."""
    from skimage.measure import marching_cubes
    half = np.array([2.0, 1.5, 1.0])
    ax = [np.arange(-h - 0.2, h + 0.2 + pitch, pitch) for h in half]
    X = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    q = np.abs(X) - (half - r)
    d = np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
    d[np.abs(d) < 1e-6] = 1e-6                                     # an exact 0 on a node: non-manifold MC faces
    v, f, _, _ = marching_cubes(d, 0.0, spacing=(pitch,) * 3)
    m = trimesh.Trimesh(v + np.array([a[0] for a in ax]), f[:, ::-1])
    if m.volume < 0:
        m.invert()
    return m


def test_creases_crisp():
    # Tripo rounds a designer's crisp edge: the sculpt finds the box's edges and cuts them crisp again
    import finish_metrics as FM
    ref = _soft_box()
    P, N = S._sample(ref, 0.02)
    out, rep = S.sculpt_mesh(ref, ring=False, cage_mm=0.4, final_edge=0.05, pitch=0.04)
    st = rep["stages"]["fit_creases"]
    assert st["creases"] >= 12 and st["feature_anchors"] > 0, st
    rng = np.random.default_rng(0)
    crisp = {}
    for k, m in (("ref", ref), ("out", out)):
        p, n, _ = FM.samples(m, 0.02)
        crisp[k] = FM.noise_and_edges(p, n, S.cKDTree(p), rng)["edge_crispness"]
    assert crisp["out"] > crisp["ref"] + 0.2, crisp                 # crisp CAD edges, not Tripo's roll
    # the form is kept: within 0.1 mm of the box (whose own corners are rounded by 0.15)
    d = np.abs(trimesh.proximity.signed_distance(ref, out.vertices[::40]))
    assert np.percentile(d, 99) < 0.1, np.percentile(d, 99)
    # the reference's flanks: a rounded box edge reads as an edge, a face centre and a smooth sphere do not
    tree = S.cKDTree(P)
    q = np.array([[2.0, 0.0, 1.0], [0.0, 1.5, 1.0], [0.0, 0.0, 1.0], [1.0, 0.5, 1.0]])
    q = q - ref.vertex_normals[ref.kdtree.query(q)[1]] * 0.02
    assert S.ref_flanks(q, P, N, tree).tolist() == [True, True, False, False]
    sph = _noisy_sphere(noise=0.0)
    Ps, Ns = S._sample(sph, 0.03)
    assert not S.ref_flanks(Ps[:200], Ps, Ns, S.cKDTree(Ps)).any()


def test_relief_strands_and_scales():
    # a flat patch with ridges (pitch 0.6) on one half and bumps (pitch 1.5) on the other
    n = 400
    x, y = np.meshgrid(np.linspace(0, 12, n), np.linspace(0, 6, n // 2))
    z = np.where(x < 6, 0.05 * np.sin(2 * np.pi * y / 0.6),
                 0.09 * np.sin(2 * np.pi * x / 1.5) * np.sin(2 * np.pi * y / 1.5))
    V = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    idx = np.arange(x.size).reshape(x.shape)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    T = np.vstack([np.c_[a, b, c], np.c_[a, c, d]])
    ana = S.analyse_relief(V, T, z.ravel(), 12 / n)
    inner = (V[:, 1] > 1.5) & (V[:, 1] < 4.5)
    left, right = inner & (V[:, 0] > 1.5) & (V[:, 0] < 4.5), inner & (V[:, 0] > 7.5) & (V[:, 0] < 10.5)
    assert np.mean(ana["zone"][left] == 2) > 0.8                   # ridges → strands
    assert np.mean(ana["zone"][right] == 1) > 0.8                  # bumps → scales
    assert abs(np.median(ana["along"][left][:, 0] ** 2) - 1) < 0.1  # strands run along x
    assert 0.45 < np.median(ana["pitch"][left]) < 0.8
    assert 1.2 < np.median(ana["pitch"][right]) < 1.8
    Vn = np.tile([0, 0, 1.0], (len(V), 1))
    m = left.copy()
    disp = S.synthesize_relief(V, T, Vn, [{"kind": "strands", "mask": m, "pitch": 0.6, "depth": 0.1,
                                           "along": ana["along"]}])
    prof = disp[m & (np.abs(V[:, 0] - 3) < 0.02)]
    assert 0.08 < np.ptp(prof) <= 0.1001, np.ptp(prof)             # the regenerated relief has the asked depth
    sc = S.imbricated_scales(V, right, 1.5, np.tile([1.0, 0, 0], (len(V), 1)))
    assert sc[right].min() >= 0 and sc[right].max() <= 1 and (sc[right] > 0.5).mean() > 0.3
    C = S.lloyd_centres(V[right], 1.5)
    nn = trimesh.points.PointCloud(C).kdtree.query(C, 2)[0][:, 1]
    assert nn.std() / nn.mean() < 0.2                              # evenly spaced, like a designer's scale grid


def test_wires():
    # a straight wire: a closed solid of the asked section
    pts = np.c_[np.linspace(0, 3, 101), np.zeros(101), np.zeros(101)]
    t = S.tube(pts, np.tile([0, 0, 1.0], (101, 1)), 0.14)
    assert t.is_watertight and t.volume > 0
    prism = 0.5 * 12 * 0.14 ** 2 * np.sin(2 * np.pi / 12)          # the 12-gon section
    assert 3 * prism < t.volume < 3 * prism + 4 / 3 * np.pi * 0.14 ** 3  # the run + two (faceted) hemispheres
    # imbricated rims on a flat patch: arcs, each of them a crisp, castable round wire, unioned into one solid
    n = 240
    x, y = np.meshgrid(np.linspace(0, 12, n), np.linspace(0, 12, n))
    V = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    Vn = np.tile([0, 0, 1.0], (len(V), 1))
    mask = (np.abs(V[:, 0] - 6) < 4.5) & (np.abs(V[:, 1] - 6) < 4.5)
    lines, C, dish = S.scale_rims(V, Vn, mask, 1.5, np.tile([1.0, 0, 0], (len(V), 1)))
    assert len(C) > 20 and len(lines) >= len(C) * 0.8
    full = [p for p, _ in lines if len(p) > 0 and np.allclose(p[0], p[-1])]
    assert len(full) < 0.3 * len(lines)                            # most rims are partly covered: imbrication
    w = S.wires_manifold(lines)
    assert w is not None and w.status().name == "NoError" and w.volume() > 0
    assert 0 <= dish.min() and dish.max() <= 1


def test_sculpt_mesh_end_to_end():
    # a bumpy torus: a stand-in organic figure with relief; symmetric about x = 0
    tor = trimesh.creation.torus(major_radius=6, minor_radius=1.6, major_sections=160, minor_sections=64)
    v = tor.vertices
    ang = np.arctan2(v[:, 1], v[:, 0])
    bump = 0.07 * np.cos(14 * ang) ** 2 * (np.abs(v[:, 2]) < 1.2)
    rng = np.random.default_rng(1)
    tor.vertices = v + tor.vertex_normals * (bump + rng.normal(0, 0.008, len(v)))[:, None]
    zone = {"kind": "scales", "where": lambda P: P[:, 2] > 0.6, "pitch": 1.2, "depth": 0.12}
    out, rep = S.sculpt_mesh(tor, symmetry="mirror", relief=[zone], ring=False, cage_mm=0.6, final_edge=0.1,
                             pitch=0.08)
    g = rep["guards"]
    assert rep["stages"]["relief"]["zones"][0]["kind"] == "scales"
    assert g["ok"], g
    assert 0.95 < g["volume_vs_ref"] < 1.05
    # nothing of the reference surface is delivered
    d, _ = trimesh.points.PointCloud(tor.vertices).kdtree.query(out.vertices[:5000])
    assert np.mean(d < 1e-6) < 0.001
    # exactly mirror-symmetric across the found plane
    import symmetry as Sy
    plane = Sy.detect(out, ring=False)[0][1]
    assert plane.rms_mm < 0.01, plane.rms_mm


def _manifold_mesh(part):
    mo = part.shape.to_mesh()
    return trimesh.Trimesh(np.asarray(mo.vert_properties)[:, :3], np.asarray(mo.tri_verts), process=False)


def _build(mesh, region, id_mm=None):
    sc = S.Sculpt()
    [part] = sc.build(sc.fit(S.Ref(spec=None, mesh=mesh, id_mm=id_mm), region))
    return part, _manifold_mesh(part)


def _beaded_slab(amp=0.07, pitch=0.6, nu=241, nv=201):
    """A closed 6 x 5 x 1.5 slab whose top carries rows of beads `pitch` apart, 2·amp high (ring-scale pavé, hair)."""
    u, v = np.meshgrid(np.linspace(-3, 3, nu), np.linspace(-2.5, 2.5, nv), indexing="ij")
    top = np.stack([u, v, amp * np.cos(2 * np.pi * u / pitch) * np.cos(2 * np.pi * v / pitch)], -1)
    bottom = np.stack([u, v, np.full_like(u, -1.5)], -1)
    V = np.concatenate([top.reshape(-1, 3), bottom.reshape(-1, 3)])
    n = nu * nv
    i = np.arange(n).reshape(nu, nv)
    a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    up = np.concatenate([np.c_[a, b, c], np.c_[a, c, d]])
    loop = np.concatenate([i[:, 0], i[-1, 1:], i[::-1, -1][1:], i[0, ::-1][1:-1]])
    nxt = np.roll(loop, -1)
    sides = np.concatenate([np.c_[nxt, loop, loop + n], np.c_[nxt, loop + n, nxt + n]])
    return trimesh.Trimesh(V, np.concatenate([up, up[:, ::-1] + n, sides]), process=False)


def test_fine_detail_of_a_figure_is_kept():
    """Beading 0.6 apart and 0.14 high must survive the sculpt: a 0.4 cage with fairness 0.3 delivered it flat."""
    amp, pitch = 0.07, 0.6
    _, m = _build(_beaded_slab(amp, pitch), {})
    P = m.vertices[(np.abs(m.vertices[:, 0]) < 2) & (np.abs(m.vertices[:, 1]) < 1.5) & (m.vertices[:, 2] > -0.5)]
    wave = np.cos(2 * np.pi * P[:, 0] / pitch) * np.cos(2 * np.pi * P[:, 1] / pitch)
    kept = np.linalg.lstsq(np.c_[wave, np.ones(len(P))], P[:, 2], rcond=None)[0][0] / amp
    assert kept > 0.4, kept


def test_region_of_a_figure_is_a_closed_solid():
    """The plan sculpts only the head region (`where`): the cut must close, not leave an open skin."""
    ball = trimesh.creation.icosphere(subdivisions=5, radius=3.0)
    part, m = _build(ball, {"where": lambda P: P[:, 2] > 0.0})
    half = 0.5 * 4 / 3 * np.pi * 27
    assert m.is_watertight and abs(m.volume - half) < 0.05 * half, (m.is_watertight, m.volume, half)
    assert part.meta["guards"]["bodies"] == 1 and m.bounds[0, 2] > -0.15, m.bounds


def test_engraved_lines_on_a_slab_get_no_beads():
    """Raised lines narrower than the floor, standing on metal, are relief and not walls: nothing is added on top."""
    slab = trimesh.creation.box((4, 4, 2))
    ridges = [trimesh.creation.box((0.2, 3, 0.3)) for _ in range(5)]
    for i, r in enumerate(ridges):
        r.apply_translation((-0.8 + 0.4 * i, 0, 1.1))           # 0.2 proud of the top face at z = 1
    ref = trimesh.boolean.union([slab] + ridges, engine="manifold")
    clean, _ = S.clean_volume(ref, floor=0.5)
    assert clean.bounds[1][2] < ref.bounds[1][2] + 0.04, clean.bounds[1][2] - ref.bounds[1][2]


def test_thin_sheet_is_thickened_to_the_floor():
    """A 0.15 mm fin of the sketch cannot cast: it is delivered at least MIN_WALL_MM thick; the body is unchanged."""
    block = trimesh.creation.box((4.0, 4.0, 3.0))
    fin = trimesh.creation.box((3.0, 0.15, 3.0))
    fin.apply_translation((0, 0, 2.6))
    ref = trimesh.boolean.union([block, fin], engine="manifold")
    _, m = _build(ref, {})
    hits, _, _ = m.ray.intersects_location([[0.0, -5.0, 3.2]], [[0.0, 1.0, 0.0]])
    t = np.ptp(hits[:, 1])
    assert t >= S.MIN_WALL_MM - 0.05, t
    side, _, _ = m.ray.intersects_location([[-5.0, 0.0, 0.0]], [[1.0, 0.0, 0.0]])
    assert abs(np.ptp(side[:, 0]) - 4.0) < 0.1, np.ptp(side[:, 0])


def test_finger_hole_is_exact():
    """A ring figure's finger hole is exact CAD at the asked size, however lumpy the sketch's bore is."""
    ref = trimesh.creation.torus(major_radius=9.9, minor_radius=1.3, major_sections=200, minor_sections=60)
    ref.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))  # finger axis Y
    rng = np.random.default_rng(0)
    ref.vertices += ref.vertex_normals * rng.normal(0, 0.03, (len(ref.vertices), 1))
    _, m = _build(ref, {}, id_mm=17.3)
    r = np.hypot(m.triangles_center[:, 0], m.triangles_center[:, 2])
    assert abs(r.min() - 8.65) < 0.005, r.min()
    hole = np.hypot(m.vertices[:, 0], m.vertices[:, 2]).min()
    assert abs(hole - 8.65) < 0.005, hole


def _head_on_band():
    """A ring with a solid ball head: heavy enough to be scooped from the finger side."""
    band = trimesh.creation.torus(major_radius=9.9, minor_radius=1.3, major_sections=200, minor_sections=60)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))  # finger axis Y
    head = trimesh.creation.icosphere(subdivisions=5, radius=4.5)
    head.apply_translation((0, 0, 11.5))
    return trimesh.boolean.union([band, head], engine="manifold"), head


def test_back_opening_that_worsens_castability_is_not_made():
    import lighten
    ref, _ = _head_on_band()
    _, solid = _build(ref, {"open_back": False}, id_mm=17.3)  # opens when nothing forbids it: the test below
    real = lighten.castability_regression
    lighten.castability_regression = lambda before, after: True
    try:
        out, rep = S.open_heavy_back(solid, 18, True)
    finally:
        lighten.castability_regression = real
    assert rep["rejected_for_castability"] and not rep["opened"] and rep["saved_frac"] == 0.0
    assert out is solid, "the solid figure is delivered"


def test_heavy_figure_is_opened_from_the_back():
    """KNOWDATA-08: a solid figure head on a ring is scooped from the finger side; the wall under it is measured."""
    ref, head = _head_on_band()
    _, solid = _build(ref, {"open_back": False}, id_mm=17.3)
    part, m = _build(ref, {}, id_mm=17.3)
    rep = part.meta["back_opening"]
    # 9.7 % with every face labelled exactly; the simplified copy that stood in for it called 5 % too much metal hidden
    assert rep["opened"] and m.volume < 0.91 * solid.volume, (rep, m.volume, solid.volume)
    assert m.is_watertight and len(part.shape.decompose()) == 1, "open to the bore: one shell, no sealed hollow"
    # measured on the finished solid: straight down from the head's outer surface, the first void is a wall away
    up = head.vertices - head.center_mass
    top = head.vertices[up[:, 2] > 0.3 * 4.5][::5]
    inward = head.center_mass - top
    inward /= np.linalg.norm(inward, axis=1)[:, None]
    walls = []  # first stretch of metal under the surface, along the finished solid (exact rays, no sampling)
    for start, d in zip(top - inward, inward):
        hits = part.shape.ray_cast(tuple(start), tuple(start + d * 8.0))
        if len(hits) >= 2:
            walls.append((hits[1].distance - hits[0].distance) * 8.0)
    assert len(walls) > 0.9 * len(top) and min(walls) >= 1.0, (len(walls), len(top), min(walls))
    region, _ = _build(ref, {"where": lambda P: P[:, 2] > 8.0}, id_mm=17.3)
    assert "back_opening" not in region.meta, "a region of a figure is opened after the union, not before"


def test_finger_hole_cut_leaves_no_membrane():
    """A sketch with a small bore and a hollow over it (CB05): the exact hole must not leave a 0.1 web."""
    band = trimesh.creation.annulus(r_min=8.45, r_max=11.5, height=5.0, sections=200)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))  # finger axis Y
    hollow = trimesh.creation.box((3.0, 4.0, 2.0))
    hollow.apply_translation((0, 1.0, 9.75))  # from 0.1 over the 8.65 hole, open on the +Y side
    ref = trimesh.boolean.difference([band, hollow], engine="manifold")
    part, m = _build(ref, {"open_back": False}, id_mm=17.3)
    for y in (-0.5, 0.0, 0.8, 1.6):
        hits = part.shape.ray_cast((0.0, y, 0.0), (0.0, y, 12.0))
        wall = (hits[1].distance - hits[0].distance) * 12.0
        assert wall > S.MIN_WALL_MM - 0.05, (y, wall)
    assert abs(np.hypot(m.vertices[:, 0], m.vertices[:, 2]).min() - 8.65) < 0.005


def test_guards_reject_a_figure_in_pieces():
    """CADLIB-22: two loose bodies are not one figure, even when the sketch is open (no volume to compare)."""
    a, b = trimesh.creation.box((2, 2, 2)), trimesh.creation.box((2, 2, 2))
    b.apply_translation((5, 0, 0))
    both = trimesh.util.concatenate([a, b])
    g = S.guards(both, both.submesh([np.arange(len(both.faces) - 1)], append=True))
    assert not g["ok"] and g["bodies"] == 2, g


def main():
    t0 = time.time()
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        t1 = time.time()
        t()
        print(f"ok {t.__name__} {time.time() - t1:.1f}s")
    print(f"{len(tests)} passed in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
