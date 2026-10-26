"""Phase 3b gold gate (#74): designer pieces in the karats customers order, through render.render_job.

The product is always gold (ledger #38/#40: 18k, 21k, 22k, rarely 14k), and complex designs are the bar (ledger
#48: the mermaid ring is the minimum). This set renders the complex training designs (mermaid, crouched panther,
dragon, the pavé panther bracelet centre), a link bracelet, a pendant and an earring in karat gold. It goes
through `render_job`, the same call engine/job.py makes, so the files are the web contract's render_01.png …
Training-data-v1 only, never the blind holdout (analysis/BLIND_HOLDOUT.md).

usage: uv run python analysis/render/gold_gate.py <dir with the designer files> <out dir> [--preset final]
       [--only mermaid,...]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import render as R  # noqa: E402

# GLBR-0020 was tried and dropped: like GLBR-0031/0013 in examples.py it is a layout of cast parts, not a
# catalogue subject (fill 0.08-0.10 on the front and top views).
# design id: (file name(s) under src, gold colour, karat, kind, note)
DESIGNS = {
    "mermaid": ("STL....stl", "yellow", "18k", "ring", "goddess-of-the-sea mermaid ring (ledger #48 minimum)"),
    "panther_ring": ("03.stl", "yellow", "22k", "ring", "crouched full-body panther ring"),
    "dragon": ("dragon.stl", "yellow", "21k", "ring", "dragon signet"),
    "panther_bracelet": ("20.stl", "yellow", "18k", "bracelet", "pavé panther heads bracelet centre, oval link"),
    "ee_bangle": (("EE1.stl", "EE2.stl"), "yellow", "22k", "bracelet",
                  "hinged braided oval bangle, both cast halves in place (sprue runners included)"),
    "pendant10010": ("12#10010P.stl", "yellow", "21k", "pendant", "pendant with bail"),
    "earring_3alola": ("3alola-earning1.stl", "yellow", "22k", "earring", "Gulf drop earring"),
    "rg188": ("1 (188).stl", "rose", "18k", "ring", "7-stone flower cluster (the #79 reference)"),
    "rg154": ("1 (154).stl", "white", "18k", "ring", "geometric open ring, pavé channel"),
    # #296: the blind H1 job's own delivered ring (release phase3-jobs-v3), rendered with the job's stone placements
    "H1": ("H1_ring_*_mm.stl", "yellow", "18k", "ring", "H1 halo engagement ring (engine job, blind)"),
}


def run(src: Path, out: Path, preset: str, only=None, options=R.OPTIONS, views=None) -> list:
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for did, (fname, colour, karat, kind, note) in DESIGNS.items():
        if only and did not in only:
            continue
        names = (fname,) if isinstance(fname, str) else fname
        paths = [next(src.rglob(n), None) for n in names]
        if None in paths:
            print(f"skip {did}: {names} not under {src}")
            continue
        t0 = time.time()
        mesh = trimesh.util.concatenate([trimesh.load(p, force="mesh") for p in paths])
        # an engine job's package carries its stone placements (manifest); designer STLs carry none: #194, a gem in
        # every seat the detector finds. Both render options.
        man = next(paths[0].parent.glob("*_manifest.json"), None)
        gems = R.stones_from_manifest(man) if man else []
        files = R.render_job(mesh, gems, out / did, metal=colour, karat=karat, preset=preset, name=did, kind=kind,
                             stone_material="diamond", options=tuple(options), views=views,
                             invent_stones=not gems)
        summ = json.loads((out / did / "render_report.json").read_text())
        rep = json.loads((out / did / options[0] / "render_report.json").read_text())
        rep["seats"], rep["options"] = summ["seats"], summ["options"]
        rep.update(design=did, file=" + ".join(names), note=note, karat=karat, colour=colour, faces=len(mesh.faces),
                   offered=[f.name for f in files], total_s=round(time.time() - t0, 1))
        (out / did / "render_report.json").write_text(json.dumps(rep, indent=1))
        rows.append(rep)
        print(f"{did:18s} {karat} {colour:6s} catalogue {rep['catalogue']}/{len(rep['views'])} "
              f"gate {rep['gate']['verdict']}  render {rep['render_s']} s", flush=True)
    (out / "results.json").write_text(json.dumps(rows, indent=1))
    (out / "summary.md").write_text(summary(rows))
    return rows


def summary(rows) -> str:
    lines = ["| Design | Kind | Gold | Gate | Views catalogue | Strict | Render s | s / view |",
             "|---|---|---|---|---|---|---|---|"]
    tot = ok = gates = 0
    for r in rows:
        n = len(r["views"])
        strict = sum(v["verdict_strict"] == "catalogue" for v in r["views"])
        tot, ok, gates = tot + n, ok + r["catalogue"], gates + (r["gate"]["verdict"] == "catalogue")
        lines.append(f"| {r['design']} | {r['kind']} | {r['metal_label']} | "
                     f"{'✅' if r['gate']['verdict'] == 'catalogue' else '❌'} | {r['catalogue']}/{n} | {strict}/{n} | "
                     f"{r['render_s']} | {r['render_s'] / max(n, 1):.1f} |")
    lines.append(f"| **all** | | | **{gates}/{len(rows)}** | **{ok}/{tot}** | | | |")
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
    ap.add_argument("--option", choices=R.OPTIONS, help="render one option only (default: both)")
    ap.add_argument("--views", help="comma-separated views (default: every view of the kind)")
    a = ap.parse_args()
    run(Path(a.src), Path(a.out), a.preset, a.only.split(",") if a.only else None,
        (a.option,) if a.option else R.OPTIONS, a.views.split(",") if a.views else None)
