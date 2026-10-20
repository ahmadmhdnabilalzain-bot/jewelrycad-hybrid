"""Claim: line-bracelet link pitch 5.3-6.0 (GLBR-0031, 91). Own method: face-area density along
the long axis (excluding the Ø2 rails), autocorrelation peak = pitch. GLBR-0031 is an exploded
grid, so report the link length and the grid pitch only."""
import numpy as np
from alib import DS, OR, read_tris
t = read_tris(DS + "91.stl").astype(np.float64)
c = t.mean(1); a = 0.5*np.linalg.norm(np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0]), axis=1)
yc = np.median(c[:,1]); k = np.abs(c[:,1]-yc) < 6.0
x = c[k,0]; lo, hi = np.percentile(x, [5, 70])  # stay clear of the clasp end
h, e = np.histogram(x[(x>lo)&(x<hi)], bins=np.arange(lo, hi, 0.02), weights=a[k][(x>lo)&(x<hi)])
h = h - h.mean(); ac = np.correlate(h, h, "full")[len(h)-1:]
lag = np.arange(len(ac))*0.02; m = (lag > 3) & (lag < 10)
print(f"91: autocorr pitch = {lag[m][np.argmax(ac[m])]:.2f} mm (window {lo:.1f}..{hi:.1f})")
# rails: Ø from section area at mid
from alib import slice_segments
import trimesh
# GLBR-0031 link extents
from alib import tmesh
m = tmesh(read_tris(OR + "GLBR-0031.stl"))
ex = []
for s in m.split(only_watertight=False):
    if len(s.faces) > 50: ex.append(np.round(s.extents, 2))
ex = np.array(ex)
u, cnt = np.unique(ex, axis=0, return_counts=True)
for row, n in sorted(zip(u.tolist(), cnt), key=lambda r: -r[1])[:6]: print("  GLBR-0031 shell extents", row, "x", n)
