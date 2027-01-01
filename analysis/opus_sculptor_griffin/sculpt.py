"""The head sculpted: every form drawn once on a plain ground, then joined.   sculpt.py <work with ground.npz> [name] [only: body|all]
Bodies: the head's mass, the crest, two ears; each is a ground of its own (parts.npz, kept), each gets its drawn forms (forms.py); then they are joined, hollowed, opened (compose.finish)."""
import sys, time, os, numpy as np
from concurrent.futures import ThreadPoolExecutor
from core import *
from places import C, lines
from hulls import smin
from scipy import ndimage as nd
from scipy.spatial import cKDTree
import mouth, compose
from ground import true
from drawn import lay_all
from bodies import grow
from dataclasses import replace
from carve import carve, bead, inset
import forms, panel
def key(D):
    """What a kept file was made from: the text of every .py of this folder, the cameras, and the files before it. parts_*.npz and ease.npz carry it: without it an old fit of the outlines was signed (1 January)."""
    import glob; here = os.path.dirname(os.path.abspath(__file__)); own = sorted(glob.glob(f'{here}/*.py'))
    import hashlib; d = hashlib.sha256()
    for n in own+[f'{here}/cams.json']+[f'{D}/{n}.npz' for n in ('masks', 'relief', 'ground')]: d.update(os.path.basename(n).encode()+open(n, 'rb').read())
    return d.hexdigest()
def load(n): z = np.load(n); return Field(z['f'], float(z['step']), z['lo'])
def keep(n, F): np.savez(n, f=F.f.astype(np.float32), step=F.step, lo=F.lo)
def parts(D, h):
    """Ears and crest as plain bodies, once."""
    n = f'{D}/parts_{h}.npz'; now = key(D)
    if not os.path.exists(n) or str(np.load(n).get('key', 'none')) != now:
        L = {n: p for n, (k, p) in lines([n for n in __import__('lines').S if n.startswith(('ear', 'ring', 'rim', 'crest'))]).items()}; out = {}
        for s in 'RL': l, g, r = compose.ear(s, h, L); out |= {f'e{s}': g, f'e{s}_lo': l, f'e{s}_root': r}
        lo = LO+np.round((np.array([-14.5, 1.5, -6.5])-LO)/h)*h; out |= dict(crest=compose.crest_of(grid(h, lo, np.array([1., 11.8, 6.5]))), crest_lo=lo); np.savez(n, **out, key=now)
    return dict(np.load(n))
def body(D, G):
    G = panel.ground(forms.beak(G)); F = lay_all(G, forms.FORMS); F = lay_all(panel.put(F, G, forms.CULMEN), forms.STEP)
    for v in forms.LOCKS: F = grow(F, G, v, forms.LOCKS[v])
    return lay_all(Field(mouth.lips_on(F.f, F.lo, F.step), F.step, F.lo), forms.MOUTH)
def eased(f, h, lo, e): return f if e is None else f-nd.map_coordinates(e, np.stack(np.meshgrid(*[(lo[i]-LO[i]+np.arange(k)*h)/.5 for i, k in enumerate(f.shape)], indexing='ij')), order=1, mode='nearest').astype(np.float32)
ROOTS = [((-7.15,3.55,9.6), 1.2), ((-6.6,3.1,8.8), .9), ((-7.0,2.25,-8.1), .8)]
EVEN = [([(1.12,-1.18,-3.95),(.57,-.96,-4.3),(-.02,-.75,-4.65),(-.42,-.6,-4.88)], .6, .35), ([(2.06,1.38,-2.13),(2.1,1.12,-2.1),(2.47,.8,-2.11),(2.65,.46,-2.14)], .3, .12)]      # along a line, radius, how softly (mm): ripples under the right eye's outer corner; the crease from the right brow's foot down beside the fan. Along a line, never ball by ball: that leaves beads
NARROW = [((-5.2,4.4,-4.6), (-1.6,7.4,-1.3), .24)]      # boxes (mm) where slots narrower than twice the radius are closed: between the left ear and the crest a slit no stone or wax could keep
def shut(f, h):
    for a, b, r in NARROW:
        a, b = (np.round((np.array(q)-LO)/h).astype(int) for q in (a, b)); k = tuple(slice(i, j) for i, j in zip(a, b)); g = f[k]; wide = nd.distance_transform_edt(g > 0)*h < r; c = (r-nd.distance_transform_edt(wide)*h).astype(np.float32); w = np.ones(g.shape, np.float32)
        for i, n in enumerate(g.shape): e = np.minimum(np.arange(n), np.arange(n)[::-1])*h/.35; w *= np.clip(e-.7, 0, 1).reshape([-1 if j == i else 1 for j in range(3)])
        f[k] = g+w*(smin(g, nd.gaussian_filter(c, .06/h)+.03, .12)-g)
