"""Pin layout -> implied stone size via Delaunay circumcircles. usage: pave_layout.py <stl> <comp>"""
import sys, numpy as np, trimesh
from scipy.spatial import cKDTree, Delaunay
m = trimesh.load(sys.argv[1], force='mesh'); m.merge_vertices()
c = sorted(m.split(only_watertight=False), key=lambda c: -len(c.faces))[int(sys.argv[2])]
pts = []
for z in np.linspace(*c.bounds[:, 2], 60)[1:-1]:
    s = c.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: continue
    for p in s.to_2D(to_2D=np.eye(4))[0].polygons_full:
        d = 2*np.sqrt(p.area/np.pi)
        if 0.5 < d < 0.65 and len(p.interiors) == 0 and p.minimum_rotated_rectangle.length < 0.7*4: pts.append((*p.centroid.coords[0], z))
pts = np.array(pts)
# cluster in XY (pins are vertical); keep max z per cluster = tip height
t = cKDTree(pts[:, :2]); seen = np.zeros(len(pts), bool); pins = []
for i in np.argsort(-pts[:, 2]):
    if seen[i]: continue
    nb = t.query_ball_point(pts[i, :2], 0.2); seen[nb] = True
    pins.append([*pts[nb, :2].mean(0), pts[nb, 2].max(), pts[nb, 2].min()])
pins = np.array(pins); print("pins", len(pins), "pin visible height (max-min section z) p50", np.median(pins[:, 2]-pins[:, 3]).round(2))
nn = cKDTree(pins[:, :2]).query(pins[:, :2], k=2)[0][:, 1]
print("pin NN centre spacing p10/50/90", np.percentile(nn, [10, 50, 90]).round(3))
tri = Delaunay(pins[:, :2]); P = pins[:, :2][tri.simplices]
a = np.linalg.norm(P[:, 1]-P[:, 2], axis=1); b = np.linalg.norm(P[:, 0]-P[:, 2], axis=1); cc = np.linalg.norm(P[:, 0]-P[:, 1], axis=1)
s = (a+b+cc)/2; area = np.sqrt(np.clip(s*(s-a)*(s-b)*(s-cc), 1e-12, None)); R = a*b*cc/(4*area)
R = R[(R < 1.2) & (np.max(np.c_[a, b, cc], 1) < 2.2)]
print("circumradius among pins p25/50/75", np.percentile(R, [25, 50, 75]).round(3))
print("=> implied stone dia (2R - pin_d/2 overlap ~ 2R-0.3)~", np.round(2*np.percentile(R, 50) - 0.3, 2), "if 3-pin; 2R if pins touch girdle:", np.round(2*np.percentile(R, 50), 2))
hist = np.histogram(nn, bins=np.arange(0.4, 2.0, 0.1)); print("NN hist", list(zip(hist[1][:-1].round(1), hist[0])))
