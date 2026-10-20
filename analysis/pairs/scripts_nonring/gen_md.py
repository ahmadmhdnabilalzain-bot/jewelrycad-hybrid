"""Render analysis/pairs/<id>.json -> <id>.md (8 sections). usage: gen_md.py id [id ...]"""
import sys, json, pathlib
P = pathlib.Path(__file__).resolve().parents[1]
def kv(d): return "; ".join(f"{k} {v}" for k, v in d.items())
for pid in sys.argv[1:]:
    d = json.loads((P / f"{pid}.json").read_text(encoding="utf-8")); ph, sa = d["photo"], d["scale_anchoring"]
    L = [f"# {pid}: {d['category']}", "", f"STL `{d['stl_file']}` · photo `{d['photo_file']}` · units {d['units']}", "",
         "## 1. Photo", f"- Viewpoint: {ph['viewpoint']}", f"- Visible: {'; '.join(ph['visible'])}", f"- Occluded / ambiguous: {'; '.join(ph['occluded_or_ambiguous'])}", "",
         "## 2. Scale anchoring", f"- Anchors: {'; '.join(sa['anchors'])}", f"- STL proportions: {kv(sa['stl_proportions'])}", f"- {sa['recovering_mm']}"]
    if "photo_check" in sa: L.append(f"- Photo check: {sa['photo_check']}")
    L += ["", "## 3. Visible features", "| photo | STL construction | key mm | n |", "|---|---|---|---|"]
    L += [f"| {f['photo']} | {f['stl']} | {kv(f['key_mm'])} | {f['count']} |" for f in d["visible_features"]]
    L += ["", "## 4. Hidden construction"] + [f"- **{h['what']}** ({kv(h['numbers'])}): {h['rule']}" for h in d["hidden_construction"]]
    L += ["", "## 5. Photo vs STL"] + [f"- {x}" for x in d["photo_vs_stl_differences"]]
    L += ["", "## 6. Recipe"] + [f"- {x}" for x in d["recipe"]]
    L += ["", "## 7. Generalisable rules"] + [f"- {x}" for x in d["generalisable_rules"]]
    L += ["", "## 8. Confidence"] + [f"- {k}: {v}" for k, v in d["confidence"].items()]
    L += ["", "Conventions checked: " + kv(d["verified_conventions"]), "", f"Metal: {kv(d['metal'])}", ""]
    (P / f"{pid}.md").write_text("\n".join(L), encoding="utf-8"); print("wrote", pid)
