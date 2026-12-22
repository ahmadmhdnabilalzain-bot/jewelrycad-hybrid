"""What the factory must read besides the numbers: the stone-in-place casting schedule and the warnings of the order.

    block = casting_schedule([stone_policy.construction_rules(...), ...])   # one rule set per stone row
    meta['casting'] = block                                                 # export prints it and the manifest carries it
    schedule_lines(block)                                                   # the lines on the spec sheet
    plain_warning(text)                                                     # a warning without the repo's own citations
"""
from __future__ import annotations

import re

STONE_IN_PLACE = 'stone-in-place'
TITLE = 'STONE-IN-PLACE CASTING'
LIMITS = ('burnout_max_c', 'flask_max_c')       # the lowest of all stones counts: one flask, one burnout
SCHEDULE = ('investment', 'resin', 'fill', 'cooling')
POLICY_CUT = {'cabochon_round': 'cabochon', 'mixed': 'round'}     # a row's shape -> stone_policy's cut
CITATION = re.compile(r'\s*\([^()]*(?:knowledge/|\.(?:csv|ya?ml|md|py)\b)[^()]*\)')


def casting_schedule(rules: list[dict]) -> dict | None:
    """One casting schedule for all stones cast in place, or None when none is. The strictest limits win; texts that
    differ between stone types (boric acid: needed for corundum, harmful to CZ) are all kept, each with its stones."""
    cip = [r for r in rules if r['cast_in_place']]
    if not cip:
        return None
    block = {'process': STONE_IN_PLACE, **{k: min(r['casting'][k] for r in cip) for k in LIMITS},
             'hold_at_cast_temp_min': max(r['casting']['hold_at_cast_temp_min'] for r in cip)}
    for key in SCHEDULE:
        texts: dict[str, list[str]] = {}
        for r in cip:
            texts.setdefault(r['casting'][key], []).append(r['stone_type'])
        block[key] = next(iter(texts)) if len(texts) == 1 else '; '.join(
            f"{', '.join(sorted(set(who)))}: {t}" for t, who in texts.items())
    for key, name in (('spec_sheet', 'stones'), ('factory_steps', 'steps')):
        block[name] = list(dict.fromkeys(line for r in cip for line in r['deliverables'][key]))
    block['src'] = sorted({s for r in cip for s in r['casting']['src']})
    return block


def casting_of_rows(rows: list[dict], stone_type: str, karat: int, colour: str) -> dict | None:
    """casting_schedule of a job's stone rows, from the stone policy of each one's cut and size."""
    import stone_policy as S
    return casting_schedule([S.construction_rules(stone_type, POLICY_CUT.get(r['shape'], r['shape']),
                                                  float(r['size_mm'][1]), karat, r['setting'], gold_colour=colour)
                             for r in rows if r['cast_in_place']])


def schedule_lines(block: dict) -> list[str]:
    """The block as printed. The limits come first and in numbers: the standard burnout destroys the stones."""
    return [f"Burnout max {block['burnout_max_c']} °C; flask max {block['flask_max_c']} °C at the pour, held "
            f"{block['hold_at_cast_temp_min']} min at casting temperature",
            f"Investment: {block['investment']}", f"Resin: {block['resin']}", f"Fill: {block['fill']}",
            f"Cooling: {block['cooling']}", *block['stones'], 'Steps: ' + ' > '.join(block['steps'])]


def plain_warning(text: str) -> str:
    return CITATION.sub('', text).strip()
