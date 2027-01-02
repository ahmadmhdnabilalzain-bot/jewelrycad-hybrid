"""The eye rings measured: width .06 and .12 mm under the band's top, height over the floor inside and the socket outside, mm at the final size.    ringw.py <work> [field.npz]"""
import sys, numpy as np
from sculpt import load
D = sys.argv[1]; F = load(sys.argv[2] if len(sys.argv) > 2 else f'{D}/detail.npz'); z = np.load(f'{D}/marks.npz'); S = .982; t = np.arange(-.6, .6, .005)
for i in z['hoops']:
    q = z['ways'][i][:-1]; c = q[:, :3]; m = q[:, 3:6]; mid = c.mean(0); W = {.06: [], .12: []}; H = []
    for p, n in zip(c, m):
        o = p-mid; o -= (o@n)*n; o /= np.linalg.norm(o); up = np.arange(.4, -.6, -.005); hit = lambda a: (lambda f: up[np.argmax(f < 0)] if (f < 0).any() else np.nan)(F(a+up[:, None]*n)); top = hit(p); H.append((top-hit(p-.3*o), top-hit(p+.3*o)))
        for d in W: f = F(p+(top-d)*n+t[:, None]*o) < 0; k = len(t)//2; W[d].append(.005*((~f[k:]).argmax()+(~f[:k][::-1]).argmax()) if f[k] and not (f[k:].all() or f[:k].all()) else np.nan)
    print('ring', *[f'{d} under the top: {np.nanmin(w)*S:.2f} to {np.nanmax(w)*S:.2f}, middle {np.nanmedian(w)*S:.2f} ({np.isnan(w).sum()} of {len(w)} run into the skin)' for d, w in W.items()], 'over the floor inside, over the socket outside (middle): %.2f %.2f' % tuple(np.nanmedian(H, 0)*S), sep=' | ')
