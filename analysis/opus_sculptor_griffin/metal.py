"""The metal step, planned: the same outer skin, hollowed for casting.   metal.py <work with closed.npz> <name> <wall> <wall at the neck's edge> <floor> <g per cm3>
Writes <work>/cast_<name>.npz and .json.  Two measures of the wall: from the hollow's skin the nearest way out (what the distance promises), and from the outer skin straight in."""
import json, sys, numpy as np, trimesh
from scipy import ndimage as nd
from skimage.measure import marching_cubes
from core import Field, LO
from places import lines
from sculpt import load, keep
import compose
from hulls import smin
from scipy.spatial import cKDTree
SCALE = .982
def skin(F): v, f, *_ = marching_cubes(np.pad(F.f, 1, constant_values=1.), 0.); return trimesh.Trimesh(((v-1)*F.step+F.lo), f[:, ::-1])
def blunt(F, S, floor):
    """Inside the lips the hollow runs out into the open mouth and left a feather edge of .24 mm. Metal there that does not hold a ball of the floor's width is taken away; nothing nearer than .15 mm to the outer skin S is touched; the cut fades out over .8 mm at its box's borders (stopping dead there it left a seam of .03 mm in the hollow, a nick for the sign-off) (at .5 feathers of .3 mm stayed just inside the mouth; thickening them only moved the thin tip along)."""
    r, h = floor/2/SCALE+.04, F.step; X = F.lo[0]+np.arange(F.f.shape[0])*h; Y = F.lo[1]+np.arange(F.f.shape[1])*h; s = (slice(*np.searchsorted(X, [-1.8, 9.3])), slice(*np.searchsorted(Y, [-7., -2.2]))); f = F.f[s]
    fade = [np.clip(np.minimum(q[k]-q[k][0], q[k][-1]-q[k])/.8, 0, 1) for q, k in ((X, s[0]), (Y, s[1]))]; fade = (fade[0][:, None]*fade[1][None])[..., None]; fade = (fade*fade*(3-2*fade)).astype(np.float32)
    held = nd.distance_transform_edt(f < 0, sampling=h)-.5*h > r; ball = nd.gaussian_filter(nd.distance_transform_edt(~held, sampling=h)-r, .7).astype(np.float32); deep = nd.distance_transform_edt(S.f < 0, sampling=h)[s]
    new = np.maximum(f, ball-.06-1.5*np.clip((.3-deep)/.15, 0, 1)).astype(np.float32); print('feather edge taken, mm3', round(float(((f < 0) & (new >= 0)).sum())*h**3, 2))
    cut = np.clip(4*nd.gaussian_filter(((f < 0) & (new >= 0)).astype(np.float32), 2.5), 0, 1)*np.clip((deep-.2)/.2, 0, 1); new = new+(nd.gaussian_filter(np.clip(new, -.4, .4), 3.)-np.clip(new, -.4, .4))*cut; F.f[s] = (f+(new-f)*fade).astype(np.float32)      # the cut face evened, or the balls' steps stay as fine ribs one sees in the mouth
THIN = [(.4, 4.75, -5.85), (-.64, 4.26, -6.12), (-1.5, 3.87, -6.31), (-2.72, 3.4, -6.75), (-3.9, 3.0, -7.3)], [(-6.0, 2.75, -8.1), (-6.4, 2.79, -8.26), (-6.8, 2.85, -8.4)]      # from the sign-offs' own lists (final mm): the left ear's edge, a true thin leaf
RIM = [(.85, 4.64, -5.56), (.35, 4.5, -5.62), (-.1, 4.36, -5.68), (-.6, 4.2, -5.8), (-1.1, 4.02, -5.95), (-1.6, 3.8, -6.1)]      # the front of that ear's rim: .42 mm at its thinnest, wanted .6
def swell(F, S, more=.085):
    """A leaf's thin edge, thickened as one body along a line, half on each face, fading at both ends, at most .08 mm (the rim's front .2). (One swelling per spot looked like the joints of a finger.)"""
    h = F.step; put = np.zeros(F.f.shape, np.float32); most = np.full(F.f.shape, .08, np.float32)
    for q in (*THIN, RIM):
        front = q is RIM; q = np.array(q)/SCALE; t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; u = np.arange(0, t[-1], .02); c = nd.gaussian_filter1d(np.stack([np.interp(u, t, q[:, i]) for i in range(3)], 1), 15, axis=0, mode='nearest'); w = np.clip(np.minimum(u, t[-1]-u)/min(.8, t[-1]/2), 0, 1); w = w*w*(3-2*w)
        a = np.round((c.min(0)-1.8-F.lo)/h).astype(int); b = np.round((c.max(0)+1.8-F.lo)/h).astype(int); s = tuple(slice(i, j) for i, j in zip(a, b)); X = F.lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, b)], indexing='ij'), -1)*h; d, n = cKDTree(c).query(X.reshape(-1, 3), workers=-1)
        here = ((.2 if front else more)*w[n]*np.exp(-(d/(.6 if front else .9))**2)).reshape(X.shape[:3]); put[s] = np.maximum(put[s], here)
        if front: most[s] = np.maximum(most[s], here)
    F.f = np.minimum(F.f, np.maximum(F.f-put, S.f-most)).astype(np.float32); return F
