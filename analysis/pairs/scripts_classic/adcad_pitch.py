"""ADCAD-323: angular pitch of the seat/prong shells about the TRUE finger centre (MIC from pair_measure json)."""
import json, math, sys
from pathlib import Path
import numpy as np, trimesh
J = json.loads((Path(__file__).parent / 'out' / 'adcad323_measure.json').read_text())
m = trimesh.load(sys.argv[1], force='mesh')
ax = 'xyz'.index(J['ring']['axis']); oth = [i for i in range(3) if i != ax]
c = np.array(J['ring']['hole_center'])
for p in sorted(m.split(only_watertight=False), key=lambda p: -abs(p.volume))[1:]:
    q = p.vertices[:, oth] - c
    r = np.hypot(*q.T); ang = np.degrees(np.arctan2(q[:, 1], q[:, 0]))
    print(f'vol {abs(p.volume):6.2f} ang {np.median(ang):7.2f} span {np.ptp(ang):5.2f} deg  r {r.min():5.2f}-{r.max():5.2f}  axial {np.ptp(p.vertices[:, ax]):.2f}')
