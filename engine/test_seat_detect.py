"""Self-check for engine/seat_detect.py and engine/complex_seats.py (#113, #67). Offline, no Tripo credits.

Known-answer pieces in the image-to-3D style (engine/synth.py's idea): a smooth form whose pavé is melted
into bumps at a known pitch, the way Tripo returns it.
1. A sphere (R 6 and 9) with a melted cap at pitch 1.15 (stone 1.1) and 1.35 (stone 1.3): one field is
   found on the cap and none on the smooth half; the stone width is within 10 %.
2. A smooth sphere: no field.
3. The cap is rebuilt with complex_seats.build: every stone seated, pitch within stone + 0.05–0.25, skin
   0.55–0.95 under ≥ 80 % of the stones, beads ≥ 0.33, no girdle overlaps, one watertight body.
4. match(): a pavé group takes the fields; a centre takes the largest dome, sized by its crown only.
8. crown_width (#113): a brilliant crown (35°, table 0.55) standing on a plate is sized within 3 % at 1.2, 4 and
   7 mm, also when seeded from the top of the head (head_apex_domes); a smooth Gaussian bump (a Tripo stone
   melted into its setting) is declined, so the photo size stands.
5. Photo path: a rendered photo of the melted cap (bright specks only where the pavé is) is matched back to
   the mesh, and the sparkle confirms the cap.
7. job.step_seats builds the detected field with complex_seats.build (the job and the bench run one path).
8. A photo whose sparkle reads no pavé (mermaid's): with ≥ 6 seat-set stones read the texture field is kept.
6. Pre-hollow: the 2 mm shell's pavé needs none (its open back reaches the inside); on the solid sphere every
   melted top sits over ~12 mm of metal, so complex_seats.deep_share calls for one.

    uv run python engine/test_seat_detect.py
"""
import math
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complex_seats  # noqa: E402
import seat_detect as sd  # noqa: E402


def fib_sphere(n):
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n)
    th = math.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)


def melted_sphere(R=6.0, pitch=1.15, cap_z=0.45, amp=0.2, subdiv=7, wall=2.0):
    """A sphere whose cap z > cap_z·R carries melted stones: Gaussian bumps on a near-hex lattice, 0.2 proud
    (Tripo's melted pavé stands 0.1–0.3), as a shell with a `wall` mm wall."""
    m = trimesh.creation.icosphere(subdivisions=subdiv, radius=R)
    if pitch is None:
        return m
    n = int(4 * math.pi * R * R / (math.sqrt(3) / 2 * pitch ** 2))
    C = fib_sphere(n) * R
    C = C[C[:, 2] > cap_z * R]
    v = m.vertices.copy()
    u = v / np.linalg.norm(v, axis=1, keepdims=True)
    from scipy.spatial import cKDTree
    d, _ = cKDTree(C).query(v, k=3)
    s = 0.25 * pitch
    bump = amp * np.exp(-(d / s) ** 2).sum(1)
    m.vertices = v + u * bump[:, None]
    if wall:  # a hollow shell like a cast piece: the open back of the pavé reaches it
        inner = trimesh.creation.icosphere(subdivisions=5, radius=R - wall)
        inner.invert()
        m = trimesh.util.concatenate([m, inner])
    return m


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    return bool(cond)


