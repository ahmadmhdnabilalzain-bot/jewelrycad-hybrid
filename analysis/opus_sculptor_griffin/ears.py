"""The ears as leaves with firm edges: rings of corners strung from the tip to the neck. Round each ring: inner rim, inner side's upper edge, inner back, top of the back, two places of the domed back, outer rim, then the shallow bowl."""
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from core import unit
from places import C
from solid import field
def by_x(v, px, x): o, d = C[v].rays(np.array(px, float)); return o+d*((x-o[0])/d[0])
def by_z(v, px, z): o, d = C[v].rays(np.array(px, float)); return o+d*((z-o[2])/d[2])
AT = [.035, .13, .28, .46, .64, .82, 1.]       # how far along both rims
# top of the back: px in the near side photo, place across (from front and back photo); inner side's upper edge: px in the front photo, place along
TOP = dict(L=[(1440,803,-6.05), (1560,778,-5.5), (1720,793,-5.1), (1880,862,-5.2), (2040,960,-5.7), (2150,1095,-6.7), (2225,1210,-7.8)],
           R=[(2640,1018,5.35), (2530,988,5.35), (2390,990,5.4), (2240,1010,5.6), (2090,1055,6.1), (1950,1120,6.9), (1830,1185,7.8)])
SIDE = dict(L=[(2560,825,1.5), (2460,832,1.), (2370,868,-.1), (2275,868,-1.9), (2240,895,-4.), (2240,940,-6.3), (2250,990,-7.8)],
            R=[(1598,835,1.35), (1660,868,.9), (1705,895,-.2), (1735,925,-2.), (1745,960,-4.), (1735,1000,-6.3), (1705,1050,-7.8)])
DOME, FLOOR = dict(L=.4, R=.56), 0.        # mm: how proud the back's one break line stands, how deep the bowl lies under the rim (a guess: no photo shows its depth)
RIM_O, RIM_I = dict(L=[.4,.65,.7,.7,.7,.65,.55], R=[.4,.6,.65,.7,.75,.8,.9]), dict(L=[.3,.35,.35,.4,.45,.5,.5], R=[.4,.6,.65,.8,1.,1.1,1.])      # mm, rim widths on the front photo, tip to neck: outer (notched) and inner
ROUND = .17        # mm: how far the edges are rolled over
def rings(s, L):
    def course(p, end=1.): u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; return np.stack([np.interp(np.array(AT)*u[-1]*end, u, p[:, k]) for k in range(3)], 1)
    I, O = course(L[f'ear {s} inner rim'], .78 if s == 'R' else 1.), course(L[f'ear {s} outer rim'])
    if s == 'R': I[5], I[6], O[5], O[6] = (-6.2,3.15,7.7), (-6.7,3.35,9.2), (-5.6,5.35,10.5), (-7.1,4.6,10.5)      # the rim turns round its rear end here: corners read off the inner rim's course
    T = np.array([by_z(s, p[:2], p[2]) for p in TOP[s]]); K = np.array([by_x('F', p[:2], p[2]) for p in SIDE[s]])
    mid = (I+K+T+O)/4; along = unit(np.gradient(mid, axis=0)); out = unit(np.cross(along, O-T)); out *= np.sign((out*((O+T)/2-(I+K)/2)).sum(1, keepdims=True))
    wide = unit(I-O); face = unit(np.cross(along, wide)); face *= np.sign((face*((I+O)/2-mid)).sum(1, keepdims=True)); w = np.linalg.norm(I-O, axis=1)[:, None]; a, ai = (np.minimum(np.array(q[s])[:, None], w*.3) for q in (RIM_O, RIM_I)); run = np.array([.25, .8, 1, 1, 1, .8, .3])[:, None]
    D1 = T*.42+O*.58+out*DOME[s]*run; D2 = D1*.4+O*.6+out*.05*run; G1 = O+wide*(a+.13*w)-face*FLOOR*run; G2 = I-wide*(ai+.12*w)-face*FLOOR*run; B1, B2 = O+wide*a+face*.06, I-wide*ai+face*.06
    back = unit(np.cross(along, T-K)); back *= np.sign((back*((K+T)/2-(I+O)/2)).sum(1, keepdims=True)); b = back*np.array([.12, .4, .65, .7, .65, .5, .3])[:, None]*(.45 if s == 'R' else 1.); S1, S2 = K*.67+T*.33+b*.9, K*.33+T*.67+b*.9
    R = np.stack([I, K, S1, S2, T, D1, D2, O, B1, G1, G2, B2], 1); c = R[:, :8].mean(1); ahead, behind = unit(c[0]-c[1]), unit(c[-1]-c[-2])
    cap = [c[0]+(R[0]-c[0])*k+ahead*d for k, d in ((.45, .3), (.78, .22), (.94, .1))]; sunk = c[-1]+(R[-1]-c[-1])*.6+behind*1.3+np.array([0, -.5, .9 if s == 'L' else -.9])
    return np.concatenate([cap, R, [sunk]])      # a round tip; behind, running into the neck
def solid_ear(s, L, h, lo, hi):
    R = rings(s, L); c = R.mean(1); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; t /= t[-1]; u = np.linspace(0, 1, 90); q = PchipInterpolator(t, R, axis=0)(u);     # smooth along the ear, straight between corners round it
    q = nd.gaussian_filter1d(q, 1.5, axis=0, mode='nearest'); n = 120; out = []
    for n_, r in enumerate(q):      # even steps round it, then every edge rolled over; both rims stay firm
        p = np.r_[r, r[:1]]; d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; e = np.stack([np.interp(np.arange(n)/n*d[-1], d, p[:, k]) for k in range(3)], 1); step = d[-1]/n
        soft, firm = (nd.gaussian_filter1d(e, k/step, axis=0, mode='wrap') for k in (ROUND, ROUND*.6)); g = np.maximum(np.exp(-(np.linalg.norm(e-r[0], axis=1)/.4)**2), np.exp(-(np.linalg.norm(e-r[7], axis=1)/.4)**2))[:, None]*np.clip((n_-10)/40, 0, 1); out.append(soft*(1-g)+firm*g)
    q = np.array(out)
    a, b = np.meshgrid(np.arange(89), np.arange(n), indexing='ij'); c = (b+1) % n; g = lambda i, j: (i*n+j).ravel(); f = np.concatenate([np.stack([g(a, b), g(a+1, b), g(a+1, c)], 1), np.stack([g(a, b), g(a+1, c), g(a, c)], 1)]); v = q.reshape(-1, 3)
    for k, turn in ((0, 1), (89, -1)):      # both ends closed
        e = np.arange(n)+k*n; v = np.r_[v, [v[e].mean(0)]]; z = np.full(n, len(v)-1); f = np.r_[f, np.stack([e, np.roll(e, -1), z][::1] if turn > 0 else [np.roll(e, -1), e, z], 1)]
    p = v[f]; f = f if np.einsum('ij,ij->', p[:, 0], np.cross(p[:, 1], p[:, 2])) > 0 else f[:, ::-1]; g = nd.gaussian_filter(field(v, f, h, lo, hi).f, .5)-.05; X = lo[0]+np.arange(g.shape[0])*h; tip = float(q[:12].reshape(-1, 3)[:, 0].max()); near = np.clip((X-(tip-1.3))/.7, 0, 1)[:, None, None]; return g*(1-near)+(nd.gaussian_filter(g, .24/h)-.04)*near      # the tip one round end, no knobs;      # the rolling took about this much off
