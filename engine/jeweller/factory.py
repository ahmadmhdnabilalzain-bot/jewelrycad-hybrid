"""The page a gold factory reads first: what it is, what each version weighs, which machines can make it, what to watch.

    page(order, standard, lightweight, why_no_lightweight, notes)  ->  markdown

Everything on it was measured on the written files (bench.versions, bench.machines); nothing is worded stronger here than
it was found there.
"""
from __future__ import annotations

from bench import machines


def _weights(versions: dict[str, dict]) -> list[str]:
    rows = ['| | cast, gold only | after polishing (estimate) | gold to melt (estimate) | with stones |', '|---|---|---|---|---|']
    for name, rep in versions.items():
        w = rep['weight']
        low, high = w['polished_g_range']
        rows.append(f'| {name} | **{w["cast_g"]:.2f} g** | {low:.2f} to {high:.2f} g | {w["melt_g"][0]:.1f} to '
                    f'{w["melt_g"][1]:.1f} g | {w["total_g"]:.2f} g |')
    return rows


def _answers(found: dict[str, dict], label) -> list[str]:
    yes = [label(n) for n, a in found.items() if a['answer'] == 'yes']
    no = [f'- {label(n)}: {"; ".join(a["why"])}' for n, a in found.items() if a['answer'] == 'no']
    return ['Can make it: ' + (', '.join(yes) or 'none of the machines we know') + '.', *(['', 'Cannot:', *no] if no else [])]


def machines_said(table: dict) -> list[str]:
    printers_known = machines.pattern_machines()
    casters = {m['id']: f'{m["maker"].split(" (")[0]} {m["model"]}' for m in machines.casting_data()['machines']}
    out = ['### Printing the pattern', '', *_answers(table['printers'], lambda n: printers_known[n]['label']), '',
           '### Casting', '', *_answers(table['casters'], casters.get)]
    for pattern, a in table['casting_process'].items():
        out += [f'- {pattern} pattern: ' + ('fills' if a['answer'] == 'yes' else 'does NOT fill')
                + ''.join(f'; {x}' for x in (*a['why'], *a.get('risks', ())))]
    unknown = sorted({f'{casters[n]}: {u}' for n, a in table['casters'].items() for u in a['unknown'] if 'flask' in u})
    return [*out, *(['', 'Not published by the maker: ' + '; '.join(unknown) + '.'] if unknown else [])]


def page(order, standard: dict, lightweight: dict | None, why_not: str | None, notes: str) -> str:
    versions = {'standard': standard} | ({'lightweight': lightweight} if lightweight else {})
    size = ' x '.join(f'{x:g}' for x in standard['size_mm'])
    out = [f'# {order.design}', '', f'{order.kind}, {order.karat} {order.colour} gold, {size} mm'
           + (f', inside {order.inner_diameter_mm:g} mm' if order.inner_diameter_mm else ''), '', '## Weight', '',
           *_weights(versions)]
    out += [] if lightweight else ['', f'No lightweight version: {why_not}']
    for name, rep in versions.items():
        out += ['', f'## Machines, {name}', '', *machines_said(rep['machines'])]
        if rep['notes']:
            out += ['', '### To watch', '', *(f'- {n}' for n in rep['notes'])]
    return '\n'.join([*out, '', '## From the designer', '', notes.strip() or '(nothing)', ''])
