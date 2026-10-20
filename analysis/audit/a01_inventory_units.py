"""Claim: '44 training STLs'; 'cm files: Stark, 3alola, 2 of 44'; rule 'max extent < 8 -> x10'."""
import glob, hashlib, os, numpy as np
from alib import DS, OR, EX, read_tris

files = sorted(glob.glob(DS + "*.stl") + glob.glob(OR + "*.stl") + glob.glob(EX + "**/*.stl", recursive=True))
files = [f for f in files if "blind_holdout" not in f]
seen = {}
print(f"{'file':70s} {'tris':>9s} {'ext_x':>8s} {'ext_y':>8s} {'ext_z':>8s} max<8 dup")
for f in files:
    h = hashlib.md5(open(f, "rb").read()).hexdigest()
    t = read_tris(f)
    e = t.reshape(-1, 3).max(0) - t.reshape(-1, 3).min(0)
    dup = seen.get(h, "")
    seen.setdefault(h, os.path.basename(f))
    print(f"{f[-70:]:70s} {len(t):9d} {e[0]:8.3f} {e[1]:8.3f} {e[2]:8.3f} {'CM?' if e.max() < 8 else '':5s} {dup}")
    del t
print("total STL files:", len(files), " unique by md5:", len(seen))
