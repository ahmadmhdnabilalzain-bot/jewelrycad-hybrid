"""Self-check for tools/score_intent.py on synthetic rings (never the sealed targets).

    cd tools && uv run python test_score_intent.py
"""
import json
import sys
import tempfile
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "tools")]
warnings.filterwarnings("ignore", category=RuntimeWarning)

import trimesh  # noqa: E402

import score_intent as SI  # noqa: E402
import score_phase0 as S0  # noqa: E402
from cad import fit as F  # noqa: E402
from cad.types import Ref  # noqa: E402

ID = 17.32


def band(w, t):
    m = trimesh.creation.annulus(ID / 2, ID / 2 + t, w, sections=256)
    m.apply_transform(trimesh.transformations.rotation_matrix(1.5707963, [1, 0, 0]))  # finger axis Z -> Y
    return m


# the "designer" is a 2.4 x 1.6 band; the intent says 2.4 x 1.6 (exact), the sketch is a lumpy 3.6 x 2.6 band
S0.load_target = lambda name: band(2.4, 1.6)  # noqa: E731
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    sk = F.fit(Ref(spec=None, mesh=band(3.6, 2.6), id_mm=ID))
    for h in SI.RINGS:
        (d / f"{h}.intent.json").write_text(json.dumps({"expect": {
            "id_mm": ID, "bottom_w": 2.4, "bottom_t": 1.6, "head_top": 1.6, "head_x": 20.5, "head_y": 2.4, "arms": 1}}))
        (d / f"{h}.fit.json").write_text(json.dumps({"fit": sk.to_dict()}))
    sys.argv = ["score_intent.py", str(d), "--out", str(d / "out")]
    SI.main()
    res = json.loads((d / "out" / "intent_scores.json").read_text())
    r = res["rings"]["H1"]["axes"]
    assert r["bottom_w"]["intent_err"] < 0.05 and r["bottom_w"]["sketch_err"] > 0.3, r["bottom_w"]
    assert r["bottom_t"]["beats_sketch"] is True and r["arms"]["beats_sketch"] == "tie"
    assert res["wins"] >= 8 and (d / "out" / "INTENT_TABLE.md").read_text().count("| H") == 4 * len(SI.AXES)
print("test_score_intent: all checks passed")
