"""Self-check for knowledge/expert/gold_production/.

- Every data CSV has the shared header, unique ids, a real source_url, H/M/L confidence and a source_access tag
  (opened / search-excerpt / derived). Search-excerpt rows backed by a single URL cannot claim H.
- vs_existing.csv: verdict is AGREES / CONFLICTS / NEW and every cited row id exists.
- printer_profiles.yaml: a cited printer row is this machine's (or a software-format row, or named in the note as
  borrowed), and a pixel row's range holds the profile's xy_um.
- engine_defaults.yaml: every row id it cites exists, and each karat's density matches its cited alloy row.
Run: python knowledge/expert/gold_production/validate.py  (exit 1 on any problem)
"""
import csv
import math
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
DATA = ["alloys_gold.csv", "karat_min_dimensions.csv", "hallmarking.csv", "printers.csv",
        "factory_file_requirements.csv"]
HEADER = ["id", "topic", "parameter", "value", "value_min", "value_max", "unit", "applies_to", "condition",
          "source_name", "source_url", "evidence", "confidence", "source_access", "note"]
REQUIRED = ["id", "topic", "parameter", "value", "unit", "applies_to", "source_name", "source_url", "evidence",
            "confidence", "source_access"]
COMPARE = "vs_existing.csv"
COMPARE_HEADER = ["id", "topic", "rule", "gold_production_value", "existing_value", "existing_ref", "verdict",
                  "engine_decision", "row_ids", "note"]
ACCESS = ("opened", "search-excerpt", "derived")
URL = re.compile(r"^https?://[^\s]+\.[^\s]+$")
NUM = re.compile(r"^-?\d+(\.\d+)?$")
ROW_ID = re.compile(r"\b[a-z0-9_]+(?:\.[a-z0-9_\-]+)+\b")


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def check_data(path, ids):
    errors, rows = [], read(path)
    if not rows or rows[0] != HEADER:
        return [f"{path.name}: header must be {','.join(HEADER)}"], {}
    out = {}
    for n, raw in enumerate(rows[1:], start=2):
        if len(raw) != len(HEADER):
            errors.append(f"{path.name}:{n}: {len(raw)} columns, expected {len(HEADER)}")
            continue
        row = dict(zip(HEADER, raw))
        where = f"{path.name}:{n} ({row['id']})"
        errors += [f"{where}: empty {k}" for k in REQUIRED if not row[k].strip()]
        if row["id"] in ids:
            errors.append(f"{where}: duplicate id")
        ids.add(row["id"])
        out[row["id"]] = row
        urls = [u.strip() for u in row["source_url"].split(" | ")]
        errors += [f"{where}: bad source_url {u!r}" for u in urls if not URL.match(u)]
        if row["confidence"] not in ("H", "M", "L"):
            errors.append(f"{where}: confidence must be H/M/L")
        if row["source_access"] not in ACCESS:
            errors.append(f"{where}: source_access must be one of {ACCESS}")
        if row["source_access"] == "search-excerpt" and row["confidence"] == "H" and len(urls) < 2:
            errors.append(f"{where}: a single search-excerpt source cannot be H")
        for k in ("value_min", "value_max"):
            if row[k] and not NUM.match(row[k]):
                errors.append(f"{where}: {k} must be numeric")
        if row["value_min"] and row["value_max"] and float(row["value_min"]) > float(row["value_max"]):
            errors.append(f"{where}: value_min > value_max")
    return errors, out


def check_compare(path, ids):
    errors, rows = [], read(path)
    if not rows or rows[0] != COMPARE_HEADER:
        return [f"{path.name}: header must be {','.join(COMPARE_HEADER)}"], 0
    seen = set()
    for n, raw in enumerate(rows[1:], start=2):
        if len(raw) != len(COMPARE_HEADER):
            errors.append(f"{path.name}:{n}: {len(raw)} columns, expected {len(COMPARE_HEADER)}")
            continue
        row = dict(zip(COMPARE_HEADER, raw))
        where = f"{path.name}:{n} ({row['id']})"
        if row["id"] in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(row["id"])
        if row["verdict"] not in ("AGREES", "CONFLICTS", "NEW"):
            errors.append(f"{where}: verdict must be AGREES/CONFLICTS/NEW")
        for k in ("rule", "existing_ref", "engine_decision", "row_ids"):
            if not row[k].strip():
                errors.append(f"{where}: empty {k}")
        errors += [f"{where}: unknown row id {r}" for r in row["row_ids"].split(";") if r.strip() not in ids]
    return errors, len(rows) - 1