def main():
    ok = True
    t0 = time.time()
    for R, pitch in ((6.0, 1.15), (9.0, 1.35)):
        m = melted_sphere(R, pitch)
        det = sd.detect(m, None, with_domes=False)
        want = pitch - 0.05
        big = [f for f in det.fields if f.area_mm2 > 5]
        print(f"R {R}, pitch {pitch}: fields {[(round(f.area_mm2), f.stone_mm, f.pitch_mm and round(f.pitch_mm, 3)) for f in big]}")
        ok &= check(len(big) == 1, "one field")
        if big:
            f = big[0]
            ok &= check(f.centroid[2] > 0.6 * R, f"field on the cap (centroid z {f.centroid[2]:.2f})")
            cap_area = 2 * math.pi * R * R * (1 - 0.45)
            ok &= check(0.6 * cap_area <= f.area_mm2 <= 1.15 * cap_area, f"field area {f.area_mm2:.0f} vs cap {cap_area:.0f}")
            ok &= check(abs(f.stone_mm - want) / want <= 0.10, f"stone {f.stone_mm} vs {want:.2f} (±10 %)")
            low = f.face_mask & (m.triangles_center[:, 2] < 0.2 * R)
            ok &= check(m.area_faces[low].sum() < 1.0, "nothing on the smooth half")
        if R == 6.0:
            # 3: seats on the cap
            det.groups = [{"group": 0, "role": "melee", "shape": "round", "count": 100, "arrangement": "pave_field",
                           "setting": "pave", "found": "pave_fields", "fields": [det.fields.index(big[0])],
                           "width_mm": big[0].stone_mm}]
            out = complex_seats.build(m, det, None, stone_type="diamond_natural", karat=18)
            row = out.rows[0]
            meas = row["measured"]["fields"][0]
            print("  seats:", {k: meas[k] for k in ("stones", "pitch_p50", "skin_p10_p50_p90", "skin_share_in_range",
                                                   "bead_d", "girdle_overlaps", "through_or_open")})
            ok &= check(meas["stones"] >= 0.6 * big[0].area_mm2 / (math.sqrt(3) / 2 * (want + 0.1) ** 2),
                        f"{meas['stones']} stones on {big[0].area_mm2:.0f} mm²")
            ok &= check(row["measured"]["ok"], f"measured seat checks pass {row['measured']['problems']}")
            ok &= check(out.report["watertight"] and out.report["bodies"] == 1, "one watertight body")
            # #280: the sliver merge keeps the detail, the finest tolerance that welds closed (1 µm here)
            ok &= check(out.report["finish"].get("simplify_mm") == complex_seats.FINISH_EPS[0] == 0.001,
                        f"finish at 1 µm {out.report['finish']}")
            ok &= check(len(out.gems) == meas["stones"], "a gem per seat")
            # 6: pre-hollow only where the pavé sits over more metal than an open back reaches
            ok &= check(out.report["prehollow"] is None, "shell: no pre-hollow")
            reach = complex_seats.sp.SURFACE_RULES["back_max"] + 0.33 * want + 0.8
            share = complex_seats.deep_share(melted_sphere(R, pitch, wall=0), det, reach)
            ok &= check(share >= complex_seats.PREHOLLOW["deep_share"], f"solid: deep share {share:.2f}")
            ok &= job_check(m, det, meas["stones"])
            # 5: photo path
            ok &= photo_check(m, det)
            ok &= blind_photo_check(m)
    smooth = melted_sphere(6.0, None)
    det = sd.detect(smooth, None, with_domes=False)
    ok &= check(not [f for f in det.fields if f.area_mm2 > 5], "smooth sphere: no field")
    # 4: matching
    F = [sd.PaveField(np.zeros(1, bool), 50.0, 1.15, 1.1, np.zeros((0, 3)), np.zeros(3), np.zeros(3), [None] * 3)]
    Dm = [sd.Dome(np.zeros(3), np.array([0, 0, 1.0]), 2.0, 0.3, 2.0),
          sd.Dome(np.ones(3), np.array([0, 0, 1.0]), 3.0, 0.6, 6.0)]
    spec = type("S", (), {"stones": [{"role": "centre", "shape": "round", "count": 1, "arrangement": "single",
                                      "setting": "prong"},
                                     {"role": "melee", "shape": "round", "count": 40, "arrangement": "pave_field",
                                      "setting": "pave"}]})()
    g = sd.match(F, Dm, spec)
    ok &= check(g[0]["domes"] == [1] and g[0]["width_mm"] == 6.0, "centre = the largest dome")
    ok &= check(g[1]["fields"] == [0] and g[1]["width_mm"] == 1.1, "pavé group takes the field")
    ok &= check(sd.seat_mm(type("D", (), {"groups": g})()) == {0: 6.0, 1: 1.1}, "seat_mm for recommend")
    Dm[0].stone_mm = Dm[1].stone_mm = None  # bumps the crown could not size: located (the largest), not measured
    g = sd.match(F, Dm, spec)
    ok &= check(g[0]["domes"] == [1] and not g[0]["width_mm"] and 0 not in sd.seat_mm(type("D", (), {"groups": g})()),
                "an unsized dome gives recommend no width")
    ok &= crown_check()
    # count fit: a field holding 1.5× the read count steps up to D·√1.5; within ±15 % nothing changes
    g = {"count": 100, "width_mm": 1.0}
    fit = complex_seats.fit_count(g, 150, photo_mm=1.1)
    ok &= check(fit is not None and abs(fit - ((1.05 * math.sqrt(1.5)) - 0.05)) <= 0.1, f"count fit 150/100 → {fit}")
    ok &= check(complex_seats.fit_count(g, 110) is None, "count within 15 %: no refit")
    ok &= check(complex_seats.fit_count(g, 40, photo_mm=1.0) >= 0.8, "refit never below the 0.8 melee floor")
    # a flow FAIL locates the guard at the hot spots the seats added, not the form's own (#67, CB21 7 -> 29)
    hs = lambda *p: {"suggested_sprues": [{"point": list(x), "reason": "hot spot"} for x in p]
                     + [{"point": [9, 9, 9], "reason": "fill length"}]}
    pre = {"checks": {"flow": {"verdict": "warn", **hs((0, 0, 0))}}}
    post = {"checks": {"flow": {"verdict": "fail", **hs((0.5, 0, 0), (5, 0, 0), (0, 6, 0))}}}
    pts = complex_seats._fail_points(post, pre)
    ok &= check(sorted(map(tuple, np.round(pts, 1))) == [(0, 6, 0), (5, 0, 0)], f"flow points: the new hot spots {pts}")
    ok &= check(len(complex_seats._fail_points(post)) == 3, "flow points without a before: every hot spot")
    # prehollow's remap keeps a field whose triangles the boolean split (CB16: 15 % lost, 0 stones, #67)
    import copy
    import types
    old = trimesh.creation.box((10, 10, 4))
    top = old.face_normals[:, 2] > 0.9
    v, f = trimesh.remesh.subdivide(old.vertices, old.faces, face_index=np.flatnonzero(top))
    new = trimesh.Trimesh(v, f, process=False)
    det = types.SimpleNamespace(fields=[types.SimpleNamespace(face_mask=top)])
    m = complex_seats._remap_fields(copy.copy(det), old, new).fields[0].face_mask
    ok &= check(abs(new.area_faces[m].sum() - 100.0) < 1e-6 and not m[new.face_normals[:, 2] < 0.9].any(),
                f"remap: split top faces keep the field ({new.area_faces[m].sum():.1f} of 100 mm²), no side face")
    print(f"{'PASS' if ok else 'FAIL'} in {time.time() - t0:.0f} s")
    return 0 if ok else 1


