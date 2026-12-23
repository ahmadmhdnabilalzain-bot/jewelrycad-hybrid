"""Gem AND seat small together (3, 5, 8 %), read by bench/stones_rim.rim_ratios (branch claude/audit-03-photo-stones)
against a stand-in photo of the true piece. Largest round stone facing the camera of each piece.

    PYTHONPATH=engine python analysis/judge_card/seat_small.py PIECES_DIR NAME ..."""
import pickle
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import cases
import numpy as np
import rim_inputs as RI
from bench import stones_rim as rim
from bench.piece import as_photographed
from scipy.spatial.transform import Rotation


def shrunk(mesh, stone, k):
    """The gem's seat drawn in with the gem: metal within 0.75 of its size from its axis by k, blending out at 1.25."""
    d = stone.size_mm[0]
    n = np.asarray(stone.direction, float) / np.linalg.norm(stone.direction)
    rel = mesh.vertices - np.asarray(stone.position, float)
    along = rel @ n
    radial = rel - along[:, None] * n
    r = np.linalg.norm(radial, axis=1)
    w = np.clip((1.25 * d - r) / (.5 * d), 0, 1) * (np.abs(along) < d)
    out = mesh.copy()
    out.vertices = mesh.vertices - radial * ((1 - k) * w)[:, None]
    return out

def read(photo, piece, stone, cam, k0, k, work):
    """(photo over build of the stone's rim, its width in px) with the girdle drawn at k of the true size."""
    g = np.array(RI.girdle(stone, cam, k0, k))
    drawn = np.array(RI.built(piece, cam, work))
    return float(rim.rim_ratios(np.array(photo), drawn, [g])[0]), np.ptp(g, axis=0).max()


for i, path in enumerate(sorted(Path(sys.argv[1]).glob('*.pkl'))):
    if path.stem not in sys.argv[2:]:
        continue
    t = time.time()
    p = as_photographed(pickle.loads(path.read_bytes()).shown())
    rng = np.random.default_rng([RI.SEED, i])
    yaw, pitch = rng.uniform(.5, 1, 2) * cases.TURN_DEG * rng.choice((-1, 1), 2)
    cam = replace(p.camera, rot=Rotation.from_euler('yx', (yaw, pitch), degrees=True).as_matrix() @ p.camera.rot)
    seen = [j for j, s in enumerate(p.stones) if s.shape == 'round' and np.dot(s.direction, np.asarray(cam.rot, float)[2]) > 0]
    if not seen:
        print(path.stem, 'no round stone faces the camera'); continue
    j = max(seen, key=lambda j: p.stones[j].size_mm[0]); stone = p.stones[j]
    with tempfile.TemporaryDirectory() as work:
        photo = cases.stand_in_photo(p, np.random.default_rng([RI.SEED, i]), Path(work) / 'photo')[0]
        k0 = photo.width / cam.width
        true, px = read(photo, p, stone, cam, k0, 1.0, Path(work) / 'true')
        row = [f'{path.stem}: stone {stone.size_mm[0]:.2f} mm {stone.setting} {px:.0f} px, true {true:.3f}']
        for k in (.97, .95, .92):
            small = replace(p, metal=shrunk(p.metal, stone, k),
                            stones=[*p.stones[:j], replace(stone, size_mm=tuple(x * k for x in stone.size_mm)), *p.stones[j + 1:]])
            v, _ = read(photo, small, stone, cam, k0, k, Path(work) / f'k{int(k * 100)}')
            row.append(f'{round((1 - k) * 100)}%: {v:.3f}')
        print(' | '.join(row), f'| {time.time() - t:.0f} s', flush=True)
