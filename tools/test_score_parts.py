"""Self-check for tools/score_parts.py (offline, synthetic, no targets): bodies are counted after union, a part
scored against itself scaled ×1.1 reads size 1.1 and near-perfect shape, and the blind guard refuses to run
while any cast-part file is missing."""
import subprocess
import sys
import tempfile
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_parts as SP  # noqa: E402


def piece():
    a = trimesh.creation.annulus(r_min=3, r_max=5, height=1.5)
    b = trimesh.creation.box((2, 2, 1.5))
    b.apply_translation((0, 5.5, 0))
    small = trimesh.creation.icosphere(subdivisions=3, radius=2)
    small.apply_translation((20, 0, 0))
    return trimesh.util.concatenate([a, b, small])


def main():
    with tempfile.TemporaryDirectory() as d:
        gen = Path(d)
        p = piece()
        p.export(gen / 'H4_cast.stl')
        # blind guard: H5/H7 missing → refuses before touching any target
        r = subprocess.run([sys.executable, str(Path(SP.__file__)), '--gen', str(gen)], capture_output=True, text=True)
        assert r.returncode != 0 and 'blind protocol' in (r.stderr + r.stdout), r.stderr
        bodies, opened = SP.bodies(trimesh.load(gen / 'H4_cast.stl', force='mesh'))
        assert len(bodies) == 2 and opened == 0, (len(bodies), opened)  # annulus + box fuse into one body
        t = p.copy()
        t.apply_scale(1 / 1.1)
        tb, _ = SP.bodies(t)
        res, _, _ = SP.compare(bodies[0], tb[0])
        assert abs(res['size_ratio_rms'] - 1.1) < 0.01, res['size_ratio_rms']
        assert abs(res['volume_ratio'] - 1.1 ** 3) < 0.02, res['volume_ratio']
        assert res['shape']['f@0.5'] > 0.95 and res['shape']['chamfer_mm'] < 0.15, res['shape']
        assert 'real_size' in res
    print('score_parts OK: part census, size ratio, shape score, blind guard')


if __name__ == '__main__':
    main()
