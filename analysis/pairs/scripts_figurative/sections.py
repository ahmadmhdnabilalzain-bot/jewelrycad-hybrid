"""Two sections per ring: (A) plane containing the finger axis and the head direction, (B) plane normal to the axis at mid width.
usage: sections.py <stl> <label> [max_faces]"""
import sys, json, math
import numpy as np, trimesh
from pathlib import Path
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT = Path(__file__).parent / 'out'
src, label = sys.argv[1], sys.argv[2]
P = json.loads((OUT / f'{label}_probe.json').read_text())
m = trimesh.load(src, force='mesh')
if len(sys.argv) > 3 and len(m.faces) > int(sys.argv[3]):
    import fast_simplification
    v_, f_ = fast_simplification.simplify(m.vertices.astype(np.float32), m.faces.astype(np.int32), 1 - int(sys.argv[3]) / len(m.faces))
    m = trimesh.Trimesh(v_, f_, process=False)
if m.extents.max() < 8: m.apply_scale(10)
ax = P['axis']; others = [i for i in range(3) if i != ax]; c = np.array(P['hole_centre']); ID = P['ID_inscribed']
ha = math.radians(P['head_angle_deg']); hd = np.array([math.cos(ha), math.sin(ha)]); pd = np.array([-hd[1], hd[0]])
wmid = (m.bounds[0, ax] + m.bounds[1, ax]) / 2
o = np.zeros(3); o[others] = c; o[ax] = wmid
nA = np.zeros(3); nA[others] = pd
nB = np.zeros(3); nB[ax] = 1
fig, axs = plt.subplots(1, 2, figsize=(16, 8))
for a_, n, name in ((axs[0], nA, 'A: axis+head plane (x = w along finger, y = u radial)'), (axs[1], nB, 'B: mid-width plane (x = v, y = u)')):
    sec = m.section(plane_origin=o, plane_normal=n)
    if sec is None: continue
    for e in sec.discrete:
        rel = e[:, others] - c
        uu, vv = rel @ hd, rel @ pd; ww = e[:, ax] - wmid
        if n is nA: a_.plot(ww, uu, 'k-', lw=0.6)
        else: a_.plot(vv, uu, 'k-', lw=0.6)
    t = np.linspace(0, 2 * np.pi, 200)
    if n is nB: a_.plot(ID / 2 * np.sin(t), ID / 2 * np.cos(t), 'r--', lw=0.5)
    else:
        for sg in (1, -1): a_.axhline(sg * ID / 2, color='r', ls='--', lw=0.5)
    a_.set_aspect('equal'); a_.grid(alpha=0.3); a_.set_title(name)
fig.suptitle(f'{label} sections (red = ID {ID:.2f})'); fig.tight_layout(); fig.savefig(OUT / f'{label}_sections.png', dpi=70)
print('ok')
