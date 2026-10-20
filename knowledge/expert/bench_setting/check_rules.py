"""Self-check for the bench-setting knowledge tables.

Every row of every rules_*.csv must have: a unique id, a rule, a numeric value (min <= value <= max
when given), a unit, CAD/BENCH/BOTH, an http(s) source_url, a source_title, an author and a year,
confidence H/M/L, and a verdict AGREES/CONFLICTS/NEW (AGREES and CONFLICTS also name what they were
compared with). No source may come from a known pirate-book host. Every rule id cited in
engine_defaults.yaml must exist.

Run: python check_rules.py   (exit code 1 on any failure)
"""

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED = ["id", "rule", "parameter", "value", "unit", "cad_or_bench", "source_url", "source_title",
            "author", "year", "confidence", "verdict", "engine_rule"]
PIRATE_HOSTS = ("oceanofpdf", "pdfcoffee", "dokumen.pub", "vdoc.pub", "epdf.", "libgen", "z-lib",
                "scribd.com", "pdfdrive", "annas-archive")


def num(s):
    return float(s) if s.strip() else None


def check_csv(path, ids):
    errors = []
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return [f"{path.name}: no rows"]
    missing = [c for c in REQUIRED if c not in rows[0]]
    if missing:
        return [f"{path.name}: missing columns {missing}"]
    for i, r in enumerate(rows, start=2):
        where = f"{path.name}:{i} ({r['id']})"
        for c in REQUIRED:
            if not (r[c] or "").strip():
                errors.append(f"{where}: empty {c}")
        if r["id"] in ids:
            errors.append(f"{where}: duplicate id")
        ids.add(r["id"])
        try:
            v, lo, hi = num(r["value"]), num(r["value_min"]), num(r["value_max"])
            if lo is not None and v < lo or hi is not None and v > hi:
                errors.append(f"{where}: value {v} outside [{lo}, {hi}]")
        except (ValueError, AttributeError):
            errors.append(f"{where}: non-numeric value/min/max")
        if r["cad_or_bench"] not in ("CAD", "BENCH", "BOTH"):
            errors.append(f"{where}: cad_or_bench {r['cad_or_bench']!r}")
        if r["confidence"] not in ("H", "M", "L"):
            errors.append(f"{where}: confidence {r['confidence']!r}")
        if r["verdict"] not in ("AGREES", "CONFLICTS", "NEW"):
            errors.append(f"{where}: verdict {r['verdict']!r}")
        if r["verdict"] in ("AGREES", "CONFLICTS") and not r["compared_with"].strip():
            errors.append(f"{where}: {r['verdict']} without compared_with")
        url = r["source_url"].lower()
        if not url.startswith(("http://", "https://")):
            errors.append(f"{where}: source_url not http(s)")
        if any(h in url for h in PIRATE_HOSTS):
            errors.append(f"{where}: source from a pirate-book host")
    return errors


def main():
    ids, errors, n = set(), [], 0
    files = sorted(HERE.glob("rules_*.csv"))
    if not files:
        errors.append("no rules_*.csv files")
    for p in files:
        errors += check_csv(p, ids)
    n = len(ids)
    cited = set(re.findall(r"\b(?:PR|BZ|PV|CD)-\d{3}\b", (HERE / "engine_defaults.yaml").read_text(encoding="utf-8")))
    for c in sorted(cited - ids):
        errors.append(f"engine_defaults.yaml cites unknown rule {c}")
    for e in errors:
        print("FAIL", e)
    print(f"{len(files)} files, {n} rules, {len(cited)} ids cited in engine_defaults.yaml, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
