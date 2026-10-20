"""Self-check for the gems/settings knowledge tables.

Every row of every *.csv in this folder must have a numeric `value`, a `unit`, `applies_to`,
an http(s) `source_url`, a `source_name` and a confidence of H, M or L. Ids must be unique,
and value_min <= value <= value_max where those are given.

Run: python check_tables.py   (exit code 1 on any failure)
"""

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED = ["id", "parameter", "applies_to", "value", "unit", "source_name", "source_url", "confidence"]
VERDICTS = {"AGREES", "CONFLICTS", "NEW"}


def num(s):
    return float(s) if s not in ("", None) else None


def check(path):
    errors = []
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return [f"{path.name}: no rows"]
    missing = [c for c in REQUIRED if c not in rows[0]]
    if missing:
        return [f"{path.name}: missing columns {missing}"]
    ids = set()
    for i, r in enumerate(rows, start=2):
        where = f"{path.name}:{i} ({r.get('id')})"
        for c in REQUIRED:
            if not (r.get(c) or "").strip():
                errors.append(f"{where}: empty {c}")
        if r["id"] in ids:
            errors.append(f"{where}: duplicate id")
        ids.add(r["id"])
        try:
            v, lo, hi = num(r["value"]), num(r.get("value_min")), num(r.get("value_max"))
        except ValueError:
            errors.append(f"{where}: non-numeric value/value_min/value_max")
            continue
        if v is not None and lo is not None and v < lo - 1e-9:
            errors.append(f"{where}: value {v} < value_min {lo}")
        if v is not None and hi is not None and v > hi + 1e-9:
            errors.append(f"{where}: value {v} > value_max {hi}")
        if not all(u.strip().startswith(("http://", "https://")) for u in r["source_url"].split(";")):
            errors.append(f"{where}: source_url must be http(s) (';' separates several)")
        if r["confidence"] not in ("H", "M", "L"):
            errors.append(f"{where}: confidence must be H/M/L")
        if "verdict" in r and r["verdict"] not in VERDICTS:
            errors.append(f"{where}: verdict must be one of {sorted(VERDICTS)}")
    return errors


def main():
    files = sorted(HERE.glob("*.csv"))
    errors = []
    total = 0
    for p in files:
        e = check(p)
        errors += e
        with p.open(newline="", encoding="utf-8") as f:
            n = sum(1 for _ in csv.DictReader(f))
        total += n
        print(f"{p.name}: {n} rows, {len(e)} problems")
    for e in errors:
        print("  " + e)
    print(f"{len(files)} tables, {total} rows, {len(errors)} problems")
    return 1 if errors or not files else 0


if __name__ == "__main__":
    sys.exit(main())
