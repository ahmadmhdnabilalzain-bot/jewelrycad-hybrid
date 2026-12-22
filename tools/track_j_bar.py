"""Track J pass bar (relief, piercing, textures, the dome head): the engine's TAKIM 6 R against the designer's file,
the same tools on both (analysis/track_j/README.md).

    J1  same design:   the photo-vs-CAD judge (engine/cad/compare.py QUESTIONS) on a sheet of the designer render
                       and the engine render from the same cameras; recorded answers (analysis/compare/answers.json,
                       key TAKIM6R): no structural mismatch
    J2  relief:        motif pitch (the plate lattice's translation period, autocorrelation of its occupancy on
                       sections) and relief depth (the pierced sheet's thickness on sections; its engraved outlines'
                       depth; for a solid plate the relief's height on sections) within 10 % of the designer's
    J3  smoothness:    plain-metal wobble (finish_surface via quality.polish_check) <= the designer's; textures:
                       no sliver facets (aspect > SLIVER_ASPECT) and no crease pairs (turn > CREASE_DEG) in their
                       region beyond the designer's own share, and 100 % crops looked at
    J4  castable:      one watertight body; the quality gate (gauges, surface, detail, edges) pass; castability
                       pass or warn
    J5  weight:        18k weight within 15 % of the designer's
    J6  elsewhere:     the relief and the textures on a plain band and a pendant plate build as one watertight body
                       each (proof renders)

    uv run python tools/track_j_bar.py measure MESH [--json out.json]
    uv run python tools/track_j_bar.py bar DESIGNER.stl ENGINE.stl [--json out.json] [--md out.md] [--gate]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tools")]

import numpy as np  # noqa: E402

G18 = 15.5            # 18k yellow, g / cm3 (karat.py's 18k yellow)
PLATE_Z = 9.5         # sections: pieces above this are the plate (TAKIM 6 R's plate sits at z 10.9-11.3)
FLOWER_R = 9.0        # the rosette's reach from the centre: left out of the lattice measures
RES = 0.04            # occupancy raster (mm)
SLIVER_ASPECT = 12.0  # a facet longer than this x its height is a sliver
CREASE_DEG = 40.0     # detail_metrics.CREASE_DEG: adjacent facets turning more meet on a crease


def load(path):
    import trimesh
    return trimesh.load(path, force="mesh")


def plate_occupancy(m, res: float = RES, zlo: float = PLATE_Z):
    """Top-view occupancy of the plate from sections at constant x: (occ[y, x], xs, ys, top[y, x]) where top is the
    highest metal z over each cell (NaN where open)."""
    xs = np.arange(m.bounds[0][0] + res / 2, m.bounds[1][0], res)
    ys = np.arange(m.bounds[0][1], m.bounds[1][1], res)
    occ = np.zeros((len(ys), len(xs)), bool)
    top = np.full((len(ys), len(xs)), np.nan)
    for i, x in enumerate(xs):
        s = m.section(plane_origin=[x, 0, 0], plane_normal=[1, 0, 0])
        if s is None:
            continue
        for e in s.entities:
            P = s.vertices[e.points]
            if P[:, 2].mean() < zlo:
                continue
            a, b = np.searchsorted(ys, [P[:, 1].min(), P[:, 1].max()])
            occ[a:b, i] = True
            for p0, p1 in zip(P[:-1], P[1:]):
                lo, hi = sorted((p0[1], p1[1]))
                j0, j1 = np.searchsorted(ys, [lo, hi])
                if j1 <= j0 or p1[1] == p0[1]:
                    continue
                t = (ys[j0:j1] - p0[1]) / (p1[1] - p0[1])
                z = p0[2] + t * (p1[2] - p0[2])
                top[j0:j1, i] = np.fmax(top[j0:j1, i], z)
    return occ, xs, ys, top


def lattice_window(xs, ys, centre=(0.0, 0.0)):
    X, Y = np.meshgrid(xs, ys)
    a, b = 0.5 * (xs[-1] - xs[0]), 0.5 * (ys[-1] - ys[0])
    return ((X / a) ** 2 + (Y / b) ** 2 < 0.88 ** 2) & (np.hypot(X - centre[0], Y - centre[1]) > FLOWER_R + 0.5)


def period(field, win, res: float = RES, rmin: float = 1.0, rmax: float = 8.0) -> dict:
    """The translation period of a 2-D field inside a window: the shortest strong peak of its windowed
    autocorrelation (mm), with the peak's lattice vectors."""
    from scipy import ndimage as nd
    f = np.where(win, field - field[win].mean(), 0.0)
    H, W = f.shape
    F = np.fft.fft2(f, s=(2 * H, 2 * W))
    ac = np.fft.ifft2(np.abs(F) ** 2).real
    Fw = np.fft.fft2(win.astype(float), s=(2 * H, 2 * W))
    aw = np.fft.ifft2(np.abs(Fw) ** 2).real
    ac = np.fft.fftshift(ac / np.maximum(aw, aw.max() * 0.05))
    hc, wc = ac.shape[0] // 2, ac.shape[1] // 2
    ac /= ac[hc, wc]
    Yg, Xg = np.mgrid[-hc:hc, -wc:wc] * res
    R = np.hypot(Xg, Yg)
    pk = (ac == nd.maximum_filter(ac, 9)) & (R > rmin) & (R < rmax)
    vals = ac[pk]
    if not len(vals):
        return {"period_mm": None}
    strong = vals > 0.6 * vals.max()
    rr, xx, yy = R[pk][strong], Xg[pk][strong], Yg[pk][strong]
    i = np.argsort(rr)[:6]
    return {"period_mm": round(float(np.median(rr[i])), 3), "peak": round(float(vals.max()), 3),
            "vectors": [[round(float(a), 2), round(float(b), 2)] for a, b in zip(xx[i], yy[i])]}


