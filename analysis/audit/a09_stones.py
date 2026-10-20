"""Claim: 'Stones are never modelled; 0 gem bodies in 44 files'. Own method: split every file
(<50 MB) into shells; a gem candidate is a closed, convex (vol/hull >= 0.93), faceted shell
(<= 200 distinct face-normal directions, >= 8) of min extent >= 0.8 mm. Also report
inverted (negative-volume) shells, which can be stone placeholders."""
import glob, os, numpy as np
from alib import DS, OR, EX, read_tris, tmesh
files = sorted(glob.glob(DS+"*.stl")+glob.glob(OR+"*.stl")+glob.glob(EX+"**/*.stl", recursive=True))
files = [f for f in files if "blind_holdout" not in f and os.path.getsize(f) < 50e6 and "(154) (1)" not in f]
for f in files:
    m = tmesh(read_tris(f))
    sc = 10.0 if m.extents.max() < 8 else 1.0
    gem, inv, n = [], [], 0
    for s in m.split(only_watertight=False):
        n += 1
        if len(s.faces) < 8: continue
        v = s.volume
        if s.is_watertight and v < -1e-3 * 1 / sc**3:
            inv.append((round(-v*sc**3, 3), np.round(s.extents*sc, 2).tolist()))
        if not s.is_watertight or v <= 0 or s.extents.min()*sc < 0.8 or len(s.faces) > 4000: continue
        hull = s.convex_hull.volume
        if v / hull < 0.93: continue
        nrm = np.unique(np.round(s.face_normals, 2), axis=0)
        if 8 <= len(nrm) <= 200:
            gem.append((len(nrm), np.round(s.extents*sc, 2).tolist(), len(s.faces)))
    print(f"{os.path.basename(f)[:45]:45s} shells {n:5d} gem-candidates {len(gem):3d} inverted {len(inv)}", flush=True)
    for g in gem[:4]: print("     cand normals/extents/faces", g)
    for g in inv[:3]: print("     inverted vol/extents", g)
