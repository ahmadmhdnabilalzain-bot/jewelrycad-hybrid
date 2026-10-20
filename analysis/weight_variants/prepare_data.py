"""Clean the training designer STLs (release training-data-v1) with engine/repair.py for the weight calibration.

<data_dir> holds designer/ originals/ extracted/ (the unzipped training zips; the mermaid .rar unpacked with
unar into extracted/goddess-of-the-sea/.../rar_out/), the same layout as analysis/castability/calibrate.py.
Writes <out_dir>/<key>.stl and <out_dir>/repair.jsonl. Never touches the blind holdout.

    uv run python analysis/weight_variants/prepare_data.py <data_dir> <out_dir> [keys...]
"""
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "..", "engine")

# key → source STL(s) relative to <data_dir> (glob patterns; several = parts of one piece, e.g. R46 shank + head)
SOURCES = {
    "rg154": ["originals/1 (154).stl"], "rg158": ["originals/1 (158).stl"], "rg168": ["originals/1 (168).stl"],
    "rg173": ["originals/1 (173).stl"], "rg180": ["originals/1 (180).stl"], "rg188": ["originals/1 (188).stl"],
    "rg190": ["originals/1 (190).stl"], "rg193": ["originals/1 (193).stl"], "rg230": ["originals/1 (230).stl"],
    "ring008": ["originals/Ring008A1.stl"], "ring021": ["originals/Ring021.stl"], "rg112": ["originals/Rg112Nf.stl"],
    "fivestone": ["extracted/14k-gold-five-stone*/**/Five-Stone Bar Ring - Ready for printable - 3D Model.stl"],
    "adcad323": ["extracted/emerald-cut*/**/ADCAD-323.stl"],
    "stark": ["extracted/dog-necklet*/**/Ring_StarkHouse_195.stl"],
    "r46": ["extracted/R46/01.stl", "extracted/R46/02.stl"],
    "dragon": ["originals/dragon.stl"], "panther": ["originals/03.stl"], "pavedome": ["originals/a1.stl"],
    "scrollband": ["originals/drnGNf.stl"], "sunflower": ["originals/1.stl"],
    "mermaid": ["extracted/goddess-of-the-sea/**/rar_out/*.stl"],
    "crossrod": ["extracted/3alola-earning1/3alola-earning1.stl"],
    "earring122": ["extracted/turkish-earring*/**/122.stl"],
    "glbr0013": ["originals/GLBR-0013.stl"], "glbr0020": ["originals/GLBR-0020.stl"],
    "glbr0031": ["originals/GLBR-0031.stl"], "gpd0006": ["originals/GPD-0006.stl"],
    "neck10010": ["originals/12#10010P.stl"],
    # designer files without photos
    "d_011": ["designer/011.stl"], "d_5_7": ["designer/5 (7).stl"], "d_takim6r": ["designer/TAKIM 6 R.stl"],
    "d_1kocanli": ["designer/1 KOCANLi.stl"], "d_20": ["designer/20.stl"], "d_50": ["designer/50.stl"],
    "d_51": ["designer/51.stl"], "d_91": ["designer/91.stl"], "d_ee1": ["designer/EE1.stl"],
    "d_ee2": ["designer/EE2.stl"], "d_takim6": ["designer/TAKIM 6.stl"],
}

CODE = """
import sys, json, trimesh
sys.path.insert(0, {engine!r})
import repair as R
parts = [R.load_mesh(p) for p in {paths!r}]
m = parts[0]
if len(parts) > 1:
    c = trimesh.util.concatenate(parts)
    m = trimesh.Trimesh(c.vertices, c.faces, process=False)
scale = parts[0].metadata.get('unit_scale', 1.0)
fixed, rep = R.repair(m, floor=False)
fixed.export({out!r})
rep['unit_scale'] = scale
print(json.dumps(rep, default=str))
"""


# Fallback when engine/repair.py crashes on a file (manifold3d segfaults on some open inputs, e.g. the panther 03):
# castability.py's repair-lite (seam welding at 0.1/1/5 µm, hole capping, union), as in CASTABILITY_CALIBRATION.
CODE_LITE = """
import sys, json, numpy as np, trimesh
sys.path.insert(0, {engine!r})
import castability as C
tris = np.concatenate([C.read_triangles(p) for p in {paths!r}])
prep = C.prepare(tris)
if not prep['ok']:
    raise SystemExit(prep['reason'])
U = prep['solid']
m = U.to_mesh()
trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False).export({out!r})
print(json.dumps({{'path': 'castability repair-lite (repair.py crashed)', 'volume_mm3': round(U.volume(), 3),
                  'shells_out': len(U.decompose()), 'seconds': prep.get('prepare_s'), 'units': prep['units']}}))
"""


def resolve(data, pats):
    out = []
    for p in pats:
        hits = sorted(glob.glob(os.path.join(data, p), recursive=True))
        if not hits:
            raise FileNotFoundError(p)
        out.append(hits[0])
    return out


def main():
    data, out = sys.argv[1], sys.argv[2]
    keys = sys.argv[3:] or list(SOURCES)
    os.makedirs(out, exist_ok=True)
    log = open(os.path.join(out, "repair.jsonl"), "a")
    for key in keys:
        dst = os.path.join(out, key + ".stl")
        if os.path.exists(dst):
            continue
        paths = resolve(data, SOURCES[key])
        code = CODE.format(engine=os.path.abspath(ENGINE), paths=paths, out=dst)
        r = subprocess.run([sys.executable, "-I", "-W", "ignore", "-c", code], capture_output=True, text=True)
        if r.returncode:
            code = CODE_LITE.format(engine=os.path.abspath(ENGINE), paths=paths, out=dst)
            r = subprocess.run([sys.executable, "-I", "-W", "ignore", "-c", code], capture_output=True, text=True)
        if r.returncode:
            rep = {"error": (r.stderr.strip().splitlines() or [f"rc={r.returncode}"])[-1]}
        else:
            rep = json.loads(r.stdout.strip().splitlines()[-1])
        rep.update(key=key, sources=[os.path.relpath(p, data) for p in paths])
        log.write(json.dumps(rep) + "\n")
        log.flush()
        print(key, rep.get("error") or f'{rep["volume_mm3"]} mm3, {rep["shells_out"]} bodies, '
              f'{rep["path"]}, {rep["seconds"]}s', flush=True)


if __name__ == "__main__":
    main()
