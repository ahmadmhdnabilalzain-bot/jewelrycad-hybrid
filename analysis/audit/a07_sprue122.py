"""122 casting/print supports. Claims: sprue button Ø3.0->2.2, 2.8 tall; >=2 feeders per shell;
pins Ø0.6-0.8, tips 0.32-0.5; raft 0.5; lift 3.1. Own method: split shells, classify by
volume/extent, horizontal sections for diameters."""
import numpy as np, shapely
from alib import EX, read_tris, tmesh
p = EX + "turkish-earring-exclusive-for-the-first-time20240408-147488-8gx3al/alareefi3d/turkish-earring-exclusive-for-the-first-time/122 with casting supports, printing supports.stl"
m = tmesh(read_tris(p))
sh = m.split(only_watertight=False)
zmin = m.bounds[0, 2]
print("shells", len(sh), "plate z", round(zmin, 3))
def dia(c, z):
    s = c.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: return np.nan
    P, _ = s.to_2D(); a = sum(q.area for q in P.polygons_full)
    return 2*np.sqrt(a/np.pi)
vols = sorted([(abs(c.volume), c) for c in sh], key=lambda x: -x[0])
model = [c for v, c in vols[:2]]
mz = min(c.bounds[0, 2] for c in model)
print("model shells vol", [round(v, 2) for v, _ in vols[:2]], " lift above plate", round(mz - zmin, 3))
rows = []
for v, c in vols[2:]:
    b = c.bounds; e = c.extents
    rows.append((v, e, b))
# raft = flat wide shell on the plate
for v, e, b in rows:
    if e[2] < 0.7 and max(e[:2]) > 1.2 and b[0, 2] - zmin < 0.01:
        print(f"  flat plate on bed: {e.round(2)}  thickness {e[2]:.3f} vol {v:.1f}")
# button: on the plate, ~3 wide, 2-3.5 tall
for v, c in vols[2:]:
    e, b = c.extents, c.bounds
    if b[0, 2] - zmin < 0.6 and 2.5 < e[0] < 3.6 and 2.5 < e[1] < 3.6 and e[2] < 4:
        print(f"  button? extents {e.round(2)}  Ø bottom {dia(c, b[0,2]+0.05):.2f} top {dia(c, b[1,2]-0.05):.2f} height {e[2]:.2f} vol {v:.1f}")
# feeders: thick shells reaching the model (top above model bottom) with min section >=1.2
feed, pins = [], []
for v, c in vols[2:]:
    e, b = c.extents, c.bounds
    if e[2] < 2: continue
    zs = np.linspace(b[0, 2] + 0.2, b[1, 2] - 0.2, 9)
    d = np.array([dia(c, z) for z in zs])
    tilt = np.degrees(np.arctan2(np.hypot(*e[:2]) - np.nanmin(d), e[2]))
    if np.nanmedian(d) > 1.15 and b[0, 2] > zmin + 0.5:
        feed.append((v, np.nanmedian(d), tilt))
    elif np.nanmedian(d) < 1.0:
        tip = dia(c, b[1, 2] - 0.03)
        pins.append((np.nanmedian(d), tip, e[2]))
print(f"  feeder-like shells (median Ø>1.15, not on bed): {len(feed)}; Ø median {[round(f[1],2) for f in feed]}; approx tilt {[round(f[2]) for f in feed]}")
P = np.array(pins)
if len(P):
    h = np.round(P[:, 0], 1)
    print(f"  pin-like shells: {len(P)}; body Ø classes {dict(zip(*np.unique(h, return_counts=True)))}; tip Ø p10/p50/p90 {np.nanpercentile(P[:,1],[10,50,90]).round(2)}")

print("--- largest shells by face count")
big = sorted(sh, key=lambda c: -len(c.faces))[:8]
for c in big:
    print(f"  faces {len(c.faces):6d} vol {abs(c.volume):7.2f} extents {c.extents.round(2)} z {c.bounds[:,2].round(2)}")
model = big[:2]
mz = min(c.bounds[0, 2] for c in model)
print("model volume", round(sum(abs(c.volume) for c in model), 2), " model lowest z above plate", round(mz - zmin, 3))
# the feeder tree: shell with Ø~2 median found above; count separate branches in z-sections
for v, c in vols[2:]:
    e, b = c.extents, c.bounds
    if c in model or e[2] < 5: continue
    zs = np.linspace(b[0, 2] + 0.3, b[1, 2] - 0.3, 12)
    counts = []
    for z in zs:
        s = c.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        counts.append(0 if s is None else len(s.to_2D()[0].polygons_full))
    if max(counts) >= 3:
        print(f"  tree shell vol {v:.1f} extents {e.round(2)} z {b[:,2].round(2)} branches per z-section {counts}")
print("--- shells with volume > 5 mm3 excluding model/raft")
for v, c in vols:
    if v < 5 or any(c is q for q in model) or c.extents[2] < 0.6: continue
    b = c.bounds; e = c.extents
    top = dia(c, b[1, 2] - 0.05); bot = dia(c, b[0, 2] + 0.05); midd = dia(c, (b[0,2]+b[1,2])/2)
    L = np.linalg.norm(e); tilt = np.degrees(np.arccos(min(1, e[2] / L)))
    print(f"  vol {v:6.2f} z {b[:,2].round(2)} extents {e.round(2)} Ø bot/mid/top {bot:.2f}/{midd:.2f}/{top:.2f} bbox-tilt {tilt:.0f}")
