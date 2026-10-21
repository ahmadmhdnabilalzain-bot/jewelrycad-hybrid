"""Issue #173: why derived counts of large pavé fields overshot 1.6–4.7× in blind rounds v4 and v5.

Rebuilds every large-field miss (V13, V20, V24, W04, W09, W14, W17) and the square-on control W24 from its sealed
seed (blind_v4_cases.json / blind_v5_cases.json), lays the true field with seats.py's own layout (as
synth.Builder.pave_cyl / pave_flat build it), and derives the count four ways:
  exact        true extents, true melee size            -> is the pitch MODEL right?
  read ext     the reader's extents, true melee size     -> extent reading error alone
  read size    true extents, the reader's melee size     -> melee size reading error alone
  read         the reader's extents and size (rule 12, what the engine scored)
Counts are per field (a ring with pavé shoulders has 2 identical fields; the truth sums them).
Run: uv run python analysis/understanding/pave_errors.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "engine"))
import seats as S  # noqa: E402
import shank as SH  # noqa: E402
import stone_count as SC  # noqa: E402
import synth  # noqa: E402
import understand as U  # noqa: E402

CASES = {4: ["V24", "V13", "V20"], 5: ["W04", "W09", "W14", "W17", "W24"]}


def true_field(case: dict) -> dict:
    """Stone size, patch, layout, count and edge-to-edge extent of ONE pavé field of a synth case."""
    p = synth.sample_params(case)
    d = p["pave"]["stone_d"]
    if case["pave"] == "pave.cylindrical":
        id_mm = p.get("id_mm") or SH.ring_size_to_id(us=p["us"])
        u = math.radians(p["pave"]["arc_deg"]) * (id_mm / 2 + p["shank"]["thickness_bottom"])
        if case["piece"] == "piece.bangle":
            u = min(u, 40.0)
        v = p["shank"]["width_bottom"] - 0.5
        fields = 2 if case.get("head") else 1
    else:
        h = p["head"]
        u, v, fields, id_mm = h["table_l"] - 1.2, h["table_w"] - 1.2, 1, None
    rail = v < S.pave_pitch(d) * (1 + math.sqrt(3) / 2)
    stones = S._rail_layout(d, u)[0] if rail else S._hex_layout(d, u, v, d / 2)[0]
    a = np.array(stones)
    rows = len({round(float(y), 6) for y in a[:, 1]})
    return {"d": d, "id_mm": id_mm, "layout": "rail" if rail else "hex", "n": len(stones), "fields": fields,
            "rows": rows, "per_row": len(stones) // rows,
            "ext": (float(np.ptp(a[:, 0])) + d, float(np.ptp(a[:, 1])) + d)}


def count(ext, d, rows=None):
    return SC.row_count(ext[0], d) if len(ext) == 1 or rows == 1 else SC.field_count(ext[0], ext[1], d, rows=rows)


def main():
    out = []
    print("| case | layout | d true / read | rows × per row | extent true / read (mm) | true | exact | read ext "
          "| read size | read |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for rnd, ids in CASES.items():
        readings = json.loads((HERE / f"readings_v{rnd}.json").read_text())["readings"]
        sealed = {c["id"]: c for c in json.loads((HERE / f"blind_v{rnd}_cases.json").read_text())["cases"]}
        for cid in ids:
            t = true_field(sealed[cid])
            g = next(x for x in U.parse_spec(readings[cid]["spec"]).stones if x.field_rel)
            ref, dr = SC._ref_mm(g), SC.stone_mm(g)
            rext = tuple(x * ref for x in g.field_rel[:2])
            row = {"case": cid, **t, "d_read": round(dr, 3), "ext_read": rext,
                   "exact": count(t["ext"], t["d"]), "read_ext": count(rext, t["d"]),
                   "read_size": count(t["ext"], dr), "read": count(rext, dr)}
            out.append(row)
            print(f"| {cid} | {t['layout']} | {t['d']:.2f} / {dr:.2f} | {t['rows']} × {t['per_row']} "
                  f"| {t['ext'][0]:.1f}×{t['ext'][1]:.1f} / {rext[0]:.1f}×{rext[1]:.1f} | {t['n']} | {row['exact']} "
                  f"| {row['read_ext']} | {row['read_size']} | {row['read']} |")
    return out


if __name__ == "__main__":
    main()
