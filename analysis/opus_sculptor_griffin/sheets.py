"""Step 5: every photo beside the clay from the same camera, and how far the outlines miss each other.
    sheets.py <work folder> <photos folder> [clay | detail | metal_18k]   -> clay_{front,right,left,back}.jpg, outlines.jpg, outlines.json here"""
import json, sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from skimage.measure import find_contours
from places import BOX, C
from see import cast, picture
from side import FILE, clay
HERE = Path(__file__).parent; WIDE = 3200; NAME = sys.argv[3] if len(sys.argv) > 3 else 'clay'
def edge(m): return max(find_contours(np.pad(nd.binary_fill_holes(m), 1).astype(float), .5), key=len)[:, ::-1]-1
def far(a, b, mm): return nd.distance_transform_edt(~b)[tuple(np.clip(np.round(a[:, ::-1]).astype(int), 0, np.array(b.shape)-1).T)]/mm
def line(e, shape): m = np.zeros(shape, bool); m[tuple(np.clip(np.round(e[:, ::-1]).astype(int), 0, np.array(shape)-1).T)] = True; return m
def view(v, D, photos):
    F = clay(D, NAME); x0, y0, x1, y1 = b = BOX[v]; pad = 60; q = (x0-pad, y0-pad, x1+pad, y1+pad)
    seen = edge(np.load(f'{D}/masks.npz')[v][q[1]:q[3], q[0]:q[2]]); T = cast(F, C[v], q, 1.)[0]; made = edge(np.isfinite(T)); mm = C[v].px_mm
    d = np.r_[far(seen, line(made, T.shape), mm), far(made, line(seen, T.shape), mm)]; at = np.r_[seen, made][d.argmax()]+np.array(q[:2])
    s = (WIDE/2-10)/(x1-x0); c = picture(F, C[v], b, s); p = Image.open(f'{photos}/{FILE[v]}.jpg').crop(b).resize(c.size, Image.LANCZOS)
    o = Image.new('RGB', (2*c.width+20, c.height), 'white'); o.paste(p, (0, 0)); o.paste(c, (c.width+20, 0)); o.save(HERE/f'clay_{FILE[v]}.jpg', quality=88)
    k = Image.new('RGB', (T.shape[1], T.shape[0]), 'white'); g = ImageDraw.Draw(k); g.line([tuple(a) for a in seen], fill=(200, 140, 0), width=5); g.line([tuple(a) for a in made], fill=(30, 30, 30), width=3)
    return v, dict(median=round(float(np.median(d)), 3), p95=round(float(np.percentile(d, 95)), 3), max=round(float(d.max()), 2), worst_at_px=[int(a) for a in at]), k
if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex: got = list(ex.map(view, 'FRLB', [sys.argv[1]]*4, [sys.argv[2]]*4))
    out = {FILE[v]: m for v, m, _ in got}; [print(n, m) for n, m in out.items()]; (HERE/'outlines.json').write_text(json.dumps(out, indent=1))
    w, h = max(k.width for *_, k in got), max(k.height for *_, k in got); o = Image.new('RGB', (2*w, 2*h), 'white')
    for i, (*_, k) in enumerate(got): o.paste(k, (i % 2*w, i//2*h))
    o.resize((w, h), Image.LANCZOS).save(HERE/'outlines.jpg', quality=88)
