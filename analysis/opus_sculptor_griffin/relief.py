"""The head's one skin: a stiff calm mass through the outlines and the traced lines, then every roll and groove laid on it.

Where a line runs and how deep the mass lies there comes from both photos (or the one that shows it); how far the roll or groove
stands over the calm mass is set by eye (`H` in lines.py), because two photos do not fix depth to better than about 0.2 mm."""
import numpy as np
from scipy import ndimage as nd
from core import *
from skin import *
from places import *
from see import _cast
from solid import field
def hit(F, cam, px):
    o, d = cam.rays(px); t = _cast(F.f, F.lo, F.step, np.broadcast_to(o, d.shape).copy(), d, -cam.t[2]-24, -cam.t[2]+24); return o+d*t[:, None], d
def laid(F, seen, h):
    """A line seen in one photo, on the mass F, h mm over it."""
    (v, px), = seen.items(); p, d = hit(F, C[v], dense(px, 60)); ok = np.isfinite(p[:, 0]); p = p[ok]; n = F.normal(p, .4); return p+n*h
def foot(F, P, h):
    """A line met from two photos: its nearest place on the mass F, h mm over it."""
    p = P.copy()
    for _ in range(6): p = p-.8*F(p)[:, None]*F.normal(p, .3)
    return p+F.normal(p, .4)*h
