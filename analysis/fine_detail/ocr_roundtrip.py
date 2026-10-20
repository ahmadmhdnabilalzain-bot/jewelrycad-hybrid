"""Synthetic OCR round trip (issue #76, coordinator item 3): known text on a flat signet → photo → fit → engrave →
read back off the built mesh, glyph by glyph.

    uv run python analysis/fine_detail/ocr_roundtrip.py

Each case is a one- or two-line inscription drawn on the flat signet table of engine/test_surface_detail.py by
PIL's own TrueType rasteriser (blur, noise, lighting gradient), at a cap height between 0.9 and 1.4 mm, the range
of the bench and designer signets (CB13 1.18–1.51, Stark ≈ 1.0–1.1). Two-line cases are fitted with one shared cap
(surface_detail.fit_words). Results: analysis/fine_detail/out/ocr_roundtrip.json.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import surface_detail as SD  # noqa: E402
import test_fit_words as T  # noqa: E402

# (lines, cap mm); a line is (text, z of its centre in mm, faint)
CASES = [
    ([("LOVE", 0.0, False)], 1.4),
    ([("AMOR", 0.0, False)], 1.1),
    ([("FOREVER", 0.0, False)], 1.1),
    ([("QUEEN", 0.0, False)], 0.9),
    ([("XYZ 0427", 0.0, False)], 1.0),
    ([("J & M", 0.0, False)], 1.4),
    ([("ALWAYS", -1.6, False), ("1985", 1.6, False)], 1.1),
    ([("BEST", -1.6, False), ("FRIENDS", 1.6, True)], 1.1),
    ([("HOUSE", -1.6, True), ("STARK", 1.6, False)], 1.2),
]


def run_case(mesh, lines, cap, seed):
    spec = [(t, z, 110 if faint else T.INK, faint) for t, z, faint in lines]
    gray, pmask = T.photo(mesh, spec, cap=cap, seed=seed)
    face, grid, st = T.setup(mesh, gray, pmask)
    words = T.split_lines(face, grid, st, spec) if len(spec) > 1 else [{"text": spec[0][0], "target": st, "kind": "line"}]
    lays, rep = SD.fit_words(words, grid)
    reads, m = T.round_trip(mesh, face, grid, lays)
    chars = [(a, b) for r in reads for a, b in zip(r["read"], r["expected"]) if b != " "]
    return {"lines": [t for t, *_ in lines], "faint": [t for t, _, f in lines if f], "cap_mm": cap,
            "fitted_cap_mm": [round(la.height, 3) for la in lays], "fit": rep,
            "read": [r["read"] for r in reads], "ok": all(r["ok"] for r in reads),
            "glyphs_right": sum(a == b for a, b in chars), "glyphs": len(chars),
            "glyph_iou_min": min(min(r["glyph_iou"]) for r in reads),
            "stroke_p5_mm": m["stroke"]["stroke_width_mm"]["p5"]}


def main():
    mesh = T.slab()
    rows = []
    for k, (lines, cap) in enumerate(CASES):
        t0 = time.time()
        row = run_case(mesh, lines, cap, seed=k)
        row["seconds"] = round(time.time() - t0, 1)
        print(json.dumps(row), flush=True)
        rows.append(row)
    right, total = sum(r["glyphs_right"] for r in rows), sum(r["glyphs"] for r in rows)
    caps = [abs(h - r["cap_mm"]) for r in rows for h in r["fitted_cap_mm"]]
    summary = {"cases": len(rows), "cases_read_exactly": sum(r["ok"] for r in rows),
               "glyph_accuracy": round(right / total, 4), "glyphs": total,
               "cap_error_mm_max": round(max(caps), 3), "cap_error_mm_mean": round(sum(caps) / len(caps), 3)}
    print(json.dumps(summary))
    out = Path(__file__).resolve().parent / "out" / "ocr_roundtrip.json"
    out.write_text(json.dumps({"summary": summary, "cases": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
