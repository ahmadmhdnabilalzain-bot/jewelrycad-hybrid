"""Track K, K1: the repo's geometry judge (engine/judge.py geometry_features + compare_features: silhouettes,
the D2 shape distribution, proportions, symmetry, openwork) on each designer / engine pair, both posed alike.

    python analysis/track_k/judge_pairs.py OUT.json name designer.stl engine.stl [name designer.stl engine.stl ...]
"""
import json
import sys
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import judge as J  # noqa: E402


def main(out, args):
    res = {}
    for i in range(0, len(args), 3):
        name, a, b = args[i:i + 3]
        fa = J.geometry_features(trimesh.load(a, force="mesh"))
        fb = J.geometry_features(trimesh.load(b, force="mesh"))
        m = J.compare_features(fb, fa)
        res[name] = {"verdict": m.verdict, "score": m.score, "scores": m.scores, "notes": m.notes,
                     "piece_class": [fa.piece_class, fb.piece_class]}
        print(name, res[name])
    Path(out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
