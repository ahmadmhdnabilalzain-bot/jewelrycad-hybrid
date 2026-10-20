"""Phase 4 blind check, step 1 of 2: GENERATE the cast parts of H4 / H5 / H7 from the holdout photo readings
(analysis/phase4/holdout_specs.json) and the Phase 0 Tripo GLBs (release phase0-tripo). No target is read here;
targets are revealed only by the phase0 workflow's `score-parts` stage (tools/score_parts.py), after these
outputs are on release phase4-nonring.

usage: uv run python analysis/phase4/holdout_generate.py --tripo DIR --out DIR [--repair-dir DIR] [--only H4]

Per design: crop the cast part out of the AI mesh (chains, hooks and floor sheets are bought or photo debris),
turn it into the engine frame (face XY, hanging +Y, front +Z), scale it to mm with the photo anchor, repair it
(engine/repair.py), add the engine findings (eyes, bail, pair) and write the factory package (engine/export.py).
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
    "H4": {"bar": ([0.37, -0.068, -0.226], [0.445, 0.2, 0.226])},
    "H5": {"big": ([0.03, -0.238, -0.135], [0.11, -0.115, 0.035]),
           "small_1": ([0.03, -0.39, -0.09], [0.11, -0.335, -0.03]),
           "small_2": ([0.03, -0.472, -0.055], [0.11, -0.42, 0.02])},
    "H7": {"drop": ([-1, -0.5, 0.08], [1, -0.098, 0.52])},
}


def load_glb(path):
    s = trimesh.load(str(path))
    return s.to_geometry() if hasattr(s, "to_geometry") else s.dump(concatenate=True)


def crop(m, lo, hi):
    c = m.triangles_center
    k = np.all((c >= lo) & (c <= hi), axis=1)
    sub = m.submesh([np.where(k)[0]], append=True)
    return sub


def loop_diameter(m):
    """H4: the bracelet loop lies in the Tripo XZ plane; its centreline diameter is twice the median radius of
    the points that are not floor (|y| < 0.06)."""
    v = m.vertices[np.abs(m.vertices[:, 1]) < 0.06]
    c = (v[:, [0, 2]].max(0) + v[:, [0, 2]].min(0)) / 2
    return 2 * float(np.median(np.hypot(v[:, 0] - c[0], v[:, 2] - c[1])))


def largest(man, keep_frac=0.05):
    parts = sorted(man.decompose(), key=lambda p: -p.volume())
    big = parts[0].volume()
    return [p for p in parts if p.volume() >= keep_frac * big]


def to_engine(mesh, scale):
    m = mesh.copy()
    m.apply_transform(TO_ENGINE)
    m.apply_scale(scale)
    m.apply_translation(-m.bounds.mean(axis=0))
    return m


CACHE = {}


def repair_part(R, S, mesh):
    """engine/repair.py on the cropped, scaled part; cached on disk by the mesh hash (repair takes minutes)."""
    key = hashlib.sha256(np.ascontiguousarray(mesh.vertices, np.float32).tobytes()).hexdigest()[:16]
    cdir = CACHE.get("dir")
    if cdir and (cdir / f"{key}.stl").exists():
        fixed = trimesh.load(cdir / f"{key}.stl", force="mesh")
        rep = json.loads((cdir / f"{key}.json").read_text())
        return S.trimesh_to_manifold(fixed), rep
    fixed, rep = R.repair(mesh, floor=False)
    if cdir:
        cdir.mkdir(parents=True, exist_ok=True)
        fixed.export(cdir / f"{key}.stl")
        (cdir / f"{key}.json").write_text(json.dumps(rep, default=str))
    return S.trimesh_to_manifold(fixed), {k: rep[k] for k in ("faces_in", "shells_in", "shells_out", "watertight",
                                                                "volume_mm3", "path", "seconds") if k in rep}


def gen_h4(glb, R, S, F, B, P):
    spec = SPECS["H4"]
    L = spec["anchor"]["length_mm"]
    d_ai = loop_diameter(glb)
    scale = L / (math.pi * d_ai)
    raw = to_engine(crop(glb, *map(np.array, CROPS["H4"]["bar"])), scale)
    man, rep = repair_part(R, S, raw)
    parts = largest(man)
    bar = parts[0]
    for p in parts[1:]:
        bar = bar + p
    bb = bar.bounding_box()
    eyes = []
    for sx in (-1, 1):
        x = bb[0] if sx < 0 else bb[3]
        bar, f = P.add_eye(bar, (x, (bb[1] + bb[4]) / 2, (bb[2] + bb[5]) / 2), (sx, 0, 0))
        eyes.append(f.dims)
    bb2 = bar.bounding_box()
    bar_len = bb2[3] - bb2[0]
    chain = B.station_chain(bar_len, L)
    return {"cast": [("station_bar", bar)], "scale_mm_per_unit": round(scale, 3),
            "anchor": f"loop Ø {d_ai:.3f} units = {L} / π mm", "repair": rep,
            "bought": [chain, {"item": "lobster clasp", "spec": "10.25 mm", "qty": 1},
                       {"item": "jump ring", "spec": "ID 1.6 × 0.7 (chain to eye)", "qty": 2}],
            "dims": {"bar_len": round(bar_len, 2), "station_d": round(bb[4] - bb[1], 2), "eyes": eyes,
                     "ordered_length_mm": L}}


def gen_h5(glb, R, S, F, B, P):
    spec = SPECS["H5"]
    out, reps = {}, {}
    big_raw = crop(glb, *map(np.array, CROPS["H5"]["big"]))
    tmp = to_engine(big_raw, 1.0)
    scale = spec["anchor"]["butterfly_width_mm"] / tmp.extents[0]
    centre_big = None
    parts = {}
    for name, box in CROPS["H5"].items():
        raw = crop(glb, *map(np.array, box))
        m = raw.copy()
        m.apply_transform(TO_ENGINE)
        m.apply_scale(scale)
        if centre_big is None:
            centre_big = m.bounds.mean(axis=0)
        m.apply_translation(-centre_big)  # keep the parts' true relative positions (wearing order)
        man, rep = repair_part(R, S, m)
        parts[name] = largest(man, 0.2)[0]
        reps[name] = rep
    # eyes: two at the upper wing tips (chain ends), two under the body (dangle chains), one on each small top
    big = parts["big"]
    v = np.asarray(big.to_mesh().vert_properties)[:, :3]
    eyes = []
    for side in (-1, 1):
        half = v[(v[:, 0] * side) > 0]
        top = half[np.argmax(half[:, 1] + 0.35 * np.abs(half[:, 0]))]
        big, f = P.add_eye(big, top, (side * 0.4, 1.0, 0))
        eyes.append({"at": "upper wing tip", **f.dims})
    smalls = {}
    for name in ("small_1", "small_2"):
        sm = parts[name]
        sv = np.asarray(sm.to_mesh().vert_properties)[:, :3]
        top = sv[np.argmax(sv[:, 1])]
        # matching bottom eye on the big butterfly, straight above the small one
        near = v[np.abs(v[:, 0] - top[0]) < 0.6]
        if len(near) == 0:
            near = v
        bot = near[np.argmin(near[:, 1])]
        big, fb = P.add_eye(big, bot, (0, -1.0, 0))
        eyes.append({"at": "under the body", **fb.dims})
        sm, ft = P.add_eye(sm, top, (0, 1.0, 0))
        smalls[name] = (sm, float(np.linalg.norm(top - bot)))
    cast = [("butterfly_large", big)] + [(n, m) for n, (m, _) in smalls.items()]
    laid = B.layout_flat(cast, 3.0)
    bought = [{"item": "neck chain (bought)", "spec": "1.5 mm cable, 2 × 210 mm for a 457 mm (18 in) necklace", "qty": 2},
              {"item": "dangle chain (bought)", "spec": "1.5 mm cable, %.0f mm and %.0f mm" % tuple(d for _, d in smalls.values()),
               "qty": 2},
              {"item": "jump ring", "spec": "ID 1.6 × 0.7", "qty": 6}, {"item": "lobster clasp", "spec": "10.25 mm", "qty": 1}]
    return {"cast": laid, "assembled": cast, "scale_mm_per_unit": round(float(scale), 3),
            "anchor": "butterfly width %.1f mm (1.5 mm chain anchor)" % spec["anchor"]["butterfly_width_mm"],
            "repair": reps, "bought": bought,
            "dims": {"butterfly_large": [round(e, 2) for e in np.ptp(np.asarray(big.to_mesh().vert_properties)[:, :3], 0)],
                     "eyes": eyes}}


def gen_h7(glb, R, S, F, B, P, E):
    spec = SPECS["H7"]
    raw = crop(glb, *map(np.array, CROPS["H7"]["drop"]))
    tmp = to_engine(raw, 1.0)
    scale = spec["anchor"]["flower_width_mm"] / tmp.extents[0]
    m = to_engine(raw, scale)
    man, rep = repair_part(R, S, m)
    drop = largest(man, 0.2)[0]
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

    a.out.mkdir(parents=True, exist_ok=True)
    CACHE["dir"] = a.out / "repair_cache"
    summary = {}
    for h in ([a.only] if a.only else ["H4", "H5", "H7"]):
        t = time.time()
        glb = load_glb(a.tripo / f"{h}.glb")
        res = {"H4": gen_h4, "H5": gen_h5}.get(h, None)
        res = res(glb, R, S, F, B, P) if res else gen_h7(glb, R, S, F, B, P, E)
        parts = res["cast"]
        mesh = trimesh.util.concatenate([S.manifold_to_trimesh(m) for _, m in parts])
        stl = a.out / f"{h}_cast.stl"
        mesh.export(stl)
        vol = sum(m.volume() for _, m in parts)
        bought = res["bought"]
        meta = P.spec_meta(f"{h} {SPECS[h]['class']}", 18, bought, {"volume_mm3": vol},
                           [f"Scale anchor: {res['anchor']}."])
        meta["metal"] = "gold_18k_yellow"
        findings = [(n, S.manifold_to_trimesh(m)) for n, m in res.get("findings", [])]
        pkg = X.deliver(a.out / h, mesh, [], meta, findings=findings, stem=h)
        man = {"id": h, "class": SPECS[h]["class"], "parts": [n for n, _ in parts],
               "part_extents_mm": {n: [round(float(e), 2) for e in S.manifold_to_trimesh(m).extents] for n, m in parts},
               "volume_mm3": round(vol, 2), "weight_g": {k: F.weight_g(vol, k) for k in (22, 21, 18, 14)},
               "scale_mm_per_unit": res["scale_mm_per_unit"], "anchor": res["anchor"], "repair": res["repair"],
               "bought": bought, "dims": res["dims"], "stl_sha256": hashlib.sha256(stl.read_bytes()).hexdigest(),
               "package": {k: str(Path(v).name) if not isinstance(v, list) else len(v) for k, v in pkg.items()},
               "seconds": round(time.time() - t, 1), "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        (a.out / f"{h}_manifest.json").write_text(json.dumps(man, indent=1, default=str))
        summary[h] = man
        print(json.dumps({k: man[k] for k in ("id", "parts", "part_extents_mm", "volume_mm3", "weight_g", "seconds")},
                         default=str), flush=True)
    (a.out / "generation.json").write_text(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
