"""Traced lines -> lines in space.  Points slide along the second view's line until the sight lines meet; reports what is left (mm)."""
import numpy as np
from scipy.optimize import least_squares
def dense(px, n):
    px = np.array(px, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(px, axis=0), axis=1))]; s /= s[-1]
    t = np.linspace(0, 1, n); return np.stack([np.interp(t, s, px[:, k]) for k in (0, 1)], 1)
def knots(px): return np.array(px, float)
def at(px, u):
    k = np.arange(len(px)); return np.stack([np.interp(u, k, px[:, i]) for i in (0, 1)], 1)
def line3(cams, seen, every=8, stiff=.35, body=None):
    (va, a), (vb, b) = list(seen.items())[:2]
    a, b = np.array(a, float), np.array(b, float)
    n = max(5, int(np.linalg.norm(np.diff(a, axis=0), axis=1).sum()/every/3))
    ua = np.linspace(0, len(a)-1, n); g = ua*(len(b)-1)/(len(a)-1)
    oa, da = cams[va].rays(at(a, ua))
    def gap(u):
        ob, db = cams[vb].rays(at(b, u)); c = np.cross(da, db); c /= np.linalg.norm(c, axis=1, keepdims=True)
        return ((ob-oa)*c).sum(1), ob, db
    def mid(ob, db):
        w = oa-ob; B = (da*db).sum(1); D = (da*w).sum(1); E = (db*w).sum(1); k = 1-B*B
        return (oa+da*((B*E-D)/k)[:, None]+ob+db*((E-B*D)/k)[:, None])/2
    def off(d):
        e, ob, db = gap(g+d); near = [body(mid(ob, db))/.5] if body is not None else []      # nearly level lines: the plain mass steadies them
        return np.r_[np.concatenate(near) if near else [], e/.05, d*stiff, np.diff(d)/ (ua[1]-ua[0]) *1.0, 3*d[[0,-1]]*stiff]
    d = least_squares(off, np.zeros(n)).x
    left, ob, db = gap(g+d); return mid(ob, db), np.abs(left), d
if __name__ == '__main__':
    from cams import load; from lines import S
    C = load()
    for n, (k, v) in S.items():
        p, m, d = line3(C, v)
        print(f'{n:22} miss med {np.median(m):.2f} max {m.max():.2f} slid {np.abs(d).max():.2f}  x {p[:,0].min():.1f}..{p[:,0].max():.1f} y {p[:,1].min():.1f}..{p[:,1].max():.1f} z {p[:,2].min():.1f}..{p[:,2].max():.1f}')
