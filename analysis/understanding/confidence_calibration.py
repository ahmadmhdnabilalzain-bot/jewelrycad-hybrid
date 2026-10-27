"""Reading-confidence calibration (#337): does the reader's own confidence predict a wrong reading?

Known answers only (no human reviewer, ledger #31):
  - the 29 training pairs, both blind readers (readings.json, readings_r2.json) scored against the designer truth
    in results.json (reader1 / reader2 rows: piece, count, setting);
  - the complex benchmark, reader 2 against the designer reading (results.json complex_agreement rows).
A reading is "wrong" when its piece, count or setting misses (a count with no truth, None, is not a miss).

For each threshold t, a reading with confidence < t is flagged for a re-read. Output: per threshold the flagged
readings, how many of them were wrong (hits), how many right (false alarms), and the wrong readings left
unflagged; the chosen engine/understand.READ_CONFIDENCE_MIN is the threshold reported in
UNDERSTANDING_CALIBRATION.md §13. Writes confidence_calibration.json next to this file.

Run: uv run python analysis/understanding/confidence_calibration.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "engine"))
import understand as U  # noqa: E402

THRESHOLDS = (0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8)


def readings(name):
    d = json.loads((HERE / name).read_text())
    d = d.get("readings", d)
    return {k: v.get("spec", v) for k, v in d.items() if isinstance(v, dict)}


def rows():
    res = json.loads((HERE / "results.json").read_text())
    out = []
    for reader, file in (("reader1", "readings.json"), ("reader2", "readings_r2.json")):
        r = readings(file)
        for x in res[reader]["rows"]:
            if x["pair"] in r:
                wrong = [k for k in ("piece_ok", "count_ok", "settings_ok") if x.get(k) is False]
                out.append({"set": "training", "reader": reader, "id": x["pair"],
                            "confidence": r[x["pair"]].get("confidence"), "wrong": [k[:-3] for k in wrong]})
    r2 = readings("readings_r2.json")
    for x in res["complex_agreement"]["rows"]:
        if x["id"] in r2:
            wrong = [k for k in ("piece", "type", "count", "settings") if x.get(k) is False]
            out.append({"set": "complex", "reader": "reader2", "id": x["id"],
                        "confidence": r2[x["id"]].get("confidence"), "wrong": wrong})
    return [o for o in out if isinstance(o["confidence"], (int, float))]


def sweep(rs):
    table = {}
    for t in THRESHOLDS:
        flagged = [o for o in rs if o["confidence"] < t]
        hits = [o for o in flagged if o["wrong"]]
        missed = [o for o in rs if o["wrong"] and o["confidence"] >= t]
        table[str(t)] = {"flagged": len(flagged), "hits": len(hits), "false_alarms": len(flagged) - len(hits),
                         "wrong_unflagged": len(missed),
                         "flagged_ids": [f"{o['reader']}:{o['id']}" + ("*" if o["wrong"] else "") for o in flagged]}
    return table


def main():
    rs = rows()
    by_set = {s: [o for o in rs if o["set"] == s] for s in ("training", "complex")}
    out = {"threshold": U.READ_CONFIDENCE_MIN, "n": {s: len(v) for s, v in by_set.items()},
           "wrong_share": {s: round(sum(bool(o["wrong"]) for o in v) / max(1, len(v)), 3) for s, v in by_set.items()},
           "sweep": {s: sweep(v) for s, v in by_set.items()}, "rows": rs}
    (HERE / "confidence_calibration.json").write_text(json.dumps(out, indent=1))
    for s, tab in out["sweep"].items():
        print(f"{s}: n={out['n'][s]}, wrong share {out['wrong_share'][s]}")
        for t, x in tab.items():
            print(f"  < {t}: flagged {x['flagged']}, hits {x['hits']}, false alarms {x['false_alarms']}, "
                  f"wrong unflagged {x['wrong_unflagged']}")


if __name__ == "__main__":
    main()