def back(F, S, floor=.5, spare=.03):
    """Ears thinner than a caster takes (the lower edge): balls of the floor's width are laid along the middle of the thin metal; an ear's leaf grows by the few hundredths it lacks, half on each face, .05 mm at most."""
    r = floor/2/SCALE+spare; h = F.step; m = skin(F); p, n = m.triangles_center, m.face_normals*(1 if m.volume > 0 else -1); k = (p[:, 0] > -8.) & (p[:, 1] > 2.) & (np.abs(p[:, 2]) > 3.); p, n = p[k], n[k]
    t = np.arange(.1, 2*r+.03, .02); w = F((p[:, None]-n[:, None]*t[None, :, None]).reshape(-1, 3)).reshape(len(p), -1) > 0; thin = w[:, t < 2*r].any(1); half = t[w[thin].argmax(1)]/2; c = p[thin]-n[thin]*half[:, None]
    c = c[nd.map_coordinates(nd.distance_transform_edt(F.f < 0, sampling=h), ((c-F.lo)/h).T, order=1) > half-.06]      # the true middle only: a sharp edge is no thin wall
    if not len(c): return F
    s_ = S(c); off = np.where(s_ < -.24, np.maximum(s_+r, 0), 0.); c = c-S.normal(c, .2)*off[:, None]      # behind the lips a ball stays under the skin
    lo = np.maximum(((c.min(0)-1-F.lo)/h).astype(int), 0); hi = np.minimum(((c.max(0)+1-F.lo)/h).astype(int), F.f.shape); s = tuple(slice(a, b) for a, b in zip(lo, hi)); X = F.lo+np.stack(np.meshgrid(*[np.arange(a, b) for a, b in zip(lo, hi)], indexing='ij'), -1)*h
    g = cKDTree(c).query(X.reshape(-1, 3), distance_upper_bound=1., workers=-1)[0].reshape(X.shape[:3]); g = np.where(np.isfinite(g), g, 1.)-r; old = F.f[s]; new = np.minimum(old, np.maximum(smin(old, g.astype(np.float32), .06), S.f[s]-.05)); print('thin places thickened, mm3', round(float(((new < 0) & (old >= 0)).sum())*h**3, 2)); F.f[s] = new; return F
if __name__ == '__main__':
    D, name = sys.argv[1:3]; wall, edge, floor, rho = map(float, sys.argv[3:7]); S = load(f'{D}/closed.npz'); h = S.step
    L = {n: p for n, (k, p) in lines([n for n in __import__('lines').S if n.startswith(('ear', 'ring', 'rim', 'crest'))]).items()}
    head, bar = (compose.largest(b) for b in compose.finish(S.f, L, h, eyes=False, walls=(wall/SCALE, edge/SCALE))); blunt(head, S, floor); head = compose.largest(swell(back(head, S), S))
    if __import__('os').path.exists(f'{D}/marks.npz'): z = np.load(f'{D}/marks.npz'); __import__('detail').under(head, nd.distance_transform_edt(S.f < 0, sampling=h).astype(np.float32), list(zip(z['kinds'], z['ways'])))      # the wall under the graver's cuts
    one = Field(np.minimum(head.f, bar.f), h, LO); keep(f'{D}/cast_{name}.npz', one)
    m = skin(head); m = m if m.volume > 0 else trimesh.Trimesh(m.vertices, m.faces[:, ::-1]); i = np.random.default_rng(0).choice(len(m.faces), 20000, p=m.area_faces/m.area_faces.sum()); p, n = m.triangles_center[i], m.face_normals[i]
    was = load(f'{D}/head.npz'); out = np.abs(S(p)) < .5*h      # on the outer skin, away from the openings
    t = np.arange(.1, 4, .02); q = head((p[:, None]-n[:, None]*t[None, :, None]).reshape(-1, 3)).reshape(len(p), -1) > 0; w = np.where(q.any(1), t[q.argmax(1)], 4.)*SCALE
    deep = nd.distance_transform_edt(S.f < 0, sampling=h).astype(np.float32); near = Field(deep, h, LO)(p)*SCALE; inside = ~out & (near > .15)
    neck = p[:, 0] < -13; lip = (p[:, 0] > 0) & (p[:, 1] < -1.5); pc = lambda a: [round(float(x), 2) for x in np.percentile(a, [1, 5, 50, 95])]
    one_ = skin(one); r = dict(wall=wall, edge=edge, floor=floor, closed=bool(one_.is_watertight and one_.body_count == 1), volume_mm3=round(abs(one_.volume)*SCALE**3, 1)); r['grams'] = round(r['volume_mm3']*rho/1000, 1)
    for k, z in dict(all=out, neck=out & neck, lips=out & lip, elsewhere=out & ~neck & ~lip).items(): r['straight in, '+k] = pc(w[z]); r['under the floor, '+k+', %'] = round(100*float((w[z] < floor).mean()), 2)
    r['from the hollow, nearest way out'] = pc(near[inside]); low = p[out & (w < floor)]; r['thin places'] = [np.round(c, 1).tolist() for c in low[::max(1, len(low)//8)]]
    json.dump(r, open(f'{D}/cast_{name}.json', 'w'), indent=1); print(json.dumps(r, indent=1))
