"""Part C's judges (ledger #54; analysis/LAUNCH_GATE.md §5): the judge step of .github/workflows/launch-gate.yml.

`pack` lays out what the judges read from the pair jobs' outputs: the photo, each side's metal-only views and the
blind A/B sheet, in folders x/ and y/ that never say which side is the engine. `judge_all` asks the live judges and
writes the three judgment files that launch_gate_c.report applies, each bound to the sha256 of the images it judged.

    uv run python tools/launch_gate_judge.py --results gate/c_out --photos gate/c_in --house gate/house --out gate/judged

Calls per compared pair: 2 fidelity + 2 render + 1 A/B + 1 house (engine side), each one request. A failed call is
listed in errors.json and left unjudged (the report then reads "could not verify": a failure, never a pass).
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import gate_rules as GR  # noqa: E402
import preprocess  # noqa: E402

METAL = '18k yellow gold'      # the benchmark order (launch_gate_c.KARAT); both sides rendered metal-only
MAX_REFS = 4                   # house reference images shown next to the engine piece


def _vision_record(j) -> dict:
    return {**j.scores, **j.gates, 'extraneous_geometry': j.extraneous_geometry, 'verdict': j.verdict,
            'reason': j.reason, 'judge': j.provider} | ({'parts': j.parts} if j.parts else {})


def _render_record(j) -> dict:
    return {**j.scores, 'verdict': j.verdict, 'reason': j.reason, 'defects': j.defects, 'judge': j.provider}


def pack(results: Path, photos: Path, dest: Path) -> dict:
    """The judges' inputs of every compared pair under `results` → the manifest (also dest/manifest.json)."""
    import ab_judge as A
    import launch_gate_c as C
    rows = {r['id']: r for r in C.plan()['pairs']}
    man = {'run': None, 'engine_sha': None, 'pairs': {}}

    def put(src: Path, name: str) -> str:
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest / name)
        return name
    for f in sorted(results.glob('*/result.json')):
        r = json.loads(f.read_text())
        pid, run = r['id'], r.get('run') or {}
        if not (r.get('engine') or {}).get('render'):
            continue
        man |= {'run': run.get('nonce'), 'engine_sha': run.get('engine_sha')}
        photo = photos / pid / rows[pid]['source']['photo']
        ent = {'photo': put(photo, f'{pid}/photo{photo.suffix}'), 'sides': {}}
        key = A.order(pid)
        for slot, label in (('x', key['A']), ('y', key['B'])):  # x = sheet A, y = sheet B
            files = ((r.get(label) or {}).get('render') or {}).get('files') or []
            if not files:
                continue
            views = [put(f.parent / f'render_{label}' / fn, f'{pid}/{slot}/view{i}{Path(fn).suffix}')
                     for i, fn in enumerate(files[:C.FIDELITY_VIEWS])]
            ent['sides'][slot] = {'views': views, 'hero': views[0], 'record_as': f'{pid}:{label}',
                                  'house': label == 'engine'}
        sheet = (r.get('ab') or {}).get('sheet')
        if sheet:
            ent['ab'] = put(f.parent / 'sheets' / sheet, f'{pid}/ab.jpg')
        man['pairs'][pid] = ent
    GR.write_json(dest / 'manifest.json', man)
    return man


def judge_all(inputs: Path, house: Path | None, out: Path, vision=None, render=None, ab=None) -> dict:
    """inputs = a `pack` folder (manifest.json). → {'judgments', 'render', 'ab', 'house', 'errors'}."""
    import ab_judge as A
    import judge as J
    import render_judge as RJ
    from PIL import Image
    vision = vision or J.AnthropicVisionProvider()
    render = render or RJ.AnthropicRenderProvider()
    ab = ab or A.AnthropicABProvider()
    man = json.loads((inputs / 'manifest.json').read_text())
    refs = []
    if house and (house / 'house.json').exists():
        refs = [house / r['file'] for r in json.loads((house / 'house.json').read_text()) if r.get('file')][:MAX_REFS]
    meta = {'run': man.get('run'), 'engine_sha': man.get('engine_sha'),
            'protocol': 'blind: sides x/y only, engine/designer order hidden (pack)',
            'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    res = {'judgments': {}, 'render': {}, 'ab': {}, 'house': {}, 'errors': []}

    def call(what, fn):
        try:
            return fn()
        except Exception as e:  # listed, left unjudged: the report reads "could not verify"
            res['errors'].append({'what': what, 'error': f'{type(e).__name__}: {e}'[:300]})
            return None

    def save():
        for name, content in (('judgments.json', {'judgments': res['judgments']}),
                              ('render_judgments.json', {'judgments': res['render']}),
                              ('ab_judgments.json', {'ab': res['ab'], 'house': res['house']}),
                              ('errors.json', res['errors'])):
            GR.write_json(out / name, content)

    save()
    for pid, ent in man['pairs'].items():
        photo = preprocess.open_photo(inputs / ent['photo']).convert('RGB')
        for slot, side in sorted(ent['sides'].items()):
            key = side['record_as']
            sha = [GR.file_sha256(inputs / v) for v in side['views']]  # what was judged: launch_gate_c.bound_judgment
            views = [Image.open(inputs / v).convert('RGB') for v in side['views']]
            j = call(f'{key} fidelity', lambda: vision.judge(views, photo, key=key))
            if j is not None:
                res['judgments'][key] = _vision_record(j) | meta | {'inputs_sha256': sha}
            j = call(f'{key} render', lambda: render.judge_render(views[0], METAL, False, key=key))
            if j is not None:
                res['render'][key] = _render_record(j) | meta | {'inputs_sha256': sha[:1]}
            if side.get('house') and refs:
                h = call(f'{pid} house', lambda: ab.judge_house(inputs / side['hero'], refs, pid))
                if h is not None:
                    res['house'][pid] = {'finish': h.finish, 'render': h.render,
                                         'indistinguishable': h.indistinguishable, 'reason': h.reason,
                                         'judge': h.provider, 'refs': [r.name for r in refs],
                                         'inputs_sha256': sha[:1]} | meta
        if ent.get('ab'):
            j = call(f'{pid} ab', lambda: ab.judge_ab(inputs / ent['ab'], pid))
            if j is not None:
                res['ab'][pid] = {**j.choices, 'reason': j.reason, 'judge': j.provider,
                                  'inputs_sha256': [GR.file_sha256(inputs / ent['ab'])]} | meta
        save()  # after every pair: a run that is cut keeps the answers already paid for
    return res


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Part C's live judges (needs ANTHROPIC_API_KEY).")
    ap.add_argument('--results', required=True, help='<pair id>/result.json with its renders and sheets')
    ap.add_argument('--photos', required=True, help='<pair id>/<photo>, as launch_gate.py c-fetch leaves them')
    ap.add_argument('--house', help='launch_gate.py c-house output (house reference images)')
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    pack(Path(a.results), Path(a.photos), GR.fresh_dir(Path(a.out) / 'inputs', ('manifest.json',)))
    res = judge_all(Path(a.out) / 'inputs', Path(a.house) if a.house else None, Path(a.out))
    n = {k: len(res[k]) for k in ('judgments', 'render', 'ab', 'house')}
    print(json.dumps({'judged': n, 'errors': len(res['errors'])}))
    return 1 if res['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
