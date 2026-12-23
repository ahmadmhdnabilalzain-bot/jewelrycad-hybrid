"""Driver for issues #69 (set stones and colour inlays) and #75 (hidden sides) on the complex benchmark.

Stages (run in the retired workflow inlays-hidden, git history; the blind holdout is never touched):
  probe     Tripo balance vs what the plan still needs (no credits)
  generate  the off-angle photos the benchmark never generated or that need a second route:
            PLAN below, hard cap BUDGET credits / MAX_TASKS paid tasks, each paid output cached
  evaluate  on the cached benchmark meshes (release bench-complex-v1) and this run's GLBs:
            holders and cells (engine/inlays.py), hidden-side completion (engine/hidden_sides.py),
            then repair → castability → judge sheets, before and after (no credits)

usage: uv run python tools/inlays_hidden.py probe|generate|evaluate --work ih [--only CB05,CB13]
"""
from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

OUT_DIR = ROOT / 'analysis' / 'inlays_hidden'
MODEL = 'v3.1-20260211'  # the bench-complex-v1 model and settings, so routes compare like for like
AUTOFIX = True
# Paid plan (≤ 200 credits for this work): the two off-angle photos the benchmark never generated (single
# route, 40 each) and the multiview route on the two generated off-angle photos whose hidden parts were wrong
# (50 each: image-to-multiview 10 + multiview-to-model 40, analysis/multiview/MULTIVIEW_RESULTS.md).
PLAN = ['CB04:single', 'CB06:single', 'CB05:multiview', 'CB09:multiview']
BUDGET = 200.0
MAX_TASKS = 6  # paid tasks (a multiview generation is 2)
ESTIMATE = {'image-to-model': 40.0, 'image-to-multiview': 10.0, 'multiview-to-model': 40.0}
STEPS = {'single': ['image-to-model'], 'multiview': ['image-to-multiview', 'multiview-to-model']}


# ---------------------------------------------------------------------------------------------------------
# budget (counts this work's own credits_consumed, never balance deltas: the account is shared)

def task_files(tripo: Path) -> list[Path]:
    import tripo_generate as tg
    return tg.paid_records(tripo)


def step_of(path: Path) -> str:
    if '.mv.' in path.name:
        return 'image-to-multiview'
    return 'multiview-to-model' if '-multiview' in path.name else 'image-to-model'


def spent(tripo: Path) -> float:
    total = 0.0
    for p in task_files(tripo):
        rec = json.loads(p.read_text())
        if rec.get('cache_hit'):
            continue
        c = rec.get('credits_consumed')
        total += float(c) if c is not None else ESTIMATE[step_of(p)]
    return total


def paid_tasks(tripo: Path) -> int:
    return sum(1 for p in task_files(tripo) if not json.loads(p.read_text()).get('cache_hit'))


def remaining(tripo: Path, plan=PLAN) -> list[tuple[str, str]]:
    todo = []
    for item in plan:
        cid, route = item.split(':')
        hid = f'{cid}-{route}'
        if (tripo / f'{hid}.glb').exists():
            continue
        for step in STEPS[route]:
            done = (tripo / (f'{hid}.mv.task.json' if step == 'image-to-multiview' else f'{hid}.task.json')).exists()
            if not done:
                todo.append((hid, step))
    return todo


def budget_ok(spent_now: float, n_tasks: int, step: str, budget=BUDGET, max_tasks=MAX_TASKS) -> bool:
    return n_tasks + 1 <= max_tasks and spent_now + ESTIMATE[step] <= budget


