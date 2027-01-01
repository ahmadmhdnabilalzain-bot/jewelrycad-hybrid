"""Gold and zebra stripes side by side: a stripe that kinks or pinches is a facet or a crease the polish will show.

    PYTHONPATH=../../engine:. python checks/kit/stripes.py OUT.jpg "[('L', 340, 640, 700, 860)]" FIELD.npy [FIELD.npy ...]

One field per state, from form.py (.1 mm grid) or detail.py (.045 mm); boxes in the views' own pixels, as in stage.py. Ribs, cuts and hair break
the stripes too, rightly: read only the plain skin between them."""
import sys

sys.path[:0] = ['.', 'checks/kit']
import numpy as np
from PIL import Image

import detail
import form
import look
import stage

WIDE = 900


def stripes(mesh, view, box):
    cam = stage.C[view]
    on, n, _ = look.see(mesh, cam, view, WIDE, box)
    n = (n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)) @ cam.R.T
    way = 2 * n[:, 2:] * n - [0, 0, 1]                                        # where the eye's ray goes from the polish
    out = np.full((*on.shape, 3), 175.)
    out[on] = (np.clip(.5 + 6 * np.sin(16 * np.arctan2(way[:, 1], way[:, 2] + 1.2)), 0, 1) * 190 + 40)[:, None]
    return Image.fromarray(out.astype(np.uint8))


def load(path):
    f = np.load(path)
    for step in (.1, detail.STEP):
        c = form.block(step)
        if c.f.shape == f.shape:
            c.f = f
            return c
    raise SystemExit(f'{path}: {f.shape} is neither grid of the ram')


if __name__ == '__main__':
    out, boxes, *paths = sys.argv[1:]
    boxes = eval(boxes)
    cap, rows = np.load(stage.CACHE / 'cap.npz'), [[] for _ in boxes]
    for p in paths:
        c = load(p)
        m = c.mesh(blur=0)
        for row, (v, *b) in zip(rows, boxes):
            row += [stage.lit(c, m, v, WIDE, b, cap), stripes(m, v, b)]
    o = Image.new('RGB', (len(rows[0]) * (WIDE + 6), sum(r[0].height + 6 for r in rows)), 'white')
    y = 0
    for r in rows:
        for i, q in enumerate(r):
            o.paste(q, (i * (WIDE + 6), y))
        y += r[0].height + 6
    o.save(out, quality=90)
