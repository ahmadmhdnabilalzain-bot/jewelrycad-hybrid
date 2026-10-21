"""Self-check for engine/pave_extent.py and escalate.rebuild_pave(prefer=) (#136, CB01: the photo paves the whole
face, but distance from the figure reached the neck before the cheeks).
- photo_pave_mask finds a sparkling pavé field and leaves smooth polished gold out
- paved_points maps the photo's pavé onto the faces the pose sees, and mirrors it across a head plane onto the
  side the photo hides; nothing lands on the far side
- a covering field paves the photo-paved faces first, even on the tile farthest from the figure
Run: uv run python engine/test_pave_extent.py"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import escalate as E  # noqa: E402
import pave_extent as PE  # noqa: E402
import test_escalate as TE  # noqa: E402


def gold_photo(n=600, seed=0):
    """A polished gold disc, its left half set with melee: white sparkles with dark facets between them."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:n, :n]
    mask = (xx - n / 2) ** 2 + (yy - n / 2) ** 2 < (0.45 * n) ** 2
    shade = 0.55 + 0.35 * (yy / n)                               # a smooth studio gradient on the gold
    rgb = np.stack([shade, 0.78 * shade, 0.38 * shade], -1)       # yellow gold: saturation ≈ 0.6
    pave = mask & (xx < n / 2 - 5)
    for cy, cx in rng.uniform(0, n, (6000, 2)).astype(int):        # stones of ≈ 5 px: a bright core and a dark rim
        if pave[cy, cx]:
            rgb[max(cy - 3, 0):cy + 3, max(cx - 3, 0):cx + 3] = 0.15
            rgb[max(cy - 1, 0):cy + 2, max(cx - 1, 0):cx + 2] = 0.95
    rgb[~mask] = 1.0
    return rgb, mask, pave


class OrthoPose:
    """photo_map.PhotoPose's projection for a camera on +Z, 20 px/mm, the origin at the image centre."""
    view_dir = np.array([0.0, 0.0, 1.0])

    def __init__(self, n):
        self.n, self.s = n, 20.0

    def project(self, pts):
        pts = np.asarray(pts, float)
        return np.stack([self.n / 2 + pts[:, 0] * self.s, self.n / 2 - pts[:, 1] * self.s], 1), pts[:, 2]

    def visible(self, pts, ref=None, **_):
        return np.ones(len(pts), bool)        # a sphere is convex: facing the camera is visible


def test_mask():
    rgb, mask, pave = gold_photo()
    pm = PE.photo_pave_mask(rgb, mask)
    inner = pave & (np.abs(np.arange(pave.shape[1]) - pave.shape[1] / 2) > 20)[None, :]
    gold = mask & ~pave
    got, leak = pm[inner].mean(), pm[gold & (np.arange(pave.shape[1]) > pave.shape[1] / 2 + 20)[None, :]].mean()
    assert got > 0.75 and leak < 0.03, (got, leak)
    assert not PE.photo_pave_mask(np.where(mask[..., None], rgb[300, 500], 1.0), mask).any(), 'plain gold is no pavé'
    print(f'photo_pave_mask: {got:.0%} of the pavé half found, {leak:.1%} of the polished half')


