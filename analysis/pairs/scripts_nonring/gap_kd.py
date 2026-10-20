"""Approx min surface gap between the first two shells via KD-tree on 200k surface samples. usage: gap_kd.py <stl>"""

import sys, numpy as np, trimesh
from scipy.spatial import cKDTree
m = trimesh.load(sys.argv[1], force="mesh"); sh = m.split(only_watertight=False)
a, b = sh[0].sample(200000), sh[1].sample(200000)
d, _ = cKDTree(b).query(a); print("approx min gap hoop0-hoop1 (200k samples each):", round(float(d.min()), 3))

