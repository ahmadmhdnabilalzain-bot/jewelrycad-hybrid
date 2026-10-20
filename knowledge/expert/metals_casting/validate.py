"""Schema check for knowledge/expert/metals_casting/*.csv.

Every row must carry value, unit, applies_to, source_url, source_name and confidence.
Run: python knowledge/expert/metals_casting/validate.py  (exit 1 on any problem)
"""
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEADER = ["id", "topic", "parameter", "value", "value_min", "value_max", "unit", "applies_to", "condition",
          "source_name", "source_url", "evidence", "confidence", "note"]
REQUIRED = ["id", "parameter", "value", "unit", "applies_to", "source_name", "source_url", "confidence"]
# vs_designer_files.csv compares a source rule with our measured files; its source is the web rule it cites
COMPARE_HEADER = ["id", "topic", "rule", "value", "unit", "applies_to", "designer_value", "designer_ref",
                  "verdict", "engine_decision", "source_name", "source_url", "confidence", "note"]
COMPARE_REQUIRED = ["id", "rule", "value", "unit", "applies_to", "designer_ref", "verdict", "engine_decision",
                    "source_name", "source_url", "confidence"]
URL = re.compile(r"^https?://[^\s]+\.[^\s]+$")
NUM = re.compile(r"^-?\d+(\.\d+)?$")


def check(path, header, required):
    errors, ids = [], set()
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != header:
        return [f"{path.name}: header must be {','.join(header)}"], 0
    for n, raw in enumerate(rows[1:], start=2):
        if len(raw) != len(header):
            errors.append(f"{path.name}:{n}: {len(raw)} columns, expected {len(header)}")
            continue
        row = dict(zip(header, raw))
        where = f"{path.name}:{n} ({row['id']})"
        for k in required:
            if not row[k].strip():
                errors.append(f"{where}: empty {k}")
        if row["id"] in ids:
            errors.append(f"{where}: duplicate id")
        ids.add(row["id"])
        for url in row["source_url"].split(" | "):
            if not URL.match(url.strip()):
                errors.append(f"{where}: bad source_url {url!r}")
        if row["confidence"] not in ("H", "M", "L"):
            errors.append(f"{where}: confidence must be H/M/L")
        for k in ("value_min", "value_max"):
            if k in row and row[k] and not NUM.match(row[k]):
                errors.append(f"{where}: {k} must be numeric")
        if row.get("value_min") and row.get("value_max") and float(row["value_min"]) > float(row["value_max"]):
            errors.append(f"{where}: value_min > value_max")
        if "verdict" in row and row["verdict"] not in ("AGREES", "CONFLICTS", "NEW"):
            errors.append(f"{where}: verdict must be AGREES/CONFLICTS/NEW")
    return errors, len(rows) - 1


def main():
    errors, total = [], 0
    for path in sorted(HERE.glob("*.csv")):
        if path.name == "vs_designer_files.csv":
            e, n = check(path, COMPARE_HEADER, COMPARE_REQUIRED)
        else:
            e, n = check(path, HEADER, REQUIRED)
        errors += e
        total += n
        print(f"{path.name}: {n} rows")
    for e in errors:
        print("ERROR", e)
    print(f"{total} rows, {len(errors)} errors")
    return 1 if errors or total == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
