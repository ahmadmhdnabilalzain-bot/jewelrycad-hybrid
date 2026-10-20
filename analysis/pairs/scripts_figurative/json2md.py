"""Render analysis/pairs/<id>.json as a short <id>.md (sections 1-8)."""
import json, sys
from pathlib import Path
D = Path(__file__).parents[1]


def fmt(x, ind=''):
    nl = chr(10)
    if isinstance(x, dict):
        return nl.join((f'{ind}- **{k}**:' + nl + fmt(v, ind + '  ')) if isinstance(v, (dict, list)) else f'{ind}- **{k}**: {v}' for k, v in x.items())
    if isinstance(x, list):
        return nl.join((f'{ind}-' + nl + fmt(v, ind + '  ')) if isinstance(v, dict) else f'{ind}- {v}' for v in x)
    return str(x)

for pid in sys.argv[1:]:
    j = json.loads((D / f'{pid}.json').read_text(encoding='utf-8'))
    out = [f'# {pid}', '', f'STL: `{j["stl"]}`  ', f'Photo: `{j["photo_file"]}`  ', f'Scripts/outputs: `analysis/pairs/scripts_figurative/` (`out/{pid}_*`)', '']
    for n, (k, title) in enumerate([('photo', 'Photo'), ('scale_anchoring', 'Scale anchoring'), ('visible_features', 'Visible features'),
                                     ('hidden_construction', 'Hidden construction'), ('photo_vs_stl_differences', 'Photo vs STL'),
                                     ('recipe', 'Recipe'), ('generalisable_rules', 'Generalisable rules'), ('confidence', 'Confidence')], 1):
        out += [f'## {n}. {title}', '']
        if k == 'visible_features':
            out += ['| photo | STL construction | dims (mm) | count |', '|---|---|---|---|']
            for f in j[k]:
                out.append(f'| {f["photo"]} | {f["stl"]} | {"; ".join(f"{a} {b}" for a, b in f.get("dims_mm", {}).items())} | {f.get("count", "")} |')
        else:
            out.append(fmt(j[k]))
        out.append('')
    (D / f'{pid}.md').write_text('\n'.join(out), encoding='utf-8')
    print('wrote', pid)
