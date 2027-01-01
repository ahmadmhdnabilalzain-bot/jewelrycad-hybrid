"""The export's grouping of pinch edges holds no list of pairs, and a build with more bare edges than any sound piece is
refused by name and place (export._pinch_clusters, export.clean_for_stl).

    python engine/test_pinch_clusters.py
"""
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import export as X  # noqa: E402

CAP_GB = 3                  # the planted case runs under this; the old grouping needed more than 4.5


def blocks(cuts: int) -> trimesh.Trimesh:
    """Two 1 mm blocks face to face, each face cut into 4 ** cuts squares: every edge of the shared face is bare."""
    a = trimesh.creation.box([1.0, 1.0, 1.0])
    v, f = a.vertices, a.faces
    for _ in range(cuts):
        v, f = trimesh.remesh.subdivide(v, f)
    return trimesh.Trimesh(np.r_[v, v + [1.0, 0, 0]], np.r_[f, f + len(v)], process=False)


def as_before(bad, gap=0.5):
    """The grouping as it was, every near pair held: the answer the new one must give on any build that closes."""
    t = cKDTree(bad.mean(axis=1))
    _, lab = connected_components(t.sparse_distance_matrix(t, gap), directed=False)
    return [bad[lab == k] for k in range(lab.max() + 1)]


def same(a, b) -> bool:
    return len(a) == len(b) and all(x.shape == y.shape and np.array_equal(x, y) for x, y in zip(a, b))


def child(cuts: int) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (CAP_GB * 2 ** 30,) * 2)
    began = time.time()
    try:
        if sys.argv[1] == 'group':
            bad = X.pinch_edges(blocks(cuts))
            print(len(bad), 'edges in', len(X._pinch_clusters(bad)), 'clusters')
        else:
            X.clean_for_stl(blocks(cuts), named=[('left block', [-.5, -.5, -.5], [.5, .5, .5]),
                                                 ('right block', [.5, -.5, -.5], [1.5, .5, .5])])
            print('cleaned')
    except BaseException as e:  # noqa: BLE001 the parent reads which
        print(type(e).__name__, e)
    print('SECONDS', round(time.time() - began, 1))
    print('PEAK_MB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)


def run(mode: str, cuts: int):
    out = subprocess.run([sys.executable, str(Path(__file__).resolve()), mode, str(cuts)], capture_output=True,
                         text=True, timeout=600).stdout
    told = dict(line.split(' ', 1) for line in out.splitlines() if line.startswith(('SECONDS', 'PEAK_MB')))
    return out, float(told['SECONDS']), int(told['PEAK_MB'])


def main() -> None:
    rng = np.random.default_rng(7)
    for trial in range(300):
        n = int(rng.integers(1, 120))
        if trial % 3 == 0:      # on a quarter-millimetre lattice: pairs exactly the gap apart, and edges on edges
            mids = rng.integers(0, 9, (n, 3)) * 0.25
        else:
            mids = rng.uniform(0, rng.uniform(0.3, 6.0), (n, 3))
        half = rng.integers(-4, 5, (n, 3)) / 64.0
        bad = np.stack([mids - half, mids + half], axis=1)
        assert same(X._pinch_clusters(bad), as_before(bad)), (trial, n)
    for cuts in (3, 4):
        bad = X.pinch_edges(blocks(cuts))
        assert same(X._pinch_clusters(bad), as_before(bad)), cuts
    print('same clusters as before on 302 sets')

    out, seconds, peak = run('group', 6)
    assert '8320 edges in 1 clusters' in out, out
    assert seconds < 30 and peak < 1000, (seconds, peak)
    print(f'8320 bare edges grouped in {seconds} s, peak {peak} MB')

    out, seconds, peak = run('clean', 6)
    assert out.startswith('PinchedError'), out
    for word in ('8320 bare edges', 'left block', 'right block', '[0.5, 0.0, 0.0]', 'sink', '0.05 mm'):
        assert word in out, (word, out)
    assert seconds < 30 and peak < 1000, (seconds, peak)
    print(f'refused in {seconds} s, peak {peak} MB: {out.splitlines()[0]}')

    # a small touch is still closed as before, with no refusal
    a = trimesh.creation.box([3.0, 3.0, 3.0])
    b = a.copy()
    b.apply_translation([3.0, 3.0, 0.0])
    touching = trimesh.Trimesh(np.r_[a.vertices, b.vertices], np.r_[a.faces, b.faces + len(a.vertices)], process=False)
    assert X.clean_for_stl(touching)[1]['rods'] == 1
    print('ok')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        child(int(sys.argv[2]))
    else:
        main()
