"""Back-hollow (open-back scoop) census from <label>_samples.npz: along the arc, recess depth, roof thickness, rail widths.
usage: backscoop.py <label>"""
import sys, json
import numpy as np
from pathlib import Path
OUT = Path(__file__).parent / 'out'
label = sys.argv[1]
d = np.load(OUT / f'{label}_samples.npz'); u, v, w, ID = d['u'], d['v'], d['w'], float(d['ID'])
r = np.hypot(u, v); s = np.arctan2(v, u) * ID / 2; R = ID / 2
rows = []
for s0 in np.arange(np.floor(s.min()), s.max(), 2.0):
    k = (s >= s0) & (s < s0 + 2.0)
    if k.sum() < 100: continue
    kc = k & (np.abs(w) < 0.75)
    rin_c = float(r[kc].min()) if kc.any() else None
    # rails: w-bins (0.25) whose min r is within 0.15 of the finger surface
    wb = np.arange(w[k].min(), w[k].max(), 0.25)
    touch = [float(x) for x in wb if (k & (np.abs(w - x - 0.125) < 0.125)).any() and r[k & (np.abs(w - x - 0.125) < 0.125)].min() < R + 0.15]
    rows.append(dict(s=float(s0 + 1), deg=round(float(np.degrees((s0 + 1) / R)), 0), recess_depth_centre=round(rin_c - R, 2) if rin_c else None,
                     roof_t_centre=round(float(r[kc].max()) - rin_c, 2) if rin_c else None,
                     width=round(float(np.ptp(w[k])), 2), contact_width=round(len(touch) * 0.25, 2)))
rec = [x for x in rows if x['recess_depth_centre'] and x['recess_depth_centre'] > 0.5]
res = dict(ID=ID, rows=rows, scoop_arc_deg=round(len(rec) * 2.0 / R * 57.3, 0) if rec else 0,
           scoop_depth_max=max((x['recess_depth_centre'] for x in rec), default=0))
(OUT / f'{label}_backscoop.json').write_text(json.dumps(res, indent=0))
for x in rows: print(x)
print('scoop arc deg', res['scoop_arc_deg'], 'max depth', res['scoop_depth_max'])
