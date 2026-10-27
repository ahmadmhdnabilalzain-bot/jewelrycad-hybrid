"""Self-check for SurfaceRegion.project_many (#361): the batched projection that _shell_patch uses (the compiled
engine/surface_fit.py, and the numpy batch without numba) gives the same result as the per-vertex
SurfaceRegion.project loop it replaced (max deviation <= 1 um, same seat count).

1. The bumpy dome of test_surface_pave (melted stones), every patch vertex: feet within 1 um, normals within
   1e-6, the same vertices projected; with and without normal hints.
2. _shell_patch with the old loop and with the batch: the same faces, points within 1 um.
3. surface_pave on the dome with the old loop and with the batch: the same stone count and seat frames.
4. A CB04 crop (engine/testdata/cb04_pave_crop.npz: one detected pavé field of the 1.35 M-face gate mesh,
   cropped to keep this test fast; tools/launch_gate_local.py dry run): the same checks, and the speed-up.

Run: cd engine && uv run python test_surface_pave_batch.py
"""

import sys
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface_fit  # noqa: E402
import surface_pave as sp  # noqa: E402
import test_surface_pave as T  # noqa: E402

TOL_UM = 1.0
CROP = Path(__file__).resolve().parent / 'testdata' / 'cb04_pave_crop.npz'


def loop_project_many(region, Q, hints=None, **_):
    """The old per-vertex loop (the reference)."""
    P, N, ok = np.array(Q, float), np.zeros((len(Q), 3)), np.zeros(len(Q), bool)
    for i, q in enumerate(P.copy()):
        pr = region._project_py(q, None if hints is None else hints[i])
        if pr is not None:
            P[i], N[i], ok[i] = pr[0], pr[1], True
    return P, N, ok


def same_projection(region, Q, H, what):
    t = time.time()
    a = loop_project_many(region, Q, H)
    t_loop = time.time() - t
    dps = []
    for jit in ((True, False) if surface_fit.available() else (False,)):
        t = time.time()
        b = region.project_many(Q, H, jit=jit)
        if jit:
            t_batch = time.time() - t
        assert (a[2] == b[2]).all(), f'{what} (jit {jit}): {a[2].sum()} vs {b[2].sum()} projected'
        k = a[2]
        dp = 1000 * np.abs(a[0][k] - b[0][k]).max() if k.any() else 0.0
        dn = np.abs(a[1][k] - b[1][k]).max() if k.any() else 0.0
        assert dp <= TOL_UM and dn <= 1e-6, (what, jit, dp, dn)
        dps.append(dp)
    if not surface_fit.available():
        t_batch = time.time() - t
    for i in range(0, len(Q), max(1, len(Q) // 300)):  # single points: project (compiled) vs the reference
        h = None if H is None else H[i]
        r, ref = region.project(Q[i], h), region._project_py(Q[i], h)
        assert (r is None) == (ref is None), (what, i)
        if r is not None:
            dps.append(1000 * np.abs(r[0] - ref[0]).max())
            assert dps[-1] <= TOL_UM and np.abs(r[1] - ref[1]).max() <= 1e-6, (what, i, dps[-1])
    return max(dps), t_loop, t_batch


def patch_and_seats(host, mask, smooth, d, region_kw=None):
    """_shell_patch and surface_pave with the old loop, then with the batch."""
    out, region_kw = {}, region_kw or {}
    for name in ('loop', 'batch'):
        orig, orig1 = sp.SurfaceRegion.project_many, sp.SurfaceRegion.project
        if name == 'loop':  # everything on the numpy reference, as before #361
            sp.SurfaceRegion.project_many = loop_project_many
            sp.SurfaceRegion.project = sp.SurfaceRegion._project_py
        try:
            region = sp.SurfaceRegion(host, mask, smooth=smooth, **region_kw)
            t = time.time()
            patch = sp._shell_patch(region)
            tp = time.time() - t
            region._patch = None
            t = time.time()
            st = sp.surface_pave(sp.SurfaceRegion(host, mask, smooth=smooth, **region_kw), d, skin=0.8, seat_depth=0.0)
            ts = time.time() - t
        finally:
            sp.SurfaceRegion.project_many, sp.SurfaceRegion.project = orig, orig1
        out[name] = (patch, st, tp, ts)
    (pa, sa, ta, _), (pb, sb, tb, _) = out['loop'], out['batch']
    print(f"  surface_pave: {sa.meta['report']['stones']} stones in {out['loop'][3]:.1f} s (numpy) → "
          f"{out['batch'][3]:.1f} s (compiled)")
    assert (pa is None) == (pb is None)
    if pa is not None:
        assert pa[2].shape == pb[2].shape and (pa[2] == pb[2]).all(), 'patch faces differ'
        dp = 1000 * np.abs(pa[0] - pb[0]).max()
        assert dp <= TOL_UM, dp
    ra, rb = sa.meta['report']['stones'], sb.meta['report']['stones']
    assert ra == rb, (ra, rb)
    fa, fb = np.array(sa.meta['seat_frames']), np.array(sb.meta['seat_frames'])
    if len(fa):
        assert 1000 * np.abs(fa[:, :3, 3] - fb[:, :3, 3]).max() <= TOL_UM
    return ra, ta, tb


def main():
    rng = np.random.default_rng(3)
    dirs = rng.normal(size=(60, 3))
    dirs[:, 2] = np.abs(dirs[:, 2]) + 1.2
    host = T.dome(bumps=dirs / np.linalg.norm(dirs, axis=1, keepdims=True))
    mask = T.cap_mask(host)
    region = sp.SurfaceRegion(host, mask, smooth=0.8)
    region.project_many(host.vertices[:4], None)  # compile once, outside the timing
    vid = np.unique(host.faces[mask])
    Q, H = host.vertices[vid], host.vertex_normals[vid]
    dp1, tl, tb = same_projection(region, Q, H, 'dome, hinted')
    dp2, *_ = same_projection(region, Q[::3], None, 'dome, no hint')
    stones, tpl, tpb = patch_and_seats(host, mask, 0.8, T.D)
    print(f'dome: {len(Q)} vertices, max dev {max(dp1, dp2):.2e} um, {stones} stones both ways; '
          f'projection {tl:.1f} s → {tb:.1f} s, patch {tpl:.1f} s → {tpb:.1f} s')
    if CROP.exists():
        z = np.load(CROP)
        crop = trimesh.Trimesh(z['vertices'], z['faces'], process=False)
        region = sp.SurfaceRegion(crop, z['mask'], spacing=float(z['spacing']), smooth=float(z['smooth']))
        vid = np.unique(crop.faces[z['mask']])
        sub = vid[:: max(1, len(vid) // 3000)]
        dp, tl, tb = same_projection(region, crop.vertices[sub], crop.vertex_normals[sub], 'CB04 crop')
        stones, tpl, tpb = patch_and_seats(crop, z['mask'], float(z['smooth']), float(z['d']),
                                           region_kw={'spacing': float(z['spacing'])})
        print(f'CB04 crop: {len(sub)} vertices, max dev {dp:.2e} um, {stones} stones both ways; projection '
              f'{tl:.1f} s → {tb:.1f} s ({tl / max(tb, 1e-9):.1f}x), patch {tpl:.1f} s → {tpb:.1f} s')
    else:
        print(f'(no {CROP.name}: CB04 crop skipped)')
    print('project_many OK')


if __name__ == '__main__':
    main()
