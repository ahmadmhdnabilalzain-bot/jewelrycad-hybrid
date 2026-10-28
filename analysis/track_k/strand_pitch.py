"""Track K, K2 strands: the braid's strand spacing read the same way on any mesh: the outer surface's height map over
a patch at the crown (rays straight down), the dominant ripple wavelength of its 2-D spectrum (strand centre to
strand centre, across the strands) and its direction.

    python analysis/track_k/strand_pitch.py MESH.stl [x0 y0 size]     (default: the bangle's top, x = y = 0)
"""
import json
import sys

import numpy as np
import trimesh


def strand_pitch(mesh, x0=0.0, y0=0.0, size=2.4, px=0.01, top_z=None):
    n = int(size / px)
    xs = x0 - size / 2 + px * np.arange(n)
    ys = y0 - size / 2 + px * np.arange(n)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    z0 = (top_z if top_z is not None else mesh.bounds[1, 2]) + 1.0
    O = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z0)]
    D = np.tile([0, 0, -1.0], (len(O), 1))
    loc, idx, _ = mesh.ray.intersects_location(O, D, multiple_hits=False)
    H = np.full(X.size, np.nan)
    H[idx] = loc[:, 2]
    H = H.reshape(X.shape)
    ok = np.isfinite(H)
    H[~ok] = np.nanmin(H)
    # a gap between two strands reads as a groove 0.15 deep, not the structure far below it
    from scipy.ndimage import maximum_filter
    top = maximum_filter(H, size=int(0.5 / px))
    H = np.maximum(H, top - 0.15)
    # remove the dome / lobes (a 2nd-order fit), keep the ripple
    A = np.c_[np.ones(X.size), X.ravel(), Y.ravel(), X.ravel() ** 2, X.ravel() * Y.ravel(), Y.ravel() ** 2]
    c = np.linalg.lstsq(A, H.ravel(), rcond=None)[0]
    R = H - (A @ c).reshape(H.shape)
    R *= np.hanning(n)[:, None] * np.hanning(n)[None, :]
    F = np.abs(np.fft.fftshift(np.fft.fft2(R))) ** 2
    f = np.fft.fftshift(np.fft.fftfreq(n, px))
    FX, FY = np.meshgrid(f, f, indexing="ij")
    rad = np.hypot(FX, FY)
    band = (rad > 1 / 0.8) & (rad < 1 / 0.12)           # wavelengths 0.12-0.8 mm: strands, not the lobes
    k = np.argmax(np.where(band, F, 0))
    return {"pitch_mm": round(float(1 / rad.flat[k]), 4),
            "angle_deg": round(float(np.degrees(np.arctan2(FY.flat[k], FX.flat[k]))) % 180, 1),
            "ripple_rms_um": round(float(np.nanstd(R[ok])) * 1000, 1), "hit_share": round(float(ok.mean()), 3)}


if __name__ == "__main__":
    m = trimesh.load(sys.argv[1], force="mesh")
    a = list(map(float, sys.argv[2:5])) if len(sys.argv) > 4 else [0.0, 0.0, 2.4]
    print(json.dumps(strand_pitch(m, a[0], a[1], a[2])))