def cited_ids(node):
    """Every string under a `rows:` key in the YAML."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "rows":
                yield from (v if isinstance(v, list) else [v])
            else:
                yield from cited_ids(v)
    elif isinstance(node, list):
        for v in node:
            yield from cited_ids(v)


def check_defaults(data, ids, rows):
    errors = []
    cfg = yaml.safe_load((HERE / "engine_defaults.yaml").read_text(encoding="utf-8"))
    cited = list(cited_ids(cfg))
    errors += [f"engine_defaults.yaml: unknown row id {c}" for c in cited if c not in ids]
    metals = cfg["metals"]
    if cfg["default_metal"] not in metals:
        errors.append("engine_defaults.yaml: default_metal is not in metals")
    for key, m in metals.items():
        src = rows.get(m.get("density_row"))
        if src is None:
            errors.append(f"engine_defaults.yaml: {key} density_row missing or unknown")
        elif abs(float(src["value"]) - float(m["density_g_cm3"])) > 1e-9:
            errors.append(f"engine_defaults.yaml: {key} density {m['density_g_cm3']} != {src['id']} {src['value']}")
    mult = cfg["karat_multipliers"]
    for name, m in cfg["minimums_mm"].items():
        if m.get("kind") not in ("round", "flat") or "by_karat" not in m:
            continue
        for karat, got in m["by_karat"].items():
            f = mult[m["kind"]][karat]
            want = m["floor"] if f == 1 else math.ceil(round(m["floor"] * f / 0.05, 6)) * 0.05
            if abs(got - want) > 1e-6:
                errors.append(f"engine_defaults.yaml: minimums_mm.{name} {karat}k = {got}, floor x mult -> {want:.2f}")
            if got < m["floor"]:
                errors.append(f"engine_defaults.yaml: minimums_mm.{name} {karat}k is below the designer floor")
    return errors, len(cited)


SAME_MACHINE = {"mjp_2500w": ("3ds2500w",)}     # the maker's rows are filed under its own prefix


def check_printers(profiles, rows):
    errors = []
    for key, p in profiles.items():
        own = key.replace("_", "")
        for rid in p["rows"]:
            _, machine, *rest = rid.split(".")
            if key.startswith("generic") or machine == "table" or rest[-1].endswith("_formats") or rid not in rows:
                continue
            m = machine.replace("_", "")
            if not (own.startswith(m) or m.startswith(own) or m in own or m in SAME_MACHINE.get(key, ())) \
                    and rid not in p.get("note", ""):
                errors.append(f"printer_profiles.yaml: {key} cites {rid}, another machine, and its note does not say so")
            low, high = rows[rid]["value_min"], rows[rid]["value_max"]
            if rest == ["xy"] and low and high and not float(low) <= p["xy_um"] <= float(high):
                errors.append(f"printer_profiles.yaml: {key} xy_um {p['xy_um']} is outside {rid} ({low}-{high})")
    return errors


def main():
    errors, ids, rows, total = [], set(), {}, 0
    for name in DATA:
        e, r = check_data(HERE / name, ids)
        errors += e
        rows.update(r)
        total += len(r)
        access = {a: sum(x["source_access"] == a for x in r.values()) for a in ACCESS}
        print(f"{name}: {len(r)} rows  {access}")
    e, n = check_compare(HERE / COMPARE, ids)
    errors += e
    print(f"{COMPARE}: {n} rows")
    e, n = check_defaults(DATA, ids, rows)
    errors += e
    print(f"engine_defaults.yaml: {n} row ids cited")
    profiles = yaml.safe_load((HERE / "printer_profiles.yaml").read_text(encoding="utf-8"))["profiles"]
    errors += [f"printer_profiles.yaml: unknown row id {r}" for r in cited_ids(profiles) if r not in ids]
    errors += check_printers(profiles, rows)
    for e in errors:
        print("ERROR", e)
    print(f"{total} data rows, {len(errors)} errors")
    return 1 if errors or total == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
