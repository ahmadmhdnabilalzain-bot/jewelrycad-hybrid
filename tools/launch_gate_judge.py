"""Part C's real judge, as one small dispatched step (ledger #54, #63; analysis/LAUNCH_GATE.md §3b).

Every part C judgment is applied at report time (launch_gate_c.refresh): the fidelity rubric (judgments.json), the
render rubric (render_judgments.json) and the blind A/B + house judgments (ab_judgments.json). So the CAD, the
measuring and the renders run in Claude sessions with the recorded judge (`launch_gate_local.py c-run`), the
session packs what the judge reads (`c-pack`: photo, each side's metal-only views, the A/B sheet; sides named x/y
only), and this script, on a small runner with ANTHROPIC_API_KEY (workflow `launch-gate`, stage `judge`), asks the Anthropic
judges and writes the three files in the recorded format, `judge: anthropic:<model>`. The session then reports with
`launch_gate_local.py c-merge --judgments <them>`. No CAD, no Blender, no Tripo.

    uv run python tools/launch_gate_judge.py --inputs gate/judge_in --house gate/house --out gate/judge_out

Calls per compared pair: 2 fidelity + 2 render + 1 A/B + 1 house (engine side), each one request. A failed call is
listed in errors.json and left unjudged (the report then reads "could not verify": a failure, never a pass).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import gate_rules as GR  # noqa: E402

METAL = '18k yellow gold'      # the benchmark order (launch_gate_c.KARAT); both sides rendered metal-only
MAX_REFS = 4                   # house reference images shown next to the engine piece


def _vision_record(j) -> dict:
    return {**j.scores, **j.gates, 'extraneous_geometry': j.extraneous_geometry, 'verdict': j.verdict,
            'reason': j.reason, 'judge': j.provider} | ({'parts': j.parts} if j.parts else {})


def _render_record(j) -> dict:
    return {**j.scores, 'verdict': j.verdict, 'reason': j.reason, 'defects': j.defects, 'judge': j.provider}


def judge_all(inputs: Path, house: Path | None, out: Path, vision=None, render=None, ab=None) -> dict:
    """inputs = an extracted c-pack zip (manifest.json). → {'judgments', 'render', 'ab', 'house', 'errors'}."""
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
            'protocol': 'blind: sides x/y only, engine/designer order hidden (launch_gate_local c-pack)',
            'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    res = {'judgments': {}, 'render': {}, 'ab': {}, 'house': {}, 'errors': []}

    def call(what, fn):
        try:
            return fn()
        except Exception as e:  # listed, left unjudged: the report reads "could not verify"
            res['errors'].append({'what': what, 'error': f'{type(e).__name__}: {e}'[:300]})
            return None

    for pid, ent in man['pairs'].items():
        photo = Image.open(inputs / ent['photo']).convert('RGB')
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
    out.mkdir(parents=True, exist_ok=True)
    (out / 'judgments.json').write_text(json.dumps({'judgments': res['judgments']}, indent=1))
    (out / 'render_judgments.json').write_text(json.dumps({'judgments': res['render']}, indent=1))
    (out / 'ab_judgments.json').write_text(json.dumps({'ab': res['ab'], 'house': res['house']}, indent=1))
    (out / 'errors.json').write_text(json.dumps(res['errors'], indent=1))
    return res


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Part C's real judge on a c-pack zip (needs ANTHROPIC_API_KEY).")
    ap.add_argument('--inputs', required=True, help='the extracted c-pack zip')
    ap.add_argument('--house', help='launch_gate.py c-house output (house reference images)')
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    res = judge_all(Path(a.inputs), Path(a.house) if a.house else None, Path(a.out))
    n = {k: len(res[k]) for k in ('judgments', 'render', 'ab', 'house')}
    print(json.dumps({'judged': n, 'errors': len(res['errors'])}))
    return 1 if res['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
