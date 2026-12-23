"""The four photos' cameras, fitted together on `marks.py`; writes cams.json.

    ../../.venv/bin/python cams.py            # fit, misses of marks left out one at a time (mm)

Piece frame, mm: X to the beak, Y up, Z to the head's own right side."""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from marks import CHECK, MARKS
KEPT = Path(__file__).with_name('cams.json')
VIEWS = 'FRLB'
SIZE = dict(F=(4000, 3000), R=(4000, 3000), L=(4000, 3000), B=(4000, 2955))
# rows: image right, image up, to the viewer
FACING = dict(F=[[0,0,-1],[0,1,0],[1,0,0]], R=[[1,0,0],[0,1,0],[0,0,1]], L=[[-1,0,0],[0,1,0],[0,0,-1]], B=[[0,0,1],[0,1,0],[-1,0,0]])
AWAY = 420.                   # mm, guess for the lens distance
LENGTH = 25.4                 # recorded length

class Cam:
    """q = R p + t (x right, y up, z to the viewer); px = c + f (x, -y) / -z"""
    def __init__(s, R, t, f, c): s.R, s.t, s.f, s.c = np.asarray(R,float), np.asarray(t,float), float(f), np.asarray(c,float)
    def project(s, p):
        q = np.asarray(p) @ s.R.T + s.t
        k = -s.f / q[..., 2]
        return np.stack([s.c[0] + q[..., 0]*k, s.c[1] - q[..., 1]*k], -1), q[..., 2]
    @property
    def eye(s): return -s.t @ s.R
    def rays(s, px):
        px = np.asarray(px, float)
        d = np.stack([(px[...,0]-s.c[0])/s.f, -(px[...,1]-s.c[1])/s.f, -np.ones(px.shape[:-1])], -1) @ s.R
        return s.eye, d/np.linalg.norm(d, axis=-1, keepdims=True)
    @property
    def px_mm(s): return s.f / -s.t[2]          # px per mm at the piece's middle

def unpack(x):
    out = {}
    for i, v in enumerate(VIEWS):
        r, (tx, ty, lz, lk) = x[7*i:7*i+3], x[7*i+3:7*i+7]
        away = AWAY*np.exp(lz)
        out[v] = Cam(Rotation.from_rotvec(r).as_matrix() @ np.array(FACING[v], float), [tx, ty, -away], 90.*np.exp(lk)*away, (SIZE[v][0]/2, SIZE[v][1]/2))
    return out

def load():
    d = json.loads(KEPT.read_text())
    return {v: Cam(*d[v]) for v in VIEWS}

def meet(cams, seen):
    """The place nearest to all its sight lines, and how far each passes it (mm)."""
    A, b, L = np.zeros((3,3)), np.zeros(3), []
    for v, px in seen.items():
        o, d = cams[v].rays(px); P = np.eye(3)-np.outer(d,d); A += P; b += P@o; L.append((v,o,P))
    p = np.linalg.solve(A, b)
    return p, {v: float(np.linalg.norm(P@(p-o))) for v,o,P in L}

def fit(marks, x0=None):
    def off(x):
        cams = unpack(x); rows = []
        for n, seen in marks.items():
            p, m = meet(cams, seen); w = 1/.25 if n.endswith('~') else 1/.07
            rows += [np.array([(np.eye(3)-np.outer(d,d))@(p-o) for o,d in [cams[v].rays(px)]][0])*w for v,px in seen.items()]
        tip = meet(cams, marks.get('beak tip~', MARKS['beak tip~']))[0]
        ps = np.array([meet(cams, s)[0] for s in marks.values()])
        free = [x[7*i+5]/.35 for i in range(4)] + [x[7*i+2]/.3 for i in range(4)]
        # free choice of the frame: middle at 0, right view square to the piece
        return np.r_[np.concatenate(rows), free, ps.mean(0)/1., x[7:10]/.05, x[13]/.001]
    return least_squares(off, np.zeros(28) if x0 is None else x0, loss='soft_l1', x_scale=np.tile([.1,.1,.1,3,3,.3,.1],4), max_nfev=200).x

