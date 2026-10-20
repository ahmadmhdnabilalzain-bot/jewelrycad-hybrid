"""File units of an external jewelry mesh: mm or cm (issue #89).

CONVENTIONS §1: designer STLs are in mm, but 7 of 50 are in cm (Stark ×5, 3alola ×2). The old rule read every file
whose largest extent is under 8 as cm. A genuine mm stud or charm under 8 mm (a 5-7 mm stud earring) was scaled ×10,
so it weighed 1000× too much and its thickness checks ran on a part ten times too big.

What tells the two apart is the metal itself, not the outline. Under 8 file units, the two readings are:
  - cm: a piece 8-80 mm across (ring, pendant, earring). Its mean wall 2·V/A is that of real jewelry: 0.18-1.39 mm
    over all 55 training meshes, so 0.018-0.14 file units (the cm files themselves read 0.09-0.14).
  - mm: a stud, charm or tiny earring under 8 mm. Its mean wall in file units is the wall in mm, ≥ 0.18 like every
    real piece (the lightest openwork, 011, reads 0.18; a bezel stud ≈ 0.4; a prong head ≈ 0.37).
The rule therefore reads cm only when the extent is under 8 AND the mean wall in file units is under WALL_CM_MAX
(0.16: a cm reading would mean walls < 1.6 mm, a mm reading walls ≥ 0.16 mm). Calibration: `tools/units_audit.py`,
analysis/UNITS.md.

Engine-built meshes (job, verify, synth) are always in mm: their callers pass scale=1 / units='mm' and never
reach this rule.

Run: uv run python engine/units.py <file.stl> [...]   (prints the features and the decision)
"""
import sys

import numpy as np

CM_MAX_EXTENT = 8.0   # CONVENTIONS §1: a file at least this large (file units) is in mm
WALL_CM_MAX = 0.16    # mean wall 2·V/A in file units: below this a sub-8 file is in cm (calibrated, UNITS.md)
TINY_EXTENT = 2.5     # under this, a mm reading would be a piece < 2.5 mm across: no jewel is that small → cm


def features(tris):
    """Unit-free shape numbers of (n,3,3) triangles, in file units: extent, area, |volume|, mean wall 2V/A."""
    t = np.asarray(tris, np.float64).reshape(-1, 3, 3)
    if not len(t):
        return {'extent': 0.0, 'area': 0.0, 'volume': 0.0, 'wall': 0.0}
    ext = float(np.ptp(t.reshape(-1, 3), axis=0).max())
    c = t - t.reshape(-1, 3).mean(0)     # centre first: signed volume is exact for closed shells, better for open
    cr = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
    area = float(0.5 * np.linalg.norm(cr, axis=1).sum())
    vol = float(abs(np.einsum('ij,ij->i', c[:, 0], np.cross(c[:, 1], c[:, 2])).sum()) / 6.0)
    wall = 2.0 * vol / area if area > 0 else 0.0
    return {'extent': ext, 'area': area, 'volume': vol, 'wall': wall}


def detect(tris):
    """(scale, reason): 10.0 when the file is in cm, 1.0 when it is in mm."""
    f = features(tris)
    if f['extent'] >= CM_MAX_EXTENT:
        return 1.0, f"mm (max extent {f['extent']:.3g} ≥ {CM_MAX_EXTENT:g})"
    if f['extent'] < TINY_EXTENT:
        return 10.0, f"cm→mm (max extent {f['extent']:.3g} < {TINY_EXTENT:g}: too small for mm)"
    if f['wall'] < WALL_CM_MAX:
        return 10.0, f"cm→mm (max extent {f['extent']:.3g} < {CM_MAX_EXTENT:g}, mean wall {f['wall']:.3g} < {WALL_CM_MAX:g})"
    return 1.0, f"mm (small piece: max extent {f['extent']:.3g}, mean wall {f['wall']:.3g} ≥ {WALL_CM_MAX:g})"


def main(argv):
    from castability import read_triangles
    for p in argv:
        t = read_triangles(p)
        f = features(t)
        s, why = detect(t)
        print(f"{p}: extent {f['extent']:.4g} wall {f['wall']:.4g} → ×{s:g}  {why}")


if __name__ == '__main__':
    main(sys.argv[1:])
