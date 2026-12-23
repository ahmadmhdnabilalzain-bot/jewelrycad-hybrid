"""The second jeweller: compares the build with the photo, and never saw how it was built.

It gets the photo, the checker's own pictures and the measured facts. Not the builder's notes: a good story must not pass
a bad piece. The card and the rule are the ones every hand-built piece is judged by (agent/JUDGE.md, bench/judging.py): each
reading grades the elements, the rule says yes or no, two of three readings decide.
"""
from __future__ import annotations

import json

from bench import coarse_look, judging
import preprocess

from .model import NoAnswer
from .workshop import ToolError, picture

SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['elements', 'worst', 'workmanship'],
    'properties': {
        'elements': judging.elements_schema(),
        'worst': {'type': 'string', 'description': 'the one thing to correct first, or "nothing"'},
        'workmanship': {'type': 'string', 'description': 'what a jeweller would object to on any side (floating, melted, '
                                                         'crossing where it should not, sharp on the skin), or "nothing"'}}}


def _finished(who: str, model, content: list[dict], system: str, **how) -> tuple[list[str], str | None]:
    """(the texts, the model that answered) of one finished answer. An answer that cannot be used is a tool's error, so the job goes on; only the
    end of the job's time goes through."""
    try:
        got = model.say([{'role': 'user', 'content': content}], system, **how)
        if got['stop_reason'] != 'end_turn':
            raise NoAnswer(got['stop_reason'], got['stop_reason'])
    except NoAnswer as e:
        if e.reason == 'time':
            raise
        raise ToolError(f'the {who} gave no usable answer ({e}); nothing is wrong with your files') from e
    return [b['text'] for b in got['content'] if b['type'] == 'text'], got.get('model')


def _reading(model, content: list[dict]) -> dict:
    texts, answered = _finished('judge', model, content, judging.card(), schema=SCHEMA, max_tokens=32_000)
    try:
        said = json.loads(texts[-1])
        if why := judging.unsupported(said['elements'], said['worst']):
            raise ValueError(why)
    except (IndexError, KeyError, ValueError) as e:
        raise ToolError(f'the judge gave no usable answer ({e!r:.200}); nothing is wrong with your files') from e
    return said | {'same_piece': judging.verdict(said['elements']), 'model': answered}


CLOSE_CARD = (
    'A judge raised one remark against an earlier copy of the piece in a photo. The picture shows one place, enlarged '
    "alike: the customer's photo on the left, the new build on the right. Judge that remark only and nothing else.\n"
    'GONE: the build now has at this place what the photo has there.\n'
    'STILL THERE: it does not, or the picture does not show the thing the remark is about.\n'
    "NEW FAULT HERE: the remark's fault is gone, and the build now has another fault at this place.")
CLOSE_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['answer', 'seen'],
    'properties': {'answer': {'type': 'string', 'enum': ['GONE', 'STILL THERE', 'NEW FAULT HERE']},
                   'seen': {'type': 'string', 'description': 'what the right half shows there, in a few words'}}}


def close(model, sheet, remark: dict, measure: dict) -> tuple[str, str | None]:
    """(the answer for bench.judging.settle, the model that gave it) on one remark. Not the builder, and not told what
    the builder changed or hopes: only the remark, the two halves and the measure before and after."""
    text = (f'The remark: {remark["element"]} ({remark["grade"].lower()}). The photo has: {remark["photo"]}. The earlier '
            f'build had: {remark["build"]}.\nMeasured before: {measure["before"]}. After: {measure["after"]}.')
    content = [{'type': 'text', 'text': text}, picture(preprocess.open_photo(sheet).convert('RGB'))]
    texts, answered = _finished('closing judge', model, content, CLOSE_CARD, schema=CLOSE_SCHEMA, max_tokens=8_000)
    try:
        said = json.loads(texts[-1])
        if said['answer'] not in CLOSE_SCHEMA['properties']['answer']['enum']:
            raise ValueError(said['answer'])
        return f'{said["answer"]}: {said["seen"]}', answered
    except (IndexError, KeyError, ValueError) as e:
        raise ToolError(f'the closing judge gave no usable answer ({e!r:.200}); nothing is wrong with your files') from e


def coarse(model, sheet: dict) -> str:
    """One reader's words on a rough build. sheet: the picture block of bench.coarse_look's sheet. Nothing is tallied."""
    texts, _ = _finished('coarse reader', model, [sheet], coarse_look.CARD.format(sheet='below'), max_tokens=16_000)
    return '\n'.join(texts).strip() or 'The reader said nothing.'


def judge(model, photo, pictures: dict, facts: dict) -> dict:
    """{'same_piece', 'yes', 'of', 'worst_difference', 'differences', 'workmanship', 'readings', 'models'}. The differences are those of
    the readings that said no (of all, when it passed), the faults of the main elements first."""
    from PIL import Image
    content = [{'type': 'text', 'text': 'The customer\'s photo:'}, picture(preprocess.open_photo(photo).convert('RGB'))]
    for name, path in pictures.items():
        content += [{'type': 'text', 'text': f'The build, {"same camera as the photo, polished" if name == "photo" else name}:'},
                    picture(preprocess.open_photo(path).convert('RGB'))]
    content.append({'type': 'text', 'text': 'Measured on the files: ' + json.dumps(facts, sort_keys=True)})
    answered: dict[str, dict] = {}                                    # the same answer twice is one reader
    for _ in range(judging.READERS):
        reading = _reading(model, content)
        answered.setdefault(judging._same(reading), reading)
        readings = list(answered.values())
        if len(readings) >= judging.NEEDED:
            break
    counted = judging.tally(readings)
    same, yes = counted['same_piece'], counted['yes']
    told = [r for r in readings if bool(judging.remarks([r])) is not same] or readings
    found = [e for e in counted['remarks']]
    found.sort(key=lambda e: (e['grade'] == 'WEAK', not e['main']))
    return {'same_piece': same, 'yes': yes, 'of': len(readings), 'worst_difference': told[0]['worst'], 'differences': found,
            'workmanship': '; '.join(r['workmanship'] for r in told), 'readings': readings,
            'models': list(dict.fromkeys(r['model'] for r in readings if r['model']))}
