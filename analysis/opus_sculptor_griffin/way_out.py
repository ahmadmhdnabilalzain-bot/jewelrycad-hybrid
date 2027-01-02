"""How the investment gets out of the hollow: the widest ball that passes the neck, and the mouth.   way_out.py <cast_*.npz> [...]
The other opening is stopped up each time. A ball passes if the air more than its radius from any metal still joins the hollow to the outside."""
import sys, numpy as np
from scipy import ndimage as nd
from sculpt import load
from metal import SCALE
def widest(F, stop, seed, end):
    """end: 0 or -1, the corner of the grid that is outside (never in the stopped half).  stop: a mask of cells filled up; seed: a place in the hollow. mm at the final scale."""
    s = max(1, int(round(.1/F.step))); f = np.pad(F.f, 25, constant_values=5.)[::s, ::s, ::s]; h = F.step*s; lo = F.lo-25*F.step; ax = [lo[i]+np.arange(n)*h for i, n in enumerate(f.shape)]
    air = nd.distance_transform_edt((f >= 0) & ~stop(*np.meshgrid(*ax, indexing='ij')), sampling=h); inside = air*(np.sqrt(sum((g-c)**2 for g, c in zip(np.meshgrid(*ax, indexing='ij'), seed))) < 3.); deep = np.unravel_index(inside.argmax(), air.shape); a, b = 0., float(air[deep])
    for _ in range(9):
        r = (a+b)/2; l = nd.label(air > r)[0]; a, b = (r, b) if l[deep] and l[deep] == l[end, end, end] else (a, r)
    return round(2*a*SCALE, 2)
if __name__ == '__main__':
    for n in sys.argv[1:]:
        F = load(n); mouth = widest(F, lambda x, y, z: x < -13.5, (-8, 0, 0), -1); neck = widest(F, lambda x, y, z: x > -2., (-8, 0, 0), 0); print(n.split('/')[-1], 'ball through the neck beside the bar', neck, 'mm; through the mouth', mouth, 'mm')
