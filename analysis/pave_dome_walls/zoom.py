"""A shaded close-up of a pavé dome side wall seen along the finger (#311).

usage: uv run python analysis/pave_dome_walls/zoom.py <mesh.stl> <axis x|y> <head +z|-z> x0 x1 z0 z1 <out.png> <side 1|-1>
"""
import sys

import numpy as np
import trimesh
sys.path.insert(0, __import__('os').path.dirname(__file__))
import census as C
from PIL import Image
m, r = C.canonical(trimesh.load(sys.argv[1]), sys.argv[2], sys.argv[3])
x0, x1, z0, z1 = map(float, sys.argv[4:8]); st = 0.015; side = float(sys.argv[9])
xs = np.arange(x0, x1, st); zs = np.arange(z0, z1, st)
X, Z = np.meshgrid(xs, zs, indexing='ij')
o = np.stack([X.ravel(), np.full(X.size, side*40.0), Z.ravel()], 1)
loc, ray, tri = m.ray.intersects_location(o, np.tile([0, -side, 0.0], (len(o), 1)), multiple_hits=False)
img = np.zeros((X.size, 3))
n = m.face_normals[tri]
L = np.array([0.4, side*0.8, 0.45]); L /= np.linalg.norm(L)
img[ray] = (np.clip(n @ L, 0, 1)[:, None] * [230, 200, 120]) + 20
img = img.reshape(X.shape + (3,)).astype(np.uint8)
Image.fromarray(np.flipud(img.transpose(1, 0, 2))).resize((len(xs)*2//2, len(zs)*2//2)).save(sys.argv[8])
