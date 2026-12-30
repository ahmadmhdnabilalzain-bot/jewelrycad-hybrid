"""A place of a photo enlarged with its pixel numbers, to trace on; with a work folder also the clay beside it.   grid.py out.jpg view:x0,y0,x1,y1:scale [clay.npz]"""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
from side import FILE
from places import C
def ticks(im, b, s, step):
    g = ImageDraw.Draw(im, 'RGBA'); font = ImageFont.load_default(15)
    for x in range(-(-b[0]//step)*step, b[2], step): g.line([((x-b[0])*s, 0), ((x-b[0])*s, im.height)], fill=(0, 90, 255, 110 if x % (2*step) else 170)); g.text(((x-b[0])*s+2, 1), str(x), fill=(255, 0, 0), font=font)
    for y in range(-(-b[1]//step)*step, b[3], step): g.line([(0, (y-b[1])*s), (im.width, (y-b[1])*s)], fill=(0, 90, 255, 110 if y % (2*step) else 170)); g.text((1, (y-b[1])*s+1), str(y), fill=(255, 0, 0), font=font)
    return im
if __name__ == '__main__':
    v, b, s = sys.argv[2].split(':'); b = tuple(map(int, b.split(','))); s = float(s); p = Image.open(f'photos/{FILE[v]}.jpg').crop(b); p = p.resize((int(p.width*s), int(p.height*s)), Image.LANCZOS)
    step = 50 if s >= 1 else 100; p = ticks(p, b, s, step)
    if len(sys.argv) > 3:
        from core import Field; from see import picture
        z = np.load(sys.argv[3]); m = ticks(picture(Field(z['f'], float(z['step']), z['lo']), C[v], b, s), b, s, step); o = Image.new('RGB', (p.width+m.width+6, p.height)); o.paste(p, (0, 0)); o.paste(m, (p.width+6, 0)); p = o
    p.save(sys.argv[1], quality=90)
