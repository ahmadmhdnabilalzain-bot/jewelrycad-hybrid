"""Everything seen, as places in space: traced lines met from two photos, and the outlines' pixels, each named for the body it bounds."""
import numpy as np
from skimage.measure import find_contours
from cams import Cam, load
from lines import S
from solve import line3, dense
C = load()
BELOW = Cam([[0,0,-1],[1,0,0],[0,-1,0]], [0,5.5,-118], 90*110, (1000,1000))      # no photo: a camera straight below the chin, 90 px a mm, for forms no photo shows; px (1000, 1000) is x -5.5, z 0
views = lambda v: BELOW if v == 'U' else C.get(v)
BOX = dict(F=(1100, 550, 2980, 2280), R=(930, 630, 3240, 2320), L=(655, 620, 3065, 2450), B=(1000, 505, 3010, 2355))
EAR_L, EAR_R = 'ear L', 'ear R'
def lines(names=None, body=None):
    out = {}
    for n, (k, v) in S.items():
        if len(v) == 2 and (names is None or n in names): out[n] = (k, line3(C, v, every=4, stiff=1.2 if any(w in n for w in ('jaw', 'lip', 'cheek L rear', 'upper crest')) else .35, body=None if n.startswith(('ear', 'rim')) else body)[0])
    return out
# edges of a form against another form behind it (px): the sight line grazes the first
OVER = dict(F=[(1600,1108),(1660,1060),(1720,1020),(1780,1003),(1850,1003),(1920,1020),(2000,1040),(2060,1047),(2130,1030),(2200,1015),(2300,1003),(2360,1010),(2430,1035),(2500,1075),(2570,1120),(2610,1165)])
def outline(masks, v, every=6, over=True):
    c = max(find_contours(masks[v].astype(float), .5), key=len)[::every, ::-1]
    x, y = c.T; who = np.full(len(c), 'core ', object); who[:] = 'core'
    if v == 'F': who[(y < 1225) & (x < 1700)] = EAR_R; who[(x > 2235) & (y < 1290)] = EAR_L
    if v == 'R': who[(x > 2238) & (x < 2790) & (y < 1012)] = EAR_L; who[(x > 2985) & (y > 1946) & (y < 2046)] = 'mouth'
    if v == 'L': who[(x > 1405) & (x < 1935) & (y < 800)] = EAR_R; who[(x < 1435) & (x > 1400) & (y >= 800) & (y < 945)] = EAR_L; who[(x < 1060) & (y > 1702) & (y < 1826)] = 'mouth'
    if v == 'B': who[(x < 1825) & (y < 1270)] = EAR_L; who[(x > 2370) & (y < 1240)] = EAR_R
    if v == 'F': who[(y < 975) & (x > 1690) & (x < 2245)] = 'crest'
    if v == 'B': who[(y < 975) & (x > 1820) & (x < 2400)] = 'crest'
    if v == 'R': who[(y < 1010) & (x > 1440) & (x < 2245)] = 'crest'; who[x < 1125] = 'rim'
    if v == 'L': who[(y < 1130) & (x > 1930) & (x < 2740)] = 'crest'; who[x > 2790] = 'rim'
    if over and v in OVER:
        q = dense(OVER[v], int(1200/every)); c = np.concatenate([c, q]); who = np.r_[who, np.full(len(q), 'core', object)]
    return c, who
if __name__ == '__main__':
    for n, (k, p) in lines([n for n in S if 'ear' in n or 'crest' in n]).items(): print(n, p[::max(1, len(p)//7)].round(1).tolist())
