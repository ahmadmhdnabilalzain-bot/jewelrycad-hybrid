"""The crest as one surface stretched between its edges: every edge the photos show is a line in space, and between the lines lie plain faces.
A line's corners are met from two photos (px); where only one photo shows it, given in mm by eye.  Seen from above no part hides another, so the surface is one height over (x, z)."""
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import LinearNDInterpolator, RegularGridInterpolator
from scipy.spatial import Delaunay, cKDTree
from cams import meet
from places import C
SKULL = RegularGridInterpolator((np.arange(-13., 0), np.arange(-4., 6)), np.array([[4.5,5.,5.4,5.7,6.,6.2,6.2,6.2,6.1,5.9],[4.7,5.2,5.6,5.9,6.2,6.3,6.3,6.2,6.1,5.8],[5.,5.5,5.9,6.2,6.3,6.4,6.4,6.3,6.1,5.8],[5.3,5.8,6.1,6.3,6.4,6.5,6.5,6.4,6.2,5.9],[5.5,5.9,6.2,6.3,6.4,6.4,6.5,6.4,6.2,5.9],[5.7,6.,6.2,6.3,6.4,6.4,6.4,6.4,6.2,5.9],[5.7,6.,6.2,6.3,6.4,6.4,6.4,6.3,6.2,5.9],[5.7,6.,6.1,6.2,6.3,6.3,6.3,6.3,6.1,5.7],[5.6,5.8,6.,6.1,6.2,6.2,6.2,6.1,5.9,5.5],[5.3,5.7,5.8,5.9,6.,6.,6.,5.9,5.6,5.1],[5.1,5.4,5.6,5.7,5.8,5.8,5.8,5.6,5.3,4.6],[4.8,5.2,5.4,5.5,5.6,5.6,5.6,5.4,4.9,4.1],[4.9,5.2,5.3,5.3,5.3,5.4,5.4,5.2,4.7,3.4]]), bounds_error=False, fill_value=None)
at = lambda **s: tuple(meet(C, s)[0])
TL, TR, NL, NR = (-5.75,10.0,.56), (-5.8,10.03,-.06), (-3.85,9.0,.76), (-3.8,8.95,-.42)
LINES = dict(
 ridge=[(-7.3,10.06,.62),(-8.2,10.06,.45),(-9.1,9.88,.42),(-9.9,9.42,.5),(-10.45,8.88,.65),(-10.95,8.2,.95),(-11.35,7.65,1.2),(-12.2,7.1,1.6),(-13.2,6.45,1.7),(-14.2,5.6,1.7)],
 edge=[(-7.3,9.88,.95),(-7.6,9.12,1.88),(-7.85,8.5,2.6),(-8.1,7.92,3.2),(-8.1,7.38,3.9),(-8.12,6.85,4.45),(-8.25,6.1,5.05)],      # the rear piece's one sharp edge
 flank=[(-9.9,9.3,.6),(-10.56,8.83,.93),(-11.06,8.24,1.82),(-11.43,7.61,2.82),(-11.6,6.85,3.8),(-11.5,6.0,4.7)],      # where its hatched side turns into the back: it swings out and dies away on the neck
 hollow=[(-8.7,9.35,1.15),(-9.3,8.42,1.95),(-9.65,7.6,2.9),(-9.7,6.95,3.7)],
 brim=[(-7.3,9.88,.95),(-7.22,10.0,.62),(-7.25,9.93,.36),(-7.42,9.2,.12),(-7.5,8.2,-.12),(-7.62,7.2,-.42),(-7.8,6.3,-.75)],
 left=[(-9.1,8.6,.02),(-9.6,7.6,-.15),(-9.9,6.75,-.4)],
 notch=[(-7.0,8.9,1.1),(-6.98,9.3,.75),(-6.97,9.38,.3),(-7.0,9.1,-.1),(-7.05,8.3,-.45),(-7.15,7.3,-.8),(-7.3,6.3,-1.15)], notch2=[(-6.6,8.8,1.05),(-6.55,9.26,.74),(-6.52,9.34,.3),(-6.55,9.05,-.15),(-6.65,8.2,-.6),(-6.75,7.2,-1.),(-6.9,6.2,-1.35)],
 groove=[(-6.8,8.85,1.07),(-6.55,8.0,1.35),(-6.2,7.2,1.55),(-5.7,6.5,1.7),(-5.,6.1,1.75),(-4.,5.9,1.65),(-3.,5.7,1.55)],
 crown=[(-6.3,10.0,.48),TL,TR,(-6.32,10.0,-.08),(-6.3,10.0,.48)], bevel=[(-6.28,9.6,-.36),(-5.75,9.6,-.44),(-5.2,9.5,-.52)], front_r=[TL,(-4.9,9.85,.74),(-4.25,9.42,.78),NL], front_l=[TR,(-5.,9.92,-.24),(-4.35,9.45,-.34),NR], nose=[NL,(-3.68,9.08,.2),NR],
 under=[(-3.6,8.15,1.02),(-3.45,8.0,.75),(-3.38,7.95,.1),(-3.45,7.95,-.55),(-3.6,7.75,-1.05),(-3.85,7.45,-1.6)],      # the rounded valley under the nose
 lobe=[(-3.1,7.72,.98),(-2.85,7.98,.74),(-2.62,8.04,.1),(-2.72,7.86,-.75),(-3.05,7.6,-1.4),(-3.5,7.3,-1.85)],
 lip=[(-1.95,7.14,.82),(-1.53,7.0,.55),(-1.36,6.68,-.1),(-1.36,6.44,-.8),(-1.52,6.14,-1.65),(-1.95,5.86,-2.45)],      # the slanting break at the foot
 post=[(-3.1,7.72,.98),(-2.1,7.1,.82),(-2.02,6.4,1.),(-1.95,5.8,1.12),(-1.9,5.4,1.2)],
 wall=[(-5.6,8.6,1.02),(-4.4,8.2,1.1),(-3.6,8.15,1.02)], wall2=[(-5.3,7.2,1.36),(-4.,6.9,1.3),(-2.9,6.5,1.24)],
 side=[TR,(-5.2,9.3,-.52),(-5.05,8.72,-1.05),(-4.95,8.25,-1.48),(-4.7,7.6,-1.88),(-4.75,6.8,-2.1),(-4.85,5.9,-2.65)],
 toe=[(-1.86,5.3,.86),(-1.44,5.2,.55),(-1.26,5.1,-.1),(-1.26,5.,-.8),(-1.42,4.9,-1.65),(-1.85,4.8,-2.45)])
