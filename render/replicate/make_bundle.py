"""A renderer bundle (render/remote.py) of one sample's proof set: tools/proof_sheets.py's preview views in both
options, then the final-preset hero with stones (on by default). The input of the Replicate benchmark
(.github/workflows/replicate_render.yml).

    uv run python render/replicate/make_bundle.py --sample H6 --inputs data/inputs --work data/proof --out H6.zip
    uv run python render/replicate/make_bundle.py --job-dir data/proof/H6 --out H6.zip [--no-final] [--tiny]

--sample builds the job first, as tools/proof_sheets.py does (the cached Tripo sketch and the recorded reading: 0
credits, no render); --job-dir takes a job already built (its delivered STL and *_manifest.json).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "render"), str(ROOT / "tools")]

# --tiny (the $0 verify, render/replicate/verify.py): the same scene, views, options and final hero at a few samples
TINY = {"preview": {"size": 256, "samples": 4}, "final": {"size": 384, "samples": 4}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sample", help="a proof_sheets key (H1, H2, H3, H6, W1, W2, W3): build its job first")
    ap.add_argument("--inputs", default=str(ROOT / "data" / "inputs"))
    ap.add_argument("--work", default=str(ROOT / "data" / "proof"))
    ap.add_argument("--job-dir", help="a built job folder (delivered STL + *_manifest.json)")
    ap.add_argument("--views", default=",".join(("hero", "front", "top")))
    ap.add_argument("--no-final", action="store_true", help="no final-preset hero")
    ap.add_argument("--tiny", action="store_true", help=f"the verify bundle: presets overridden with {TINY}")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    import proof_sheets as PS
    import remote
    if a.job_dir:
        jd = Path(a.job_dir)
    elif a.sample:
        jd = Path(a.work) / a.sample
        if not (jd / "job_report.json").exists():
            PS.run_job(Path(a.inputs), a.sample, jd)
        pend = PS.pending(jd)
        if pend:  # the render time is what is measured: render the build as it stands, and say so
            print(f"[bundle] {a.sample}: compare round pending ({pend['step']}): bundling the build as it is",
                  file=sys.stderr)
    else:
        ap.error("--sample or --job-dir")
    mesh, gems, metal = PS.delivered(jd)
    proof = {"metal": metal, "preview": {"views": a.views.split(","), "options": ["with_stones", "metal_only"]},
             "final_hero": not a.no_final, "sample": a.sample or jd.name}
    out = remote.make_bundle(a.out, mesh, gems, proof=proof, presets=TINY if a.tiny else None)
    print(json.dumps({"bundle": str(out), "faces": len(mesh.faces), "stones": len(gems), "metal": metal,
                      "views": proof["preview"]["views"], "final_hero": proof["final_hero"], "tiny": a.tiny}))
    return out


if __name__ == "__main__":
    main()
