"""The views a judge holds beside the museum's: .venv/bin/python agent/pieces/rehearsal_r5/pictures.py <out folder> [names]

view_1 and view_5 stand for the museum's _1 and _5, ears for _4. About 9 minutes to build, 1 a picture."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine'), str(Path(__file__).parent)]
import body  # noqa: E402
import build  # noqa: E402
import clasp  # noqa: E402
import numpy as np  # noqa: E402
import seats  # noqa: E402
from bench import camera, finish, look  # noqa: E402
from PIL import Image  # noqa: E402


def cam(way, at, half: float, px: int, up=(0, 0, 1)):
    """Looking against `way` at the point `at`, `half` mm to each side."""
    d = np.array(way, float) / np.linalg.norm(way)
    x = np.cross(np.array(up, float), d)
    x /= np.linalg.norm(x)
    turn = np.stack([x, np.cross(d, x), d])
    c, far = turn @ np.array(at, float), 300.
    f = px / 2 / half * far
    return camera.Camera(turn, far + c[2], f, px / 2 - f * c[0] / far, px / 2 + f * c[1] / far, px, px)


def main(out: Path, names: list) -> None:
    out.mkdir(parents=True, exist_ok=True)
    piece = build.build(ROOT / 'data/proof/in/rehearsal_r5/photo')
    plain, plated = finish.areas(piece.metal, piece.plated)
    extras, stones, box = [*plated, *(('yellow', f) for _, f in piece.findings)], look.gems(piece.stones), clasp.BOX.frame[:3, :3]
    views = {'view_1': ((0, 0, 1), piece.metal.bounds.mean(0), 44, (0, 1, 0)), 'view_5': ((0, 1, .5), (0, 20, 0), 36, (0, 0, 1)),
             'front': ((0, 1, .1), (0, 38, 0), 11, (0, 0, 1)), 'ears': ((-.35, .25, 1), (28, 18, 8), 17, (0, 0, 1)),
             'wrist': ((-1, .1, .35), (28, 10, 0), 13, (0, 0, 1)), 'end_bar': ((.3, 1, .3), (-28, -3, 2), 12, (0, 0, 1)),
             'clasp': (box @ (0, -.25, 1.), clasp.BOX.origin, 9.5, box @ (0, 1., 0))}
    for name in names or views:
        way, at, half, up = views[name]
        shot = look.render(plain, stones, cam(way, at, half, 1400, up), out / 'work', 'yellow', views=('photo',), size=1400, samples=40, extras=extras, room='tent')
        look.on_white(Image.open(shot['photo'])).save(out / f'{name}.jpg', quality=88)
        print(name, flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]), sys.argv[2:])