def plate_pieces(m, zlo: float = PLATE_Z, step: float = 0.5):
    """The plate's section pieces (constant-x sections) outside the rosette: thickness (z extent) and width (y)."""
    th, wd = [], []
    for x in np.arange(-9, 9.01, step):
        s = m.section(plane_origin=[x, 0, 0], plane_normal=[1, 0, 0])
        if s is None:
            continue
        for e in s.entities:
            P = s.vertices[e.points]
            cy = P[:, 1].mean()
            if np.hypot(x, cy) < FLOWER_R or P[:, 2].mean() < zlo or abs(cy) > 14:
                continue
            th.append(np.ptp(P[:, 2]))
            wd.append(np.ptp(P[:, 1]))
    th, wd = np.array(th), np.array(wd)
    flat = th < 0.6
    return {"pieces": int(len(th)), "sheet_mm": round(float(np.median(th[flat])), 3) if flat.any() else None,
            "web_p10_mm": round(float(np.percentile(wd, 10)), 3) if len(wd) else None}


def grooves(m, zlo: float = PLATE_Z, step: float = 0.25, sample: float = 0.005):
    """Engraved / sunk lines on the plate's top: the prominence of each dip of the top profile on constant-x
    sections (pieces wider than 0.8 mm, outside the rosette)."""
    from scipy.signal import find_peaks
    deps = []
    for x in np.arange(-8.5, 8.51, step):
        s = m.section(plane_origin=[x, 0, 0], plane_normal=[1, 0, 0])
        if s is None:
            continue
        for e in s.entities:
            P = s.vertices[e.points]
            if P[:, 2].mean() < zlo or np.hypot(x, P[:, 1].mean()) < FLOWER_R:
                continue
            y0, y1 = P[:, 1].min(), P[:, 1].max()
            if y1 - y0 < 0.8:
                continue
            ys = np.arange(y0 + 0.08, y1 - 0.08, sample)
            top = np.full(len(ys), -np.inf)
            for a, b in zip(P[:-1], P[1:]):
                lo, hi = sorted((a[1], b[1]))
                i0, i1 = np.searchsorted(ys, [lo, hi])
                if i1 <= i0 or b[1] == a[1]:
                    continue
                t = (ys[i0:i1] - a[1]) / (b[1] - a[1])
                top[i0:i1] = np.maximum(top[i0:i1], a[2] + t * (b[2] - a[2]))
            ok = np.isfinite(top)
            if ok.sum() < 20:
                continue
            z, yy = top[ok], ys[ok]
            z = z - np.polyval(np.polyfit(yy, z, 1), yy)
            _, pr = find_peaks(-z, prominence=0.03, width=2)
            deps += list(pr["prominences"])
    d = np.array(deps)
    return {"grooves": int(len(d)), "depth_mm": round(float(np.median(d)), 3) if len(d) else 0.0,
            "depth_p90_mm": round(float(np.percentile(d, 90)), 3) if len(d) else 0.0}


def relief_height(top, win):
    """A solid plate's relief: the p95 - p5 of its top heights after a smooth base (a 1 mm closing) is removed."""
    from scipy import ndimage as nd
    ok = np.isfinite(top)
    idx = nd.distance_transform_edt(~ok, return_distances=False, return_indices=True)
    T = top[tuple(idx)]
    base = nd.gaussian_filter(nd.grey_closing(T, size=(25, 25)), 6)
    D = (T - base)[win & ok]
    return round(float(np.percentile(D, 95) - np.percentile(D, 5)), 3) if D.size else None


