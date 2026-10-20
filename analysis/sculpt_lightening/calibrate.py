"""Calibrate engine/sculpt.py on the figurative pieces: the training panther, dragon and mermaid (repaired by
analysis/weight_variants/prepare_data.py) and the figurative bench pieces (release bench-complex-v1,
bench_repaired_stl.zip: the cached Tripo meshes, repaired; no new credits). Never touches the blind holdout.

    uv run python analysis/sculpt_lightening/calibrate.py <train_dir> <bench_dir> <out_dir> [keys...]

Writes <out_dir>/results.jsonl (one row per piece and karat) and <out_dir>/<key>_<version>.stl.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "..", "engine")

# key → (file, category, what it is). Bench: the figurative pieces of COMPLEX_BENCHMARK.md (CB13 is the engraved
# signet named in #77's acceptance); CB09 (floral pavé), CB11 (lattice) and CB18 (circle chandeliers) are not figures.
PIECES = {
    "panther": ("train:panther.stl", "ring", "training panther (open back channel 1.5–2.0, rails 1.0–1.6)"),
    "dragon": ("train:dragon.stl", "ring", "training dragon signet (designer shipped it solid, ≈ 22 g 18k)"),
    "mermaid": ("train:mermaid.stl", "ring", "training mermaid (sizing segment ≈ 100° + rails, open back)"),
    "CB01": ("bench:CB01_repaired.stl", "ring", "Panthère ring, bypass"),
    "CB02": ("bench:CB02_repaired.stl", "ring", "Serpenti Viper, 2 coils"),
    "CB03": ("bench:CB03_repaired.stl", "ring", "hedgehog"),
    "CB05": ("bench:CB05_repaired.stl", "ring", "tiger, body as shank"),
    "CB08": ("bench:CB08_repaired.stl", "ring", "mermaid signet (head only: shank never shown)"),
    "CB13": ("bench:CB13_repaired.stl", "ring", "intaglio signet"),
    "CB16": ("bench:CB16_repaired.stl", "pendant", "Panthère pendant"),
    "CB17": ("bench:CB17_repaired.stl", "earring", "Panthère tassel earrings (pair)"),
    "CB21": ("bench:CB21_repaired.stl", "bracelet", "panther-head open cuff"),
}

CODE = """
import sys, json, time
sys.path.insert(0, {engine!r})
import numpy as np, trimesh
import sculpt as S, lighten as L, weight as W
m = trimesh.load({path!r}, force="mesh")
t = time.time()
f = S.figure_field(m, {cat!r})
vin = None
bound = S.removable_bound(f, {cat!r})
for karat in {karats!r}:
    res = S.figure_versions(m, karat, {cat!r}, field_=f, input_report=vin)
    vin = f.verdict_in
    row = {{"key": {key!r}, "karat": karat, "category": {cat!r}, "frame": res["recommended"].checks["frame"],
           "volume_in_mm3": round(res["recommended"].volume_in_mm3, 2),
           "grams_in": round(W.weight_g(res["recommended"].volume_in_mm3, karat), 2),
           "input": {{k: vin[k] for k in ("verdict", "checks", "flow", "sealed_cavities")}},
           "removable_bound_pct": bound}}
    for v, r in res.items():
        c = r.checks.get("castability") or {{}}
        row[v] = {{"strategy": r.strategy, "saved_pct": round(100 * r.saved_frac, 1),
                  "volume_mm3": round(r.volume_mm3, 2), "grams": round(W.weight_g(r.volume_mm3, karat), 2), "params": r.params,
                  "geometry": {{k: r.checks.get(k) for k in ("min_wall_mm", "visible_unchanged", "sealed_voids",
                                                             "bodies_in", "bodies_out", "passed")}},
                  "castability": {{k: c.get(k) for k in ("verdict", "checks", "flow", "sealed_cavities",
                                                        "karat_warnings")}},
                  "ladder": r.checks.get("ladder"), "note": r.checks.get("note")}}
        if karat == "18k":
            L.to_trimesh(r.manifold).export({out!r} + "_" + v + ".stl")
    row["seconds"] = round(time.time() - t, 1)
    print(json.dumps(row, default=str), flush=True)
"""


def main():
    train, bench, out = sys.argv[1:4]
    keys = sys.argv[4:] or list(PIECES)
    karats = os.environ.get("KARATS", "18k").split(",")
    os.makedirs(out, exist_ok=True)
    log = open(os.path.join(out, "results.jsonl"), "a")
    for key in keys:
        src, cat, _ = PIECES[key]
        where, name = src.split(":")
        path = os.path.join(train if where == "train" else bench, name)
        code = CODE.format(engine=os.path.abspath(ENGINE), path=path, cat=cat, key=key, karats=karats,
                           out=os.path.join(out, key))
        r = subprocess.run([sys.executable, "-I", "-W", "ignore", "-c", code], capture_output=True, text=True)
        rows = [ln for ln in r.stdout.splitlines() if ln.startswith("{")]
        if r.returncode or not rows:
            rows = [json.dumps({"key": key, "error": (r.stderr.strip().splitlines() or [f"rc={r.returncode}"])[-1]})]
        for ln in rows:
            log.write(ln + "\n")
            d = json.loads(ln)
            print(key, d.get("karat"), d.get("error") or
                  f'rec {d["recommended"]["saved_pct"]}% {d["recommended"]["castability"]["verdict"]} / '
                  f'light {d["lightest"]["saved_pct"]}% {d["lightest"]["castability"]["verdict"]} '
                  f'({d["seconds"]}s)', flush=True)
        log.flush()


if __name__ == "__main__":
    main()