def test_points():
    n = 600
    sphere = trimesh.creation.icosphere(4, radius=10.0)
    region = np.zeros((n, n), bool)
    region[:, : n // 2] = True                              # the photo's left half (x < 0) is paved
    pose = OrthoPose(n)
    pts = PE.paved_points(sphere, pose, region, n=40_000)
    assert len(pts) and (pts[:, 2] > -0.05).all() and (pts[:, 0] < 0.05).all(), 'only the seen, paved quarter'
    both = PE.paved_points(sphere, pose, region, plane=([0, 0, 0], [1, 0, 0]), n=40_000)
    right = both[both[:, 0] > 1.0]
    assert len(right) > 0.8 * (len(both) - len(right)), (len(right), len(both))     # mirrored onto the hidden side
    off = PE.paved_points(sphere, pose, region, plane=([0, 0, 0], [0, 0, 1]), n=40_000)
    assert (off[:, 2] < -1).any(), 'a plane facing the camera mirrors onto the back'
    bad = PE.paved_points(trimesh.creation.box([20, 20, 2]), pose, region, plane=([30, 0, 0], [1, 0, 0]), n=40_000)
    assert (bad[:, 0] < 0.05).all(), 'a mirror image off the surface is dropped'
    mask = PE.near(sphere, right, 0.5)
    assert mask.any() and (sphere.triangles_center[mask, 0] > 0).all()
    print(f'paved_points: {len(both) - len(right)} seen, {len(right)} mirrored onto the hidden side')


def test_prefer():
    m = trimesh.creation.annulus(8.5, 10.5, 6.0, sections=8)
    for _ in range(4):
        m = m.subdivide()
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    rec = NS(stones=[{'size': {'width': 1.2, 'length': 1.2}}])
    head = NS(role='melee', setting='pave', count=40, arrangement='pave_field', field_rel=None)
    s = TE.spec(stones=[head])
    origin = E.cover_origin(m, 17.0)
    tiles = E.cover_regions(m, 17.0)
    far = max(tiles, key=lambda t: np.linalg.norm(m.triangles_center[t].mean(0) - origin))
    photo = m.triangles_center[far]
    out, settings, rep = E.rebuild_pave(m, s, rec, 'cz', 17.0, prefer=photo)
    row = next(r for r in rep['groups'] if 'photo_tiles' in r)
    assert row["photo_tiles"] == 1, rep["groups"]
    pos = np.array([f[:3, 3] for st in settings for _, f, _ in st.stones])
    on = PE.near(m, photo, 0.5)
    from scipy.spatial import cKDTree
    d, _ = cKDTree(m.triangles_center[on]).query(pos)
    assert len(pos) == 40 and (d < 1.0).sum() >= 10, (len(pos), (d < 1.0).sum())
    _, settings0, _ = E.rebuild_pave(m, s, rec, 'cz', 17.0)     # without the photo: the nearest tiles, not that one
    pos0 = np.array([f[:3, 3] for st in settings0 for _, f, _ in st.stones])
    assert (cKDTree(m.triangles_center[on]).query(pos0)[0] < 1.0).sum() == 0
    _, _, rep2 = E.rebuild_pave(m, s, rec, 'cz', 17.0, prefer=photo[:3])   # a glint orders nothing
    assert not any('photo_tiles' in r for r in rep2['groups'])
    assert out.is_watertight
    print(f'prefer: {(d < 1.0).sum()} of {len(pos)} stones on the photo-paved tile, farthest from the figure')


def test_photo_admits():
    """A head's underside overhangs the band, low and turned to the finger: no outward rule paves it, the photo
    does (CB01's jaw and chin: 54 mm² of its paved face)."""
    ring = trimesh.creation.annulus(8.5, 10.5, 6.0, sections=64).apply_transform(
        trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    head = trimesh.creation.box([12.0, 8.0, 6.0]).apply_translation([0, 0, 13.5])     # z 10.5 → 16.5
    m = trimesh.boolean.union([ring, head], engine='manifold')
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, max_edge=0.5)
    m = trimesh.Trimesh(v, f)
    c, n = m.triangles_center, m.face_normals
    jaw = (n[:, 2] < -0.99) & (np.abs(c[:, 2] - 10.5) < 0.05)                           # the underside, facing down
    assert jaw.any()
    plain = np.logical_or.reduce(E.cover_regions(m, 17.0))
    seen = np.logical_or.reduce(E.cover_regions(m, 17.0, photo=jaw))
    bore = np.hypot(c[:, 0], c[:, 2]) < 8.5 + 0.3
    assert plain[jaw].mean() < 0.05 and seen[jaw].mean() > 0.9, (plain[jaw].mean(), seen[jaw].mean())
    tiles = E.cover_regions(m, 17.0, photo=bore)          # a photo mask on the finger side admits nothing
    assert not any(t[bore].any() for t in tiles)
    print(f'photo admits: {seen[jaw].mean():.0%} of the overhanging jaw paved with the photo, '
          f'{plain[jaw].mean():.0%} without; the bore never')


if __name__ == '__main__':
    test_mask()
    test_points()
    test_prefer()
    test_photo_admits()
    print('test_pave_extent: OK')