def plate_surface(top, xs, ys, win):
    """The plate's own surface under its relief: a quadric z(x, y) fitted to the top heights in the lattice window
    (TAKIM 6 R's plate is a saddle, z = z0 + k x y)."""
    X, Y = np.meshgrid(xs, ys)
    ok = win & np.isfinite(top)
    A = np.stack([np.ones(ok.sum()), X[ok], Y[ok], X[ok] * Y[ok], X[ok] ** 2, Y[ok] ** 2], 1)
    c, *_ = np.linalg.lstsq(A, top[ok], rcond=None)
    return c[0] + c[1] * X + c[2] * Y + c[3] * X * Y + c[4] * X ** 2 + c[5] * Y ** 2, c


def rosette(top, xs, ys, base, centre=(0.37, 0.68)):
    """The rosette's petal count (the dominant lobe count of its outline) and tip radius, from the top heights over
    the plate's own surface."""
    X, Y = np.meshgrid(xs, ys)
    hi = np.isfinite(top) & (top > base + 0.45) & (np.hypot(X - centre[0], Y - centre[1]) < FLOWER_R + 0.5)
    r = np.hypot(X - centre[0], Y - centre[1])
    a = np.degrees(np.arctan2(Y - centre[1], X - centre[0]))
    prof = []
    for ang in range(0, 360, 2):
        sel = hi & (np.abs(((a - ang + 180) % 360) - 180) < 1.0)
        prof.append(r[sel].max() if sel.any() else 0.0)
    prof = np.array(prof)
    spec = np.abs(np.fft.rfft(prof - prof.mean()))
    k = int(np.argmax(spec[3:40]) + 3)
    while k % 2 == 0 and k // 2 >= 3 and spec[k // 2] > 0.35 * spec[k]:   # a harmonic: each petal's tip is double
        k //= 2
    return {"petals": k, "tip_r_mm": round(float(np.percentile(prof, 90)), 2)}


def facet_health(m, mask=None) -> dict:
    """Sliver facets (longest edge over height > SLIVER_ASPECT) and crease pairs (adjacent facets turning more than
    CREASE_DEG) as shares, over the faces in `mask` (all when None)."""
    import trimesh
    F = np.asarray(m.faces)
    V = np.asarray(m.vertices)
    sel = np.ones(len(F), bool) if mask is None else np.asarray(mask, bool)
    tri = V[F[sel]]
    e = np.linalg.norm(tri[:, [1, 2, 0]] - tri, axis=2)
    area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    L = e.max(1)
    h = 2 * area / np.maximum(L, 1e-12)
    sliver = L / np.maximum(h, 1e-12) > SLIVER_ASPECT
    adj = m.face_adjacency
    ang = np.degrees(m.face_adjacency_angles)
    both = sel[adj[:, 0]] & sel[adj[:, 1]]
    crease = (ang > CREASE_DEG) & both
    del trimesh
    return {"faces": int(sel.sum()), "sliver_share": round(float(sliver.mean()), 5),
            "crease_share": round(float(crease.sum() / max(both.sum(), 1)), 5)}


def measure(path_or_mesh, gate: bool = False, designer=None) -> dict:
    m = load(path_or_mesh) if isinstance(path_or_mesh, (str, Path)) else path_or_mesh
    occ, xs, ys, top = plate_occupancy(m)
    win = lattice_window(xs, ys)
    hole_share = float(1 - occ[win].mean())
    if hole_share > 0.05:
        per = period(occ.astype(float), win)
    else:
        from scipy import ndimage as nd
        ok = np.isfinite(top)
        T = np.where(ok, top, np.nanmean(top))
        per = period(T - nd.gaussian_filter(T, 25), win & ok)
    out = {"faces": int(len(m.faces)), "watertight": bool(m.is_watertight),
           "bodies": int(len(m.split(only_watertight=False))),
           "extent_mm": [round(float(v), 2) for v in m.extents],
           "volume_mm3": round(float(m.volume), 2), "weight_18k_g": round(float(m.volume) * G18 / 1000, 3),
           "hole_share": round(hole_share, 3), "lattice": per, "plate": plate_pieces(m), "engraved": grooves(m),
           "relief_mm": relief_height(top, win)}
    base, c = plate_surface(top, xs, ys, win)
    out["plate"]["surface"] = {"z0": round(float(c[0]), 3), "k_xy": round(float(c[3]), 4)}
    out["rosette"] = rosette(top, xs, ys, base)
    out["facets"] = facet_health(m)
    from cad import quality as Q
    out["polish"] = Q.polish_check(m)
    if gate:
        rep = Q.gate(m, (), kind="ring", karat=18, designer=designer, checks=("gauges", "surface", "detail", "edges"))
        out["gate"] = {"verdict": rep["verdict"], "failing": rep["failing"],
                       "castability": rep["checks"]["gauges"].get("verdict"), "summary": Q.summary(rep)}
    return out


