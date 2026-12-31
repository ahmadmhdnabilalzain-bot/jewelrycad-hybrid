"""Real-data check of engine/seats.py: measure the settings in designer STLs, regenerate them from the
rules at the designer's stone positions, and measure ours with the same code.

Run in the cloud session or on GitHub Actions, never on the laptop (embree makes the ray maps fast):
    uv run --with embreex python analysis/seats/compare_seats.py <dir> <out.json>
<dir> holds '1 (180).stl', '1 (154).stl' and 'five.stl' (Five-Stone Bar Ring) from release
training-data-v1 (training_originals.zip; the five-stone STL is inside its nested zip).

Ring axis is world Y and the head is at +Z in all three files.
"""

import json
import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.ndimage import maximum_filter, minimum_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))
import seats as S

# --- generic measuring (identical for designer and ours) ----------------------------------------

def first_hits(mesh, o, d, chunk=1000):
    """First ray hits in chunks (trimesh's rtree ray path is memory-hungry on big batches)."""
    locs, idxs = [], []
    for i in range(0, len(o), chunk):
        loc, idx, _ = mesh.ray.intersects_location(o[i:i + chunk], d[i:i + chunk], multiple_hits=False)
        locs.append(loc)
        idxs.append(idx + i)
    return np.concatenate(locs), np.concatenate(idxs)


def ring_frame(theta, y, r):
    n = [math.sin(theta), 0.0, math.cos(theta)]
    return S.frame_at(np.multiply(n, r) + [0, y, 0], n, [math.cos(theta), 0, -math.sin(theta)])


def to_local(mesh, frame, reach=4.0):
    """Mesh cropped to `reach` around the frame origin, in frame coordinates."""
    keep = np.linalg.norm(mesh.triangles_center - frame[:3, 3], axis=1) < reach
    sub = mesh.submesh([np.flatnonzero(keep)], append=True)
    return sub.apply_transform(np.linalg.inv(frame))


def loops(local, z, xy=(0.0, 0.0), max_off=0.08):
    """Area-equivalent Ø of every closed section loop at height z centred within max_off of xy."""
    sec = local.section([0, 0, 1], [0, 0, z])
    out = []
    if sec is None:
        return out
    for p in sec.discrete:
        p = p[:, :2]
        if len(p) < 6 or np.linalg.norm(p[0] - p[-1]) > 1e-4:
            continue
        a = 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))
        if np.linalg.norm(p.mean(0) - xy) < max_off:
            out.append(2 * math.sqrt(a / math.pi))
    return sorted(out)


def top_hit(local, xy=(0.0, 0.0), start=4.0):
    loc, _, _ = local.ray.intersects_location([[xy[0], xy[1], start]], [[0, 0, -1]])
    return float(loc[:, 2].max()) if len(loc) else float("nan")


def seat_profile(local, bore_z, rim_z=-0.004):
    """Cup/seat measured in its seat frame: cone Ø at rim_z (the seat plane on a flat cup; 0.05
    below a curved band, where a plane just under the surface would not close the loop), bore Ø,
    cone depth (from the seat plane to where the cone meets the bore), OD."""
    rim = loops(local, rim_z)
    bore = loops(local, bore_z)
    res = {"rim": rim[0] if rim else None, "rim_z": rim_z, "bore": bore[0] if bore else None,
           "od": bore[-1] if len(bore) > 1 else None}
    if res["bore"]:
        for z in np.arange(rim_z, bore_z, -0.0025):
            lz = loops(local, z)
            if lz and lz[0] <= res["bore"] + 0.01:
                res["cone_depth"] = float(-z)
                break
    return res


def prong_profile(local, xy, z0, z1):
    ds = [loops(local, z, xy) for z in np.arange(z0, z1, 0.05)]
    ds = [d[0] for d in ds if d]
    return {"d_max": max(ds), "d_min": min(ds), "tip": top_hit(local, xy)}


