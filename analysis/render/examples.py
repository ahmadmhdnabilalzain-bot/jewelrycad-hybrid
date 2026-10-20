"""Phase 3b example renders and quality gate (analysis/RENDER_RESULTS.md, release renders-examples-v1).

usage: uv run python analysis/render/examples.py <training_originals dir> <out dir> [--preset final] [--only rg188,...]
       [--turntable rg188] [--frames 36]

Renders designer STLs from release training-data-v1 (never the blind holdout) in several metals, plus one
ring built by the engine itself (seats.py prong head; its gems come from seats.stone_solids), scores every image
with judge.judge_render_quality and writes <out>/results.json and <out>/summary.md.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "analysis" / "export"))
import render as R  # noqa: E402
from export import CUTS, Stone  # noqa: E402

# design id: (file in training_originals, metal, kind, note)
DESIGNS = {
    "rg188": ("1 (188).stl", "gold_rose", "ring", "7-stone flower cluster, bypass shank (seats empty, as delivered)"),
    "fivestone": ("Five-Stone Bar Ring - Ready for printable - 3D Model.stl", "gold_yellow", "ring",
                  "5 x 1.5 mm diamonds placed in the detected seats (as in export-examples-v1)"),
    "rg154": ("1 (154).stl", "gold_white", "ring", "geometric open ring, pavé channel (seats empty)"),
    "rg230": ("1 (230).stl", "silver_925", "ring", "filigree scroll ring with a bezel"),
    "ring021": ("Ring021.stl", "platinum", "ring", "domed openwork ring"),
    "ee_bangle": (("EE1.stl", "EE2.stl"), "gold_yellow", "bracelet",
                  "hinged braided oval bangle, both cast halves in place (designer folder; sprue runners included)"),
    "glbr0031": ("GLBR-0031.stl", "gold_rose", "bracelet", "princess tennis bracelet, cast links laid out flat"),
    "glbr0013": ("GLBR-0013.stl", "gold_white", "bracelet", "mixed-shape station bracelet, cast parts"),
    "pendant10010": ("12#10010P.stl", "gold_yellow", "pendant", "pendant with bail"),
    "gpd0006": ("GPD-0006.stl", "gold_rose", "pendant", "small pendant"),
    "engine_solitaire": (None, "platinum", "ring",
                         "built by the engine: 2 mm band + seats.prong_head 6.5 mm sapphire, 4 prongs"),
}


def fivestone_stones(mesh):
    """Seat detection from analysis/export/fivestone_example.py: 5 x 1.5 mm rounds in the bar."""
    from fivestone_example import D, seat_bottoms
    _, _, girdle, pav = (f * D for f in CUTS["round"])
    return [Stone("round", (D,), (x, 0.0, z + pav + girdle / 2), (0, 0, 1), "bead") for x, z in seat_bottoms(mesh)]


def engine_solitaire():
    """A solitaire made by engine code only: plain US 6.5 band (finger axis Y, export convention) and a
    seats.prong_head on top; the gem solid comes from seats.stone_solids, as the 3DM Stones layer does."""
    import seats as S
    r_in = (11.63 + 0.8128 * 6.5) / 2
    band = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.6, height=2.0, sections=256)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    top = S.frame_at((0, 0, r_in + 1.6), (0, 0, 1))
    head = S.prong_head(6.5, top, n_prongs=4, start_deg=45, sink=0.3)
    metal = S.apply_settings(band, [head])
    gems = S.stone_solids([head])
    stones = [R.stone_from_solid(g, "round", "sapphire") for g in gems]
    return metal, stones


def run(src: Path, out: Path, preset: str, only=None, turntable=None, frames=36):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for did, (fname, metal, kind, note) in DESIGNS.items():
        if only and did not in only:
            continue
        t0 = time.time()
        if fname is None:
            mesh, stones = engine_solitaire()
        else:
            names = (fname,) if isinstance(fname, str) else fname
            paths = [next(src.rglob(n), None) for n in names]
            if None in paths:
                print(f"skip {did}: {names} not found under {src}")
                continue
            mesh = trimesh.util.concatenate([trimesh.load(p, force="mesh") for p in paths])
            stones = fivestone_stones(mesh) if did == "fivestone" else []
        job = R.RenderJob(mesh, stones, metal, kind=kind, preset=preset, name=did,
                          turntable=frames if did == turntable else 0)
        rep = R.render(job, out / did)
        rep.update(design=did, file=(fname if isinstance(fname, str) else " + ".join(fname)) if fname else "engine-built", note=note, total_s=round(time.time() - t0, 1))
        rows.append(rep)
        print(f"{did:18s} {metal:12s} catalogue {rep['catalogue']}/{len(rep['views'])}  render {rep['render_s']} s")
    (out / "results.json").write_text(json.dumps(rows, indent=1))
    (out / "summary.md").write_text(summary(rows))
    return rows


def summary(rows) -> str:
    lines = ["| Design | Kind | Metal | Stones | Gate | Views catalogue | Strict (all 12 criteria) | Render s (views) | s / view |",
             "|---|---|---|---|---|---|---|---|---|"]
    tot = tot_ok = tot_strict = gates = 0
    for r in rows:
        n = len(r["views"])
        strict = sum(v["verdict_strict"] == "catalogue" for v in r["views"])
        tot, tot_ok, tot_strict = tot + n, tot_ok + r["catalogue"], tot_strict + strict
        gate = R.design_verdict(r["views"])["verdict"]
        gates += gate == "catalogue"
        lines.append(f"| {r['design']} | {r['kind']} | {r['metal_label']} | {r['stones']} | "
                     f"{'✅' if gate == 'catalogue' else '❌'} {gate} | {r['catalogue']}/{n} | "
                     f"{strict}/{n} | {r['render_s']} | {r['render_s'] / max(n, 1):.1f} |")
    lines.append(f"| **all** | | | | **{gates}/{len(rows)} designs** | **{tot_ok}/{tot}** | {tot_strict}/{tot} | | |")
    lines += ["", "Failures:", ""]
    for r in rows:
        for v in r["views"]:
            if v["verdict"] != "catalogue":
                lines.append(f"- {r['design']} / {v['view']}: {'; '.join(v['failures'])}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--preset", default="final")
    ap.add_argument("--only")
    ap.add_argument("--turntable")
    ap.add_argument("--frames", type=int, default=36)
    a = ap.parse_args()
    run(Path(a.src), Path(a.out), a.preset, a.only.split(",") if a.only else None, a.turntable, a.frames)
