"""Phase 4 blind check, step 1 of 2: GENERATE the cast parts of H4 / H5 / H7 from the holdout photo readings
(analysis/phase4/holdout_specs.json) and the Phase 0 Tripo GLBs (release phase0-tripo). No target is read here;
targets are revealed only by the phase0 workflow's `score-parts` stage (tools/score_parts.py), after these
outputs are on release phase4-nonring.

usage: uv run python analysis/phase4/holdout_generate.py --tripo DIR --out DIR [--repair-dir DIR] [--only H4]

Per design: turn the AI mesh into the engine frame (face XY, hanging +Y, front +Z) at real scale (photo anchor),
repair it with engine/repair.py (photo floor removed), cut the cast part out of the closed solid with a box
(chains, hooks and beads are bought), add the engine findings (eyes, pair) and write the factory package
(engine/export.py). Tripo delivers open surface patches that only close together, so a part is cut AFTER
repair, never before (see repaired()).
"""

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
SPECS = json.loads((ROOT / "analysis" / "phase4" / "holdout_specs.json").read_text())

# Tripo frame → engine frame: Tripo puts the face of these pieces in its YZ plane (normal X) with Y up, and H4's
# station bar along Z facing +X. new X = −old Z, new Y = old Y, new Z = old X (a proper rotation).
TO_ENGINE = np.array([[0, 0, -1, 0], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1]], float)

CROPS = {  # Tripo units (about 1 across); boxes found by inspecting the AI mesh only
    "H4": {"bar": ([0.36, -0.069, -0.226], [0.46, 0.2, 0.226])},
    "H5": {"big": ([0.03, -0.238, -0.135], [0.11, -0.115, 0.035]),
           "small_1": ([0.03, -0.392, -0.1], [0.11, -0.333, -0.022]),
           "small_2": ([0.03, -0.474, -0.062], [0.11, -0.41, 0.026])},
    "H7": {"drop": ([-1, -0.5, 0.08], [1, -0.098, 0.52])},
}
CACHE = {}
KIND = {"H4": "bracelet", "H5": "pendant", "H7": "earring"}  # castability: anything but 'ring' disables the shank rule


def load_glb(path):
    s = trimesh.load(str(path))
    return s.to_geometry() if hasattr(s, "to_geometry") else s.dump(concatenate=True)


def loop_diameter(m):
    """H4: the bracelet loop lies in the Tripo XZ plane; its centreline diameter is twice the median radius of
    the points that are not floor (|y| < 0.06)."""
    v = m.vertices[np.abs(m.vertices[:, 1]) < 0.06]
    c = (v[:, [0, 2]].max(0) + v[:, [0, 2]].min(0)) / 2
    return 2 * float(np.median(np.hypot(v[:, 0] - c[0], v[:, 2] - c[1])))


def box_to_engine(lo, hi, scale):
    """Tripo-frame box → engine-frame box (TO_ENGINE permutes axes, so a box stays a box)."""
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    e = (c @ TO_ENGINE[:3, :3].T) * scale
    return e.min(0), e.max(0)


def _cached_repair(R, S, m, pitch=None):
    key = hashlib.sha256(np.ascontiguousarray(m.vertices[::97], np.float32).tobytes() + str(pitch).encode()).hexdigest()[:16]
    cdir = CACHE.get("dir")
    if cdir and (cdir / f"{key}.stl").exists():
        fixed = trimesh.load(cdir / f"{key}.stl", force="mesh")
        rep = json.loads((cdir / f"{key}.json").read_text())
    else:
        fixed, rep = R.repair(m, floor=True, pitch=pitch)
        if cdir:
            cdir.mkdir(parents=True, exist_ok=True)
            fixed.export(cdir / f"{key}.stl")
            (cdir / f"{key}.json").write_text(json.dumps(rep, default=str))
    rep = {k: rep[k] for k in ("faces_in", "shells_in", "shells_out", "watertight", "volume_mm3", "path",
                               "floor_removed", "seconds") if k in rep}
    rep["pitch_mm"] = pitch
    return S.trimesh_to_manifold(fixed), rep


