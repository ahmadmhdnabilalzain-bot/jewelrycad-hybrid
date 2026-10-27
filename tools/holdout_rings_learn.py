"""The blind designer rings (release blind-holdout-v1, holdout_targets.zip) measured exactly as
tools/design_grammar_learn.py measures the training rings, for the track H bar's H3 (#295): the designer range of a
type is the training rings of that archetype PLUS these, each sample compared leave-one-out (never against its own
designer file). The intent itself never reads this file (intent.exemplars reads rings.json only), so the blind
targets stay out of what the engine learns.

usage: uv run python tools/holdout_rings_learn.py --targets data/holdout/targets --out knowledge/design_grammar/holdout_rings.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "tools")]

import design_grammar_learn as G  # noqa: E402
import design_spec as D  # noqa: E402
import recommend  # noqa: E402
import score_phase0 as S0  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default=str(ROOT / "data" / "holdout" / "targets"))
    ap.add_argument("--out", default=str(ROOT / "knowledge" / "design_grammar" / "holdout_rings.json"))
    a = ap.parse_args()
    S0.TARGETS = Path(a.targets)
    readings = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]
    out = {}
    for h, name in S0.TARGET.items():
        spec = D.from_dict(readings[h]["spec"])
        if spec.piece.category != "ring":
            continue
        r = G.measure(S0.load_target(name))
        r = json.loads(json.dumps(r, default=float))
        main_ = spec.main_stone()
        c = None
        if main_ is not None and main_.role == "centre" and main_.size_rel:
            c = recommend.stone_size(main_, r["id_mm"], False)["width"]
        r["spec"] = {"archetype": recommend.archetype(spec, c), "head": spec.head.style if spec.head else None,
                     "type": spec.piece.type, "file": name}
        out[h] = r
        print(h, name, r["spec"]["archetype"], f"head top {r['head']['top_id']:.3f} x ID, bottom W "
              f"{r['bottom']['w_id']:.3f} x ID", flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