def whole(F, Q, h, e=None):
    """e: the easing of ears and crest (mm on a .5 mm grid), before their hollows are carved."""
    f = F.f.copy(); at = (LO, h); lo = Q['crest_lo']; cr = Field(eased(Q['crest'], h, lo, e), h, lo); cr = lay_all(cr, forms.CREST) if forms.CREST else cr
    soft = (.35-.17*np.clip((lo[0]+np.arange(cr.f.shape[0])*h+3.)/1., 0, 1)+1.*np.clip((-6.-(lo[0]+np.arange(cr.f.shape[0])*h))/3, 0, 1))[:, None, None]; X_, Z_ = (lo[i]+np.arange(cr.f.shape[i])*h for i in (0, 2)); up = lambda q: np.clip(q, 0, 1)**2*(3-2*np.clip(q, 0, 1)); w = (up((X_-X_[0]-.1)/1.9)[:, None]*up((Z_-Z_[0]-.1)/1.6)*up((Z_[-1]-Z_-.1)/1.6))[:, None]      # the crest dies away before its own box ends
    compose.put(f, at, cr.f, lo, lambda a, b: a+w*(smin(a, b, soft)-a))
    for s in 'RL':
        l = Q[f'e{s}_lo']; g = Field(eased(Q[f'e{s}'], h, l, e), h, l); view, (bevel, bowl) = forms.EARS[s]; cam = C[view]; stout = dict(L=.18, R=.26)[s]; rim = np.minimum.reduce([bead(g, view, inset(bevel.px, q, cam) if q else bevel.px) for q in (0, stout/2, stout)]); g = Field(smin(g.f, rim, .1), h, l); g = carve(g, view, [replace(bevel, px=inset(bevel.px, stout, cam)), replace(bowl, px=inset(bowl.px, .05, cam))])      # the bead first, laid three times, each further inward (two left a groove between them), so that the rim is stout with its outline unmoved, then the bevel cut flat across it
        soft = (.12+2.1*np.clip((-5.4-(l[0]+np.arange(g.f.shape[0])*h))/3.4, 0, 1))[:, None, None]
        compose.put(f, at, Q[f'e{s}_root'], l, lambda a, b: smin(a, b, .7)); compose.put(f, at, g.f, l, lambda a, b: smin(a, b, soft[:a.shape[0]]))
    for p, r, soft in [([p], r, .4) for p, r in ROOTS]+EVEN:      # the pinch where an ear's rim meets the neck, evened there and nowhere else
        p = np.array(p, float); p = np.concatenate([a+(b-a)*np.linspace(0, 1, 30)[:, None] for a, b in zip(p, p[1:])]) if len(p) > 1 else p; l = np.round((p.min(0)-r-.5-LO)/h).astype(int); k = np.round((p.max(0)+r+.5-LO)/h).astype(int); b = tuple(slice(max(u, 0), min(v, m)) for u, v, m in zip(l, k, f.shape)); X = np.stack(np.meshgrid(*[LO[i]+np.arange(b[i].start, b[i].stop)*h for i in range(3)], indexing='ij'), -1); d = cKDTree(p).query(X.reshape(-1, 3))[0].reshape(X.shape[:3]); t = np.clip((r-d)/(.6*r), 0, 1); t = t*t*(3-2*t); f[b] = f[b]*(1-t)+nd.gaussian_filter(f[b], soft/h)*t
    shut(f, h)
    a, n = nd.label(f > 0); shut_ = (a > 0) & (a != a[0, 0, 0]); f[nd.binary_dilation(shut_, iterations=2)] = -.1      # air shut in where locks and ear roots meet is metal
    return Field(nd.gaussian_filter(f, .04/h), h, LO)      # what is finer than the cells: ripples along steep walls. An edge keeps a radius of about .04 mm
if __name__ == '__main__':
    D = sys.argv[1]; name = sys.argv[2] if len(sys.argv) > 2 else 'try'; t = time.time(); G = load(f'{D}/ground.npz'); h = G.step
    Q = parts(D, h)
    n = f'{D}/ease.npz'; E = dict(np.load(n)) if os.path.exists(n) and name != 'ease' else {}
    made, now = str(E.pop('key', 'none')), key(D)
    if name != 'ease' and made != now: print('ease.npz is missing or was made from other code or files: run  sculpt.py', D, 'ease  first'); sys.exit(1) if name != 'try' else None
    if name == 'ease':      # the finished skin against the photos' outlines: the miss goes back into the ground (broadly), then into ears and crest, and every form is laid again.  Once after ground.py, or when a form that carries an outline has changed
        true = lambda F, w: compose.true_to_outlines(F, D, 3, None, w, only=True).f; E['ground'] = true(whole(body(D, G), Q, h), 2.2); E['solids'] = true(whole(body(D, Field(eased(G.f, h, LO, E['ground']), h, LO)), Q, h), 2.2); np.savez(n, **E, key=key(D)); print('eased, most', *(round(float(np.abs(a).max()), 2) for a in E.values()), round(time.time()-t, 1)); sys.exit()
    F = whole(body(D, Field(eased(G.f, h, LO, E.get('ground')), h, LO)), Q, h, E.get('solids')); keep(f'{D}/{name}.npz', F); print('sculpted', round(time.time()-t, 1))
    if name != 'try':      # closed skin -> hollowed head and bar
        L = {n: p for n, (k, p) in lines([n for n in __import__('lines').S if n.startswith(('ear', 'ring', 'rim', 'crest'))]).items()}
        head, bar = (compose.largest(b) for b in compose.finish(F.f, L, h, t, eyes=False)); keep(f'{D}/head.npz', head); keep(f'{D}/bar.npz', bar); keep(f'{D}/clay.npz', Field(np.minimum(head.f, bar.f), h, LO)); print('finished', round(time.time()-t, 1))