def repaired(R, S, glb, lo, hi, scale, whole=False, margin=0.03, voxels=6e7):
    """The AI mesh around one cast part, in the engine frame at real scale, repaired by engine/repair.py
    (floor=True); the exact part is then cut from the CLOSED result (cut()).
    Tripo delivers open patches that only close together, so a part is never cut before repair:
    - whole=True (used for H4, H5, H7): the whole GLB is repaired at a pitch that keeps the grid near `voxels`
      (auto pitch on the whole GLB at real scale needed > 13 GB here). Needed whenever Tripo fused the part to
      the photo floor or to the chain: cutting either open lets the voxel fill leak into the part (H4's bar and
      H5's butterfly came out as hollow fragments of 4–11 mm³ with whole=False);
    - whole=False: the part's box grown by `margin` Tripo units (finer voxels, less memory) for parts that
      stand free of floor and chain."""
    if whole:
        m = glb.copy()
        m.apply_transform(TO_ENGINE)
        m.apply_scale(scale)
        pitch = round(max(0.04, float(np.prod(m.extents) / voxels) ** (1 / 3)), 3)
        return _cached_repair(R, S, m, pitch)
    c = glb.triangles_center
    k = np.all((c >= np.array(lo) - margin) & (c <= np.array(hi) + margin), axis=1)
    m = glb.submesh([np.where(k)[0]], append=True)
    m.apply_transform(TO_ENGINE)
    m.apply_scale(scale)
    return _cached_repair(R, S, m, None)


def cut(man, lo, hi, scale):
    """Cut a cast part out of the repaired solid with a box given in Tripo units (a closed boolean)."""
    import manifold3d as m3d
    a, b = box_to_engine(lo, hi, scale)
    return man ^ m3d.Manifold.cube((b - a).tolist()).translate(a.tolist())


def largest(man, keep_frac=0.05):
    parts = sorted(man.decompose(), key=lambda p: -p.volume())
    if not parts:
        raise RuntimeError("the cut is empty")
    return [p for p in parts if p.volume() >= keep_frac * parts[0].volume()]


def union(parts):
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def centred(man):
    bb = man.bounding_box()
    return man.translate([-(bb[0] + bb[3]) / 2, -(bb[1] + bb[4]) / 2, -(bb[2] + bb[5]) / 2])


def gen_h4(glb, R, S, F, B, P):
    spec = SPECS["H4"]
    L = spec["anchor"]["length_mm"]
    d_ai = loop_diameter(glb)
    scale = L / (math.pi * d_ai)
    whole, rep = repaired(R, S, glb, *CROPS["H4"]["bar"], scale, whole=True)
    bar = centred(union(largest(cut(whole, *CROPS["H4"]["bar"], scale), 0.2)))
    bb = bar.bounding_box()
    eyes = []
    for sx in (-1, 1):  # the photo's end loops: engine eyes at both bar ends, in the face plane
        x = bb[0] if sx < 0 else bb[3]
        bar, f = P.add_eye(bar, (x, (bb[1] + bb[4]) / 2, (bb[2] + bb[5]) / 2), (sx, 0, 0))
        eyes.append(f.dims)
    bb2 = bar.bounding_box()
    bar_len = bb2[3] - bb2[0]
    return {"cast": [("station_bar", bar)], "scale_mm_per_unit": round(scale, 3),
            "anchor": f"loop Ø {d_ai:.3f} units = {L} / π mm", "repair": rep,
            "bought": [B.station_chain(bar_len, L), {"item": "lobster clasp", "spec": "10.25 mm", "qty": 1},
                       {"item": "jump ring", "spec": "ID 1.6 × 0.7 (chain to eye)", "qty": 2}],
            "dims": {"bar_len": round(bar_len, 2), "station_h": round(bb[4] - bb[1], 2), "eyes": eyes,
                     "ordered_length_mm": L}}


