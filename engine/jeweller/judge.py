"""The second jeweller: compares the build with the photo, and never saw how it was built.

It gets the photo, the checker's own pictures and the measured facts. Not the builder's notes: a good story must not pass
a bad piece. The card and the rule are the ones every hand-built piece is judged by (agent/JUDGE.md, bench/judging.py): each
reading grades the elements, the rule says yes or no, two of three readings decide.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from bench import coarse_look, judging

from .workshop import picture

SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['elements', 'worst', 'workmanship'],
    'properties': {
        'elements': judging.elements_schema(),
        'worst': {'type': 'string', 'description': 'the one thing to correct first, or "nothing"'},
        'workmanship': {'type': 'string', 'description': 'what a jeweller would object to on any side (floating, melted, '
                                                         'crossing where it should not, sharp on the skin), or "nothing"'}}}


def _reading(model, content: list[dict]) -> dict:
    got = model.say([{'role': 'user', 'content': content}], judging.card(), schema=SCHEMA, max_tokens=32_000)
    said = json.loads(next(b['text'] for b in reversed(got['content']) if b['type'] == 'text'))
    return said | {'same_piece': judging.verdict(said['elements'])}


def coarse(model, sheet: dict) -> str:
    """One reader's words on a rough build. sheet: the picture block of bench.coarse_look's sheet. Nothing is tallied."""
    got = model.say([{'role': 'user', 'content': [sheet]}], coarse_look.CARD.format(sheet='below'), max_tokens=16_000)
    return '\n'.join(b['text'] for b in got['content'] if b['type'] == 'text').strip() or 'The reader said nothing.'


def judge(model, photo, pictures: dict, facts: dict) -> dict:
    """{'same_piece', 'yes', 'of', 'worst_difference', 'differences', 'workmanship', 'readings'}. The differences are those of
    the readings that said no (of all, when it passed), the faults of the main elements first."""
    from PIL import Image
    content = [{'type': 'text', 'text': 'The customer\'s photo:'}, picture(Image.open(photo).convert('RGB'))]
    for name, path in pictures.items():
        content += [{'type': 'text', 'text': f'The build, {"same camera as the photo, polished" if name == "photo" else name}:'},
                    picture(Image.open(path).convert('RGB'))]
    content.append({'type': 'text', 'text': 'Measured on the files: ' + json.dumps(facts, sort_keys=True)})
    # the first NEEDED readers are asked side by side: each is blind to the others, and the rule wants them all anyway.
    # None of them can read the others' prompt cache, so each pays for the pictures once
    with ThreadPoolExecutor(judging.NEEDED) as beside:
        sent = [beside.submit(_reading, model, content) for _ in range(judging.NEEDED)]
        readings = [f.result() for f in sent]           # not `map`: it may cancel the second when the first fails
    yes = sum(r['same_piece'] for r in readings)
    while len(readings) < judging.READERS and judging.NEEDED not in (yes, len(readings) - yes):   # they disagree
        readings.append(_reading(model, content))
        yes = sum(r['same_piece'] for r in readings)
    same = yes >= judging.NEEDED
    told = [r for r in readings if r['same_piece'] == same]
    found = [e for r in told for e in r['elements'] if e['grade'] in (*judging.FAULTS, 'WEAK')]
    found.sort(key=lambda e: (e['grade'] == 'WEAK', not e['main']))
    return {'same_piece': same, 'yes': yes, 'of': len(readings), 'worst_difference': told[0]['worst'], 'differences': found,
            'workmanship': '; '.join(r['workmanship'] for r in told), 'readings': readings}