ROUND = .07      # mm: the edges' radius
def height(x, z):
    p = []
    for l in LINES.values():
        l = np.array(l, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]; t = np.linspace(0, u[-1], int(u[-1]/.07)+2); p.append(np.stack([np.interp(t, u, c) for c in l.T], 1))
    p = np.concatenate(p); hull = foot = Delaunay(p[:, [0, 2]]); g = np.stack(np.meshgrid(np.arange(-15., 1, .4), np.arange(-7., 7, .4), indexing='ij'), -1).reshape(-1, 2); far = cKDTree(p[:, [0, 2]]).query(g)[0]; g = g[(hull.find_simplex(g) < 0) & (far > .5+.6*(g[:, 0] < -9.5))]
    s = np.c_[g[:, 0], SKULL(np.clip(g, (-13, -4), (-1, 5)))-.25+.1*(g[:, 0] < -9.5)-.5*np.clip(np.abs(g[:, 1]-.7)-4.2, 0, 9), g[:, 1]]; p = np.concatenate([p, s]); _, i = np.unique(p[:, [0, 2]].round(3), axis=0, return_index=True); p = p[i]
    X, Z = np.meshgrid(x, z, indexing='ij'); return LinearNDInterpolator(p[:, [0, 2]], p[:, 1], fill_value=0.)(X, Z), foot.find_simplex(np.stack([X, Z], -1)) >= 0
def crest(X):
    x, y, z = X[:, 0, 0, 0], X[0, :, 0, 1], X[0, 0, :, 2]; h = x[1]-x[0]; k = 4; q = h/k; fine = lambda a: a[0]+(np.arange(len(a)*k)-(k-1)/2)*q
    H, inside = height(fine(x), fine(z)); away = (nd.distance_transform_edt(~inside)-nd.distance_transform_edt(inside))*q; deep = SKULL(np.stack(np.meshgrid(fine(x), fine(z), indexing='ij'), -1))-1.3; even = lambda mm: nd.gaussian_filter(H, mm/q); u = fine(x)[:, None]; tip, tail = np.clip((H-9.2)/.5, 0, 1)*(u > -6.6), np.clip((-9.6-u)/1.5, 0, 1)*np.clip((8.2-H)/1.2, 0, 1)
    face = np.clip((u+3.6)/.6, 0, 1)*(1-tip)*np.clip((7.5-H)/.5, 0, 1)      # the front face: one slanting break, no ledges
    v = fine(z)[None]; up = lambda q: np.clip(q, 0, 1)**2*(3-2*np.clip(q, 0, 1)); side = up((u+7.55)/.5)*up((-4.9-u)/.6)*up((v-.95)/.4)*up((9.-H)/.4)*(1-tip)      # the right side between the rear piece's edge and the second lobe: one plane that turns slowly, no facets of the mesh
    H = H*(1-side)+even(.42)*side; H = even(ROUND)*(1-tip-tail-face)+even(.085)*tip+even(.35)*tail+even(.12)*face      # the front tip is a squared tuft, its edges only broken, the tail melts into the neck
    n = (len(x), k, len(z), k); s = np.sqrt(1+np.minimum(sum(a*a for a in np.gradient(H, q)), 60.))
    f = np.maximum(np.maximum((y[:, None, None]-H[None])/s[None], away[None]-.7), deep[None]-y[:, None, None]); return f.reshape((len(y),)+n).mean((2, 4)).transpose(1, 0, 2).astype(np.float32)