def gen_h5(glb, R, S, F, B, P):
    spec = SPECS["H5"]
    lo, hi = CROPS["H5"]["big"]
    scale = spec["anchor"]["butterfly_width_mm"] / (hi[2] - lo[2])  # the crop box spans the wings
    parts, rep = {}, {}
    for name, box in CROPS["H5"].items():
        region, rep[name] = repaired(R, S, glb, *box, scale, whole=True)
        parts[name] = union(largest(cut(region, *box, scale), 0.3))
    big = parts["big"]
    v = np.asarray(big.to_mesh().vert_properties)[:, :3]
    xc = (v[:, 0].max() + v[:, 0].min()) / 2
    eyes = []
    for side in (-1, 1):  # two eyes at the upper wing tips (chain ends)
        half = v[(v[:, 0] - xc) * side > 0]
        top = half[np.argmax(half[:, 1] + 0.35 * np.abs(half[:, 0] - xc))]
        big, f = P.add_eye(big, top, (side * 0.4, 1.0, 0))
        eyes.append({"at": "upper wing tip", **f.dims})
    smalls, drops = {}, []
    for name in ("small_1", "small_2"):  # each small butterfly: a top eye; its partner eye under the big body
        sm = parts[name]
        sv = np.asarray(sm.to_mesh().vert_properties)[:, :3]
        top = sv[np.argmax(sv[:, 1])]
        near = v[np.abs(v[:, 0] - top[0]) < 0.8]
        near = near if len(near) else v
        bot = near[np.argmin(near[:, 1])]
        big, fb = P.add_eye(big, bot, (0, -1.0, 0))
        eyes.append({"at": "under the body", **fb.dims})
        sm, _ = P.add_eye(sm, top, (0, 1.0, 0))
        smalls[name] = sm
        drops.append(float(np.linalg.norm(top - bot)))
    cast = [("butterfly_large", big)] + list(smalls.items())
    laid = B.layout_flat([(n, centred(m)) for n, m in cast], 3.0)
    bought = [{"item": "neck chain (bought)", "spec": "1.5 mm cable, 2 pieces for a 457 mm (18 in) necklace", "qty": 2},
              {"item": "dangle chain (bought)", "spec": "1.5 mm cable, %.0f mm and %.0f mm" % tuple(drops), "qty": 2},
              {"item": "jump ring", "spec": "ID 1.6 × 0.7", "qty": 6}, {"item": "lobster clasp", "spec": "10.25 mm", "qty": 1}]
    dims = {n: [round(float(e), 2) for e in S.manifold_to_trimesh(m).extents] for n, m in cast}
    dims["eyes"] = eyes
    return {"cast": laid, "scale_mm_per_unit": round(float(scale), 3),
            "anchor": "butterfly width %.1f mm (1.5 mm chain anchor)" % spec["anchor"]["butterfly_width_mm"],
            "repair": rep, "bought": bought, "dims": dims}