def brilliant_on_plate(D):
    """A round brilliant's crown (35°, table 0.55 D) on a 0.3 girdle, fused onto a plate: a set stone the way
    image-to-3D returns it, a dome of metal, with the crown crisp."""
    R, h = D / 2, 0.16 * D
    prof = [[0, 0.8], [R, 0.8], [R, 1.1], [0.55 * R, 1.1 + h], [0, 1.1 + h]]
    stone = trimesh.creation.revolve(np.array(prof), sections=256)
    plate = trimesh.creation.box((3 * D, 3 * D, 1.0))
    plate.apply_translation((0, 0, 0.5))
    return trimesh.boolean.union([stone, plate], engine="manifold")


def crown_check():
    ok = True
    for D in (1.2, 4.0, 7.0):
        m = brilliant_on_plate(D)
        w, info = sd.crown_width(m, np.array([0, 0, 1.1 + 0.16 * D]), np.array([0, 0, 1.0]))
        ok &= check(w is not None and abs(w - D) / D <= 0.03, f"crown of a {D} mm brilliant: {w} {info}")
    ap = sd.head_apex_domes(brilliant_on_plate(4.0))
    ok &= check(len(ap) == 1 and abs(ap[0].stone_mm - 4.0) <= 0.12, f"ring centre crown from the head's top: {ap}")
    g = trimesh.creation.box((12, 12, 1.0))
    g = g.subdivide_to_size(0.1)
    p = g.vertices
    top = p[:, 2] > 0.4
    p[top, 2] += 1.2 * np.exp(-(p[top, 0] ** 2 + p[top, 1] ** 2) / (2 * 1.2 ** 2))
    bump = trimesh.Trimesh(p, g.faces)
    w, info = sd.crown_width(bump, np.array([0, 0, 1.7]), np.array([0, 0, 1.0]))
    ok &= check(w is None, f"a smooth melted bump is not sized {info}")
    return ok


def job_check(m, det, n_bench):
    """7: the job's seats step on the same detection."""
    import design_spec as D
    import job
    import stone_policy as S
    g = D.StoneGroup(role="melee", shape="round", count=100, arrangement="pave_field", setting="pave")
    spec = type("Spec", (), {"stones": [g], "piece": type("P", (), {"category": "pendant"})()})()
    w = det.groups[0]["width_mm"]
    rec = type("Rec", (), {"stones": [{"size": {"width": w, "length": w}}]})()
    rules = S.construction_rules("diamond_natural", "round", w, 18, "pave")
    stones = {"input": {"karat": 18}, "rules": [rules]}
    (metal, gems, rows, _c, built), rep = job.step_seats(m, spec, rec, stones, "diamond_natural", True, det)
    row = rows[0]
    print("  job.step_seats:", {k: row.get(k) for k in ("count", "size_mm", "setting")}, len(gems), "gems")
    return (check(row.get("measured", {}).get("ok") and abs(row["count"] - n_bench) <= 0.1 * n_bench,
                  f"job.step_seats seats the field like build ({row['count']} vs {n_bench})")
            & check(len(gems) == row["count"] and len(built) >= 1 and rep["solid"], "job: a gem per seat, solid"))


