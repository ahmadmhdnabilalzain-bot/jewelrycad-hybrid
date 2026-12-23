"""Inputs for bench/stones_rim.rim_ratios from our own pieces, with the truth known: a stand-in photo, the build from the
photo's camera (true, and with one stone 8 % small) and the outline of every built round stone that faces the camera.

    python analysis/judge_card/rim_inputs.py PIECES_DIR OUT_DIR

Each OUT_DIR/<design>/ holds photo.png, true.png, small.png and girdles.json ({"girdles": per stone (72, 2) px,
"small": index of the shrunk stone in girdles}). A girdle is that of the stone as built in that picture, so small.png is
read with the shrunk outline ("small_girdle")."""
from __future__ import annotations

import json
import pickle
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import cases
import fine
import numpy as np
from bench import look
from bench.piece import as_photographed
from PIL import Image
from scipy.spatial.transform import Rotation

SEED = 7129


def girdle(stone, cam, k: float, scale: float = 1.0) -> list:
    axis = np.asarray(stone.direction, float) / np.linalg.norm(stone.direction)
    u = np.cross(axis, (1, 0, 0) if abs(axis[0]) < .9 else (0, 1, 0))
    u /= np.linalg.norm(u)
    turn = np.linspace(0, 2 * np.pi, 72, endpoint=False)[:, None]
    ring = np.asarray(stone.position, float) + (np.cos(turn) * u + np.sin(turn) * np.cross(axis, u)) * stone.size_mm[0] / 2 * scale
    return np.round(cam.project(ring)[0] * k, 2).tolist()


def built(piece, cam, work: Path) -> Image.Image:
    made = look.render(piece.metal, look.gems(piece.stones), cam, work, piece.order.colour, views=('photo',),
                       size=cases.PHOTO_LONG, extras=[*piece.fills, *((piece.order.colour, f) for _, f in piece.findings)],
                       room='tent')
    return Image.open(made['photo']).convert('RGBA')


def main(pieces: Path, out: Path) -> None:
    for i, path in enumerate(sorted(pieces.glob('*.pkl'))):
        p = as_photographed(pickle.loads(path.read_bytes()).shown())
        rng = np.random.default_rng([SEED, i])
        yaw, pitch = rng.uniform(.5, 1, 2) * cases.TURN_DEG * rng.choice((-1, 1), 2)      # stand_in_photo's turn
        cam = replace(p.camera, rot=Rotation.from_euler('yx', (yaw, pitch), degrees=True).as_matrix() @ p.camera.rot)
        toward = np.asarray(cam.rot, float)[2]
        seen = [j for j, s in enumerate(p.stones) if s.shape == 'round' and np.dot(s.direction, toward) > 0]
        if not seen:
            continue
        worst = max(seen, key=lambda j: p.stones[j].size_mm[0])
        stone = p.stones[worst]
        small = replace(p, stones=[*p.stones[:worst], replace(stone, size_mm=tuple(x * fine.SMALLER for x in stone.size_mm)),
                                   *p.stones[worst + 1:]])
        to = out / path.stem
        to.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as work:
            photo = cases.stand_in_photo(p, np.random.default_rng([SEED, i]), Path(work) / 'photo')[0]
            photo.save(to / 'photo.png')
            for name, piece in (('true', p), ('small', small)):
                picture = built(piece, cam, Path(work) / name)
                assert picture.size == photo.size, (path.stem, picture.size, photo.size)
                picture.save(to / f'{name}.png')
        k = photo.width / cam.width
        (to / 'girdles.json').write_text(json.dumps({'girdles': [girdle(p.stones[j], cam, k) for j in seen],
                                                     'small': seen.index(worst),
                                                     'small_girdle': girdle(stone, cam, k, fine.SMALLER)}) + '\n')
        print(path.stem, len(seen), 'stones', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
