"""180: map the shoulder teardrop openings with radial rays (outside -> in) over a theta x y grid."""
import numpy as np, trimesh
m = trimesh.load("C:/Users/Opera/jewelrycad-training-data/originals/1 (180).stl")
th = np.radians(np.arange(120, 241, 0.5)); ys = np.arange(-1.6, 1.6, 0.05)
T, Y = np.meshgrid(th, ys, indexing="ij")
d = np.stack([np.sin(T).ravel()*-1, np.zeros(T.size), np.cos(T).ravel()], 1)  # inward dir; theta from bottom
o = -d * 12 + np.stack([np.zeros(T.size), Y.ravel(), np.zeros(T.size)], 1)
loc, idx, _ = m.ray.intersects_location(o, d, multiple_hits=True)
hits = {}
for p, i in zip(loc, idx):
    r = np.hypot(p[0], p[2]); hits.setdefault(i, []).append(r)
deg = np.degrees(T.ravel()); yv = Y.ravel()
outer = np.array([max(hits[i]) if i in hits else 0 for i in range(T.size)])
inner = np.array([min(hits[i]) if i in hits else 0 for i in range(T.size)])
band = np.abs(yv) < 0.55
for side in (1, -1):
    k = band & (np.sign(deg - 180) == side) & (outer < 9.3) & (outer > 0)
    if not k.any(): print("side", side, "no pocket"); continue
    print(f"side {side}: pocket angles {deg[k].min():.1f}-{deg[k].max():.1f} deg (arc len {np.radians(np.ptp(deg[k]))*9.9:.2f} mm), y {yv[k].min():.2f}..{yv[k].max():.2f}, outer-hit r min {outer[k].min():.3f}, inner r {np.median(inner[k]):.3f}, through={np.mean(outer[k]==0):.2f}")
miss = band & (outer == 0) & (np.abs(deg-180) > 8)
print("through holes (no hit) count:", int(miss.sum()), "angles", np.unique(np.round(deg[miss])).tolist()[:20])
# profile: outer-hit radius along the centre line vs the band edge
for a in range(130, 176, 3):
    row = [f"{outer[(np.abs(deg-a)<0.01)&(np.abs(yv-yy)<0.026)][0]:.2f}" for yy in (-1.0,-0.6,-0.3,0,0.3,0.6,1.0)]
    print(a, "outer r at y=-1,-.6,-.3,0,.3,.6,1:", row, " inner", f"{inner[(np.abs(deg-a)<0.01)&(np.abs(yv)<0.026)][0]:.2f}")
