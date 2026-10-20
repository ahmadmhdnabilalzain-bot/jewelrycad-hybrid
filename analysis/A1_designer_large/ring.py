"""Ring sizing + shank profile for rings the shared tool can't size (strut-filled holes, head cut by mid-plane).
usage: uv run python ring.py <file.stl> <axis x|y|z> <offsets comma> <cu,cv guess> [res=0.02]
Rays start 2.5 mm out from the centre so internal print struts (radial, hub at centre) only block a few angles;
inner radius = median over 360 rays of the first-hit radius, refined by re-centring 3 times.
Bottom (0 deg) = -v direction (6 o'clock when head is +v).
"""
import sys
import numpy as np
import trimesh
from sect import section_poly, thickness, AX


def rays(mask, x0, y0, res, c, angs, r0=2.5, rmax=25):
    rs = np.arange(r0, rmax, res / 2)
    out = []
    for a in angs:
        px = c[0] + rs * np.cos(a); py = c[1] + rs * np.sin(a)
        i = ((px - x0) / res).astype(int); j = ((py - y0) / res).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < mask.shape[1]) & (j < mask.shape[0])
        hit = np.zeros(len(rs), bool); hit[ok] = mask[j[ok], i[ok]]
        if not hit.any():
            out.append((np.nan, np.nan)); continue
        k = np.argmax(hit); e = k + np.argmax(~hit[k:]) if (~hit[k:]).any() else len(rs)
        out.append((rs[k], rs[e - 1] - rs[k] + res / 2))
    return np.array(out)


def main(stl, axis, offs, cguess, res=0.02):
    m = trimesh.load(stl, force='mesh')
    c = np.array([float(x) for x in cguess.split(',')])
    for off in (float(o) for o in offs.split(',')):
        P, _ = section_poly(m, AX[axis], off)
        if P is None:
            print(off, 'empty'); continue
        _, mask, _ = thickness(P, res)
        x0, y0 = P.bounds[0] - res, P.bounds[1] - res
        angs = np.radians(np.arange(0, 360, 1.0))
        cc = c.copy()
        for _ in range(4):  # recentre on inner-surface hit points
            r = rays(mask, x0, y0, res, cc, angs)[:, 0]
            ok = np.isfinite(r) & (r < np.nanmedian(r) * 1.15)
            pts = cc + np.c_[np.cos(angs[ok]), np.sin(angs[ok])] * r[ok, None]
            A = np.c_[2 * pts, np.ones(len(pts))]; sol = np.linalg.lstsq(A, (pts ** 2).sum(1), rcond=None)[0]
            cc = sol[:2]
        R = rays(mask, x0, y0, res, cc, angs)
        r = R[:, 0]
        print(f'{axis}={off:+.2f} centre {np.round(cc, 2)}  inner D median {2 * np.nanmedian(r):.2f}  p5 {2 * np.nanpercentile(r, 5):.2f}'
              f'  min {2 * np.nanmin(r):.2f} max {2 * np.nanmax(r):.2f}  blocked rays(<0.85 med) {(r < 0.85 * np.nanmedian(r)).sum()}')
        prof = {}
        for deg in range(0, 360, 15):
            k = (270 + deg) % 360  # 0 deg = -v (bottom)
            prof[deg] = (round(R[k, 0], 2), round(R[k, 1], 2))
        print('   deg:(inner_r, first-wall thickness)', prof)


if __name__ == '__main__':
    main(*sys.argv[1:5], *(float(x) for x in sys.argv[5:6]))