def within(a, b, tol=0.10):
    return a is not None and b is not None and b != 0 and abs(a - b) / abs(b) <= tol


def bar(des: dict, eng: dict) -> dict:
    J = {}
    J["J2"] = {"pitch": (eng["lattice"]["period_mm"], des["lattice"]["period_mm"]),
               "sheet": (eng["plate"]["sheet_mm"], des["plate"]["sheet_mm"]),
               "engraved": (eng["engraved"]["depth_mm"], des["engraved"]["depth_mm"])}
    J["J2"]["pass"] = all(within(*v) for v in J["J2"].values())
    pe, pd = eng["polish"].get("noise_um"), des["polish"].get("noise_um")
    J["J3"] = {"plain_noise_um": (pe, pd), "slivers": (eng["facets"]["sliver_share"], des["facets"]["sliver_share"]),
               "creases": (eng["facets"]["crease_share"], des["facets"]["crease_share"])}
    J["J3"]["pass"] = (pe is not None and pd is not None and pe <= pd) and \
        eng["facets"]["sliver_share"] <= des["facets"]["sliver_share"] and \
        eng["facets"]["crease_share"] <= des["facets"]["crease_share"]
    g = eng.get("gate") or {}
    J["J4"] = {"bodies": eng["bodies"], "watertight": eng["watertight"], "gate": g.get("verdict"),
               "castability": g.get("castability"), "failing": g.get("failing")}
    J["J4"]["pass"] = eng["bodies"] == 1 and eng["watertight"] and g.get("verdict") == "pass" and \
        g.get("castability") in ("pass", "warn")
    J["J5"] = {"weight_g": (eng["weight_18k_g"], des["weight_18k_g"]),
               "off": round(eng["weight_18k_g"] / des["weight_18k_g"] - 1, 3)}
    J["J5"]["pass"] = abs(J["J5"]["off"]) <= 0.15
    return J


JUDGE_KEY = "TAKIM6R"
VIEWS = ("hero", "top", "front", "side")


def judge_sheet(designer_dir, engine_dir, engine_mesh, out) -> dict:
    """J1's sheet (engine/cad/compare.sheet): the designer's hero render as the 'photo', the engine's renders from
    the same cameras beside it, and both heroes in quarters at their own pixels. The answers are recorded against
    the engine build's digest (compare.build_digest), so a new build is judged again."""
    from cad import compare as C
    path, sha = C.sheet(Path(designer_dir) / "hero.png", [Path(engine_dir) / f"{v}.png" for v in VIEWS], out)
    digest = C.build_digest(load(engine_mesh))
    return {"sheet": str(path), "sheet_sha": sha, "digest": digest}


def judge_verdict(digest: str) -> dict:
    """J1: the recorded answers for this build and their structural mismatches (compare.mismatches)."""
    from cad import compare as C
    data = json.loads(C.ANSWERS.read_text()) if C.ANSWERS.exists() else {}
    ans = (data.get(JUDGE_KEY) or {}).get(digest)
    if ans is None:
        return {"answered": False, "pass": False}
    mm = C.mismatches(ans)
    return {"answered": True, "mismatches": mm, "pass": not mm, "notes": ans.get("notes")}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a3 = sub.add_parser("sheet")
    a3.add_argument("designer_renders")
    a3.add_argument("engine_renders")
    a3.add_argument("engine_mesh")
    a3.add_argument("out")
    a4 = sub.add_parser("record")
    a4.add_argument("digest")
    a4.add_argument("answers")
    a1 = sub.add_parser("measure")
    a1.add_argument("mesh")
    a1.add_argument("--gate", action="store_true")
    a1.add_argument("--json")
    a2 = sub.add_parser("bar")
    a2.add_argument("designer")
    a2.add_argument("engine")
    a2.add_argument("--gate", action="store_true")
    a2.add_argument("--json")
    a = ap.parse_args()
    if a.cmd == "sheet":
        print(json.dumps(judge_sheet(a.designer_renders, a.engine_renders, a.engine_mesh, a.out)))
        return
    if a.cmd == "record":
        from cad import compare as C
        C.SessionProvider.record(JUDGE_KEY, a.digest, json.loads(Path(a.answers).read_text()))
        print(json.dumps(judge_verdict(a.digest)))
        return
    if a.cmd == "measure":
        out = measure(a.mesh, a.gate)
    else:
        des = measure(a.designer, a.gate)
        eng = measure(a.engine, a.gate, designer=load(a.designer) if a.gate else None)
        out = {"designer": des, "engine": eng, "bar": bar(des, eng)}
    txt = json.dumps(out, indent=1, default=str)
    if a.json:
        Path(a.json).write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
