"""The kada's left beast head (Met 446732, public domain) as a cage, fitted to the museum's views 1 and 2.

    python analysis/cage_proof/head.py out/        # from the repository's root, engine environment; about 1 minute

The photos are the head crops committed in agent/pieces/met446732/sheet.jpg (rows 2 and 4, left column); their cameras
(cameras.json) are the old build's two cameras, registered to the old build's renders in the same sheet (register.py).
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
ROWS = {'view1': (539, 770), 'view2': (1098, 1308)}


def camera(name: str) -> Camera:
    d = json.loads((HERE / 'cameras.json').read_text())[name]
    return Camera(np.array(d['rot']), d['dist'], d['focal'], d['cx'], d['cy'], d['width'], d['height'])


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
LOBE_2 = [(62, 70), (80, 80), (100, 82), (130, 80), (160, 82), (176, 92)]  # view 2, the long lobe's lower edge


def on_plane(px, cam: Camera) -> np.ndarray:
    """A view 1 pixel on the hoop's middle plane."""
    o, d = cam.rays(np.asarray(px, float))
    return o - d * (o[2] / d[..., 2])


def start() -> cage.Cage:
    """A plain start: eight rings along the head's middle line, sized off the photo, with the features a jeweller would
    block in: two collar rings, the long lobe, the nose bulb."""
    cam = camera('view1')
    axis = [(38, 160), (62, 150), (90, 138), (120, 122), (152, 110), (184, 102), (212, 94), (232, 86)]
    above = [5.6, 6.2, 7.0, 7.6, 7.9, 6.3, 5.6, 3.4]          # mm from the axis to view 1's two outlines
    below = [5.6, 5.4, 5.4, 6.0, 6.5, 6.9, 6.0, 3.0]
    wide = [4.4, 5.0, 5.0, 5.0, 5.0, 5.0, 4.4, 2.5]           # half width: the museum gives 10 mm; no photo shows it square on
    names = ['neck', 'collar', 'ruff', 'cheek', 'brow', 'eyes', 'muzzle', 'nose']
    rings = [(n, on_plane(p, cam), a, b, w) for n, p, a, b, w in zip(names, axis, above, below, wide)]
    c = cage.loft(rings, up=(0, 1, 0), around=16, mirror='z')
    c.line('lobe', [(r, 2) for r in ('collar', 'ruff', 'cheek', 'brow', 'eyes')])
    for ring in ('collar', 'ruff'):
        c.crease(ring, 2.0)
    c.extrude('cheek', 'eyes', cols=(1, 2), by=(0, .5, .25), name='ridge')     # the long lobe stands proud
    c.crease('lobe', 2.0)
    return c


def views() -> list[cage.View]:
    return [cage.View(camera('view1'), outline=[np.array(BROW_1, float), np.array(JAW_1, float)]),
            cage.View(camera('view2'), outline=[np.array(FAR_2, float), np.array(NEAR_2, float)],
                      lines={'lobe~': np.array(LOBE_2, float)})]


def main(out: str) -> None:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    plain = start()
    try:
        fitted, report = cage.fit(plain, views(), within=.3)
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