def synth_photo(m, glints: bool):
    """A photo of the sphere at a 3/4 view: grey metal, with bright specks on the cap's pavé when `glints`."""
    import judge
    R = judge.view_rotation(20, 35, 0)
    pts, nrm = judge.sample_surface(m, 400_000, 3)
    img, mask = judge.render_points(pts, nrm, R, 500, metal=(0.55, 0.55, 0.55), outline=False)
    img = img.copy()
    if glints:
        rng = np.random.default_rng(1)
        p = pts @ R.T
        lo, hi = p[:, :2].min(0), p[:, :2].max(0)
        cx, cy = (lo + hi) / 2
        s = 500 * (1 - 0.16) / (2 * max(hi - lo) / 2)
        on = pts[:, 2] > 0.5 * 6.0
        # ≈ 3.5 bright glints per mm² of pavé: the bench photos measure 2.7 (CB02) – 3.1 (CB09) at p50
        sel = np.nonzero(on & (rng.random(len(pts)) < 0.004) & ((nrm @ R.T)[:, 2] > 0.2))[0]
        u = np.floor((p[sel, 0] - cx) * s + 250).astype(int)
        v = np.floor(250 - (p[sel, 1] - cy) * s).astype(int)
        for a, b in zip(u, v):
            img[max(0, b - 1):b + 2, max(0, a - 1):a + 2] = 255
    return np.dstack([img, np.where(mask, 255, 0).astype(np.uint8)])


def blind_photo_check(m):
    """8 (#67, mermaid): a photo whose sparkle detector reads no pavé at all. With 100 pavé stones read the
    melted cap is still a field (texture alone); with nothing read the photo's polished metal drops it."""
    rgba = synth_photo(m, glints=False)
    pave = type("S", (), {"stones": [{"role": "melee", "shape": "round", "count": 100,
                                      "arrangement": "pave_field", "setting": "pave"}]})()
    det = sd.detect(m, pave, photo=rgba, with_domes=False)
    lab = det.report["label"]
    big = [f for f in det.fields if f.area_mm2 > 5]
    print(f"  blind photo: sparkle {lab.get('photo_pave_share')}, on texture {lab.get('sparkle_on_texture')}, "
          f"source {lab.get('source')!r}")
    ok = check(len(big) == 1 and big[0].centroid[2] > 0.6 * 6.0, "100 pavé read: the cap field is kept")
    ok &= check(det.groups and det.groups[0]["found"] == "pave_fields", "the pavé group takes it")
    few = type("S", (), {"stones": [{"role": "accent", "shape": "round", "count": 3, "arrangement": "row",
                                     "setting": "pave"}]})()
    det = sd.detect(m, few, photo=rgba, with_domes=False)
    ok &= check(not det.report["label"].get("sparkle_blind"), "3 stones read: the photo still decides")
    return ok


def photo_check(m, det):
    """A synthetic photo of the cap: grey metal with bright specks on the pavé only."""
    import judge
    R = judge.view_rotation(20, 35, 0)
    pts, nrm = judge.sample_surface(m, 400_000, 3)
    img, mask = judge.render_points(pts, nrm, R, 500, metal=(0.55, 0.55, 0.55), outline=False)
    rng = np.random.default_rng(1)
    p = pts @ R.T
    lo, hi = p[:, :2].min(0), p[:, :2].max(0)
    cx, cy = (lo + hi) / 2
    s = 500 * (1 - 0.16) / (2 * max(hi - lo) / 2)
    on = pts[:, 2] > 0.5 * 6.0
    # ≈ 3.5 bright glints per mm² of pavé: the bench photos measure 2.7 (CB02) – 3.1 (CB09) at p50
    sel = np.nonzero(on & (rng.random(len(pts)) < 0.004) & ((nrm @ R.T)[:, 2] > 0.2))[0]
    u = np.floor((p[sel, 0] - cx) * s + 250).astype(int)
    v = np.floor(250 - (p[sel, 1] - cy) * s).astype(int)
    img = img.copy()
    for a, b in zip(u, v):
        img[max(0, b - 1):b + 2, max(0, a - 1):a + 2] = 255
    rgba = np.dstack([img, np.where(mask, 255, 0).astype(np.uint8)])
    F = det.field
    pav, met, info = sd.photo_samples(F, rgba, sd.texture_samples(F))
    cap = F.P[:, 2] > 0.55 * 6.0
    seen = cap & (pav | met)
    ok = check(info["pose"]["iou"] > 0.9, f"photo pose IoU {info['pose']['iou']:.3f}")
    ok &= check(seen.sum() and pav[seen].mean() > 0.7, f"photo sparkle confirms the cap ({pav[seen].mean():.2f})")
    low = (F.P[:, 2] < 0.2 * 6.0) & (pav | met)
    ok &= check(not low.sum() or pav[low].mean() < 0.1, "no sparkle on the smooth half")
    return ok


if __name__ == "__main__":
    sys.exit(main())
