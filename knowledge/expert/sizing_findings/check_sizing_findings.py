"""Self-check for knowledge/expert/sizing_findings: every row of every CSV has a value, a unit,
what it applies to, a source URL and name, and a confidence; numbers parse; the ring table is
internally consistent. Run: uv run python check_sizing_findings.py (from this folder)."""

import csv
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED = ["value", "unit", "applies_to", "source_url", "source_name", "confidence"]
CONF = {"H", "M", "L"}
NUM = r"-?\d+(?:\.\d+)?"
VALUE_RE = re.compile(rf"^{NUM}(?:\.\.{NUM})?$")
TEXT_UNITS = {"text", "enum", "bool", "letter", "formula"}  # rows whose value is a word, not a number


def check_file(path: Path) -> list[str]:
    errs = []
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return [f"{path.name}: empty"]
    missing = [c for c in REQUIRED if c not in rows[0]]
    if missing:
        return [f"{path.name}: missing columns {missing}"]
    ids = set()
    for i, r in enumerate(rows, start=2):
        where = f"{path.name}:{i}"
        for c in REQUIRED:
            if not (r.get(c) or "").strip():
                errs.append(f"{where}: empty {c}")
        if not (r["source_url"] or "").startswith("http"):
            errs.append(f"{where}: source_url is not a URL: {r['source_url']!r}")
        if r["confidence"] not in CONF:
            errs.append(f"{where}: confidence {r['confidence']!r} not in H/M/L")
        if r["unit"] not in TEXT_UNITS and not VALUE_RE.match(r["value"].strip()):
            errs.append(f"{where}: value {r['value']!r} is not a number or lo..hi range")
        if "id" in r:
            if r["id"] in ids:
                errs.append(f"{where}: duplicate id {r['id']}")
            ids.add(r["id"])
    return errs


def check_ring_table() -> list[str]:
    """US formula, circumference = pi * diameter and the ISO 8653 size must hold on every row."""
    errs = []
    with (HERE / "ring_size_table.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            us = float(r["us_size"])
            d = float(r["inner_diameter_mm"])
            c = float(r["circumference_mm"])
            if abs(d - (11.63 + 0.8128 * us)) > 0.03:
                errs.append(f"ring_size_table US {us}: ID {d} off the US formula")
            if abs(c - math.pi * d) > 0.06:
                errs.append(f"ring_size_table US {us}: circumference {c} != pi*ID")
            if abs(float(r["eu_iso"]) - c) > 0.6:     # ISO 8653: the size is the inner circumference in mm
                errs.append(f"ring_size_table US {us}: EU {r['eu_iso']} is not the circumference {c}")
    return errs


def check_awg() -> list[str]:
    errs = []
    with (HERE / "wire_gauge.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            n = int(r["gauge"])
            d = 0.127 * 92 ** ((36 - n) / 39)
            if abs(float(r["awg_mm"]) - d) > 0.006:
                errs.append(f"wire_gauge {n}: {r['awg_mm']} != {d:.3f} (ASTM B258 formula)")
    return errs


def main() -> int:
    csvs = sorted(HERE.glob("*.csv"))
    assert csvs, "no CSV files found"
    errs = []
    for p in csvs:
        errs += check_file(p)
    errs += check_ring_table() + check_awg()
    for e in errs:
        print("FAIL", e)
    n = sum(1 for p in csvs for _ in p.open(encoding="utf-8")) - len(csvs)
    print(f"{len(csvs)} files, {n} rows, {len(errs)} problems")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
