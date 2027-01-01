"""Draw patches on the kept outer skin and look:  try_.py <work> <out.jpg> <patch names, comma> view:box:scale ...   (kept clay | new clay | photo)"""
import sys, time, numpy as np
from PIL import Image
from core import Field
from places import C
from see import picture
from side import FILE
from drawn import lay_all
from forms import FORMS
W, out, names = sys.argv[1:4]; t = time.time(); z = np.load(f'{W}/ground.npz'); F = Field(z['f'], float(z['step']), z['lo']); pick = [p for p in FORMS if names == 'all' or p.name.split()[0] in names.split(',')]
G = lay_all(F, pick); print('laid', round(time.time()-t, 1)); rows = []
np.savez(f'{W}/tried.npz', f=G.f, step=G.step, lo=G.lo)
for a in sys.argv[4:]:
    v, b, s = a.split(':'); b = tuple(map(int, b.split(','))); m = picture(G, C[v], b, float(s)); p = Image.open(f'photos/{FILE[v]}.jpg').crop(b).resize(m.size, Image.LANCZOS); o = Image.new('RGB', (2*m.width+6, m.height), 'white'); o.paste(p, (0, 0)); o.paste(m, (m.width+6, 0)); rows.append(o)
o = Image.new('RGB', (max(r.width for r in rows), sum(r.height+6 for r in rows)), 'white'); y = 0
for r in rows: o.paste(r, (0, y)); y += r.height+6
o.save(out, quality=90); print('seen', round(time.time()-t, 1))
