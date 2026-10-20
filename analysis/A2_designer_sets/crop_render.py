"""usage: crop_render.py <stl-glob> <out.png> xmin xmax ymin ymax zmin zmax   (faces fully inside box)"""
import sys, glob, numpy as np, trimesh
sys.path.insert(0, "tools"); from measure_stl import render
m = trimesh.load(glob.glob(sys.argv[1])[0], force='mesh')
b = np.array(list(map(float, sys.argv[3:9]))).reshape(3, 2)
c = m.triangles.reshape(-1, 3)
k = np.all((c >= b[:, 0]) & (c <= b[:, 1]), axis=1).reshape(-1, 3).all(1)
sub = m.submesh([np.where(k)[0]], append=True)
print("faces", k.sum(), "bounds", sub.bounds.round(2).tolist())
render(sub, sys.argv[2])
