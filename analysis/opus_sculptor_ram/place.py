"""Where a photo's pixel (as read off the crops) lies in space, on a plane or at the height another view gives."""
import numpy as np

import cams
from traces import full

C = cams.load()


def on(view, px, axis, value):
    """The place under a pixel where coordinate `axis` (0 x, 1 y, 2 z) has this value (one or one per pixel)."""
    e, d = C[view].ray(full(view, np.reshape(px, (-1, 2))))
    t = (np.broadcast_to(value, len(d)) - e[axis]) / d[:, axis]
    return e + d * t[:, None]


def both(a, pa, b, pb):
    """The same place seen in two photos."""
    out = []
    for p, q in zip(np.reshape(pa, (-1, 2)), np.reshape(pb, (-1, 2))):
        out.append(cams.meet(C, {a: tuple(full(a, p)), b: tuple(full(b, q))}))
    return np.array([o[0] for o in out]), np.array([o[1] for o in out])


def show(view, p):
    """Crop pixels of places in space."""
    from marks import _AT
    x, y, k = _AT[view]
    return (C[view].project(np.reshape(p, (-1, 3)))[0] - [x, y]) / k
