"""Render analysis/pairs/<id>.json -> <id>.md (short human view). usage: json2md.py id [id ...]"""
import json, sys
from pathlib import Path
P = Path(__file__).resolve().parents[1]
def fmt(v):
    if isinstance(v, dict):
        return '; '.join(f'{k} {fmt(x)}' for k, x in v.items() if x not in ({}, '', None))
    if isinstance(v, list):
        return ', '.join(map(str, v))
    return str(v)
for pid in sys.argv[1:]:
    j = json.loads((P / f'{pid}.json').read_text(encoding='utf-8'))
    pa, sa = j['photo_analysis'], j['scale_anchoring']
    L = [f'# {pid}: photo → STL', '', f'STL `{fmt(j["stl"])}` · photo `{j["photo"]}`' + (f' · spec: {j["spec_pdf"]}' if 'spec_pdf' in j else ''), '',
         '## 1. Photo', f'- Viewpoint: {pa["viewpoint"]}', f'- Visible: {fmt(pa["visible"])}', f'- Occluded/ambiguous: {fmt(pa["occluded_or_ambiguous"])}', '',
         '## 2. Scale anchoring', f'- Anchor: {sa["anchor"]}', f'- ID {sa["ID_mm"]} mm (US {sa["us_size"]})', f'- Proportions: {fmt(sa["proportions"])}', f'- Recovery: {sa["recovery"]}', '',
         '## 3. Visible features', '| photo | STL construction | mm | n |', '|---|---|---|---|']
    L += [f'| {f["photo"]} | {f["stl"]} | {fmt(f["mm"])} | {f["count"]} |' for f in j['visible_features']]
    L += ['', '## 4. Hidden construction'] + [f'- {h["what"]}' + (f' (rule: {h["rule"]})' if h.get('rule') else '') for h in j['hidden_construction']]
    L += ['', '## 5. Photo vs STL'] + [f'- {d}' for d in j['photo_vs_stl_differences']]
    L += ['', '## 6. Recipe'] + [f'{s}' for s in j['recipe']]
    L += ['', '## 7. Generalisable rules'] + [f'- {r}' for r in j['generalisable_rules']]
    L += ['', '## 8. Confidence'] + [f'- {k}: {v}' for k, v in j['confidence'].items()]
    (P / f'{pid}.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    print('ok', pid)
