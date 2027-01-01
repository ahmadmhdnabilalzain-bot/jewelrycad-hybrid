"""Photo beside clay, any number of places, in parallel.   seen.py <clay.npz> <out.jpg> view:x0,y0,x1,y1:scale ...    ('|' starts a new column)"""
import sys, numpy as np
from PIL import Image
from places import C
from see import picture
from side import FILE
from sculpt import load
F = load(sys.argv[1]); cols = [[]]
for a in sys.argv[3:]:
    if a == '|': cols.append([]); continue
    v, b, s = a.split(':'); b = tuple(map(int, b.split(','))); m = picture(F, C[v], b, float(s)); p = Image.open(f'photos/{FILE[v]}.jpg').crop(b).resize(m.size, Image.LANCZOS); o = Image.new('RGB', (2*m.width+6, m.height+6), 'white'); o.paste(p, (0, 0)); o.paste(m, (m.width+6, 0)); cols[-1].append(o)
w = [max(r.width for r in c) for c in cols]; o = Image.new('RGB', (sum(w)+8*len(w), max(sum(r.height for r in c) for c in cols)), 'white'); x = 0
for c, d in zip(cols, w):
    y = 0
    for r in c: o.paste(r, (x, y)); y += r.height
    x += d+8
o.save(sys.argv[2], quality=90)
