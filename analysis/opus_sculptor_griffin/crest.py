"""The crest as planes: solids with flat faces between corners. Most corners are met from two or more photos (px); those of the feet, sunk in the head, are set by eye."""
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import ConvexHull
from cams import meet
from hulls import smax, smin
from places import C
V = dict(
 # the rear piece's ridge, front to back (height and length from the side photos, place across from the back)
 r1=dict(R=(1925,677), L=(2262,722), B=(2050,550)), r2=dict(R=(1840,680), L=(2335,722), B=(2015,560)), r3=dict(R=(1745,705), L=(2415,765), B=(2003,600)), r4=dict(R=(1655,785), L=(2478,860), B=(2015,690)), r5=dict(R=(1600,880), L=(2525,950), B=(2045,770)), r6=dict(R=(1500,950), L=(2620,1015), B=(2100,880)), r7=dict(R=(1435,978), L=(2700,1092)),
 # its sharp front edge, head's right side, downward: the crest's outline from the front and from behind
 e1=dict(R=(1930,695), F=(1995,605), B=(2097,590)), e2=dict(R=(1905,760), F=(1930,672), B=(2170,668)), e3=dict(R=(1885,830), F=(1850,742), B=(2250,742)), e4=dict(R=(1868,900), F=(1775,805), B=(2325,797)), e5=dict(R=(1850,965), F=(1705,850), B=(2395,845)),
 # the front piece: rear top, nose, the recess under it, its left flank
 top=dict(R=(2045,685), L=(2150,668)), nr=dict(R=(2233,783), F=(2003,680)), nl=dict(L=(1943,735), F=(2108,688)), under=dict(R=(2245,868), F=(1985,762)), left=dict(B=(1822,790), F=(2222,812)), back=dict(R=(1985,815), F=(1985,700)), saddle=dict(R=(1975,742), L=(2205,752)),
 # the third, low piece: its top edge, and the ledge below its front plane
 a=dict(R=(2300,868), F=(1985,762)), b=dict(R=(2335,853), F=(2050,757)), l1=dict(R=(2390,950), F=(2010,872)), l2=dict(R=(2398,985), F=(2100,905)))
def solid(X, p, r=.08):
    """Nearly sharp-edged: the common inside of all faces round the corners p."""
    e = np.unique(ConvexHull(np.array(p, float)).equations.round(4), axis=0); f = None
    for q in e: d = (X@q[:3]+q[3]).astype(np.float32); f = d if f is None else smax(f, d, r)
    return f
