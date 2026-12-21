"""Proof for plan.pack_cluster (W2, H2): the cluster's girdle gaps, shared claws and the quality gate, with the packing
pass and without it (the intent's own layout). 0 Tripo credits: the recorded intents in analysis/design_intent.

    uv run python tools/cluster_pack_proof.py [--keys W2,H2] [--out analysis/track_f/cluster_pack.json]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine")]
warnings.filterwarnings("ignore")


def one(key: str, packed: bool) -> dict:
    from cad import plan as PL
    from cad import quality as Q
    d = json.loads((ROOT / "analysis" / "design_intent" / f"{key}.intent.json").read_text())
    orig = PL.pack_cluster
    if not packed:
        PL.pack_cluster = lambda st, **kw: ([dict(s) for s in st], {})
    t = time.time()
    try:
        asm, rep = PL.build(d, karat=d.get("karat", 18))
    except Exception as e:  # noqa: BLE001 - the build itself failing is a result (H2's intent layout: claws collide)
        return {"key": key, "packed": packed, "build_s": round(time.time() - t, 1), "error": f"{type(e).__name__}: {e}"}
    finally:
        PL.pack_cluster = orig
    cl = next((p for p in asm.parts if p.meta.get("kind") == "cluster"), None)
    st = [{"shape": s.shape, "size_mm": s.size_mm, "position": s.position, "direction": s.direction,
           "x_axis": s.x_axis} for s in (cl.stones if cl else [])]
    O = [PL._girdle_outline(s) for s in st]
    wmin = min((min(s["size_mm"]) for s in st), default=1.0)
    reach = min(PL.CLUSTER_NEIGHBOUR_MM, PL.CLUSTER_NEIGHBOUR_REL * wmin)
    gaps = {}
    for i in range(len(O)):
        for j in range(i + 1, len(O)):
            g = PL._girdle_gap(O[i], O[j])[0]
            if g <= max(reach, 0.6):
                gaps[f"{i}-{j}"] = round(g, 3)
    q = Q.gate_assembly(asm, kind="ring", karat=d.get("karat", 18), expected_stones=len(d["stones"]))
    return {"key": key, "packed": packed, "build_s": round(time.time() - t, 1), "gaps": gaps,
            "gap_min": min(gaps.values(), default=None), "gap_max": max(gaps.values(), default=None),
            "claws": cl.meta.get("claws") if cl else None, "shared_claws": cl.meta.get("shared_claws") if cl else None,
            "bridges": cl.meta.get("bridges") if cl else None, "gate": q["verdict"], "failing": q["failing"],
            "rejects": [Q.reject_text(r) for r in q["rejects"]][:8],
            "stones_check": {k: v for k, v in q["checks"].get("stones", {}).items() if k != "rejects"}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", default="W2,H2")
    ap.add_argument("--out", default=str(ROOT / "analysis" / "track_f" / "cluster_pack.json"))
    a = ap.parse_args()
    rows = []
    for k in a.keys.split(","):
        for packed in (False, True):
            r = one(k, packed)
            print(json.dumps(r, default=str)[:1500], flush=True)
            rows.append(r)
    Path(a.out).write_text(json.dumps(rows, indent=1, default=str))


if __name__ == "__main__":
    main()
