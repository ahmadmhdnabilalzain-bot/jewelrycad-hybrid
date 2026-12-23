"""The kada's left beast head (Met 446732, public domain) as a cage, fitted to the museum's views 1 and 2.

    python analysis/cage_proof/head.py out/        # from the repository's root, engine environment; about 1 minute

The photos are the head crops committed in agent/pieces/met446732/sheet.jpg (rows 2 and 4, left column); their cameras
(cameras.json) are the old build's two cameras, registered to the old build's renders in the same sheet (register.py).
View 2's camera does not agree with the museum's 10 mm, so it is solved again with the form (`joint`).
Every pixel below was traced by eye on a 5x enlargement of a crop: about 3 px, 0.3 mm, is what that is good for.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
from bench import cage
from bench.camera import Camera

HERE = Path(__file__).resolve().parent
WITHIN = .3                     # mm rms: the traces are good to this, so a part over it is a miss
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
    """The big form only: eight rings along the head's middle line sized off view 1, the museum's 10 mm held. No mirror:
    the two sides of this head differ. The relief is worked in clay on the fitted form (relief.py)."""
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
    return c


def views(cam2: Camera | None = None) -> list[cage.View]:
    px = lambda line: np.array(line, float)
    return [cage.View(camera('view1'), outline=[px(BROW_1), px(JAW_1)]),
            cage.View(cam2 or camera('view2'), outline=[px(FAR_2), px(NEAR_2)])]


def _outline_miss(fitted: cage.Cage, cam: Camera, traces) -> np.ndarray:
    """px from every 4 px of the traced lines to the edge of the form as this camera sees it."""
    poly, matrix = fitted.surface(2)
    u = cam.project(np.asarray(matrix @ fitted.V))[0]
    k = 4                                                        # supersampling of the silhouette
    im = Image.new('1', (cam.width * k, cam.height * k))
    draw = ImageDraw.Draw(im)
    for f in poly.F:
        draw.polygon([tuple(u[i] * k) for i in f if i >= 0], fill=1)
    mask = np.asarray(im)
    edge = mask & ~ndimage.binary_erosion(mask)
    far = ndimage.distance_transform_edt(~edge) / k
    at = []
    for line in traces:
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        s = np.arange(0, d[-1], 4.0)
        at.append(np.stack([np.interp(s, d, line[:, i]) for i in (0, 1)], 1))
    at = np.concatenate(at)
    return ndimage.map_coordinates(far, (at[:, ::-1] * k - .5).T, order=1, mode='nearest')


def _moved(cam: Camera, about: np.ndarray, x: np.ndarray) -> Camera:
    """The camera turned by x[:3] about a place, its focal length times exp(x[3]), the place's pixel shifted by x[4:]."""
    was = cam.project(about[None])[0][0]
    turned = replace(cam, rot=Rotation.from_rotvec(x[:3]).as_matrix() @ cam.rot, focal=cam.focal * float(np.exp(x[3])))
    now = turned.project(about[None])[0][0]
    return replace(turned, cx=turned.cx + was[0] - now[0] + x[4], cy=turned.cy + was[1] - now[1] + x[5])


def joint(rounds: int = 4) -> tuple[cage.Cage, Camera]:
    """Camera and form together: fit the form (10 mm held), then view 2's camera to view 2's outline, and again."""
    cam = camera('view2')
    for _ in range(rounds):
        fitted, _report = cage.fit(start(), views(cam), within=float('inf'))
        traces = views(cam)[1].outline
        about = fitted.V.mean(0)
        unit = np.array([.05, .05, .05, .05, 5, 5])              # one step of each: rad, rad, rad, log, px, px
        miss = lambda y: np.r_[_outline_miss(fitted, _moved(cam, about, y * unit), traces), .5 * y]   # .5: stay near the start
        cam = _moved(cam, about, least_squares(miss, np.zeros(6), loss='soft_l1', f_scale=3, diff_step=None,
                                               x_scale=np.ones(6), jac=_steps(miss), max_nfev=25).x * unit)
        print(f'view2 camera: outline {_outline_miss(fitted, cam, traces).mean():.1f} px mean, focal x'
              f'{cam.focal / camera("view2").focal:.3f}')
    return fitted, cam


def _steps(miss, h: float = .4):
    """Differences over a step wide enough for a rasterised edge."""
    return lambda y: np.stack([(miss(y + h * e) - miss(y - h * e)) / (2 * h) for e in np.eye(len(y))], 1)


def main(out: str) -> None:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    plain = start()
    cam2 = joint()[1]
    (out / 'view2.json').write_text(json.dumps(dict(rot=cam2.rot.tolist(), dist=cam2.dist, focal=cam2.focal, cx=cam2.cx,
                                                    cy=cam2.cy, width=cam2.width, height=cam2.height)))
    try:
        fitted, report = cage.fit(plain, views(cam2), within=WITHIN)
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