def gen_h7(glb, R, S, F, B, P, E):
    spec = SPECS["H7"]
    lo, hi = CROPS["H7"]["drop"]
    v = glb.vertices
    k = np.all((v >= lo) & (v <= hi), axis=1)
    scale = spec["anchor"]["flower_width_mm"] / np.ptp(v[k, 2])  # the flower's width runs along Tripo Z
    whole, rep = repaired(R, S, glb, lo, hi, scale, whole=True, voxels=2.5e7)  # the lattice pair runs out of 15 GB at 6e7
    drop = centred(union(largest(cut(whole, lo, hi, scale), 0.3)))
    e = E.make_earring(drop, finding="french_hook", pair="auto", karat=18)
    return {"cast": e.layout, "scale_mm_per_unit": round(float(scale), 3),
            "anchor": "flower width %.1f mm (20 mm French hook)" % spec["anchor"]["flower_width_mm"], "repair": rep,
            "bought": e.bought + [{"item": "heart bead", "spec": "as photographed, on the hook", "qty": 2},
                                  {"item": "jump ring", "spec": "ID 1.6 × 0.7", "qty": 2}],
            "findings": e.findings, "dims": e.dims}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tripo", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--repair-dir", type=Path, help="folder with engine/repair.py if it is not merged yet")
    ap.add_argument("--only")
    a = ap.parse_args()
    if a.repair_dir:
        sys.path.insert(0, str(a.repair_dir))
    import bracelet as B
    import earring as E
    import export as X
    import findings as F
    import pendant as P
    import repair as R
    import seats as S
    try:
        import castability as C
    except ImportError:
        C = None

    a.out.mkdir(parents=True, exist_ok=True)
    CACHE["dir"] = a.out / "repair_cache"
    summary = {}
    for h in ([a.only] if a.only else ["H4", "H5", "H7"]):
        t = time.time()
        glb = load_glb(a.tripo / f"{h}.glb")
        res = gen_h7(glb, R, S, F, B, P, E) if h == "H7" else {"H4": gen_h4, "H5": gen_h5}[h](glb, R, S, F, B, P)
        parts = res["cast"]
        mesh = trimesh.util.concatenate([S.manifold_to_trimesh(m) for _, m in parts])
        stl = a.out / f"{h}_cast.stl"
        mesh.export(stl)
        vol = sum(m.volume() for _, m in parts)
        bought = res["bought"]
        meta = P.spec_meta(f"{h} {SPECS[h]['class']}", 18, bought, {"volume_mm3": vol},
                           [f"Scale anchor: {res['anchor']}."])
        meta["metal"] = "gold_18k_yellow"
        cast_rep = None
        if C is not None:  # engine/castability.py: verdicts, and the min wall for the spec sheet (export's ray
            # estimate runs out of 15 GB on a lattice)
            cr, _ = C.analyse(str(stl), kind=KIND[h], max_points=1_000_000)
            th = cr.get("checks", {}).get("thickness", {})
            cast_rep = {"verdict": cr.get("verdict"), "checks": {k: v.get("verdict") for k, v in cr.get("checks", {}).items()},
                        "thickness_mm": th.get("thickness_mm"), "n_thin_locations": th.get("n_locations"),
                        "seconds": cr.get("seconds")}
            if th.get("thickness_mm"):
                meta["min_wall_mm"] = th["thickness_mm"]["p1"]
        findings = [(n, S.manifold_to_trimesh(m)) for n, m in res.get("findings", [])]
        pkg = X.deliver(a.out / h, mesh, [], meta, findings=findings, stem=h)
        man = {"id": h, "class": SPECS[h]["class"], "parts": [n for n, _ in parts],
               "part_extents_mm": {n: [round(float(e), 2) for e in S.manifold_to_trimesh(m).extents] for n, m in parts},
               "part_volumes_mm3": {n: round(m.volume(), 2) for n, m in parts},
               "volume_mm3": round(vol, 2), "weight_g": {k: F.weight_g(vol, k) for k in (22, 21, 18, 14)},
               "scale_mm_per_unit": res["scale_mm_per_unit"], "anchor": res["anchor"], "repair": res["repair"],
               "bought": bought, "dims": res["dims"], "castability": cast_rep, "stl_sha256": hashlib.sha256(stl.read_bytes()).hexdigest(),
               "package": {k: str(Path(v).name) if not isinstance(v, list) else len(v) for k, v in pkg.items()},
               "seconds": round(time.time() - t, 1), "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        (a.out / f"{h}_manifest.json").write_text(json.dumps(man, indent=1, default=str))
        summary[h] = man
        print(json.dumps({k: man[k] for k in ("id", "parts", "part_extents_mm", "part_volumes_mm3", "volume_mm3",
                                              "weight_g", "seconds")}, default=str), flush=True)
    (a.out / "generation.json").write_text(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
