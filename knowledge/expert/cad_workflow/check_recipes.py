"""Self-check for knowledge/expert/cad_workflow/*.yaml.

  * every `src` key resolves in sources.yaml, and internal sources point at files that exist
  * every recipe step's `op` exists in tools.yaml, and every `after` id is an earlier step
  * every parameter that carries a value also carries a src and a known basis
  * every pair named in a recipe has analysis/pairs/<id>.md

Run from anywhere:  uv run --with pyyaml python knowledge/expert/cad_workflow/check_recipes.py
"""
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASIS = {"doc_default", "tutorial_example", "standard", "measured", "engine"}

errors = []
load = lambda name: yaml.safe_load((HERE / name).read_text(encoding="utf-8"))
sources = load("sources.yaml")["sources"]
ops = load("tools.yaml")["ops"]
recipes = load("recipes.yaml")["recipes"]
production = load("production.yaml")

for key, s in sources.items():
    for field in ("title", "url", "kind", "access"):
        if field not in s:
            errors.append(f"sources.{key}: missing {field}")
    if s.get("access") == "internal" and not (ROOT / s["url"]).exists():
        errors.append(f"sources.{key}: internal file {s['url']} does not exist")


def walk(node, where):
    """Check src keys and value/basis pairs anywhere in a YAML tree."""
    if isinstance(node, dict):
        for k in node.get("src", []) if isinstance(node.get("src"), list) else []:
            if k not in sources:
                errors.append(f"{where}: unknown src {k!r}")
        if "fallback_src" in node:
            for k in node["fallback_src"]:
                if k not in sources:
                    errors.append(f"{where}: unknown fallback_src {k!r}")
        if "value" in node and "basis" in node and node["basis"] not in BASIS:
            errors.append(f"{where}: unknown basis {node['basis']!r}")
        for k, v in node.items():
            walk(v, f"{where}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, f"{where}[{i}]")


for name, op in ops.items():
    for field in ("what", "pro_tools", "impl", "module"):
        if field not in op:
            errors.append(f"tools.{name}: missing {field}")
    for pname, p in (op.get("params") or {}).items():
        if isinstance(p, dict) and "value" in p:
            if not p.get("src"):
                errors.append(f"tools.{name}.{pname}: value without src")
            if p.get("basis") not in BASIS:
                errors.append(f"tools.{name}.{pname}: basis {p.get('basis')!r} not in {sorted(BASIS)}")
    walk(op, f"tools.{name}")

for name, r in recipes.items():
    seen = []
    if not r.get("pro_sequence", {}).get("src"):
        errors.append(f"recipes.{name}: pro_sequence has no src")
    for step in r["steps"]:
        sid = step["id"]
        if step["op"] not in ops:
            errors.append(f"recipes.{name}.{sid}: unknown op {step['op']!r}")
        for dep in step.get("after", []):
            if dep not in seen:
                errors.append(f"recipes.{name}.{sid}: after {dep!r} is not an earlier step")
        seen.append(sid)
    for pair in r.get("pairs", []):
        if not (ROOT / "analysis" / "pairs" / f"{pair}.md").exists():
            errors.append(f"recipes.{name}: pair {pair!r} has no analysis/pairs/{pair}.md")
    walk(r, f"recipes.{name}")

walk(production, "production")

if errors:
    print("\n".join(errors))
    sys.exit(f"FAIL: {len(errors)} problem(s)")
print(f"ok: {len(sources)} sources, {len(ops)} ops, {len(recipes)} recipes, "
      f"{sum(len(r['steps']) for r in recipes.values())} steps")