PAIRS = [('eye R middle','eye L middle'), ('eye R ring foot','eye L ring foot'), ('cheek groove head R','cheek groove head L')]
def aligned(cams):
    """Turn and scale the free frame: Z along the eyes' line, X level in the right view, longest measure LENGTH."""
    at = lambda n: meet(cams, MARKS[n])[0]
    z = np.mean([(d := at(a)-at(b))/np.linalg.norm(d) for a,b in PAIRS], 0); z /= np.linalg.norm(z)
    x = cams['R'].R[0]; x = x-z*(x@z); x /= np.linalg.norm(x); A = np.stack([x, np.cross(z,x), z])
    o = np.mean([at(n) for p in PAIRS for n in p], 0)
    long = (at('beak tip~')-at('rim foot R~'))@x + REST
    k = LENGTH/long
    return {v: Cam(c.R@A.T, (c.t + c.R@o)*k, c.f, c.c) for v,c in cams.items()}, k
REST = 0.                     # mm that the rim's rearmost place lies behind its foot (read after the first alignment)
def left_out(x):
    """Each mark in turn left out of the fit: how far its sight lines then pass each other (mm)."""
    names = [n for n in MARKS if not n.endswith('~')]
    with ProcessPoolExecutor() as ex: return dict(zip(names, ex.map(_without, names, [x]*len(names))))
def _without(n, x):
    c = unpack(fit({k:v for k,v in MARKS.items() if k != n}, x)); return 2*max(meet(c, MARKS[n])[1].values())

BEHIND = dict(F=(2150, 1957), R=(3195, 1942)), (1880, 1842)      # the beak's lower tip, seen in the back photo through the neck and the mouth, against the light (blurred, about .15 mm)
def back_again(cams):
    """The back camera alone once more. All its other marks lie in the rear half, which leaves its tilt loose: it stood 1.8 degrees too low. The proof is the clay's outline, not used here: the
    same clay missed the back photo's by .156 mm (median) and .43 (95 %) before, .112 and .28 after."""
    rest = {v: cams[v] for v in 'FRL'}; b = cams['B']; tip = meet(rest, BEHIND[0])[0]
    def cam(x): return Cam(Rotation.from_rotvec(x[:3]).as_matrix()@b.R, [b.t[0]+x[3], b.t[1]+x[4], b.t[2]*np.exp(x[5])], b.f*np.exp(x[5]+x[6]), b.c)
    def off(x):
        c = dict(rest, B=cam(x)); out = []
        for n, s in MARKS.items():
            if 'B' in s:
                p = meet(c, s)[0]
                for v, px in s.items(): o, d = c[v].rays(px); out.append((np.eye(3)-np.outer(d, d))@(p-o)/(.25 if n.endswith('~') else .07))
        return np.r_[np.concatenate(out), (c['B'].project(tip)[0]-BEHIND[1])/c['B'].px_mm/.15, x[5]/.1, x[6]/.05]
    return dict(rest, B=cam(least_squares(off, np.zeros(7), loss='soft_l1', x_scale=[.05, .05, .05, 1, 1, .1, .05]).x))
if __name__ == '__main__':
    x = fit(MARKS); cams = unpack(x); cams, k = aligned(cams); cams = back_again(cams)
    for v in VIEWS: print(v, 'away', round(-cams[v].t[2]), 'px/mm', round(cams[v].px_mm,1), 'looks from', (cams[v].R[2]).round(2))
    for n,s in MARKS.items():
        p,m = meet(cams,s); print(f'{n:24}', p.round(2), {q:round(a,2) for q,a in m.items()})
    for n,s in CHECK.items(): p,m = meet(cams,s); print('not in the fit:', n, p.round(2), 'sight lines pass', round(2*max(m.values()),2), 'mm')
    out = left_out(x); print('left out one at a time, sight lines pass (mm):', {n: round(d,2) for n,d in out.items()}); print('median', round(float(np.median(list(out.values()))),3), 'worst', round(max(out.values()),2))
    KEPT.write_text(json.dumps({v:[c.R.tolist(),c.t.tolist(),c.f,c.c.tolist()] for v,c in cams.items()}))