def crest(X):
    c = {n: meet(C, s)[0] for n, s in V.items()}; at = np.array; up = lambda p, *d: p+at(d)
    ridge = [c[f'r{i}'] for i in range(1, 8)]; ridge = [up(ridge[0], .1, -.03, 0)]+ridge; ridge[-1] = up(ridge[-1], -1., -.75, 0); edge = [c[f'e{i}'] for i in range(1, 6)]
    rear = solid(X, [up(p, 0, 0, .14) for p in ridge]+[up(p, 0, -.05, -.2) for p in ridge]+edge+[(-8.2,6.2,5.5), (-8.3,5.,5.6), (-7.3,6.5,-1.1), (-7.3,5.,-1.3), (-10.5,6.5,-.4), (-13.,5.,1.2), (-13.,5.,2.6), (-10.5,5.,4.6)])
    t = c['top']; front = solid(X, [up(t, 0, .02, -.05), up(t, 0, 0, -.8), (-5.,10.,.6), (-5.,9.96,-.15), c['nr'], c['nl'], c['under'], (-3.8,7.8,-.75), c['back'], (-7.,7.5,1.4), (-7.2,5.5,2.), (-3.8,5.5,1.3), (-3.8,5.5,-1.2), (-7.,5.5,-1.2), (-6.2,8.6,-.5)])
    side = solid(X, [(-4.,8.75,-.45), (-6.2,8.8,-.35), (-4.1,8.2,-1.1), (-6.3,8.,-1.), c['left'], (-3.9,7.6,-1.65), (-6.6,7.2,-1.6), (-3.8,5.5,-2.), (-7.,5.5,-2.3), (-7.,5.5,0.), (-3.8,5.5,0.)]); front = smin(front, side, .06)      # its left shoulder
    low = solid(X, [c['a'], c['b'], (-3.4,7.75,-1.6), c['l1'], (-2.2,6.55,1.15), c['l2'], (-2.2,5.95,-1.55), (-2.8,5.55,-2.6), (-2.5,5.,1.25), (-2.35,4.9,0), (-2.5,4.9,-1.5), (-5.,7.9,.9), (-5.,7.5,-1.7), (-5.,5.,1.6), (-5.,5.,-2.3)])
    foot = solid(X, [(-2.15,6.5,1.05), (-2.2,6.1,-.5), (-2.3,5.8,-1.6), (-1.9,5.4,1.), (-1.8,5.25,-.4), (-2.,5.15,-1.9), (-2.6,5.1,-2.9), (-1.7,4.2,1.), (-1.7,4.2,-2.), (-4.,6.4,1.3), (-4.,5.8,-2.6), (-4.,4.2,1.4), (-4.,4.2,-2.8)]); low = smin(low, foot, .06)      # under the ledge one more plane, down to the brows (its depth is read from the front photo alone)
    s = c['saddle']; web = solid(X, [up(s, 0, 0, .1), up(s, 0, -.1, -.6), up(s, -.9, -.1, -.1), up(s, 1.3, -.1, -.2), (-6.9,7.5,1.6), (-6.6,7.3,-1.45), (-7.4,7.3,-1.2), (-7.9,7.4,2.), (-6.,5.5,-2.), (-7.9,5.5,-1.8), (-7.9,5.5,2.6), (-6.,5.5,1.7)])
    # the trough before the rear piece is one slanting plane, not a cliff: from its sharp edge forward to the front piece's flank
    e = edge; slope = solid(X, [up(e[i], 0, -.04, -.12) for i in (1, 2, 3, 4)]+[(-8.2,5.,5.5), (-7.,9.3,1.1), (-6.2,8.2,1.25), (-5.2,7.,1.35), (-4.3,5.9,1.5), (-4.3,5.,1.5), (-8.,9.,.2), (-5.2,7.,0.), (-4.3,5.,0.), (-8.5,5.,0.)])
    # the rear piece's right flank is hollow between the ridge and the sharp edge (how deep is a guess)
    m = [(ridge[i+1]+edge[i+0])/2 for i in range(1, 5)]; k = np.array(m); t = np.interp(np.linspace(0, 3, 60), range(4), np.arange(4)); k = np.stack([np.interp(t, range(4), k[:, j]) for j in range(3)], 1)
    from scipy.spatial import cKDTree
    d = cKDTree(k).query(X.reshape(-1, 3), workers=-1)[0].reshape(rear.shape); rear = rear+.3*np.exp(-(d/.95)**2)
    ed = np.array(edge); t = np.linspace(0, len(ed)-1, 80); ed = np.stack([np.interp(t, range(len(ed)), ed[:, j]) for j in range(3)], 1); w = np.exp(-(cKDTree(ed).query(X.reshape(-1, 3), workers=-1)[0].reshape(rear.shape)/.7)**2)      # only the front edge stays a line; its back rolls
    # only the rear piece's front edge is a line; the pieces before it roll: a leaning tongue, a saddle, a low lobe
    h = X[1, 0, 0, 0]-X[0, 0, 0, 0]; roll = lambda f, mm: nd.gaussian_filter(f, mm/h)-.35*mm
    rear = rear*w+roll(rear, .16)*(1-w); fore = smin(roll(smin(front, web, .5), .11), roll(low, .1), .12); return smin(rear, smin(fore, roll(slope, .1), .25), .12)
if __name__ == '__main__':
    for n, s in V.items(): p, m = meet(C, s); print(f'{n:6}', p.round(2), 'sight lines pass by', round(2*max(m.values()), 2), 'mm')
