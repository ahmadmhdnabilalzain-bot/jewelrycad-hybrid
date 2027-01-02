"""Photo beside the parts of wip/shape.py as drawn, slits not yet closed (2 to 4 minutes): look.py out.jpg view[,view]"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[os.pardir] * 4))
sys.path[:0] = [HERE, os.path.join(ROOT, 'engine'), os.path.dirname(HERE)]

import glob
import tempfile
from dataclasses import replace

import numpy as np
import trimesh
from PIL import Image

import seats
import shape                # before build.py, which puts its own folder, with the signed shape.py, in front
from bench import look

import build

VIEWS = dict(cup=((0, 29.5, 6), 8.6), high=((0, 38, 4), 5), low=((0, 20.5, 4), 5), beads=((0, 12.6, 4), 5.4), tail=((.3, 4, 1), 4), tip=((.3, 2.4, 1), 2.4),
             ball=((0, 46.3, 2), 3.1), sleeve=((0, 52.5, 0), 3.8), hook=((0, 61.5, 0), 8.6), rope=((0, 33.3, 5), 3.2), feet=((0, 17.6, 3), 3.2),
             flutes=((0, 29.5, 7), 3.4), whole=((0, 35, 0), 36.5))          # the middle of each view, mm with +Y up, and half its height
out, views, size, tmp = sys.argv[1], sys.argv[2].split(','), 800, tempfile.mkdtemp()
parts = [shape.hook(), shape.sleeve(), shape.top(), shape.upper_cage(), shape.cup(shape.WALL['standard'] / shape.SCALE), shape.lower_cage(), shape.drop()]
mesh = trimesh.util.concatenate([seats.manifold_to_trimesh(m.simplify(.0006).scale([shape.SCALE] * 3).transform(shape.TURN)) for m in parts])
cam = build.camera()
photo = Image.open(os.path.join(ROOT, 'data/proof/in/met451068/cut.png')).convert('RGB')
sheet = Image.new('RGB', (2 * size + 10, len(views) * (size + 10)), 'white')
for i, v in enumerate(views):
    at, half = VIEWS[v]
    c, b = np.ravel(cam.project(np.array([at], float))[0])[:2], half * 30.5
    k = size / (2 * b)
    sheet.paste(photo.crop(tuple(round(x) for x in (c[0] - b, c[1] - b, c[0] + b, c[1] + b))).resize((size, size), 3), (0, i * (size + 10)))
    near = replace(cam, focal=cam.focal * k, cx=(cam.cx - c[0] + b) * k, cy=(cam.cy - c[1] + b) * k, width=size, height=size)
    look.raking(mesh, near, os.path.join(tmp, v), clock=10, above_deg=40, views=('photo',), size=size)
    a = Image.open(glob.glob(os.path.join(tmp, v, '*photo*.png'))[0]).convert('RGBA')
    white = Image.new('RGBA', a.size, 'white')
    white.alpha_composite(a)
    sheet.paste(white.convert('RGB').resize((size, size)), (size + 10, i * (size + 10)))
sheet.save(out, quality=88)