def med(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return round(float(np.median(xs)), 3) if xs else None


def rng(xs):
    xs = [x for x in xs if x is not None]
    return [round(float(min(xs)), 3), round(float(max(xs)), 3)] if xs else None


def watertight_report(man):
    tm = S.manifold_to_trimesh(man)
    return {"watertight": bool(tm.is_watertight), "bodies": len(man.decompose()),
            "volume_mm3": round(man.volume(), 2)}


# --- rg180: 7-stone flower, cups + 12 shared prongs ---------------------------------------------

def cluster_measure(mesh, seat_frames, ds, prong_xy):
    stones = []
    for f in seat_frames:
        stones.append(seat_profile(to_local(mesh, f), -0.6))
    prongs = []
    for xy in prong_xy:
        w = np.asarray(xy, float)
        dist = [np.linalg.norm(f[:2, 3] - w) for f in seat_frames]
        holders = [i for i, dd in enumerate(dist) if dd < ds[i] / 2 + 0.45]
        rim = max(seat_frames[i][2, 3] for i in holders)
        f = S.frame_at([w[0], w[1], rim], [0, 0, 1], [1, 0, 0])
        loc = to_local(mesh, f)
        p = prong_profile(loc, (0, 0), 0.05, 0.4)
        p["rise_above_rim"] = p.pop("tip")
        p["dist_to_stone"] = float(min(dist))
        p["n_holders"] = len(holders)
        prongs.append(p)
    return {
        "n_stones": len(seat_frames), "n_prongs": len(prongs),
        "cup_od_over_D": med([s["od"] / d for s, d in zip(stones, ds) if s["od"]]),
        "bore_over_D": med([s["bore"] / d for s, d in zip(stones, ds) if s["bore"]]),
        "rim_over_D": med([s["rim"] / d for s, d in zip(stones, ds) if s["rim"]]),
        "cone_depth": med([s.get("cone_depth") for s in stones]),
        "prong_d": med([p["d_max"] for p in prongs]), "prong_d_range": rng([p["d_max"] for p in prongs]),
        "prong_rise": med([p["rise_above_rim"] for p in prongs]),
        "prong_dist_over_D": med([p["dist_to_stone"] / max(ds) if p["n_holders"] > 1 else
                                  p["dist_to_stone"] / ds[0] for p in prongs]),
        "prong_dist": rng([p["dist_to_stone"] for p in prongs]),
        "prongs_per_stone": rng([sum(1 for p, xy in zip(prongs, prong_xy)
                                     if np.linalg.norm(np.asarray(xy) - f[:2, 3]) - p["d_max"] / 2 < d / 2)
                                 for f, d in zip(seat_frames, ds)]),
    }


def do_rg180(path):
    print("rg180", file=sys.stderr)
    m = trimesh.load(path)
    comps = [c for c in m.split(only_watertight=False) if c.is_watertight]
    cups = [c for c in comps if 1.4 < c.extents[0] < 1.7 and abs(c.extents[2] - 1.22) < 0.02]
    prongs = [c for c in comps if c.extents[0] < 0.7 and c.extents[2] > 2.0]
    head = trimesh.util.concatenate(cups + prongs)
    frames = [S.frame_at([*c.bounds.mean(0)[:2], c.bounds[1, 2]], [0, 0, 1], [1, 0, 0]) for c in cups]
    ds = [S.snap_stone(c.extents[0]) for c in cups]
    designer = cluster_measure(head, frames, ds, [c.bounds.mean(0)[:2] for c in prongs])
    designer["cup_height"] = med([c.extents[2] for c in cups])
    designer["prong_base_d"] = med([c.extents[0] for c in prongs])  # bbox = the base Ø
    designer["prong_length"] = med([c.extents[2] for c in prongs])

    res = {"file": "1 (180).stl", "stones": ds, "designer": designer}
    for style in ("waisted", "tapered"):
        st = S.cluster_head(list(zip(ds, frames)), style=style)
        man = S.apply_settings(m3d.Manifold(), [st])
        ours = cluster_measure(S.manifold_to_trimesh(man), frames, ds,
                               [p["world"][:2] for p in st.meta["prongs"]])
        ours["cup_od_over_D"] = None  # our cups fuse into one plate at this pitch; OD = D by construction
        ours["cup_height"] = S.RULES["cup_height"]
        ours["prong_base_d"] = med([p["d"] for p in st.meta["prongs"]])
        ours.update(watertight_report(man))
        res["ours" if style == "waisted" else "ours_tapered"] = ours
    return res


# --- rg154: pavé row on band A + 3-prong centre ---------------------------------------------------

def row_measure(mesh, yc, r_surf, thetas, d, beads):
    """Seats along a ring row at radius r_surf and beads given as (theta, y)."""
    seats = [seat_profile(to_local(mesh, ring_frame(t, yc, r_surf)), -0.5, -0.05) for t in thetas]
    bead_m = []
    for t, y in beads:
        loc = to_local(mesh, ring_frame(t, y, r_surf))
        dd = loops(loc, 0.2, max_off=0.06)
        bead_m.append({"d": dd[0] if dd else None, "top": top_hit(loc)})
    arc = [(t * r_surf, y) for t, y in beads]
    per = [sum(1 for (a, y), b in zip(arc, bead_m)
               if b["d"] and math.hypot(a - t * r_surf, y - yc) - b["d"] / 2 < d / 2) for t in thetas]
    return {
        "n_stones": len(thetas), "pitch": med(np.diff(sorted(thetas)) * r_surf),
        "hole_over_D": med([s["bore"] / d for s in seats if s["bore"]]),
        "hole": med([s["bore"] for s in seats]),
        "cone_d_0.05_below_surface": med([s["rim"] for s in seats]),
        "cone_depth": med([s.get("cone_depth") for s in seats]),
        "n_beads": len(beads), "bead_d": med([b["d"] for b in bead_m]),
        "bead_top_above_surface": med([b["top"] for b in bead_m]),
        "bead_top_range": rng([b["top"] for b in bead_m]),
        "bead_offset_from_line": med([abs(y - yc) for _, y in beads]),
        "beads_per_stone": rng(per),
    }


def find_holes(band, yc, r_out):
    """Radial holes on the band's centre line: gaps in the outer arc of the section at y = yc."""
    sec = band.section([0, 1, 0], [0, yc, 0])
    pts = np.vstack(sec.discrete)
    r = np.hypot(pts[:, 0], pts[:, 2])
    ang = np.sort(np.arctan2(pts[r > r_out - 0.02, 0], pts[r > r_out - 0.02, 2]))
    gaps = np.flatnonzero(np.diff(ang) > np.radians(3.0))  # countersinks span ~4°, facets ≤ 1.9°
    return sorted(float((ang[i] + ang[i + 1]) / 2) for i in gaps)


def do_rg154(path):
    print("rg154", file=sys.stderr)
    m = trimesh.load(path)
    comps = m.split(only_watertight=False)
    band = max(comps, key=lambda c: len(c.faces))
    yc = float(band.bounds.mean(0)[1])
    r_out = float(band.bounds[1, 0])
    thetas = find_holes(band, yc, r_out)
    bead_c = [c for c in comps if c.is_watertight and len(c.faces) == 704]
    beads = []
    for c in bead_c:
        x, y, z = c.bounds.mean(0)
        beads.append((math.atan2(x, z), y))
    pitch_d = float(np.median(np.diff(thetas)) * r_out)
    d = S.snap_stone(pitch_d - S.RULES["pave_gap"])
    designer = row_measure(trimesh.util.concatenate([band, *bead_c]), yc, r_out, thetas, d, beads)

    # Ours, on the designer's own band A: rail pavé (no plate: the band is the seat metal), same
    # stone count, centred on the designer's row.
    tc = float(np.mean(thetas))
    pf = np.eye(4)
    pf[:3, 0], pf[:3, 1], pf[:3, 2], pf[:3, 3] = [0, 0, 1], [1, 0, 0], [0, 1, 0], [0, yc, 0]
    rot = np.eye(4)
    rot[:2, :2] = [[math.cos(tc), -math.sin(tc)], [math.sin(tc), math.cos(tc)]]
    patch = S.SurfacePatch("cylinder", pf @ rot, size_u=len(thetas) * S.pave_pitch(d), size_v=1.2,
                           radius=r_out)
    st = S.pave_field(patch, d, layout="rail", plate=None, karat=18)
    # Measure ours on a clean replica of band A (the designer band already has its own holes).
    ring = m3d.Manifold.cylinder(1.2, r_out, r_out, 2048) - m3d.Manifold.cylinder(
        1.4, r_out - 1.0, r_out - 1.0, 2048).translate([0, 0, -0.1])
    rot_y = np.array([[1, 0, 0, 0], [0, 0, 1, yc - 0.6], [0, -1, 0, 0], [0, 0, 0, 1.0]])
    replica = S.place(ring, rot_y)
    on_designer = watertight_report(S.apply_settings(S.trimesh_to_manifold(band), [st]))
    ours_man = S.apply_settings(replica, [st])
    ours_tm = S.manifold_to_trimesh(ours_man)
    o_thetas = sorted(math.atan2(f[0, 3], f[2, 3]) for f in st.meta["seat_frames"])
    o_beads = [(math.atan2(f[0, 3], f[2, 3]), f[1, 3]) for f in st.meta["bead_frames"]]
    ours = row_measure(ours_tm, yc, r_out, o_thetas, d, o_beads)
    ours.update(watertight_report(ours_man))

    # Centre stone: designer cup rim at the top of the open cup shell; 3 prongs.
    cup = next(c for c in comps if 1.8 < c.extents[0] < 1.9 and c.extents[2] > 1.5)
    pr = [c for c in comps if c.extents[0] < 0.7 and c.extents[2] > 2.5]
    rim = cup.bounds[1, 2]
    cx, cy = cup.bounds.mean(0)[:2]
    centre_d = 1.75  # rg154 decode: ~1.75 (cup OD 1.86, prongs at r 1.08)

    def centre_measure(mesh, prong_xy):
        out = []
        for xy in prong_xy:
            loc = to_local(mesh, S.frame_at([xy[0], xy[1], rim], [0, 0, 1], [1, 0, 0]))
            p = prong_profile(loc, (0, 0), 0.05, 0.6)
            p["r_from_centre"] = float(np.hypot(xy[0] - cx, xy[1] - cy))
            out.append(p)
        return {"n_prongs": len(out), "prong_d": med([p["d_max"] for p in out]),
                "prong_rise": med([p["tip"] for p in out]),
                "prong_r_over_D": med([p["r_from_centre"] / centre_d for p in out])}

    centre_designer = centre_measure(trimesh.util.concatenate(pr), [c.bounds.mean(0)[:2] for c in pr])
    seat = S.frame_at([cx, cy, rim], [0, 0, 1], [1, 0, 0])
    head = S.prong_head(centre_d, S.offset_frame(seat, dz=-(S.RULES["cup_height"] - S.RULES["sink"])),
                        n_prongs=3, start_deg=0.0)
    head_tm = S.manifold_to_trimesh(S.apply_settings(m3d.Manifold(), [head]))
    centre_ours = centre_measure(head_tm, [np.add(xy, [cx, cy]) for xy in head.meta["prong_xy"]])
    return {"file": "1 (154).stl", "stone": d, "designer": designer, "ours": ours,
            "ours_on_designer_band": on_designer,
            "centre_stone": centre_d, "centre_designer": centre_designer, "centre_ours": centre_ours}


# --- Five-Stone bar: blind bead-set seats ---------------------------------------------------------

def z_map(mesh, xs, ys, start=14.0):
    X, Y = np.meshgrid(xs, ys)
    o = np.c_[X.ravel(), Y.ravel(), np.full(X.size, start)]
    loc, idx = first_hits(mesh, o, np.tile([0.0, 0, -1], (len(o), 1)))
    H = np.full(X.size, np.nan)
    H[idx] = loc[:, 2]
    return X, Y, H.reshape(X.shape)


def bar_measure(mesh, n_stones):
    """Bead-set bar seen from above (+Z): seats = the n pits on the centre line, beads = peaks in
    the channel. Heights are along Z (the bar is a near-flat chord across the ring top)."""
    xs, ys = np.arange(-5.2, 5.2, 0.02), np.arange(-1.3, 1.3001, 0.02)
    X, Y, H = z_map(mesh, xs, ys)
    line = H[np.argmin(abs(ys))]
    cand = np.flatnonzero((line == minimum_filter(line, 51)) & np.isfinite(line) & (abs(xs) < 4.6))
    pits = sorted(sorted(cand, key=lambda i: line[i])[:n_stones])
    px, pz = xs[pits], line[pits]
    rail = [float(np.nanmax(H[abs(ys) > 0.85][:, i])) for i in pits]  # rails (designer) / bar top
    Hm = np.nan_to_num(H, nan=-1)
    pk = (Hm == maximum_filter(Hm, size=11)) & (abs(Y) < 0.8) & (X > px[0] - 1.3) & (X < px[-1] + 1.3)
    pit_line = np.interp(X, px, pz)
    pk &= Hm > pit_line + 0.5
    beads = sorted(zip(X[pk], Y[pk], H[pk]))
    bead_d = []
    for x, y, z in beads:
        loc = to_local(mesh, S.frame_at([x, y, z], [0, 0, 1], [1, 0, 0]))
        dd = loops(loc, -0.3, max_off=0.06)
        bead_d.append(dd[0] if dd else None)
    return {
        "n_stones": len(pits), "pitch": med(np.hypot(np.diff(px), np.diff(pz))),
        "seat_bottom_below_bar_top": med(np.subtract(rail, pz)),
        "n_beads": len(beads), "bead_d_0.3_below_top": med(bead_d),
        "bead_top_above_seat_bottom": med([z - np.interp(x, px, pz) for x, _, z in beads]),
        "bead_top_above_bar_top": med([z - np.interp(x, px, rail) for x, _, z in beads]),
        "bead_offset_from_line": med([abs(y) for _, y, _ in beads]),
        "_pits": np.c_[px, pz].tolist(),
    }


def do_five(path):
    print("five", file=sys.stderr)
    m = trimesh.load(path)
    d, n = 1.5, 5  # Rhino tech report: 5 × round 1.5 mm
    designer = bar_measure(m, n)
    # Our blind seats are aligned so their cone apex sits on the designer's pit bottom (same metal
    # floor under the stones); the seat line is the circle through the designer's pits (XZ plane).
    px, pz = np.array(designer["_pits"]).T
    A = np.c_[2 * px, 2 * pz, np.ones(n)]
    cx, cz, c0 = np.linalg.lstsq(A, px ** 2 + pz ** 2, rcond=None)[0]
    rad = math.sqrt(c0 + cx ** 2 + cz ** 2) + S.cone_depth(d, None)
    ang = np.arctan2(px - cx, pz - cz)
    pf = np.eye(4)
    pf[:3, 0], pf[:3, 1], pf[:3, 2], pf[:3, 3] = [0, 0, 1], [1, 0, 0], [0, 1, 0], [cx, 0, cz]
    tc = float(ang.mean())
    rot = np.eye(4)
    rot[:2, :2] = [[math.cos(tc), -math.sin(tc)], [math.sin(tc), math.cos(tc)]]
    arc_pitch = float(np.median(np.diff(ang))) * rad
    patch = S.SurfacePatch("cylinder", pf @ rot, size_u=n * arc_pitch, size_v=2.0, radius=rad)
    st = S.pave_field(patch, d, layout="rail", plate=None, hole_ratio=None, pitch=arc_pitch, karat=18)
    # Real-mesh boolean check: regenerate onto the designer's own bar (its deeper V-channel pits
    # swallow our cones, so dimensions are measured on a clean replica instead).
    on_designer = watertight_report(S.apply_settings(S.trimesh_to_manifold(m), [st]))
    u0, u1, _, _ = st.meta["extent"]
    replica = patch.shell(u0 - 0.3, u1 + 0.3, -1.4, 1.4, -1.2, 0.0)  # 1.2 blind floor (fivestone)
    ours_man = S.apply_settings(replica, [st])
    ours = bar_measure(S.manifold_to_trimesh(ours_man), n)
    ours.update(watertight_report(ours_man))
    ours["rule_pitch_pave"] = S.pave_pitch(d)
    for r in (designer, ours):
        r.pop("_pits")
    return {"file": "Five-Stone Bar Ring.stl", "stone": d, "seat_line_r": round(rad, 2),
            "designer": designer, "ours": ours, "ours_on_designer_bar": on_designer}


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    only = sys.argv[3:] or ["rg180", "rg154", "fivestone"]
    jobs = {"rg180": lambda: do_rg180(src / "1 (180).stl"), "rg154": lambda: do_rg154(src / "1 (154).stl"),
            "fivestone": lambda: do_five(src / "five.stl")}
    res = {"rules": dict(S.RULES), **{k: jobs[k]() for k in only}}
    out.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
