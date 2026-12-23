"""Calibrate the design-content check (engine/cad/content.py; analysis/CONTENT_GATE.md): every proven designer file
must pass with its reading, agent 15's plain-band builds must fail. 0 Tripo credits; the blind holdout is never
opened (its photos' readings, H1-H7, are used only for the CAD samples' own builds, never with a holdout STL).

    uv run python -P analysis/content/calibrate.py designer --dir SET47 --out rows.jsonl [--jobs 2]
    uv run python -P analysis/content/calibrate.py mesh NAME=STL[:READING_KEY] ... --out rows.jsonl

SET47: the 47 distinct designer STLs of release training-data-v1 (analysis/QUALITY_GATE.md §2), one folder. Each
file's reading: analysis/understanding/readings.json for the 29 training pairs (FILES below), else
analysis/content/readings_unread.json (the 11 files without a photo). Units fixed as the quality calibration does
(analysis/finish/calibrate.load_designer).
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "analysis" / "finish")]

# designer file -> training pair (analysis/judge_calibration/calibrate.py PAIRS)
FILES = {
    "1 (154).stl": "rg154", "1 (158).stl": "rg158", "1 (168).stl": "rg168", "1 (173).stl": "rg173",
    "1 (180).stl": "rg180", "1 (188).stl": "rg188", "1 (190).stl": "rg190", "1 (193).stl": "rg193",
    "1 (230).stl": "rg230", "Ring008A1.stl": "ring008", "Ring021.stl": "ring021", "Rg112Nf.stl": "rg112",
    "fivestone.stl": "fivestone", "ADCAD-323.stl": "adcad323", "R46__01.stl": "r46", "R46__02.stl": "r46",
    "dragon.stl": "dragon", "mermaid.stl": "mermaid", "03.stl": "panther", "a1.stl": "pavedome",
    "drnGNf.stl": "scrollband", "1.stl": "sunflower", "3alola-earning1__3alola-earning1.stl": "crossrod",
    "3alola-earning1__3alola-earning1-without.stl": "crossrod", "122.stl": "earring122",
    "122_supports.stl": "earring122", "GLBR-0013.stl": "glbr0013", "GLBR-0020.stl": "glbr0020",
    "GLBR-0031.stl": "glbr0031", "GPD-0006.stl": "gpd0006", "12#10010P.stl": "neck10010",
    **{f"stark_{s}.stl": "stark" for s in (175, 185, 195, 205, 215)},
}


# one design in several files: graded as the assembled piece (the reading is of the whole ring; R46 is a plain shank,
# 01, and a filigree basket head, 02, as analysis/judge_calibration/calibrate.py loads it)
ASSEMBLIES = {"R46__01.stl": ("R46__01.stl", "R46__02.stl"), "R46__02.stl": ("R46__01.stl", "R46__02.stl")}


def reading(name):
    if name in FILES:
        r = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]
        return FILES[name], r[FILES[name]]["spec"]
    u = json.loads((ROOT / "analysis" / "content" / "readings_unread.json").read_text())
    if name in u:
        return f"unread:{name}", u[name]["spec"]
    if name.lower().replace(" ", "") in {k.lower().replace(" ", "").replace("ı", "i") for k in u}:
        k = next(k for k in u if k.lower().replace(" ", "").replace("ı", "i") == name.lower().replace(" ", ""))
        return f"unread:{k}", u[k]["spec"]
    return None, None


def load(path):
    import calibrate as FC  # analysis/finish/calibrate.py: the designer units fix
    return FC.load_designer(path)


def row(name, path, key, spec, units=None, mesh=None, stones=None):
    from cad import content as C
    t = time.time()
    try:
        if mesh is None:
            mesh, units = load(path)
        m = C.measures(mesh, ring=C.requirements(spec)["ring"])
        rep = C.check(mesh, stones, spec, measured=m)
        out = {"file": name, "reading": key, "units": units, "faces": len(mesh.faces), "measured": m,
               "needs": rep["needs"], "grades": rep.get("grades"), "pass": rep["pass"], "failing": rep["failing"]}
    except Exception as e:  # one bad file must not stop the sweep
        out = {"file": name, "reading": key, "error": f"{type(e).__name__}: {e}"}
    out["seconds"] = round(time.time() - t, 1)
    return out


def _designer(p):
    name = Path(p).name
    key, spec = reading(name)
    if name in ASSEMBLIES:
        import trimesh
        parts = [load(Path(p).parent / f) for f in ASSEMBLIES[name]]
        r = row(name, p, key, spec, parts[0][1], trimesh.util.concatenate([m for m, _ in parts]))
        return r | {"assembly": list(ASSEMBLIES[name])}
    return row(name, p, key, spec)


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("designer")
    d.add_argument("--dir", required=True)
    d.add_argument("--jobs", type=int, default=1)
    d.add_argument("--out", required=True)
    m = sub.add_parser("mesh")
    m.add_argument("items", nargs="+", help="NAME=STL[:READING_KEY]")
    m.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    done = set()
    if Path(a.out).exists():
        done = {json.loads(line)["file"] for line in open(a.out)}
    with open(a.out, "a") as out:
        if a.cmd == "designer":
            files = sorted(Path(a.dir).glob("*.stl"), key=lambda p: p.stat().st_size)
            with ProcessPoolExecutor(a.jobs) as ex:
                for r in ex.map(_designer, [str(p) for p in files if p.name not in done]):
                    out.write(json.dumps(r) + "\n")
                    out.flush()
                    print(r["file"], r.get("pass"), r.get("measured"), r.get("failing") or r.get("error"), flush=True)
        else:
            import trimesh
            readings = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]
            for it in a.items:
                name, rest = it.split("=", 1)
                path, _, key = rest.partition(":")
                if name in done:
                    continue
                spec = readings[key]["spec"] if key in readings else (reading(key)[1] if key else None)
                r = row(name, path, key, spec, "mm", trimesh.load(path, force="mesh"))
                out.write(json.dumps(r) + "\n")
                out.flush()
                print(r["file"], r.get("pass"), r.get("measured"), r.get("failing") or r.get("error"), flush=True)


if __name__ == "__main__":
    main()
