"""The tracing laid over the two photos. python tracing.py view1.jpg view2.jpg out.png"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import splev, splprep
import traces

COLOUR = {'G': (120, 160, 255), 'C': (255, 60, 220), 'V': (0, 210, 255), 'O': (60, 255, 60), 'M': (255, 170, 0)}
BOX = {'A': (440, 225, 1060, 705), 'B': (960, 1520, 1810, 2110)}


def smooth(points, n=200):
    p = np.asarray(points, float)
    if len(p) < 3:
        return np.linspace(p[0], p[-1], n)
    return np.stack(splev(np.linspace(0, 1, n), splprep(p.T, s=len(p) * .4, k=min(3, len(p) - 1))[0]), 1)


def panel(photo, view, wide, lines=True):
    b = BOX[view]
    k = wide / (b[2] - b[0])
    im = Image.open(photo).convert('RGB').crop(b).resize((wide, int((b[3] - b[1]) * k)), Image.LANCZOS)
    if not lines:
        return im
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default(20)
    at = lambda p: [tuple(q) for q in (np.asarray(p, float) - b[:2]) * k]
    outs = (traces.OUTLINE_A, traces.JAW_A) if view == 'A' else (traces.OUTLINE_B, traces.UNDER_B)
    for o in outs:
        d.line(at(o), fill=COLOUR['O'], width=3)
    for name, v, kind, p in traces.LINES:
        if v == view:
            d.line(at(smooth(p)), fill=COLOUR[kind], width=3)
            if kind == 'C':
                q = at([smooth(p)[90]])[0]
                d.text(q, name, fill='white', stroke_fill='black', stroke_width=3, font=font)
    for name, v, c, r in traces.BALLS:
        if v == view:
            q = at([c])[0]
            d.ellipse([q[0] - r * k, q[1] - r * k, q[0] + r * k, q[1] + r * k], outline=(255, 255, 0), width=3)
            d.text((q[0] - 20, q[1] - 10), name, fill='yellow', stroke_fill='black', stroke_width=3, font=font)
    if view == 'A':
        d.line(at(traces.MOUTH_A + traces.MOUTH_A[:1]), fill=(255, 140, 0), width=3)
    return im


if __name__ == '__main__':
    ps = [panel(sys.argv[1], 'A', 1700), panel(sys.argv[2], 'B', 1700)]
    out = Image.new('RGB', (1700, sum(p.height for p in ps) + 10), 'white')
    out.paste(ps[0], (0, 0)); out.paste(ps[1], (0, ps[0].height + 10))
    out.save(sys.argv[3], quality=90)
