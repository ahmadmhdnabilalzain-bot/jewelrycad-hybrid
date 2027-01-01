"""The page a gold factory reads first: what it is, what each version weighs, which machines can make it, what to watch.

    page(piece, standard, lightweight, why_no_lightweight, notes)  ->  markdown

Everything on it was measured on the written files (bench.versions, bench.machines); nothing is worded stronger here than
it was found there.
"""
from __future__ import annotations

import stone_policy
from bench import finish, machines
from bench import versions as versions_


def _weights(versions: dict[str, dict]) -> list[str]:
    rows = ['| | cast, gold only | bought parts, gold | after polishing (estimate) | gold to melt (estimate) | with stones |', '|---|---|---|---|---|---|']
    for name, rep in versions.items():
        w = rep['weight']
        low, high = w['polished_g_range']
        rows.append(f'| {name} | **{w["cast_g"]:.2f} g** | {w.get("bought_g", 0.0):.2f} g | {low:.2f} to {high:.2f} g | {w["melt_g"][0]:.1f} to '
                    f'{w["melt_g"][1]:.1f} g | {w["total_g"]:.2f} g |')
    return rows


def _answers(found: dict[str, dict], label, usable=None) -> list[str]:
    """usable: the machines that count when a `yes` of their own is not enough (machines.usable_printers)."""
    said = [n for n, a in found.items() if a['answer'] == 'yes']
    yes = [label(n) for n in said if usable is None or n in usable]
    wasted = [label(n) for n in said if usable is not None and n not in usable]
    no = [f'- {label(n)}: {"; ".join(a["why"])}' for n, a in found.items() if a['answer'] == 'no']
    return ['Can make it: ' + (', '.join(yes) or 'none of the machines we know') + '.',
            *(['', f'Prints it, but its pattern does not fill in casting, so do not use it: {", ".join(wasted)}.'] if wasted else []),
            *(['', 'Cannot:', *no] if no else [])]


def machines_said(table: dict) -> list[str]:
    printers_known = machines.pattern_machines()
    casters = {m['id']: f'{m["maker"].split(" (")[0]} {m["model"]}' for m in machines.casting_data()['machines']}
    out = ['### Printing the pattern', '', *_answers(table['printers'], lambda n: printers_known[n]['label'],
                                                       machines.usable_printers(table)), '',
           '### Casting', '', *_answers(table['casters'], casters.get)]
    for pattern, a in table['casting_process'].items():
        out += [f'- {pattern} pattern: ' + ('fills' if a['answer'] == 'yes' else 'does NOT fill')
                + ''.join(f'; {x}' for x in (*a['why'], *a.get('risks', ())))]
    unknown = sorted({f'{casters[n]}: {u}' for n, a in table['casters'].items() for u in a['unknown'] if 'flask' in u})
    return [*out, *(['', 'Not published by the maker: ' + '; '.join(unknown) + '.'] if unknown else [])]


def _stones(plan: dict, order) -> list[str]:
    if not plan['stone_type']:
        return []
    way = 'BEFORE casting, in the printed pattern' if plan['cast_in_place'] else 'AFTER casting, by the setter'
    schedule = [f'- {k.replace("_", " ")}: {v}' for k, v in (plan['casting'] or {}).items() if not isinstance(v, list)]
    table = [f'| {r["count"]} | {r["kind"]} | {r["shape"]} {" x ".join(f"{d:g}" for d in r["size_mm"])} | {r["setting"]} | '
             f'{r["tool"]} | {r["heat"]} |' for r in plan['rows']]
    return ['', '## Stones', '', f'{stone_policy.STONE_TYPES[order.stone]["name"]} unless the table names another '
            f'kind. Set {way}.', '', '| How many | Stone | Cut, mm | Setting | Tool | Heat |', '|---|---|---|---|---|---|',
            *table, '', *(f'{i}. {step}' for i, step in enumerate(plan['steps'], 1)),
            *(['', *schedule] if schedule else []), '', *(f'- {n}' for n in plan['notes'])]


def _after_casting(piece) -> list[str]:
    """What the workshop lays in or plates once the casting is polished."""
    rows = [f'- {name.replace("_", " ")}: {len(m)} area(s), {sum(i["area_mm2"] for i in m):.0f} mm2, about '
            f'{max(i["depth"] for i in m):.2f} mm deep, laid in after polishing (3DM layer Inlays, not in the STL)'
            for name, m in _grouped((i['material'], i) for _, _, i in finish.fill_table(piece.fills)).items()]
    rows += [f'- {line}' for line in finish.plating_lines(piece.plated)]
    return ['', '## After casting', '', *rows] if rows else []


def _grouped(pairs) -> dict:
    out: dict = {}
    for name, thing in pairs:
        out.setdefault(name, []).append(thing)
    return out


def page(piece, standard: dict, lightweight: dict | None, why_not: str | None, notes: str, changed: list = ()) -> str:
    order, versions = piece.order, {'standard': standard} | ({'lightweight': lightweight} if lightweight else {})
    size = ' x '.join(f'{x:g}' for x in standard['size_mm'])
    out = [f'# {order.design}', '', f'{order.kind}, {order.karat} {order.colour} gold, {size} mm'
           + (f', inside {order.inner_diameter_mm:g} mm' if order.inner_diameter_mm else ''), '', '## Weight', '',
           *_weights(versions)]
    out += ['', '## Changed from the customer\'s picture', '', *(f'- {line}' for line in changed)] if changed else []
    out += [] if lightweight else ['', f'No lightweight version: {why_not}']
    if lightweight and lightweight.get('lightening', {}).get('strategy') == versions_.NOTHING:
        out += ['', f'Lightweight: {lightweight["lightening"]["says"]}; its files are the standard\'s.']
    out += _stones(standard['stone_plan'], order)
    for name, rep in versions.items():
        out += ['', f'## Machines, {name}', '', *machines_said(rep['machines'])]
        if rep['notes']:
            out += ['', '### To watch', '', *(f'- {n}' for n in rep['notes'])]
    out += _after_casting(piece)
    return '\n'.join([*out, '', '## From the designer', '', notes.strip() or '(nothing)', ''])
