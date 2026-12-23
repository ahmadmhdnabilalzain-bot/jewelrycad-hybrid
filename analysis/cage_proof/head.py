"""The kada's left beast head (Met 446732, public domain) as a cage, fitted to the museum's views 1 and 2.

    python analysis/cage_proof/head.py out/        # from the repository's root, engine environment; about 1 minute

The photos are the head crops committed in agent/pieces/met446732/sheet.jpg (rows 2 and 4, left column); their cameras
(cameras.json) are the old build's two cameras, registered to the old build's renders in the same sheet (register.py);
view 2's scale is then corrected from the museum's size (SCALE_2).
Every pixel below was traced by eye on a 5x enlargement of a crop: about 3 px, 0.3 mm, is what that is good for.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
from bench import cage
from bench.camera import Camera

HERE = Path(__file__).resolve().parent
WITHIN = .3                     # mm rms: the traces are good to this, so a part over it is a miss
# view 2's camera came from the old build's render, and at its scale the head reads 11 to 13 mm wide: scaled about the
# head's middle until the museum's 10 mm reads as the photo shows it
SCALE_2, ABOUT_2 = 1.1, (135.0, 105.0)
ROWS = {'view1': (539, 770), 'view2': (1098, 1308)}


def camera(name: str) -> Camera:
    d = json.loads((HERE / 'cameras.json').read_text())[name]
    k = SCALE_2 if name == 'view2' else 1.0
    px, py = ABOUT_2
    return Camera(np.array(d['rot']), d['dist'], d['focal'] * k, px + k * (d['cx'] - px), py + k * (d['cy'] - py),
                  d['width'], d['height'])


def photo(name: str) -> Image.Image:
    y0, y1 = ROWS[name]
    return Image.open(ROOT / 'agent/pieces/met446732/sheet.jpg').convert('RGB').crop((0, y0, 527, y1))


# ---------------------------------------------------------------- traced on the crops
BROW_1 = [(20, 102), (40, 85), (60, 68), (80, 51), (100, 40), (120, 30), (140, 26), (155, 29), (168, 38), (180, 46),
          (192, 40), (205, 36), (218, 39), (228, 48), (240, 60), (247, 78), (248, 98), (245, 110)]
                                                                          # view 1, the upper outline and the muzzle's end
JAW_1 = [(62, 215), (80, 206), (100, 196), (125, 187), (150, 180), (175, 176), (200, 175), (218, 170), (230, 161),
         (236, 148)]                                                       # view 1, the lower outline
FAR_2 = [(42, 30), (60, 23), (80, 21), (100, 24), (130, 26), (160, 29), (190, 33), (210, 39), (230, 47), (242, 62),
         (251, 85), (255, 110)]                                            # view 2, the outline away from the hoop
NEAR_2 = [(22, 130), (36, 150), (60, 170), (90, 182), (120, 188), (150, 188), (170, 184), (186, 172), (196, 158),
          (212, 154), (232, 150), (246, 136)]                              # view 2, the outline at the bottom
# inner lines of view 2: each drives the feature of the same name
EYE_2 = [(68, 38), (74, 32), (84, 30), (94, 36), (98, 42), (88, 47), (76, 45), (68, 38)]                  # the lid
LOBE_2 = [(45, 68), (62, 88), (85, 98), (110, 104), (135, 112), (160, 114), (176, 104), (178, 86), (160, 70), (130, 62),
          (100, 60), (70, 60), (48, 58), (45, 68)]                                                    # the long lobe
MOUTH_2 = [(72, 152), (86, 166), (105, 172), (128, 172), (150, 168), (170, 158)]                  # the lower mouth


def on_plane(px, cam: Camera) -> np.ndarray:
    """A view 1 pixel on the hoop's middle plane."""
    o, d = cam.rays(np.asarray(px, float))
    return o - d * (o[2] / d[..., 2])


def start() -> cage.Cage:
    """Eight rings along the head's middle line sized off view 1, the museum's 10 mm held, then the features a jeweller
    blocks in. No mirror: the two sides of this head carry different things. Which faces take a feature was read off the
    fitted rings laid over the photos."""
    cam = camera('view1')
    axis = [(38, 160), (62, 150), (90, 138), (120, 122), (152, 110), (184, 102), (212, 94), (232, 86)]
    above = [5.6, 6.2, 7.0, 7.6, 7.9, 6.3, 5.6, 3.8]          # mm from the axis to view 1's two outlines
    below = [5.6, 5.4, 5.4, 6.0, 6.5, 6.9, 6.0, 3.8]
    wide = [4.4, 5.0, 5.0, 5.0, 5.0, 5.0, 4.4, 3.2]
    names = ['neck', 'collar', 'ruff', 'cheek', 'brow', 'eyes', 'muzzle', 'nose']
    rings = [(n, on_plane(p, cam), a, b, w) for n, p, a, b, w in zip(names, axis, above, below, wide)]
    c = cage.loft(rings, up=(0, 1, 0), around=16)
    for ring in ('collar', 'ruff'):
        c.crease(ring, 2.0)
    c.hold('z', 10.0)                                            # the museum's depth
    # view 2's side
    c.eye('collar', 'cheek', cols=(10, 12), depth=.5, ball=.45)
    c.ridge('ruff', 'eyes', cols=(13, 14), out=.8, name='lobe')
    c.hollow('cheek', 'eyes', cols=(14, 15), depth=.5, name='groove')
    c.hollow('ruff', 'eyes', cols=(0, 1), depth=.5, name='mouth')
    c.ridge('ruff', 'cheek', cols=(15, 0), out=.6, name='rosette')
    c.hollow('eyes', 'muzzle', cols=(15, 0), depth=.4, name='nostril')
    c.ridge('cheek', 'eyes', cols=(12, 13), out=.5, name='brow_ridge')
    # view 1's side
    c.ridge('collar', 'brow', cols=(2, 3), out=.7, name='lock_high')
    c.ridge('cheek', 'muzzle', cols=(4, 5), out=.7, name='lock_low')
    return c


def views() -> list[cage.View]:
    px = lambda line: np.array(line, float)
    return [cage.View(camera('view1'), outline=[px(BROW_1), px(JAW_1)]),        # its locks run across the columns: placed, not traced
            cage.View(camera('view2'), outline=[px(FAR_2), px(NEAR_2)],
                      lines={'eye': px(EYE_2), 'lobe': px(LOBE_2), 'mouth': px(MOUTH_2)})]


def main(out: str) -> None:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    plain = start()
    try:
        fitted, report = cage.fit(plain, views(), within=WITHIN)
    except cage.NotFitted as e:
        print(e)
        raise SystemExit(1)
    print(report)
    plain.mesh(.15).export(out / 'start.stl')
    solid = fitted.solid(step=.1)
    m = solid.to_mesh()
    import trimesh
    trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False).export(out / 'head.stl')
    print('solid', solid.status().name, 'mm3', round(solid.volume(), 1), 'faces', len(m.tri_verts))


if __name__ == '__main__':
    main(sys.argv[1])
