"""Side-wall pavé census on a pavé tile dome (#311): seats per wall area and the bare-metal share between them.

usage: uv run python analysis/pave_dome_walls/census.py <mesh.stl> <axis: x|y> <head: +z|-z> <stone_d> <out prefix>

The mesh is put in pave_dome's frame (finger axis Y, head at +Z, bore centre at the origin). From each side
(+Y, -Y) a ray grid (0.05 mm) along the finger axis gives a depth map of the side face. The wall surface is the
80th percentile of the outwardness within a 1.6 mm window; a seat is a blob of the depth residual (a local maximum at least 0.7 d from the next), an
elongated deep region is a slit and is not wall. The wall zone is the side face facing the axis within 45° (not the
crown seen edge-on), over the head (radius > bore + 1.0). bare share = 1 - seats · π d²/4 / wall area.
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage

STEP = 0.05


def canonical(m, axis, head):
    v = m.vertices.copy()
    if axis == "x":
        v = v[:, [1, 0, 2]] * [1, 1, -1]  # (y, x, -z): a proper rotation
        if head == "+z":
            v[:, 2] *= -1; v[:, 0] *= -1
    elif head == "-z":
        v[:, 2] *= -1; v[:, 0] *= -1
    m = trimesh.Trimesh(v, m.faces, process=False)
    # bore centre: the largest empty circle in the (x, z) plane near the middle of the band
    sl = v[np.abs(v[:, 1] - np.median(v[:, 1])) < 3.0][:, [0, 2]]
    from scipy.spatial import cKDTree
    t = cKDTree(sl)
    best = None
    for c in np.mgrid[-3:3.01:0.1, -3:3.01:0.1].reshape(2, -1).T:
        r = t.query(c)[0]
        if best is None or r > best[0]:
            best = (r, c)
    r, c = best
    for _ in range(3):  # refine
        g = np.mgrid[-0.1:0.101:0.005, -0.1:0.101:0.005].reshape(2, -1).T + c
        rr = t.query(g)[0]
        c, r = g[rr.argmax()], rr.max()
    m.vertices -= [c[0], 0.0, c[1]]
    return m, float(r)


def depth_map(m, side):
    lo, hi = m.bounds
    xs = np.arange(lo[0], hi[0], STEP)
    zs = np.arange(0.0, hi[2], STEP)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    o = np.stack([X.ravel(), np.full(X.size, side * (abs(lo[1]) + abs(hi[1]) + 5)), Z.ravel()], 1)
    d = np.tile([0.0, -side, 0.0], (len(o), 1))
    loc, ray, tri = m.ray.intersects_location(o, d, multiple_hits=False)
    D = np.full(X.size, np.nan)
    D[ray] = side * loc[:, 1]  # outwardness: larger = further out on this side
    N = np.full((X.size, 3), np.nan)
    N[ray] = m.face_normals[tri]
    return xs, zs, D.reshape(X.shape), N.reshape(X.shape + (3,))


def census(m, bore_r, d, side):
    xs, zs, D, _ = depth_map(m, side)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    hit = ~np.isnan(D)
    fill = np.where(hit, D, np.nanmin(D) if hit.any() else 0.0)
    w = round(1.6 / STEP) | 1
    # the wall between the seats: the 80th percentile of the outwardness in a 1.6 mm window (the walls sway and
    # lean, so a plane or a maximum would put the whole wall under the reference)
    ref = ndimage.percentile_filter(fill, 80, size=w)
    support = ndimage.uniform_filter(hit.astype(float), size=w) > 0.5
    gy, gx = np.gradient(ndimage.uniform_filter(ref, size=w), STEP)
    flat = (np.hypot(gx, gy) < 1.0) & support
    rad = np.hypot(X, Z)
    zone = flat & (rad > bore_r + 1.0)
    # a seat: a pit under the wall, found as a blob of the depth residual (clipped at 0.6, so a through-hole
    # into the cavity counts as one deep pit), its centre a local maximum at least 0.7 d from the next one.
    # Touching pits (pitch 0.85 on 0.8 stones) merge as regions, but not as maxima.
    resid = np.where(zone, np.clip(ref - fill, 0, 0.6), 0.0)
    resid[zone & ~hit] = 0.6
    sm = ndimage.gaussian_filter(resid, sigma=0.25 * d / STEP)
    peak = (sm == ndimage.maximum_filter(sm, size=round(0.7 * d / STEP) | 1)) & (sm > 0.08) & zone
    # slits and the tiles' ends: deep regions longer than a stone are not wall
    deep = zone & (~hit | (ref - fill > 0.6))
    lab, _ = ndimage.label(deep)
    slit = np.zeros_like(zone)
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        msk = lab[sl] == i
        if max(msk.shape) * STEP > 1.2 * d:
            slit[sl] |= msk
    slit = ndimage.binary_dilation(slit, iterations=round(0.15 / STEP))
    peak &= ~slit
    seats = [(float(X[i, j]), float(Z[i, j]), round(float(sm[i, j]), 3)) for i, j in zip(*np.nonzero(peak))]
    slit_px = (slit & zone).sum()
    pit = resid > 0.12
    wall = zone.sum() * STEP ** 2 - slit_px * STEP ** 2
    cover = len(seats) * np.pi * d * d / 4
    # nearest-neighbour pitch between seats on this side
    # continuity: how far any wall point lies from the nearest stone's girdle. Clustered pavé leaves bare strips
    # (a large p95); a field run edge to edge leaves only the beads' gaps
    gap = None
    wall_px = zone & ~slit
    if seats and wall_px.any():
        from scipy.spatial import cKDTree
        g = cKDTree(np.array([s_[:2] for s_ in seats])).query(np.stack([X[wall_px], Z[wall_px]], 1))[0] - d / 2
        gap = {"p50": round(float(np.percentile(g, 50)), 3), "p95": round(float(np.percentile(g, 95)), 3),
               "bare_over_0.5": round(float((g > 0.5).mean()), 3)}
    pitch = None
    if len(seats) > 3:
        from scipy.spatial import cKDTree
        P = np.array([s[:2] for s in seats])
        pitch = float(np.median(cKDTree(P).query(P, k=2)[0][:, 1]))
    return {"side": side, "seats": len(seats), "wall_mm2": round(float(wall), 1),
            "seats_per_mm2": round(len(seats) / wall, 3) if wall else None,
            "bare_share": round(1 - cover / wall, 3) if wall else None, "gap": gap, "pitch_p50": pitch,
            "pit_depth_p50": float(np.median([s[2] for s in seats])) if seats else None}, (xs, zs, D, zone, pit, seats)


def main():
    path, axis, head, d, out = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5]
    m, bore_r = canonical(trimesh.load(path), axis, head)
    res = {"mesh": Path(path).name, "stone_d": d, "bore_r": round(bore_r, 3), "sides": []}
    from PIL import Image
    for side in (1.0, -1.0):
        r, (xs, zs, D, zone, pit, seats) = census(m, bore_r, d, side)
        res["sides"].append(r)
        img = np.zeros(D.shape + (3,), np.uint8)
        ok = ~np.isnan(D)
        if ok.any():
            v = (D - np.nanmin(D)) / max(np.nanmax(D) - np.nanmin(D), 1e-9)
            img[ok] = (np.stack([v[ok]] * 3, 1) * 200 + 40).astype(np.uint8)
        img[zone & ~pit] = img[zone & ~pit] * [0.6, 0.8, 1.0]
        img[pit] = [220, 60, 60]
        for cx, cz, _ in seats:
            i, j = int((cx - xs[0]) / STEP), int((cz - zs[0]) / STEP)
            img[max(i - 2, 0):i + 3, max(j - 2, 0):j + 3] = [255, 255, 0]
        Image.fromarray(np.flipud(img.transpose(1, 0, 2))).save(f"{out}_side{'+' if side > 0 else '-'}.png")
    tot_s = sum(s["seats"] for s in res["sides"]); tot_a = sum(s["wall_mm2"] for s in res["sides"])
    res["total"] = {"seats": tot_s, "wall_mm2": round(tot_a, 1), "bare_share": round(1 - tot_s * np.pi * d * d / 4 / tot_a, 3)}
    Path(f"{out}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
