"""Self-check for knowledge/expert/design_vocabulary/*.yaml.

Checks that every file parses, every cited source id resolves, every taxonomy/technique/brand item
cites at least one source, and every id used in pairs_map.yaml exists (and the pair exists in
analysis/pairs/). Run: uv run --with pyyaml python knowledge/expert/design_vocabulary/check_vocabulary.py
"""

import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PAIRS_DIR = HERE.parents[2] / "analysis" / "pairs"
ACCESS = {"snippet", "repo", "gk"}
TIERS = {"A", "B", "C"}


def load(name):
    with open(HERE / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def cited(node, path=""):
    """Yield (path, source_id) for every `sources: [...]` list in the tree."""
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{path}.{k}" if path else str(k)
            if k == "sources" and isinstance(v, list):
                for s in v:
                    yield p, s
            else:
                yield from cited(v, p)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from cited(v, f"{path}[{i}]")


def main():
    errors = []
    sources_file = load("sources.yaml")
    taxonomy = load("taxonomy.yaml")
    techniques = load("techniques.yaml")
    proportions = load("proportions.yaml")
    grammar = load("variation_grammar.yaml")
    brands = load("brand_markers.yaml")
    craft = load("design_craft.yaml")
    pairs = load("pairs_map.yaml")

    registry = dict(sources_file["sources"])
    for sid, s in brands["sources"].items():
        if sid in registry:
            errors.append(f"duplicate source id {sid}")
        registry[sid] = s
    for sid, s in registry.items():
        if s.get("access") not in ACCESS:
            errors.append(f"source {sid}: access must be one of {ACCESS}")
        if s.get("tier") not in TIERS:
            errors.append(f"source {sid}: tier must be one of {TIERS}")
        if s.get("access") != "gk" and not s.get("url"):
            errors.append(f"source {sid}: url missing")

    # every citation resolves
    docs = {"taxonomy": taxonomy, "techniques": techniques, "proportions": proportions,
            "variation_grammar": grammar, "brand_markers": {"markers": brands["markers"],
            "generic_forms": brands["generic_forms"]}, "pairs_map": pairs, "design_craft": craft}
    n_cites = 0
    used = set()
    for name, doc in docs.items():
        for path, sid in cited(doc):
            n_cites += 1
            used.add(sid)
            if sid not in registry:
                errors.append(f"{name}:{path}: unknown source '{sid}'")

    # every item has at least one source
    tax_sections = ["piece_types", "bench_kinds", "profiles", "shanks", "heads", "galleries", "chains", "bails", "findings"]
    ids = {}
    for sec in tax_sections:
        for iid, item in taxonomy[sec].items():
            if isinstance(item, dict) and ("name" in item or "text" in item) and not item.get("sources"):
                errors.append(f"taxonomy.{sec}.{iid}: no sources")
            if "." in iid:
                ids[iid] = sec
    for sec in ["techniques", "motifs", "styles"]:
        for iid, item in techniques[sec].items():
            if not item.get("sources"):
                errors.append(f"techniques.{sec}.{iid}: no sources")
            ids[iid] = sec
    for iid, item in brands["markers"].items():
        if not item.get("sources"):
            errors.append(f"brand_markers.{iid}: no sources")
        if item.get("ceiling") not in {"info", "low", "medium", "high"}:
            errors.append(f"brand_markers.{iid}: bad ceiling")
        for pt in item.get("piece_types", []):
            if ids.get(pt) != "piece_types":
                errors.append(f"brand_markers.{iid}: unknown piece_type {pt}")

    for iid, item in craft.items():
        if not item.get("text") or not item.get("sources"):
            errors.append(f"design_craft.{iid}: needs text and sources")

    # parent links
    for iid, item in taxonomy["piece_types"].items():
        if "parent" in item and item["parent"] not in taxonomy["piece_types"]:
            errors.append(f"piece_types.{iid}: unknown parent {item['parent']}")

    # variation grammar examples refer to real markers
    for ex in grammar["examples"]:
        fam = ex["family"]
        if not fam.startswith("designer.") and fam not in brands["markers"]:
            errors.append(f"variation_grammar example: unknown family {fam}")

    # pairs map
    expected_sec = {"piece_type": "piece_types", "shank": "shanks", "head": "heads", "gallery": "galleries",
                    "bail": "bails", "chain": "chains"}
    seen = set()
    for p in pairs["pairs"]:
        pid = p["pair"]
        seen.add(pid)
        if not (PAIRS_DIR / f"{pid}.json").exists():
            errors.append(f"pairs_map: {pid}.json not found in analysis/pairs")
        for key, sec in expected_sec.items():
            if key in p and ids.get(p[key]) != sec:
                errors.append(f"pairs_map {pid}: {key} '{p[key]}' not in taxonomy.{sec}")
        for f in p.get("findings", []):
            if ids.get(f) != "findings":
                errors.append(f"pairs_map {pid}: finding '{f}' unknown")
        for t in p.get("techniques", []):
            if ids.get(t) not in {"techniques", "motifs"}:
                errors.append(f"pairs_map {pid}: technique '{t}' unknown")
        for s in p.get("style", []):
            if ids.get(s) != "styles":
                errors.append(f"pairs_map {pid}: style '{s}' unknown")
        for b in p.get("brand_flags", []):
            if b not in brands["markers"]:
                errors.append(f"pairs_map {pid}: brand flag '{b}' unknown")
    on_disk = {f.stem for f in PAIRS_DIR.glob("*.json")}
    for missing in sorted(on_disk - seen):
        errors.append(f"pairs_map: decoded pair {missing} is not mapped")

    unused = sorted(set(registry) - used)
    print(f"sources: {len(registry)} registered, {n_cites} citations, {len(unused)} unused")
    print(f"taxonomy ids: {len(ids)}, brand markers: {len(brands['markers'])}, pairs mapped: {len(seen)}")
    if unused:
        print("unused sources (ok, informational):", ", ".join(unused))
    if errors:
        print(f"FAIL: {len(errors)} problem(s)")
        for e in errors:
            print("  -", e)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