def guard(tripo: Path, ledger: dict, hid: str, step: str, bal_fn):
    bal = bal_fn()
    s, n = spent(tripo), paid_tasks(tripo)
    ev = {'hid': hid, 'step': step, 'balance_before': bal, 'spent_before': s, 'tasks_before': n,
          'time': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    ledger['events'].append(ev)
    (tripo / 'ledger.json').write_text(json.dumps(ledger, indent=1))
    if not budget_ok(s, n, step) or bal < ESTIMATE[step]:
        ev['stopped'] = True
        (tripo / 'ledger.json').write_text(json.dumps(ledger, indent=1))
        raise SystemExit(f'stop before {hid} {step}: spent {s} of {BUDGET}, tasks {n} of {MAX_TASKS}, balance {bal}')
    print(f'{hid} {step}: spent {s:.0f} of {BUDGET:.0f}, tasks {n} of {MAX_TASKS}, balance {bal}')


# ---------------------------------------------------------------------------------------------------------
# probe / generate

def photo_of(work: Path, cid: str) -> Path:
    hits = sorted((work / 'photos').glob(f'{cid}.*'))
    if not hits:
        raise FileNotFoundError(f'{cid}: no photo in {work}/photos')
    return hits[0]


def upload_png(work: Path, cid: str) -> Path:
    """The exact Tripo upload: the bench's own preprocessed PNG when it exists, else preprocess now."""
    import tripo_generate as tg
    bench = work / 'bench' / f'{cid}.input.png'
    if bench.exists():
        return bench
    return tg.preprocess_photo(cid, photo_of(work, cid), work / 'tripo')


def stage_probe(a):
    import tripo_generate as tg
    tripo = Path(a.work) / 'tripo'
    tripo.mkdir(parents=True, exist_ok=True)
    hdr = {'Authorization': f'Bearer {tg.api_key()}'}
    base = tg.pick_base(hdr)
    bal = tg.balance(base, hdr)
    todo = remaining(tripo)
    need = sum(ESTIMATE[s] for _, s in todo)
    s, n = spent(tripo), paid_tasks(tripo)
    print(f'plan {PLAN}\nremaining {todo}\nbalance {bal}, spent {s}, need {need}, budget {BUDGET}, '
          f'tasks {n} + {len(todo)} of {MAX_TASKS}')
    ok = bal >= need and s + need <= BUDGET and n + len(todo) <= MAX_TASKS
    print('OK' if ok else 'SHORT')
    return 0 if ok else 1


def stage_generate(a):
    import tripo_cache
    import tripo_generate as tg
    work = Path(a.work)
    tripo = work / 'tripo'
    tripo.mkdir(parents=True, exist_ok=True)
    hdr = {'Authorization': f'Bearer {tg.api_key()}'}
    base = tg.pick_base(hdr)
    lp = tripo / 'ledger.json'
    ledger = json.loads(lp.read_text()) if lp.exists() else {'events': []}
    store = tripo_cache.default_store()
    for item in PLAN:
        cid, route = item.split(':')
        if a.only and cid not in a.only:
            continue
        hid = f'{cid}-{route}'
        if (tripo / f'{hid}.glb').exists():
            print(f'{hid}: exists, skipped')
            continue
        png = upload_png(work, cid)
        before = lambda step, hid=hid: guard(tripo, ledger, hid, step, lambda: tg.balance(base, hdr))  # noqa: E731
        if route == 'single':
            tg.generate(base, hid, png, MODEL, hdr, tripo, AUTOFIX, before_paid=before)
        else:
            # the multiview route has its own cache key: same photo + model, settings tagged with the route
            settings = {**tripo_cache.settings_from_body(tg.request_body('-', MODEL, AUTOFIX)), 'route': 'multiview'}
            key = tripo_cache.cache_key(png.read_bytes(), MODEL, settings)
            task = store.get(key, tripo / f'{hid}.glb') if store is not None else None
            if task is not None:
                (tripo / f'{hid}.task.json').write_text(json.dumps({**task, 'cache_hit': key}, indent=1))
                print(f'{hid}: cache hit {key[:12]}, 0 credits')
                continue
            d = tg.generate_multiview(base, hid, png, MODEL, hdr, tripo, AUTOFIX, before_paid=before)
            if store is not None:
                store.put(key, tripo / f'{hid}.glb', d, {'model': MODEL, 'settings': settings, 'design': hid,
                                                        'source': 'tools/inlays_hidden.py'})
                print(f'{hid}: stored in the cache as {key[:12]}')
        ledger['events'].append({'hid': hid, 'done': True, 'balance_after': tg.balance(base, hdr),
                                 'spent_total': spent(tripo)})
        lp.write_text(json.dumps(ledger, indent=1))
    print(f'done: spent {spent(tripo):.0f} credits in {paid_tasks(tripo)} paid tasks')


# ---------------------------------------------------------------------------------------------------------
# evaluate

def stage_evaluate(a):
    import evaluate_inlays_hidden as ev
    work = Path(a.work)
    jobs = ev.jobs(work, a.only)
    path = work / 'eval' / 'results.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    done = {r['id']: r for r in json.loads(path.read_text())} if path.exists() else {}
    with multiprocessing.get_context('spawn').Pool(1, maxtasksperchild=1) as pool:
        for r in pool.imap(_eval_one, [(j, str(work)) for j in jobs]):
            print(json.dumps(r, default=str)[:3000], flush=True)
            done[r['id']] = r
            path.write_text(json.dumps([done[k] for k in sorted(done)], indent=1, default=str))


def _eval_one(args):
    job, work = args
    import evaluate_inlays_hidden as ev
    try:
        return ev.evaluate(job, Path(work))
    except Exception as e:  # noqa: BLE001 - one failed design is a result, not a crash of the run
        return {'id': job['id'], 'error': repr(e)[:500], 'trace': traceback.format_exc()[-3000:]}


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument('stage', choices=['probe', 'generate', 'evaluate'])
    p.add_argument('--work', default='ih')
    p.add_argument('--only', default='')
    a = p.parse_args(argv)
    a.only = [x for x in a.only.split(',') if x]
    return {'probe': stage_probe, 'generate': stage_generate, 'evaluate': stage_evaluate}[a.stage](a) or 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
