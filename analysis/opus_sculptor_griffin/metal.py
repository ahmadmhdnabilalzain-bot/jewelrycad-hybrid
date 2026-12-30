"""The metal step, planned: the same outer skin, hollowed for casting.   metal.py <work with closed.npz> <name> <wall> <wall at the neck's edge> <floor> <g per cm3>
Writes <work>/cast_<name>.npz and .json.  Two measures of the wall: from the hollow's skin the nearest way out (what the distance promises), and from the outer skin straight in."""
import json, sys, numpy as np, trimesh
from scipy import ndimage as nd
from skimage.measure import marching_cubes
from core import Field, LO
from places import lines
from sculpt import load, keep
import compose
SCALE = .982
def skin(F): v, f, *_ = marching_cubes(np.pad(F.f, 1, constant_values=1.), 0.); return trimesh.Trimesh(((v-1)*F.step+F.lo), f[:, ::-1])
def blunt(F, S, floor):
    """Inside the lips the hollow runs out into the open mouth and left a feather edge of .24 mm. Metal there that does not hold a ball of the floor's width is taken away; nothing nearer than .5 mm to the outer skin S is touched."""
    r, h = floor/2/SCALE+.04, F.step; X = F.lo[0]+np.arange(F.f.shape[0])*h; Y = F.lo[1]+np.arange(F.f.shape[1])*h; s = (slice(*np.searchsorted(X, [-1., 8.5])), slice(*np.searchsorted(Y, [-7., -3.]))); f = F.f[s]
    held = nd.distance_transform_edt(f < 0, sampling=h)-.5*h > r; ball = nd.gaussian_filter(nd.distance_transform_edt(~held, sampling=h)-r, .7).astype(np.float32); deep = nd.distance_transform_edt(S.f < 0, sampling=h)[s]
    new = np.maximum(f, ball-.06-1.5*np.clip((.8-deep)/.3, 0, 1)).astype(np.float32); print('feather edge taken, mm3', round(float(((f < 0) & (new >= 0)).sum())*h**3, 2)); F.f[s] = new
if __name__ == '__main__':
    D, name = sys.argv[1:3]; wall, edge, floor, rho = map(float, sys.argv[3:7]); S = load(f'{D}/closed.npz'); h = S.step
    L = {n: p for n, (k, p) in lines([n for n in __import__('lines').S if n.startswith(('ear', 'ring', 'rim', 'crest'))]).items()}
    head, bar = (compose.largest(b) for b in compose.finish(S.f, L, h, eyes=False, walls=(wall/SCALE, edge/SCALE))); blunt(head, S, floor); head = compose.largest(head); one = Field(np.minimum(head.f, bar.f), h, LO); keep(f'{D}/cast_{name}.npz', one)
    m = skin(head); m = m if m.volume > 0 else trimesh.Trimesh(m.vertices, m.faces[:, ::-1]); i = np.random.default_rng(0).choice(len(m.faces), 20000, p=m.area_faces/m.area_faces.sum()); p, n = m.triangles_center[i], m.face_normals[i]
    was = load(f'{D}/head.npz'); out = np.abs(S(p)) < .5*h      # on the outer skin, away from the openings
    t = np.arange(.1, 4, .02); q = head((p[:, None]-n[:, None]*t[None, :, None]).reshape(-1, 3)).reshape(len(p), -1) > 0; w = np.where(q.any(1), t[q.argmax(1)], 4.)*SCALE
    deep = nd.distance_transform_edt(S.f < 0, sampling=h).astype(np.float32); near = Field(deep, h, LO)(p)*SCALE; inside = ~out & (near > .15)
    neck = p[:, 0] < -13; lip = (p[:, 0] > 0) & (p[:, 1] < -1.5); pc = lambda a: [round(float(x), 2) for x in np.percentile(a, [1, 5, 50, 95])]
    one_ = skin(one); r = dict(wall=wall, edge=edge, floor=floor, closed=bool(one_.is_watertight and one_.body_count == 1), volume_mm3=round(abs(one_.volume)*SCALE**3, 1)); r['grams'] = round(r['volume_mm3']*rho/1000, 1)
    for k, z in dict(all=out, neck=out & neck, lips=out & lip, elsewhere=out & ~neck & ~lip).items(): r['straight in, '+k] = pc(w[z]); r['under the floor, '+k+', %'] = round(100*float((w[z] < floor).mean()), 2)
    r['from the hollow, nearest way out'] = pc(near[inside]); low = p[out & (w < floor)]; r['thin places'] = [np.round(c, 1).tolist() for c in low[::max(1, len(low)//8)]]
    json.dump(r, open(f'{D}/cast_{name}.json', 'w'), indent=1); print(json.dumps(r, indent=1))
