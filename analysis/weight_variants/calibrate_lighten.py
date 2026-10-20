"""Calibration of engine/lighten.py on the training designer STLs (release training-data-v1).

Input: the STLs cleaned by analysis/weight_variants/prepare_data.py (engine/repair.py) into <repaired>/<key>.stl.
For every file and karat (18k / 21k / 22k / 14k): `lighten.versions()`, i.e. the recommended and lightest
versions, each gated by engine/castability.py (a version castability rates worse than the input is never
delivered). Openwork windows only for designs that already have openwork (`lighten.has_openwork` on the type).
Writes <out>/lighten_results.jsonl and, for 18k, <out>/stl/<key>_{rec,light}.stl (for the images).

    uv run python analysis/weight_variants/calibrate_lighten.py <repaired_dir> <out_dir> [keys...]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import lighten as L  # noqa: E402

# the 197 mm link bracelet d_91 needs ~14 GB at the default 30 M voxels: MAX_VOXELS=12e6 runs it in 15 GB
L.RULES["max_voxels"] = float(os.environ.get("MAX_VOXELS", L.RULES["max_voxels"]))
# KARATS=18k runs one karat per process: the sunflower peaks at ~9 GB per karat, and four in one process exceed 15 GB
KARATS = os.environ["KARATS"].split(",") if os.environ.get("KARATS") else list(L.KARATS)

# key → (category for the frame, piece type: the blind photo reading's type; designer-only files by analyst notes)
FILES = {
    "rg154": ("ring", "ring.fashion.motif"), "rg158": ("ring", "ring.fashion.motif"), "rg168": ("ring", "ring.halo"),
    "rg173": ("ring", "ring.bypass"), "rg180": ("ring", "ring.cluster"), "rg188": ("ring", "ring.cluster"),
    "rg190": ("ring", "ring.fashion.wire"), "rg193": ("ring", "ring.fashion.motif"),
    "rg230": ("ring", "ring.fashion.wire"), "ring008": ("ring", "ring.cocktail"),
    "ring021": ("ring", "ring.solitaire"), "rg112": ("ring", "ring.signet"), "fivestone": ("ring", "ring.five_stone"),
    "adcad323": ("ring", "ring.eternity.half"), "stark": ("ring", "ring.signet.mens"), "r46": ("ring", "ring.cocktail"),
    "dragon": ("ring", "ring.signet"), "panther": ("ring", "ring.figurative"),
    "pavedome": ("ring", "ring.cocktail.dome"), "scrollband": ("ring", "ring.band.wide"),
    "sunflower": ("ring", "ring.figurative"), "mermaid": ("ring", "ring.figurative"), "crossrod": ("pendant", "pendant.geometric"),
    "earring122": ("earring", "earring.drop"), "glbr0013": ("bracelet", "bracelet.line.bar_link"),
    "glbr0020": ("bracelet", "bracelet.station"), "glbr0031": ("bracelet", "bracelet.tennis"),
    "gpd0006": ("pendant", "pendant.solitaire"), "neck10010": ("pendant", "pendant.charm.key"),
    # designer files without photos (analysis/A1, A2 notes)
    "d_011": ("ring", "ring.cocktail.filigree"), "d_5_7": ("ring", "ring.dome.lattice"),
    "d_takim6r": ("ring", "ring.filigree"), "d_1kocanli": (None, "pendant.filigree"),
    "d_20": (None, "necklace.station.link"), "d_50": (None, "bracelet.pave_centre"), "d_51": (None, "bracelet.pave_centre"),
    "d_91": ("bracelet", "bracelet.curb_link"), "d_ee1": (None, "bracelet.bangle"), "d_ee2": (None, "bracelet.bangle"),
    "d_takim6": (None, "bracelet.cuff.filigree"),
}


def run(args):
    key, src, out = args
    cat, ptype = FILES[key]
    t0 = time.time()
    try:
        mesh = trimesh.load(src, force="mesh", process=False)
        f = L.prepare(mesh, cat)
        openwork = L.has_openwork(None, ptype)
        rows = []
        for karat in KARATS:
            v = L.versions(None, karat, cat, ptype, field_=f, openwork=openwork)
            rec, light = v["recommended"], v["lightest"]
            if karat == "18k":
                os.makedirs(os.path.join(out, "stl"), exist_ok=True)
                L.to_trimesh(rec.manifold).export(os.path.join(out, "stl", f"{key}_rec.stl"))
                L.to_trimesh(light.manifold).export(os.path.join(out, "stl", f"{key}_light.stl"))
            rows.append({"key": key, "karat": karat, "category": cat, "piece_type": ptype, "frame": f.frame.kind,
                         "openwork": openwork, "bore_r": round(f.frame.radius, 3), "pitch": round(f.pitch, 3),
                         "designer_mm3": round(f.man.volume(), 2), "castability_in": f.verdict_in,
                         "recommended": rec.summary(), "lightest": light.summary()})
        for r in rows:
            r["seconds"] = round(time.time() - t0, 1)
        return rows
    except Exception as e:  # report, never hide
        return [{"key": key, "error": repr(e), "seconds": round(time.time() - t0, 1)}]


def main():
    rep, out = sys.argv[1], sys.argv[2]
    keys = sys.argv[3:] or [k for k in FILES if os.path.exists(os.path.join(rep, k + ".stl"))]
    os.makedirs(out, exist_ok=True)
    done = set()  # (key, karat) already in the results: a re-run resumes per karat
    res = os.path.join(out, "lighten_results.jsonl")
    if os.path.exists(res):
        done = {(r["key"], r["karat"]) for r in map(json.loads, open(res)) if "error" not in r}
    jobs = [(k, os.path.join(rep, k + ".stl"), out) for k in keys if any((k, c) not in done for c in KARATS)]
    with Pool(int(os.environ.get("WORKERS", "3")), maxtasksperchild=1) as pool, open(res, "a") as fh:
        for rows in pool.imap_unordered(run, jobs):
            for r in rows:
                fh.write(json.dumps(r) + "\n")
            fh.flush()
            r = rows[0]
            print(r["key"], r.get("error") or f'{r["designer_mm3"]} → rec {r["recommended"]["volume_mm3"]} '
                  f'light {r["lightest"]["volume_mm3"]} ({r["lightest"]["strategy"]}, '
                  f'{r["lightest"]["checks"].get("castability", {}).get("verdict")}) {r["seconds"]}s', flush=True)


if __name__ == "__main__":
    main()
