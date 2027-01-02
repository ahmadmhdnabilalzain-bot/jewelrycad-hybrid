"""A place enlarged: photo above, clay below, same camera.   side.py <work folder> <photos folder> <out.jpg> view:x0,y0,x1,y1:scale ..."""
import sys, numpy as np
from PIL import Image
from core import Field; from places import C, BOX; from see import picture
FILE = dict(F='front', R='right', L='left', B='back')
def clay(D, name='clay'): z = np.load(f'{D}/{name}.npz'); return Field(z['f'], float(z['step']), z['lo'])
if __name__ == '__main__':
    F = clay(sys.argv[1]); col = []
    for a in sys.argv[4:]:
        v, b, s = a.split(':'); b = tuple(map(int, b.split(','))) if b else BOX[v]; s = float(s); m = picture(F, C[v], b, s); p = Image.open(f'{sys.argv[2]}/{FILE[v]}.jpg').crop(b).resize(m.size, Image.LANCZOS)
        c = Image.new('RGB', (m.width, 2*m.height+6), 'white'); c.paste(p, (0, 0)); c.paste(m, (0, m.height+6)); col.append(c)
    o = Image.new('RGB', (sum(c.width for c in col)+6*len(col), max(c.height for c in col)), 'white'); x = 0
    for c in col: o.paste(c, (x, 0)); x += c.width+6
    o.save(sys.argv[3], quality=88)
